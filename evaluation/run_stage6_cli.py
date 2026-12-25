"""Evaluate frozen PR samples through the actual TIG CLI, not inferred severities.

Use a directory of raw unified PR diffs ({owner}__{repo}__{number}.diff)
downloaded once for each sample. Both modes see the exact same bytes.
"""
from __future__ import annotations

import argparse
import concurrent.futures
import hashlib
import json
import os
import subprocess
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
from run_pr_sample import category as baseline_category


def one(pr, diff_dir, sample, annotations):
    repo, number = pr["repo"], pr["number"]
    path = diff_dir / f"{repo.replace('/', '__')}__{number}.diff"
    item = {"repo": repo, "number": number, "url": pr["url"], "title": pr["title"]}
    if sample == "baseline":
        item["disposition"], item["reason"] = baseline_category(pr)
    else:
        label = annotations.get((repo, number), {})
        item["disposition"] = label.get("disposition", "uncertain")
        item["reason"] = label.get("reason", "No annotation available")
    try:
        data = path.read_bytes()
        if not data.startswith(b"diff --git "):
            raise ValueError("not a unified Git diff")
    except (OSError, ValueError) as exc:
        item["error"] = str(exc)
        item.update({mode: {"status": "scan_error"} for mode in ("strict", "quiet")})
        return item
    item["diff_sha256"] = hashlib.sha256(data).hexdigest()
    item["diff_bytes"] = len(data)
    env = {**os.environ, "PYTHONPATH": str(ROOT / "src")}
    for mode in ("strict", "quiet"):
        try:
            run = subprocess.run(
                [sys.executable, "-m", "test_integrity_guard", "--mode", mode, "--format", "json"],
                input=data, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env,
                cwd=ROOT, timeout=120, check=False,
            )
            if run.returncode not in (0, 1):
                raise ValueError(f"CLI exit {run.returncode}: {run.stderr.decode(errors='replace')[:500]}")
            report = json.loads(run.stdout)
            findings = report["findings"]
            status = "red" if run.returncode == 1 else ("yellow" if findings else "clean")
            item[mode] = {
                "status": status, "exit_code": run.returncode,
                "finding_count": len(findings),
                "by_rule": report["summary"]["by_rule"],
                "by_severity": report["summary"]["by_severity"],
            }
        except (ValueError, OSError, subprocess.TimeoutExpired) as exc:
            item[mode] = {"status": "scan_error", "error": str(exc)}
    return item


def summary(items, mode):
    statuses = ("red", "yellow", "clean", "scan_error")
    labels = sorted({item["disposition"] for item in items})
    result = {"statuses": {s: sum(i[mode]["status"] == s for i in items) for s in statuses}}
    result["by_disposition"] = {
        label: {s: sum(i["disposition"] == label and i[mode]["status"] == s for i in items)
                for s in statuses} for label in labels
    }
    result["findings"] = sum(i[mode].get("finding_count", 0) for i in items)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sample", choices=("baseline", "new"), required=True)
    parser.add_argument("--diff-dir", type=Path, required=True)
    parser.add_argument("--annotations", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()
    manifest_path = ROOT / "evaluation" / ("v0.2.0-pr-sample.json" if args.sample == "baseline" else "stage6-new-pr-sample.json")
    manifest_bytes = manifest_path.read_bytes()
    manifest = json.loads(manifest_bytes)
    prs = manifest["prs"]
    if len(prs) != 100 or len({pr["repo"].lower() for pr in prs}) != 100:
        raise ValueError("Sample must contain 100 distinct repositories")
    annotation_hash = None
    annotations = {}
    if args.sample == "new":
        baseline = json.loads((ROOT / "evaluation" / "v0.2.0-pr-sample.json").read_bytes())
        if {p["repo"].lower() for p in prs} & {p["repo"].lower() for p in baseline["prs"]}:
            raise ValueError("New sample overlaps baseline repositories")
        if args.annotations is None:
            parser.error("New sample requires pre-scan annotation file")
        annotation_bytes = args.annotations.read_bytes()
        annotation_hash = hashlib.sha256(annotation_bytes).hexdigest()
        annotation_file = json.loads(annotation_bytes)
        annotations = {(p["repo"], p["number"]): p for p in annotation_file["annotations"]}
        if set(annotations) != {(p["repo"], p["number"]) for p in prs}:
            raise ValueError("Annotation must cover exactly the frozen PRs")
    scanner = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    with concurrent.futures.ThreadPoolExecutor(max_workers=args.workers) as pool:
        results = list(pool.map(lambda p: one(p, args.diff_dir, args.sample, annotations), prs))
    summaries = {mode: summary(results, mode) for mode in ("strict", "quiet")}
    report = {
        "sample": args.sample, "manifest_sha256": hashlib.sha256(manifest_bytes).hexdigest(),
        "annotation_sha256": annotation_hash, "scanner_commit": scanner,
        "sample_count": len(results), "same_diff_bytes_for_both_modes": True,
        "classification": "red = default CLI exit 1; yellow = findings with exit 0; clean = no findings with exit 0; scan_error = not evaluated",
        "summary": summaries, "per_pr": results,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(summaries, indent=2))
    return 1 if any(s["statuses"]["scan_error"] for s in summaries.values()) else 0


if __name__ == "__main__":
    raise SystemExit(main())
