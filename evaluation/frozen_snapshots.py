"""Load verified historical PR patches as data; no network or PR code execution."""
from __future__ import annotations

import gzip
import hashlib
import json
from pathlib import Path

MISSING = {
    ("iouchatti/reMath", 23),
    ("haroonmaqbool/hackx6-bin-bole", 1),
    ("Viviana-M/gestion-obras-SECAR", 56),
    ("icefoxtail/AP------", 1109),
}


def load_snapshots(directory: Path, prs: list[dict], historical: Path):
    """Fail closed on every discrepancy beyond the four explicitly lost sources."""
    if len(prs) != 100 or len({p["repo"] for p in prs}) != 100:
        raise ValueError("Expected frozen 100 PR identities")
    reference = json.loads(historical.read_text(encoding="utf-8"))
    rows = reference["per_pr"]
    if len(rows) != 100 or [(x["repo"], x["number"]) for x in rows] != [(x["repo"], x["number"]) for x in prs]:
        raise ValueError("Historical hash identities do not match the frozen sample")
    index = json.loads((directory / "manifest.json").read_text(encoding="utf-8"))
    entries = index["entries"]
    if (index["sample_count"], index["available"], index["missing"], len(entries)) != (100, 96, 4, 100):
        raise ValueError("Expected exactly 96 saved snapshots and four documented losses")
    available, missing, filenames = {}, [], set()
    for i, (pr, row, entry) in enumerate(zip(prs, rows, entries), 1):
        key = (pr["repo"], pr["number"])
        sha, size = row["diff_sha256"], row["diff_bytes"]
        if (entry["index"], entry["repo"], entry["number"], entry["expected_sha256"], entry["expected_bytes"]) != (
                f"{i:03}", *key, sha, size):
            raise ValueError("Snapshot identity or historical hash changed")
        if key in MISSING:
            if (entry["status"] != "unavailable" or entry.get("http") != 404 or
                "file" in entry or row["disposition"] != "baseline_unflagged" or
                any(row[m]["status"] != "clean" for m in ("strict", "quiet"))):
                raise ValueError("Missing entries must remain exactly the documented historically unflagged PRs")
            missing.append({"repo": key[0], "number": key[1], "url": pr["url"],
                            "reason": "HTTP 404, historical bytes not recovered",
                            "historical_sha256": sha,
                            "historical_strict": row["strict"]["status"],
                            "historical_quiet": row["quiet"]["status"],
                            "current_status": "not_scanned"})
            continue
        name = f"{i:03}.diff.gz"
        if (entry["status"] != "verified" or entry.get("file") != name or
                entry.get("sha256") != sha or entry.get("bytes") != size):
            raise ValueError(f"Missing or unverified snapshot: {key}")
        path = directory / name
        if not path.is_file() or path.is_symlink():
            raise ValueError(f"Missing or unsafe snapshot: {key}")
        with gzip.open(path, "rb") as stream:
            data = stream.read(size + 1)
        if len(data) != size or hashlib.sha256(data).hexdigest() != sha:
            raise ValueError(f"Snapshot checksum mismatch: {key}")
        available[key] = data.decode("utf-8")
        filenames.add(name)
    if len(available) != 96 or {(x["repo"], x["number"]) for x in missing} != MISSING:
        raise ValueError("Unexpected snapshot coverage")
    if {p.name for p in directory.glob("*.diff.gz")} != filenames:
        raise ValueError("Unexpected snapshot file(s)")
    return available, missing
