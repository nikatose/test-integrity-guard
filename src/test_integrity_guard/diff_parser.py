""""Minimal unified-diff parser; it never opens or executes changed files."""

from __future__ import annotations

import ast
import re
from collections.abc import Iterable, Iterator

from .models import DiffLine

_HUNK_RE = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")
# Match each Git path token independently. A plain (.+) (.+) split is
# ambiguous when either quoted path contains spaces.
_DIFF_HEADER_RE = re.compile(r'^diff --git ("(?:\\.|[^"\\])*"|\S+) ("(?:\\.|[^"\\])*"|\S+)$')


def _decode_path(raw_path: str, prefix: str) -> str | None:
    """Decode a Git-quoted path token and remove its a/ or b/ prefix."""
    token = raw_path.strip()
    if token.startswith('"'):
        try:
            token = ast.literal_eval(token)
        except (SyntaxError, ValueError):
            return None
        if not isinstance(token, str):
            return None
        # Git quotes non-ASCII UTF-8 bytes as octal escapes. Python's
        # literal parser maps those bytes to Latin-1 code points, so recover
        # the original UTF-8 path when that byte sequence is valid.
        try:
            token = token.encode("latin-1").decode("utf-8")
        except UnicodeError:
            pass
    if not isinstance(token, str) or not token.startswith(prefix):
        return None
    return token[len(prefix):]

def parse_unified_diff(source: str | Iterable[str]) -> list[DiffLine]:
    """Parse unified diff text into source lines with old/new line numbers.

    File headers and hunk metadata are ignored. Lines outside hunks are ignored.
    Each parsed line also retains its hunk identity so analyzers never compare
    unrelated edits from separate regions of the same file.
    """
    lines: Iterator[str] = iter(source.splitlines() if isinstance(source, str) else source)
    current_path: str | None = None
    current_old_path: str | None = None
    current_new_path: str | None = None
    old_line: int | None = None
    new_line: int | None = None
    hunk_id: int | None = None
    old_remaining = new_remaining = 0
    next_hunk_id = 0
    parsed: list[DiffLine] = []

    for raw in lines:
        line = raw.rstrip("\r\n")

        if line.startswith("diff --git "):
            match = _DIFF_HEADER_RE.match(line)
            current_old_path = _decode_path(match.group(1), "a/") if match else None
            current_new_path = _decode_path(match.group(2), "b/") if match else None
            current_path = current_new_path or current_old_path
            old_line = new_line = hunk_id = None
            old_remaining = new_remaining = 0
            next_hunk_id = 0
            continue

        if line.startswith("+++ ") and old_line is None:
            candidate = line[4:].split("\t", 1)[0].strip()
            if candidate == "/dev/null":
                current_new_path = None
            else:
                decoded = _decode_path(candidate, "b/")
                if decoded is not None:
                    current_new_path = decoded
            current_path = current_new_path or current_old_path
            continue

        if line.startswith("--- ") and old_line is None:
            candidate = line[4:].split("\t", 1)[0].strip()
            if candidate == "/dev/null":
                current_old_path = None
            else:
                decoded = _decode_path(candidate, "a/")
                if decoded is not None:
                    current_old_path = decoded
            current_path = current_new_path or current_old_path
            continue

        hunk = _HUNK_RE.match(line)
        if hunk:
            old_line = int(hunk.group(1))
            old_remaining = int(hunk.group(2)) if hunk.group(2) is not None else 1
            new_line = int(hunk.group(3))
            new_remaining = int(hunk.group(4)) if hunk.group(4) is not None else 1
            hunk_id = next_hunk_id
            next_hunk_id += 1
            if old_remaining == 0 and new_remaining == 0:
                old_line = new_line = hunk_id = None
            continue
        if line.startswith("@@"):
            # A malformed hunk header ends the previous hunk; never interpret
            # following additions/deletions using stale line-number state.
            old_line = new_line = hunk_id = None
            old_remaining = new_remaining = 0
            continue

        if current_path is None or old_line is None or new_line is None:
            continue

        if line.startswith("\\ No newline at end of file"):
            continue

        if line.startswith("+"):
            if new_remaining <= 0:
                old_line = new_line = hunk_id = None
                old_remaining = new_remaining = 0
                continue
            parsed.append(
                DiffLine(current_path, "add", line[1:], new_line=new_line, hunk_id=hunk_id, old_path=current_old_path)
            )
            new_line += 1
            new_remaining -= 1
        elif line.startswith("-"):
            if old_remaining <= 0:
                old_line = new_line = hunk_id = None
                old_remaining = new_remaining = 0
                continue
            parsed.append(
                DiffLine(current_path, "delete", line[1:], old_line=old_line, hunk_id=hunk_id, old_path=current_old_path)
            )
            old_line += 1
            old_remaining -= 1
        elif line.startswith(" "):
            if old_remaining <= 0 or new_remaining <= 0:
                old_line = new_line = hunk_id = None
                old_remaining = new_remaining = 0
                continue
            parsed.append(
                DiffLine(
                    current_path, "context", line[1:],
                    old_line=old_line, new_line=new_line, hunk_id=hunk_id,
                    old_path=current_old_path,
                )
            )
            old_line += 1
            new_line += 1
            old_remaining -= 1
            new_remaining -= 1
        else:
            # An unexpected line inside a hunk invalidates the remainder.
            old_line = new_line = hunk_id = None
            old_remaining = new_remaining = 0
            continue

        if old_remaining == 0 and new_remaining == 0:
            old_line = new_line = hunk_id = None

    return parsed


def has_malformed_hunk(source: str) -> bool:
    """Return whether any hunk has fewer or more lines than its header says."""
    old = new = 0
    for line in source.splitlines():
        match = _HUNK_RE.match(line)
        if match or line.startswith("diff --git "):
            if old or new:
                return True
            if match:
                old = int(match.group(2) or 1)
                new = int(match.group(4) or 1)
        elif old or new:
            if line.startswith("-"):
                old -= 1
            elif line.startswith("+"):
                new -= 1
            elif line.startswith(" "):
                old -= 1
                new -= 1
            elif not line.startswith("\\"):
                return True
            if old < 0 or new < 0:
                return True
    return bool(old or new)
