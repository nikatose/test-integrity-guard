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
    mask_line: Callable[[DiffLine, str], str],
    *, exact_body: bool = False,
) -> set[DiffLine]:
    """Preserve renamed or moved JS/TS tests when their callback body survives.

    Test titles are masked when comparing headers. A block is paired only when
    its callback signature matches and its body has substantial line overlap.
    Only the definition and exactly matching body lines are preserved, so
    assertions that disappeared remain visible to TIG002. Only deleted
    and added headers can establish a move, not pre-existing tests.
    """

    def blocks(
        items: list[DiffLine], *, old: bool
    ) -> list[tuple[str, DiffLine, tuple[tuple[str, bool], ...], tuple[DiffLine, ...]]]:
        grouped: dict[tuple[str, int | None], list[DiffLine]] = {}
        for item in items:
            path = (item.old_path or item.path) if old else item.path
            if PurePosixPath(path.lower()).suffix not in _JS_TEST_EXTENSIONS:
                continue
            grouped.setdefault((path, item.hunk_id), []).append(item)

        found: list[tuple[str, DiffLine, tuple[tuple[str, bool], ...], tuple[DiffLine, ...]]] = []
        side = "delete" if old else "add"
        line_number = (lambda item: item.old_line) if old else (lambda item: item.new_line)

        for _, unsorted_group in grouped.items():
            group = sorted(unsorted_group, key=lambda item: line_number(item) or 0)
            for index, definition in enumerate(group):
                if definition.kind != side or _TEST_CALL.match(mask_line(definition, side)) is None:
                    continue

                header_parts: list[str] = []
                exact_header_parts: list[str] = []
                callback_seen = False
                open_index: int | None = None
                open_column: int | None = None
                for following in range(index, min(len(group), index + 40)):
                    code = mask_line(group[following], side)
                    header_parts.append(re.sub(r"\s+", " ", code.strip()))
                    exact_header_parts.append(group[following].content)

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
                body_values: list[tuple[str, bool]] = []
                body_lines: list[DiffLine] = []
                complete = False

                for position in range(open_index, len(group)):
                    item = group[position]
                    code = mask_line(item, side)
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
                        code_segment = code_segment[:close_column]

                    normalized = re.sub(r"\s+", " ", raw_segment.strip())
                    if normalized and normalized not in {";", "});", "};"}:
                        body_values.append((
                            raw_segment if exact_body else normalized, bool(code_segment.strip()),
                        ))
                        body_lines.append(item)

                    if depth == 0:
                        complete = True
                        break

                if not complete or not body_values:
                    continue

                if exact_body:
                    header = "\n".join(exact_header_parts)
                    # Ignore only a simple static title, not parameter data or
                    # other literals in the callback signature.
                    title = re.compile(
                        r"""^(\s*(?:it|specify|test|describe|context|suite)\s*\()\s*(?:"[^"\n]*"|'[^'\n]*')"""
                    )
                    header = title.sub(lambda m: m.group(1) + "<title>", header, count=1)
                else:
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
            matcher = SequenceMatcher(None, old_body, new_body, autojunk=False)
            score = matcher.ratio()
            if exact_body:
                if sum(size for _, _, size in matcher.get_matching_blocks()) != len(old_body):
                    continue
            elif score < 0.65:
                continue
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


_EXPECT_START = re.compile(r"^\s*await\s+expect\s*\(")
_MATCHER_CALL = re.compile(r"\.[A-Za-z_$][A-Za-z0-9_$]*\s*\(")


def _compact_javascript_suffix(source: str) -> str | None:
    """Remove formatting and comments while preserving quoted values.

    Regex literals and template strings are intentionally left unmatched until
    they can be tokenized without ambiguity.
    """
    result: list[str] = []
    quote: str | None = None
    escaped = False
    index = 0

    while index < len(source):
        char = source[index]
        following = source[index : index + 2]

        if quote is not None:
            result.append(char)
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == quote:
                quote = None
            index += 1
            continue

        if following == "//":
            newline = source.find("\n", index + 2)
            index = len(source) if newline < 0 else newline + 1
            continue
        if following == "/*":
            close = source.find("*/", index + 2)
            if close < 0:
                return None
            index = close + 2
            continue
        if char in {"'", '"'}:
            quote = char
            result.append(char)
            index += 1
            continue
        if char == chr(96) or char == "/":
            return None
        if not char.isspace():
            result.append(char)
        index += 1

    if quote is not None:
        return None
    return "".join(result).rstrip(";") or None


def preserved_await_javascript_assertions(
    deleted: list[DiffLine],
    added: list[DiffLine],
    context: list[DiffLine],
    mask_line: Callable[[DiffLine], str],
) -> set[DiffLine]:
    """Keep reformatted await-expect assertions with the same matcher result.

    The matcher chain and expected value must remain identical. The expression
    passed to expect() may only stay the same, gain trailing call arguments, or
    gain a chained call; unrelated replacement expressions are not preserved.
    """

    def assertions(
        items: list[DiffLine], *, old: bool
    ) -> list[tuple[str, str, tuple[DiffLine, ...]]]:
        grouped: dict[tuple[str, int | None], list[DiffLine]] = {}
        for item in items:
            grouped.setdefault((item.path, item.hunk_id), []).append(item)

        found: list[tuple[str, str, tuple[DiffLine, ...]]] = []
        line_number = (lambda item: item.old_line) if old else (lambda item: item.new_line)
        changed_kind = "delete" if old else "add"

        for unsorted_group in grouped.values():
            group = sorted(unsorted_group, key=lambda item: line_number(item) or 0)
            for index, start in enumerate(group):
                if start.kind != changed_kind:
                    continue
                first_code = mask_line(start)
                match = _EXPECT_START.match(first_code)
                if match is None:
                    continue

                expect_depth = 0
                expect_closed = False
                suffix_depth = 0
                matcher_call_seen = False
                expression_parts: list[str] = []
                suffix_parts: list[str] = []
                block_lines: list[DiffLine] = []
                suffix_signature: str | None = None
                expression_signature: str | None = None

                for position in range(index, min(len(group), index + 30)):
                    item = group[position]
                    code = mask_line(item)
                    raw = item.content
                    block_lines.append(item)

                    if not expect_closed:
                        scan_from = first_code.find("(", match.start()) if position == index else 0
                        expression_start = scan_from + 1 if position == index else 0
                        for column in range(scan_from, len(code)):
                            if code[column] == "(":
                                expect_depth += 1
                            elif code[column] == ")":
                                expect_depth -= 1
                                if expect_depth == 0:
                                    expression_parts.append(raw[expression_start:column])
                                    expect_closed = True
                                    suffix_parts.append(raw[column + 1 :])
                                    suffix_code = code[column + 1 :]
                                    matcher_call_seen |= bool(_MATCHER_CALL.search(suffix_code))
                                    for char in suffix_code:
                                        if char in "([{":
                                            suffix_depth += 1
                                        elif char in ")]}":
                                            suffix_depth -= 1
                                    break
                        if not expect_closed:
                            expression_parts.append(raw[expression_start:])
                    else:
                        suffix_parts.append(raw)
                        matcher_call_seen |= bool(_MATCHER_CALL.search(code))
                        for char in code:
                            if char in "([{":
                                suffix_depth += 1
                            elif char in ")]}":
                                suffix_depth -= 1

                    if expect_closed and matcher_call_seen and suffix_depth == 0:
                        suffix_signature = _compact_javascript_suffix("\n".join(suffix_parts))
                        expression_signature = _compact_javascript_suffix("\n".join(expression_parts))
                        break

                if suffix_signature is not None and expression_signature is not None:
                    found.append((suffix_signature, expression_signature, tuple(block_lines)))

        return found

    old_assertions = assertions(deleted + context, old=True)
    new_assertions = assertions(added + context, old=False)
    used_new: set[int] = set()
    kept: set[DiffLine] = set()

    for old_suffix, old_expression, old_lines in old_assertions:
        for index, (new_suffix, new_expression, _) in enumerate(new_assertions):
            if index in used_new or old_suffix != new_suffix:
                continue
            same_expression = old_expression == new_expression
            trailing_call_extension = (
                old_expression.endswith(")")
                and new_expression.endswith(")")
                and new_expression.startswith(old_expression[:-1])
            )
            chained_call_extension = (
                old_expression.endswith(")")
                and new_expression.startswith(old_expression)
            )
            if not (same_expression or trailing_call_extension or chained_call_extension):
                continue
            used_new.add(index)
            kept.update(item for item in old_lines if item.kind == "delete")
            break

    return kept
