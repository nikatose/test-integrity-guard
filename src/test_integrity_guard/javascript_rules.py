"""Conservative JavaScript and TypeScript test-move matching."""

from __future__ import annotations

import re
from collections.abc import Callable
from difflib import SequenceMatcher
from pathlib import PurePosixPath

from .models import DiffLine

_JS_TEST_EXTENSIONS = {".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs", ".mts", ".cts"}
_TEST_CALL = re.compile(
    r"^\s*(?:it|specify|test|describe|context|suite)(?:\.(?:only|skip|each|concurrent))*\s*\("
)


def moved_javascript_test_lines(
    deleted: list[DiffLine],
    added: list[DiffLine],
    context: list[DiffLine],
    mask_line: Callable[[DiffLine], str],
) -> set[DiffLine]:
    """Preserve renamed or moved JS/TS tests when their callback body survives.

    Test titles are masked when comparing headers. A block is paired only when
    its callback signature matches and its body has substantial line overlap.
    Only the definition and exactly matching body lines are preserved, so
    assertions that disappeared remain visible to TIG002.
    """

    def blocks(
        items: list[DiffLine], *, old: bool
    ) -> list[tuple[str, DiffLine, tuple[str, ...], tuple[DiffLine, ...]]]:
        grouped: dict[tuple[str, int | None], list[DiffLine]] = {}
        for item in items:
            path = (item.old_path or item.path) if old else item.path
            if PurePosixPath(path.lower()).suffix not in _JS_TEST_EXTENSIONS:
                continue
            grouped.setdefault((path, item.hunk_id), []).append(item)

        found: list[tuple[str, DiffLine, tuple[str, ...], tuple[DiffLine, ...]]] = []
        line_number = (lambda item: item.old_line) if old else (lambda item: item.new_line)

        for _, unsorted_group in grouped.items():
            group = sorted(unsorted_group, key=lambda item: line_number(item) or 0)
            for index, definition in enumerate(group):
                if _TEST_CALL.match(mask_line(definition)) is None:
                    continue

                header_parts: list[str] = []
                callback_seen = False
                open_index: int | None = None
                open_column: int | None = None
                for following in range(index, min(len(group), index + 40)):
                    code = mask_line(group[following])
                    header_parts.append(re.sub(r"\s+", " ", code.strip()))

                    marker = code.rfind("=>")
                    if marker >= 0:
                        callback_seen = True
                        marker += 2
                    else:
                        function_matches = list(re.finditer(r"\bfunction\b", code))
                        if function_matches:
                            callback_seen = True
                            marker = function_matches[-1].end()
                        else:
                            marker = 0

                    if callback_seen:
                        brace = code.find("{", marker)
                        if brace >= 0:
                            open_index = following
                            open_column = brace
                            break

                    if following > index and _TEST_CALL.match(code):
                        break

                if open_index is None or open_column is None:
                    continue

                depth = 0
                body_values: list[str] = []
                body_lines: list[DiffLine] = []
                complete = False

                for position in range(open_index, len(group)):
                    item = group[position]
                    code = mask_line(item)
                    if position == open_index:
                        code_segment = code[open_column + 1 :]
                        raw_segment = item.content[open_column + 1 :]
                        depth = 1
                    else:
                        code_segment = code
                        raw_segment = item.content

                    opens = code_segment.count("{")
                    closes = code_segment.count("}")
                    depth += opens - closes

                    if depth == 0 and closes:
                        close_column = code_segment.rfind("}")
                        raw_segment = raw_segment[:close_column]

                    normalized = re.sub(r"\s+", " ", raw_segment.strip())
                    if normalized and normalized not in {";", "});", "};"}:
                        body_values.append(normalized)
                        body_lines.append(item)

                    if depth == 0:
                        complete = True
                        break

                if not complete or not body_values:
                    continue

                header = " ".join(part for part in header_parts if part)
                found.append((header, definition, tuple(body_values), tuple(body_lines)))

        return found

    old_blocks = blocks(deleted + context, old=True)
    new_blocks = blocks(added + context, old=False)
    used_new: set[int] = set()
    kept: set[DiffLine] = set()

    for old_header, old_definition, old_body, old_lines in old_blocks:
        candidates = []
        for index, (new_header, _, new_body, _) in enumerate(new_blocks):
            if index in used_new or new_header != old_header:
                continue
            score = SequenceMatcher(None, old_body, new_body, autojunk=False).ratio()
            if score >= 0.65:
                candidates.append((score, index, new_body))

        if not candidates:
            continue

        _, selected, new_body = max(candidates, key=lambda candidate: candidate[0])
        used_new.add(selected)
        kept.add(old_definition)

        matcher = SequenceMatcher(None, old_body, new_body, autojunk=False)
        for old_start, _, size in matcher.get_matching_blocks():
            for offset in range(size):
                kept.add(old_lines[old_start + offset])

    return kept
