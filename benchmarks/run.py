"""Evaluate the labeled benchmark corpus with the current analyzer."""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from test_integrity_guard.analyzers import analyze_diff  # noqa: E402
from test_integrity_guard.diff_parser import parse_unified_diff  # noqa: E402

RULES = tuple(f"TIG00{number}" for number in range(1, 10))


def load_cases(benchmark_dir: Path) -> list[dict[str, Any]]:
    """Load and validate cases.jsonl without third-party dependencies."""
    manifest = benchmark_dir / "cases.jsonl"
    if not manifest.is_file():
        raise ValueError(f"benchmark manifest not found: {manifest}")

    cases: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    for line_number, raw in enumerate(manifest.read_text(encoding="utf-8").splitlines(), 1):
        if not raw.strip():
            continue
        try:
            case = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise ValueError(f"{manifest}:{line_number}: invalid JSON: {exc}") from exc
        if not isinstance(case, dict):
            raise ValueError(f"{manifest}:{line_number}: each case must be a JSON object")

        required = ("id", "diff", "source_type", "language", "framework", "expected_rules")
        missing = [key for key in required if key not in case]
        if missing:
            raise ValueError(f"{manifest}:{line_number}: missing fields: {', '.join(missing)}")
        case_id = case["id"]
        if not isinstance(case_id, str) or not case_id:
            raise ValueError(f"{manifest}:{line_number}: id must be a non-empty string")
        if case_id in seen_ids:
            raise ValueError(f"{manifest}:{line_number}: duplicate case id: {case_id}")
        seen_ids.add(case_id)

        if not isinstance(case["source_type"], str) or case["source_type"] not in {"synthetic", "real_world"}:
            raise ValueError(f"{manifest}:{line_number}: invalid source_type")
        if not isinstance(case["language"], str) or not case["language"]:
            raise ValueError(f"{manifest}:{line_number}: language must be a non-empty string")
        if not isinstance(case["framework"], str) or not case["framework"]:
            raise ValueError(f"{manifest}:{line_number}: framework must be a non-empty string")
        expected = case["expected_rules"]
        if (
            not isinstance(expected, list)
            or any(not isinstance(rule, str) or rule not in RULES for rule in expected)
            or len(expected) != len(set(expected))
        ):
            raise ValueError(f"{manifest}:{line_number}: expected_rules must contain unique TIG001-TIG007 IDs")

        provenance = case.get("provenance")
        if case["source_type"] == "real_world":
            if not isinstance(provenance, dict) or not provenance.get("url") or not provenance.get("note"):
                raise ValueError(f"{manifest}:{line_number}: real_world cases require provenance.url and provenance.note")

        diff_name = case["diff"]
        if not isinstance(diff_name, str) or not diff_name:
            raise ValueError(f"{manifest}:{line_number}: diff must be a non-empty relative path")
        benchmark_root = benchmark_dir.resolve()
        diff_path = (benchmark_root / diff_name).resolve()
        if not diff_path.is_relative_to(benchmark_root) or diff_path.suffix != ".diff" or not diff_path.is_file():
            raise ValueError(f"{manifest}:{line_number}: diff must point to an existing benchmark .diff file")
        case = dict(case)
        case["_diff_path"] = diff_path
        cases.append(case)

    if not cases:
        raise ValueError(f"benchmark manifest contains no cases: {manifest}")
    return cases


def _ratio(numerator: int, denominator: int) -> float | None:
    return numerator / denominator if denominator else None


def evaluate(cases: list[dict[str, Any]]) -> dict[str, Any]:
    """Return per-rule confusion metrics and exact-case accuracy."""
    counts = {
        rule: {"tp": 0, "fp": 0, "fn": 0, "tn": 0}
        for rule in RULES
    }
    source_counts: Counter[str] = Counter()
    exact_matches = 0
    mismatches: list[dict[str, Any]] = []

    for case in cases:
        source_counts[case["source_type"]] += 1
        diff_text = case["_diff_path"].read_text(encoding="utf-8")
        predicted = {finding.rule_id for finding in analyze_diff(parse_unified_diff(diff_text))}
        expected = set(case["expected_rules"])
        if predicted == expected:
            exact_matches += 1
        else:
            mismatches.append({
                "id": case["id"],
                "expected_rules": sorted(expected),
                "predicted_rules": sorted(predicted),
            })
        for rule in RULES:
            if rule in expected and rule in predicted:
                counts[rule]["tp"] += 1
            elif rule not in expected and rule in predicted:
                counts[rule]["fp"] += 1
            elif rule in expected and rule not in predicted:
                counts[rule]["fn"] += 1
            else:
                counts[rule]["tn"] += 1

    for values in counts.values():
        values["precision"] = _ratio(values["tp"], values["tp"] + values["fp"])
        values["recall"] = _ratio(values["tp"], values["tp"] + values["fn"])

    totals = {
        key: sum(values[key] for values in counts.values())
        for key in ("tp", "fp", "fn", "tn")
    }
    totals["precision"] = _ratio(totals["tp"], totals["tp"] + totals["fp"])
    totals["recall"] = _ratio(totals["tp"], totals["tp"] + totals["fn"])

    return {
        "case_count": len(cases),
        "source_type_counts": dict(sorted(source_counts.items())),
        "exact_match_cases": exact_matches,
        "exact_match_accuracy": _ratio(exact_matches, len(cases)),
        "micro": totals,
        "rules": counts,
        "mismatches": mismatches,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Evaluate the Test Integrity Guard benchmark corpus.")
    parser.add_argument("--benchmark-dir", type=Path, default=ROOT / "benchmarks")
    parser.add_argument("--json", action="store_true", help="print the complete report as JSON")
    args = parser.parse_args()

    try:
        report = evaluate(load_cases(args.benchmark_dir))
    except (OSError, ValueError) as exc:
        parser.error(str(exc))

    if args.json:
        print(json.dumps(report, indent=2, sort_keys=True))
    else:
        print(f"Cases: {report['case_count']} ({report['source_type_counts']})")
        print(
            "Exact case match: "
            f"{report['exact_match_cases']}/{report['case_count']} "
            f"({report['exact_match_accuracy']:.1%})"
        )
        print("\nRule       TP   FP   FN   TN   Precision   Recall")
        for rule, values in report["rules"].items():
            precision = "n/a" if values["precision"] is None else f"{values['precision']:.1%}"
            recall = "n/a" if values["recall"] is None else f"{values['recall']:.1%}"
            print(
                f"{rule:<10} {values['tp']:>3}  {values['fp']:>3}  "
                f"{values['fn']:>3}  {values['tn']:>3}  {precision:>9}  {recall:>7}"
            )
        print(
            f"Micro      {report['micro']['tp']:>3}  {report['micro']['fp']:>3}  "
            f"{report['micro']['fn']:>3}  {report['micro']['tn']:>3}  "
            f"{report['micro']['precision']:.1%}  {report['micro']['recall']:.1%}"
        )
        if report["mismatches"]:
            print("\nMismatches:")
            for item in report["mismatches"]:
                print(
                    f"- {item['id']}: expected {item['expected_rules']}, "
                    f"got {item['predicted_rules']}"
                )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
