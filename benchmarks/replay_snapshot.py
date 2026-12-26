"""Freeze/compare full CLI outputs on repository and private archived diff data.

Archives are read as bytes only. No extracted code or scripts are executed.
"""
from __future__ import annotations

import argparse
import concurrent.futures
import contextlib
import gzip
import hashlib
import io
import json
import pathlib
import sys
import zipfile

ARCHIVES = {
    "tig-v040-fresh-holdout-freeze.zip": ("98c3df8bb00de765bb69245e9e1daa4ec64468ecc40bd76ca0e2d7b5d64716df", 280),
    "tig-targeted-holdout-20261226-freeze.zip": ("0e6e94598dc24d2f7175d1b8056e7d3557b476f1ada4323a0cb9207cb8dd539d", 178),
    "tig-next-holdout-20261225-raw.zip": ("7670ea10cc37a16e3a66b0a17773c856354765371236bac24d742dd908525fb6", 99),
}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def capture(name_and_raw):
    from test_integrity_guard.cli import main

    name, raw = name_and_raw
    text = raw.decode("utf-8", errors="surrogateescape")
    results = {}
    # All inputs: full JSON with findings, exit code, stdout and stderr.
    # In-repository inputs: also compare human text and GitHub rendering.
    formats = ("json", "text", "github") if name.startswith("repo/") else ("json",)
    for mode in ("strict", "quiet"):
        for fmt in formats:
            output, errors = io.StringIO(), io.StringIO()
            before = sys.stdin
            try:
                sys.stdin = io.StringIO(text)
                with contextlib.redirect_stdout(output), contextlib.redirect_stderr(errors):
                    status = main(["--mode", mode, "--format", fmt])
            finally:
                sys.stdin = before
            results[f"{mode}/{fmt}"] = {
                "status": status, "stdout": output.getvalue(), "stderr": errors.getvalue()
            }
    return name, {"sha256": sha(raw), "bytes": len(raw), "results": results}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=pathlib.Path, action="append", required=True)
    parser.add_argument("--output", type=pathlib.Path, required=True)
    parser.add_argument("--expect", type=pathlib.Path)
    parser.add_argument("--workers", type=int, default=6)
    args = parser.parse_args()
    if {p.name for p in args.archive} != set(ARCHIVES) or len(args.archive) != len(ARCHIVES):
        parser.error("provide all three verified archives exactly once")
    root = pathlib.Path.cwd()
    inputs = {}
    for pattern in ("benchmarks/**/*.diff", "tests/fixtures/**/*.diff", "examples/*.diff"):
        for path in root.glob(pattern):
            inputs["repo/" + str(path.relative_to(root))] = path.read_bytes()
    for archive in args.archive:
        expected_hash, count = ARCHIVES[archive.name]
        if sha(archive.read_bytes()) != expected_hash:
            raise ValueError(f"archive hash mismatch: {archive.name}")
        with zipfile.ZipFile(archive) as z:
            names = [n for n in z.namelist() if n.startswith("raw/") and n.endswith(".diff")]
            if len(names) != count or len(set(names)) != count:
                raise ValueError(f"archive count mismatch: {archive.name}")
            for name in names:
                inputs["archive/" + archive.name + "/" + name] = z.read(name)
    with concurrent.futures.ProcessPoolExecutor(max_workers=args.workers) as pool:
        result = dict(pool.map(capture, sorted(inputs.items()), chunksize=1))
    data = json.dumps(result, sort_keys=True, ensure_ascii=True, separators=(",", ":")).encode()
    args.output.write_bytes(gzip.compress(data, mtime=0))
    print(json.dumps({"inputs": len(result), "runs": sum(len(v["results"]) for v in result.values()),
                      "full_output_sha256": sha(data), "compressed_sha256": sha(args.output.read_bytes())}))
    if args.expect:
        frozen = gzip.decompress(args.expect.read_bytes())
        if data != frozen:
            other = json.loads(frozen)
            changed = [name for name in sorted(set(result) | set(other)) if result.get(name) != other.get(name)]
            print("Differences (input identifiers only):", changed)
            return 1
        print("COMPLETE OUTPUT MATCH: byte-for-byte, all inputs and modes")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
