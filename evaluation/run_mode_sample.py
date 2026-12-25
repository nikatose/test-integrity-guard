"""Evaluate a frozen external PR sample in strict and quiet modes."""
from __future__ import annotations

import argparse
import concurrent.futures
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
from test_integrity_guard.diff_parser import has_malformed_hunk, parse_unified_diff

OLD_POSITIVES = {
    ("lucabose80-cmd/Frontline-Helion", 86),
    ("silverberdi/beastie-studio", 44),
    ("respinozav/pedidos.distribuidoratridente.cl", 71),
    ("amalali44/Cin-Match", 1),
    ("colemak1/mythras-character-forge", 68),
    ("OscarMeMe/kompisduellen", 98),
}
OLD_NOISE = {
    ("DeandreT/frico", 192), ("Namitchuke/ai-pm-learning-system", 9),
    ("inno-rs/embedded_innodb", 451), ("Sibhimanyu/squeak", 577),
    ("GrochowskiMichal/Moduo", 1057), ("nycguy/saco-coast-watch", 9),
    ("idodekerobo/draft", 144), ("girapphe/memostem-plugins", 75),
    ("apavlex/adhelloleadsos", 458), ("JPBattaglia/NinoSite", 52),
    ("Mr-Tat/CE-Addition-simple", 8), ("mindlindevelopersia/factura", 19),
    ("mitkogeorgiev17/StorageLens", 92), ("yuliia1024/easy_cook.backend", 19),
    ("PodioTickets/backend", 204), ("R4yHarris/github-agent-roster", 98),
    ("acg-box/decodex", 2166), ("CivicTechTO/toronto-bids", 232),
}
OLD_MIXED = {("jorgeluis594/yoyos", 707)}


def fetch_diff(pr: dict[str, object], token: str) -> str:
    repo = str(pr["repo"])
    number = int(pr["number"])
    url = f"https://api.github.com/repos/{repo}/pulls/{number}"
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
    for attempt in range(6):
        try:
            with urllib.request.urlopen(request, timeout=90) as response:
                return response.read().decode("utf-8", errors="replace")
        except urllib.error.HTTPError as exc:
            error = f"HTTP {exc.code}: {exc.read(500).decode('utf-8', errors='replace')}"
            if exc.code not in {403, 429, 500, 502, 503, 504}:
                break
        except (OSError, TimeoutError) as exc:
            error = f"{type(exc).__name__}: {exc}"
        time.sleep(min(2 ** attempt, 30))
    raise RuntimeError(f"{repo}#{number}: {error}")


def evaluate(sample_path: Path, token: str, workers: int, diff_dir: Path) -> dict[str, object]:
    manifest = json.loads(sample_path.read_text(encoding="utf-8"))
    prs = manifest["prs"]
    if len(prs) != 100 or len({item["repo"].lower() for item in prs}) != 100:
        raise ValueError("Expected exactly 100 PRs from 100 distinct repositories.")
    if sample_path.name == "stage6-new-pr-sample.json":
        baseline = json.loads((ROOT / "evaluation" / "v0.2.0-pr-sample.json").read_text(encoding="utf-8"))
        baseline_repos = {item["repo"].lower() for item in baseline["prs"]}
        overlap = baseline_repos.intersection(item["repo"].lower() for item in prs)
        if overlap:
            raise ValueError(f"Independent sample overlaps baseline repositories: {sorted(overlap)}")
        if not manifest.get("selection", {}).get("frozen_at"):
            raise ValueError("Independent sample must record a freeze timestamp before scanning.")

    scans: list[dict[str, object]] = []
    errors: list[str] = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as pool:
        futures = {pool.submit(fetch_diff, pr, token): pr for pr in prs}
        for future in concurrent.futures.as_completed(futures):
            pr = futures[future]
            try:
                diff = future.result()
                if not diff or has_malformed_hunk(diff):
                    raise ValueError('empty or malformed PR diff')
                diff_dir.mkdir(parents=True, exist_ok=True)
                diff_file = diff_dir / (str(pr["repo"]).replace("/", "__") + f"__{pr['number']}.diff")
                diff_file.write_text(diff, encoding="utf-8")
                base_findings = with_severity(analyze_diff(parse_unified_diff(diff)))
                base_findings += find_moved_out_tests(diff)
                strict = _apply_mode(base_findings, diff, "strict")
                quiet = _apply_mode(base_findings, diff, "quiet")
                scans.append({
                    "repo": pr["repo"],
                    "number": pr["number"],
                    "url": pr["url"],
                    "title": pr["title"],
                    "merged_at": pr.get("merged_at"),
                    "diff_bytes": len(diff.encode("utf-8")),
                    "diff_file": str(diff_file.relative_to(ROOT)),
                    "strict_findings": [item.to_dict() for item in strict],
                    "quiet_findings": [item.to_dict() for item in quiet],
                })
            except Exception as exc:
                errors.append(f"{pr['repo']}#{pr['number']}: {type(exc).__name__}: {exc}")

    if errors:
        raise RuntimeError("Incomplete scan; report rejected:\n" + "\n".join(sorted(errors)))

    scans.sort(key=lambda item: (str(item["repo"]).lower(), int(item["number"])))
    modes: dict[str, object] = {}
    for mode in ("strict", "quiet"):
        field = f"{mode}_findings"
        per_pr = []
        for item in scans:
            findings = item[field]
            errors_count = sum(f["severity"] == "error" for f in findings)
            warnings_count = sum(f["severity"] == "warning" for f in findings)
            status = "red" if errors_count else "yellow" if warnings_count else "clean"
            per_pr.append({
                "repo": item["repo"], "number": item["number"], "url": item["url"],
                "title": item["title"], "status": status,
                "error_findings": errors_count, "warning_findings": warnings_count,
                "total_findings": len(findings), "findings": findings,
            })

        summary: dict[str, object] = {
            "red_prs": sum(x["status"] == "red" for x in per_pr),
            "yellow_prs": sum(x["status"] == "yellow" for x in per_pr),
            "clean_prs": sum(x["status"] == "clean" for x in per_pr),
            "total_findings": sum(x["total_findings"] for x in per_pr),
            "by_rule": dict(sorted(Counter(
                f["rule_id"] for x in per_pr for f in x["findings"]
            ).items())),
        }
        if sample_path.name == "v0.2.0-pr-sample.json":
            def status_counts(keys: set[tuple[str, int]]) -> dict[str, int]:
                counts = Counter(
                    x["status"] for x in per_pr
                    if (x["repo"], x["number"]) in keys
                )
                return {name: counts.get(name, 0) for name in ("red", "yellow", "clean")}
            summary["six_known_positive_prs"] = status_counts(OLD_POSITIVES)
            summary["eighteen_known_noise_prs"] = status_counts(OLD_NOISE)
            summary["known_noise_prs_that_are_red"] = [
                f"{x['repo']}#{x['number']}" for x in per_pr
                if (x["repo"], x["number"]) in OLD_NOISE and x["status"] == "red"
            ]
            summary["mixed_pr_status"] = status_counts(OLD_MIXED)
        modes[mode] = {"summary": summary, "per_pr": per_pr}

    return {
        "evaluation": "frozen external PR sample — strict vs quiet",
        "sample_file": sample_path.name,
        "sample_selection": manifest.get("selection"),
        "scanner_commit": os.environ.get("GITHUB_SHA", "local"),
        "sample_count": len(prs),
        "scan_completed": len(scans),
        "modes": modes,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sample", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--workers", type=int, default=2)
    args = parser.parse_args()
    token = os.environ.get("GITHUB_TOKEN")
    if not token:
        parser.error("GITHUB_TOKEN is required")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    diff_dir = args.output.parent / (args.output.stem + "-diffs")
    report = evaluate(args.sample, token, args.workers, diff_dir)
    args.output.write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print(f"Scanned: {report['scan_completed']}/{report['sample_count']}")
    for mode, result in report["modes"].items():
        summary = result["summary"]
        print(
            f"{mode}: red={summary['red_prs']} yellow={summary['yellow_prs']} "
            f"clean={summary['clean_prs']} findings={summary['total_findings']}"
        )
        if "six_known_positive_prs" in summary:
            print(f"  six known positives: {summary['six_known_positive_prs']}")
            print(f"  known noise red: {len(summary['known_noise_prs_that_are_red'])}/18")
    print(f"Full report: {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
