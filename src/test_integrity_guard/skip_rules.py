"""Narrow skip recognition where lexical and scope evidence is visible."""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable
from pathlib import PurePosixPath

from .models import DiffLine

Code = Callable[[DiffLine, str], str]

_RUST_TEST_ATTRIBUTE = re.compile(r"^\s*#\[\s*(?:tokio::)?test\s*\]\s*$")
_RUST_ATTRIBUTE = re.compile(r"^\s*#\[.*\]\s*$")
_RUST_PLAIN_IGNORE = re.compile(r"^\s*#\[\s*ignore(?:\s*=\s*)?\]\s*$")
_RUST_CFG_ATTR = re.compile(r"^\s*#\[\s*cfg_attr\s*\((.*)\)\s*\]\s*$")
_QUNIT_IMPORT = re.compile(r"""^\s*import\s+\{([^}]+)\}\s+from\s*(['"])qunit\2\s*;?\s*$""")
_JS_EXTENSIONS = {".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs", ".mts", ".cts"}


def _hunks(lines: Iterable[DiffLine]) -> dict[tuple[str, int | None], list[DiffLine]]:
    groups: dict[tuple[str, int | None], list[DiffLine]] = {}
    for line in lines:
        groups.setdefault((line.path, line.hunk_id), []).append(line)
    return groups


def _regions(group: list[DiffLine]) -> Iterable[list[DiffLine]]:
    region: list[DiffLine] = []
    for item in [*group, None]:
        if item is not None and item.kind != "context":
            region.append(item)
        else:
            if region:
                yield region
            region = []


def _rust_cfg_ignore_condition(item: DiffLine, side: str, code: Code) -> str | None:
    """Split one-line cfg_attr at top-level commas, not inside a predicate."""
    match = _RUST_CFG_ATTR.fullmatch(code(item, side))
    if not match:
        return None
    args = match.group(1)
    depth = 0
    start = 0
    parts: list[tuple[int, int]] = []
    for index, char in enumerate(args):
        if char in "([{":
            depth += 1
        elif char in ")]}":
            depth -= 1
            if depth < 0:
                return None
        elif char == "," and depth == 0:
            parts.append((start, index))
            start = index + 1
    if depth:
        return None
    parts.append((start, len(args)))
    if len(parts) < 2 or not any(
        re.fullmatch(r"\s*ignore(?:\s*=\s*)?\s*", args[a:b]) for a, b in parts[1:]
    ):
        return None
    # Keep actual predicate strings (feature names), while normalizing
    # whitespace outside strings. The ignored-test reason is not a predicate.
    a, b = parts[0]
    predicate = item.content[match.start(1) + a:match.start(1) + b]
    return "".join(re.findall(r'"(?:\\.|[^"\\])*"|[^\s"]+', predicate)) or None


def rust_conditional_ignore_lines(lines: Iterable[DiffLine], code: Code) -> set[DiffLine]:
    result: set[DiffLine] = set()
    for (path, _), group in _hunks(lines).items():
        if not path.lower().endswith(".rs"):
            continue
        new_side = [item for item in group if item.kind != "delete"]
        for i, item in enumerate(new_side):
            if item.kind != "add" or _rust_cfg_ignore_condition(item, "add", code) is None:
                continue
            # Attribute cluster must visibly belong to a Rust test, not a
            # helper in a test directory or the condition named "ignore".
            cluster = [item]
            for sequence in (reversed(new_side[:i]), iter(new_side[i + 1:])):
                for other in sequence:
                    text = code(other, "add")
                    if not text.strip():
                        continue
                    if not _RUST_ATTRIBUTE.fullmatch(text):
                        break
                    cluster.append(other)
            if any(_RUST_TEST_ATTRIBUTE.fullmatch(code(other, "add")) for other in cluster):
                result.add(item)

        for region in _regions(group):
            added = [item for item in region if item in result]
            removed = [item for item in region if item.kind == "delete"]
            # Only suppress a local one-to-one attribute replacement. A skip
            # removed from another function cannot excuse a newly added skip.
            if (
                len(added) == len(removed) == 1
                and all(_RUST_ATTRIBUTE.fullmatch(code(item, item.kind)) for item in region)
            ):
                old, new = removed[0], added[0]
                if (
                    _RUST_PLAIN_IGNORE.fullmatch(code(old, "delete"))
                    or _rust_cfg_ignore_condition(old, "delete", code)
                    == _rust_cfg_ignore_condition(new, "add", code)
                ):
                    result.discard(new)
    return result


def qunit_skip_replacement_lines(lines: Iterable[DiffLine], code: Code) -> set[DiffLine]:
    """Recognize a bare QUnit skip only for a visible test-to-skip replacement."""
    groups = _hunks(lines)
    imported: set[str] = set()
    for (path, _), group in groups.items():
        if PurePosixPath(path.lower()).suffix not in _JS_EXTENSIONS:
            continue
        for item in group:
            if item.kind == "delete":
                continue
            if not re.match(r"^\s*import\s+\{", code(item, "add")):
                continue
            match = _QUNIT_IMPORT.fullmatch(item.content)
            if match and {"test", "skip"} <= {name.strip() for name in match.group(1).split(",")}:
                imported.add(path)

    result: set[DiffLine] = set()
    for (path, _), group in groups.items():
        if path not in imported:
            continue
        for region in _regions(group):
            available: dict[tuple[str, str], int] = {}
            for item in region:
                if item.kind != "delete" or not re.match(r"^\s*test\s*\(", code(item, "delete")):
                    continue
                match = re.match(r"^(\s*)test\s*(\(.*)$", item.content)
                if match:
                    key = (match.group(1), match.group(2))
                    available[key] = available.get(key, 0) + 1
            for item in region:
                if item.kind != "add" or not re.match(r"^\s*skip\s*\(", code(item, "add")):
                    continue
                match = re.match(r"^(\s*)skip\s*(\(.*)$", item.content)
                if match:
                    key = (match.group(1), match.group(2))
                    if available.get(key, 0):
                        result.add(item)
                        available[key] -= 1
    return result
