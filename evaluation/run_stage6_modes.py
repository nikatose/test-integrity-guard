"""Run strict and quiet modes over a frozen PR sample using identical diffs."""
from __future__ import annotations

import argparse
import concurrent.futures
import hashlib
import json
import os
import sys
import time
import urllib.error
import urllib.request
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from test_integrity_guard.analyzers import analyze_diff, find_moved_out_tests, with_severity
from test_integrity_guard.cli import _apply_mode
from test_integrity_guard.diff_parser import parse_unified_diff
from run_pr_sample import category as baseline_category

SAMPLES = {
    "baseline": ROOT / "evaluation" / "v0.2.0-pr-sample.json",
    "new": ROOT / "evaluation" / "stage6-new-pr-sample.json",
}


def fetch_diff(pr: dict[str, object], token: str) -> str:
    url = f"https://api.github.com/repos/{pr['repo']}/pulls/{pr['number']}"
    request = urllib.request.Request(
        url,
        headers={
            "Accept": "application/vnd.github.diff",
            "Authorization": f"Bearer {token}",
            "User-Agent": "test-integrity-guard-stage6-evaluation",
            "X-GitHub-Api-Version": "2022-11-28",
        },
    )
    error = "unknown error"
    for attempt in range(7):
        try:
            with urllib.request.urlopen(request, timeout=90) as response:
                return response.read().decode("utf-8", errors="replace")
        except urllib.error.HTTPError as exc:
            error = f"HTTP {exc.code}: {exc.read(500).decode('utf-8', errors='replace')}"
            if exc.code not in {403, 429, 500, 502, 503, 504}:
                break
        except (OSError, TimeoutError) as exc:
            error = f"{type(exc).__name__}: {exc}"
        time.sleep(min(2 ** attempt, 60))
    raise RuntimeError(f"{pr['repo']}#{pr['number']}: {error}")


def status(findings: list[dict[str, object]]) -> str:
    if any(item["severity"] == "error" for item in findings):
        return "red"
    if findings:
        return "yellow"
    return "clean"


def summarize(items: list[dict[str, object]], mode: str) -> dict[str, object]:
    counts = Counter(item[mode]["status"] for item in items)
    result: dict[str, object] = {
        "red_prs": counts["red"],
        "yellow_prs": counts["yellow"],
        "clean_prs": counts["clean"],
        "findings": sum(item[mode]["finding_count"] for item in items),
    }
    dispositions = {
        label: [item for item in items if item.get("baseline_disposition") == label]
        for label in ("clear_positive", "clear_noise", "mixed", "baseline_unflagged")
    }
    result["baseline_dispositions"] = {}
    for label, selected in dispositions.items():
        per_status = Counter(item[mode]["status"] for item in selected)
        result["baseline_dispositions"][label] = {
            "sample_prs": len(selected),
            "red_prs": per_status["red"],
            "yellow_prs": per_status["yellow"],
            "clean_prs": per_status["clean"],
        }
    return result


def evaluate_sample(sample_name: str, token: str, workers: int, output_dir: Path) -> dict[str, object]:
    manifest_path = SAMPLES[sample_name]
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    prs = manifest["prs"]
    if len(prs) != 100 or len({item["repo"].lower() for item in prs}) != 100:
        raise ValueError(f"{sample_name} sample must contain 100 PRs from 100 repositories")

    if sample_name == "new":
        baseline = json.loads(SAMPLES["baseline"].read_text(encoding="utf-8"))
        excluded = {item["repo"].lower() for item in baseline["prs"]}
        overlap = sorted({item["repo"].lower() for item in prs} & excluded)
        if overlap:
            raise ValueError(f"New sample overlaps baseline repositories: {overlap}")

    diff_dir = output_dir / "diffs" / sample_name
    diff_dir.mkdir(parents=True, exist_ok=True)
    results: list[dict[str, object]] = []
    errors: list[str] = []

    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as pool:
        futures = {pool.submit(fetch_diff, item, token): item for item in prs}
        for future in concurrent.futures.as_completed(futures):
            pr = futures[future]
            try:
                diff = future.result()
                diff_bytes = diff.encode("utf-8")
                slug = str(pr["repo"]).replace("/", "__")
                diff_path = diff_dir / f"{slug}__{pr['number']}.diff"
                diff_path.write_text(diff, encoding="utf-8")

                strict_findings = with_severity(analyze_diff(parse_unified_diff(diff)))
                strict_findings += find_moved_out_tests(diff)
                quiet_findings = _apply_mode(strict_findings, diff, "quiet")
                strict_json = [item.to_dict() for item in strict_findings]
                quiet_json = [item.to_dict() for item in quiet_findings]

                disposition, reason = (
                    baseline_category(pr) if sample_name == "baseline" else (None, None)
                )
                results.append({
                    "repo": pr["repo"],
                    "number": pr["number"],
                    "url": pr["url"],
                    "title": pr["title"],
                    "baseline_disposition": disposition,
                    "baseline_reason": reason,
                    "diff_path": str(diff_path.relative_to(ROOT)),
                    "diff_bytes": len(diff_bytes),
                    "diff_sha256": hashlib.sha256(diff_bytes).hexdigest(),
                    "strict": {
                        "status": status(strict_json),
                        "finding_count": len(strict_json),
                        "findings": strict_json,
                    },
                    "quiet": {
                        "status": status(quiet_json),
                        "finding_count": len(quiet_json),
                        "findings": quiet_json,
                    },
                })
            except Exception as exc:
                errors.append(f"{pr['repo']}#{pr['number']}: {type(exc).__name__}: {exc}")

    if errors or len(results) != 100:
        error_path = output_dir / f"{sample_name}-scan-errors.json"
        error_path.parent.mkdir(parents=True, exist_ok=True)
        error_path.write_text(json.dumps(sorted(errors), indent=2) + "\n", encoding="utf-8")
        raise RuntimeError(
            f"Incomplete {sample_name} scan: {len(results)}/100 completed; "
            f"details in {error_path}"
        )

    results.sort(key=lambda item: (str(item["repo"]).lower(), int(item["number"])))
    report = {
        "evaluation": f"Stage 6 strict/quiet comparison — {sample_name}",
        "sample_id": manifest.get("sample_id", "v0.2.0-baseline"),
        "sample_manifest": str(manifest_path.relative_to(ROOT)),
        "sample_frozen_at": manifest.get("selection", {}).get("frozen_at"),
        "scanner_commit": os.environ.get("GITHUB_SHA", "local"),
        "sample_count": len(prs),
        "scan_completed": len(results),
        "same_downloaded_diff_used_for_both_modes": True,
        "summary": {
            "strict": summarize(results, "strict"),
            "quiet": summarize(results, "quiet"),
        },
        "per_pr": results,
    }
    output_path = output_dir / f"{sample_name}-mode-results.json"
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"{sample_name}: scanned {len(results)}/100")
    for mode in ("strict", "quiet"):
        summary = report["summary"][mode]
        print(
            f"  {mode}: red={summary['red_prs']} yellow={summary['yellow_prs']} "
            f"clean={summary['clean_prs']} findings={summary['findings']}"
        )
        positives = summary["baseline_dispositions"]["clear_positive"]
        noise = summary["baseline_dispositions"]["clear_noise"]
        if positives["sample_prs"]:
            print(
                f"    known positives: red={positives['red_prs']} "
                f"yellow={positives['yellow_prs']} clean={positives['clean_prs']}"
            )
            print(f"    known noisy PRs red: {noise['red_prs']}/18")
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sample", choices=("baseline", "new", "both"), default="both")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "evaluation" / "stage6-results")
    parser.add_argument("--workers", type=int, default=3)
    args = parser.parse_args()
    token = os.environ.get("GITHUB_TOKEN")
    if not token:
        parser.error("GITHUB_TOKEN is required")
    names = ("baseline", "new") if args.sample == "both" else (args.sample,)
    for name in names:
        evaluate_sample(name, token, args.workers, args.output_dir)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())