"""Minimal unified-diff parser; it never opens or executes changed files."""

from __future__ import annotations

import re
from collections.abc import Iterable, Iterator

from .models import DiffLine

_HUNK_RE = re.compile(r"^@@ -(\d+)(?:,\d+)? \+(\d+)(?:,\d+)? @@")
_DIFF_HEADER_RE = re.compile(r"^diff --git a/(.+) b/(.+)$")


def parse_unified_diff(source: str | Iterable[str]) -> list[DiffLine]:
    """Parse unified diff text into source lines with old/new line numbers.

    File headers and hunk metadata are ignored. Lines outside hunks are ignored.
    Each parsed line also retains its hunk identity so analyzers never compare
    unrelated edits from separate regions of the same file.
    """
    lines: Iterator[str] = iter(source.splitlines() if isinstance(source, str) else source)
    current_path: str | None = None
    old_line: int | None = None
    new_line: int | None = None
    hunk_id: int | None = None
    next_hunk_id = 0
    parsed: list[DiffLine] = []

    for raw in lines:
        line = raw.rstrip("\r\n")

        if line.startswith("diff --git "):
            match = _DIFF_HEADER_RE.match(line)
            current_path = match.group(2) if match else None
            old_line = new_line = hunk_id = None
            next_hunk_id = 0
            continue

        if line.startswith("+++ "):
            candidate = line[4:].strip()
            if candidate != "/dev/null":
                current_path = candidate.removeprefix("b/")
            continue

        if line.startswith("--- "):
            continue

        hunk = _HUNK_RE.match(line)
        if hunk:
            old_line = int(hunk.group(1))
            new_line = int(hunk.group(2))
            hunk_id = next_hunk_id
            next_hunk_id += 1
            continue

        if current_path is None or old_line is None or new_line is None:
            continue

        if line.startswith("\\ No newline at end of file"):
            continue

        if line.startswith("+"):
            parsed.append(
                DiffLine(current_path, "add", line[1:], new_line=new_line, hunk_id=hunk_id)
            )
            new_line += 1
        elif line.startswith("-"):
            parsed.append(
                DiffLine(current_path, "delete", line[1:], old_line=old_line, hunk_id=hunk_id)
            )
            old_line += 1
        elif line.startswith(" "):
            parsed.append(
                DiffLine(
                    current_path, "context", line[1:],
                    old_line=old_line, new_line=new_line, hunk_id=hunk_id,
                )
            )
            old_line += 1
            new_line += 1

    return parsed
