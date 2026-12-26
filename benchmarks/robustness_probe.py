"""Measure the installed CLI on synthetic large diffs; never execute patch code."""
import argparse
import json
import statistics
import subprocess
import sys
import time

try:
    import resource
except ImportError:
    resource = None


def synthetic_diff(files: int) -> bytes:
    return "".join(
        f"diff --git a/tests/test_{i}.py b/tests/test_{i}.py\n"
        f"--- a/tests/test_{i}.py\n+++ b/tests/test_{i}.py\n"
        "@@ -1,2 +1,3 @@\n def test_value():\n"
        "     assert value() == 1\n+    # harmless comment\n"
        for i in range(files)
    ).encode()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--files", type=int, default=3000)
    parser.add_argument("--repeat", type=int, default=3)
    args = parser.parse_args()
    if args.files < 1 or args.repeat < 1:
        parser.error("files and repeat must be positive")
    diff = synthetic_diff(args.files)
    report = {"files": args.files, "bytes": len(diff), "modes": {}}
    for mode in ("quiet", "strict"):
        times = []
        for _ in range(args.repeat):
            start = time.perf_counter()
            result = subprocess.run(
                [sys.executable, "-m", "test_integrity_guard", "--mode", mode],
                input=diff, capture_output=True, timeout=120,
            )
            times.append(time.perf_counter() - start)
            if result.returncode != 0 or b"No test-integrity issues" not in result.stdout:
                raise RuntimeError("synthetic clean diff did not return the expected clean result")
        report["modes"][mode] = {
            "seconds": [round(t, 3) for t in times],
            "median_seconds": round(statistics.median(times), 3),
            # Linux reports KiB; macOS reports bytes. This is the cumulative
            # maximum RSS of completed subprocesses, not Python heap size.
            "child_peak_rss_kib": (
                round(resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss /
                      (1024 if sys.platform == "darwin" else 1), 1)
                if resource else None
            ),
        }
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
