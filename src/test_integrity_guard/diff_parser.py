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
    lines: Iterator[str] = iter(source.split("\n") if isinstance(source, str) else source)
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
    """Reject incomplete/unusable textual patches before scanning.

    The low-level parser deliberately recovers partial data for callers that
    inspect individual lines. A security gate must not report that such an
    incomplete scan is clean. Recognize Git's metadata-only and opaque binary
    sections separately from text hunks.
    """
    old = new = 0
    paths: tuple[str | None, str | None] = (None, None)
    file_open = False
    file_change = False
    old_header = False
    binary = False
    metadata: set[str] = set()
    empty_blob_index = False
    known_metadata = (
        "index ", "old mode ", "new mode ", "new file mode ",
        "deleted file mode ", "similarity index ", "dissimilarity index ",
        "rename from ", "rename to ", "copy from ", "copy to ",
    )

    def complete_metadata() -> bool:
        return (
            {"old mode ", "new mode "} <= metadata
            or {"rename from ", "rename to "} <= metadata
            or {"copy from ", "copy to "} <= metadata
            # Preserve legacy non-attribution for isolated rename records.
            or bool({"rename from ", "rename to "} & metadata)
            or (("new file mode " in metadata or "deleted file mode " in metadata)
                and empty_blob_index)
        )

    def finish_file() -> bool:
        return not file_open or (file_change or complete_metadata())

    for raw in source.split("\n"):
        line = raw.rstrip("\r")
        if old or new:
            if line.startswith("-"):
                old -= 1
            elif line.startswith("+"):
                new -= 1
            elif line.startswith(" "):
                old -= 1
                new -= 1
            elif line == "\\ No newline at end of file":
                continue
            else:
                return True
            if old < 0 or new < 0:
                return True
            continue

        if line.startswith("diff --git "):
            if not finish_file():
                return True
            match = _DIFF_HEADER_RE.match(line)
            paths = ((_decode_path(match.group(1), "a/"), _decode_path(match.group(2), "b/"))
                     if match else (None, None))
            file_open, file_change, old_header, binary = True, False, False, False
            metadata = set()
            empty_blob_index = False
            continue
        if binary:
            # Git binary patch payload is encoded, not a textual hunk.
            continue
        if line.startswith("--- "):
            # Plain unified diffs may start a new file without a Git header.
            if file_change:
                paths = (None, None)
                file_change = False
                metadata = set()
                empty_blob_index = False
            elif old_header:
                return True
            raw_path = line[4:].split("\t", 1)[0].strip()
            decoded = _decode_path(raw_path, "a/")
            if raw_path != "/dev/null" and decoded is None:
                return True
            paths = (decoded, None)
            file_open, old_header = True, True
            continue
        if line.startswith("+++ "):
            if not old_header:
                return True
            raw_path = line[4:].split("\t", 1)[0].strip()
            decoded = _decode_path(raw_path, "b/")
            if raw_path != "/dev/null" and decoded is None:
                return True
            paths = (paths[0], decoded)
            old_header = False
            continue
        if line.startswith("@@"):
            match = _HUNK_RE.match(line)
            if not match or not file_open or old_header or not any(paths):
                return True
            if any(len(number) > 20 for number in match.groups() if number is not None):
                return True
            try:
                old = int(match.group(2) or 1)
                new = int(match.group(4) or 1)
                # Validate both starting offsets too, including overlong ints.
                int(match.group(1))
                int(match.group(3))
            except ValueError:
                return True
            if not (old or new):
                return True
            file_change = True
            continue
        if (line.startswith("Binary files ") and line.endswith(" differ")) or line == "GIT binary patch":
            if not file_open:
                return True
            binary = file_change = True
            continue
        if file_open and not file_change:
            key = next((prefix for prefix in known_metadata if line.startswith(prefix)), None)
            if key:
                metadata.add(key)
                if key == "index ":
                    hashes = line[len(key):].split(" ", 1)[0].split("..")
                    empties = ("e69de29bb2d1d6434b8b29ae775ad8c2e48c5391",
                               "473a0f4c3be8a93681a267e3b1e9a7dcda1185436fe141f7749120a303721813")
                    if len(hashes) == 2:
                        left, right = hashes
                        empty_blob_index = any(
                            re.fullmatch(r"0{4,64}", zero) and len(blob) >= 4
                            and any(empty.startswith(blob) for empty in empties)
                            for zero, blob in ((left, right), (right, left))
                        )
                continue
        if not line or line == "\\ No newline at end of file":
            continue
        # Nonempty input outside recognized sections is not a complete patch.
        return True
    return bool(old or new or old_header or not finish_file())
