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


def pytest_fixture_skip_names(lines: Iterable[DiffLine], code: Code) -> set[str]:
    """Attribute a newly added literal skip to its visible decorated fixture.

    Work with masked new-side lines, not raw string/comment content. A sibling
    function or decorator at the same indentation ends the fixture body.
    This is diff-local evidence, not a pytest dependency resolver.
    """
    names: set[str] = set()

    def indentation(source: str) -> int:
        expanded = source.expandtabs(8)
        return len(expanded) - len(expanded.lstrip())

    def balance(source: str) -> int:
        return sum(source.count(c) for c in "([{") - sum(source.count(c) for c in ")]}")

    skip_call = re.compile(r"\bpytest\.skip\s*\(")
    for group in _hunks(line for line in lines if line.kind != "delete"
                        and line.path.lower().endswith(".py")).values():
        group.sort(key=lambda item: item.new_line or 0)
        masked = [code(item, "add") for item in group]
        for index, decorator in enumerate(masked):
            if not re.match(r"^\s*@pytest\.fixture\b", decorator):
                continue
            indent = indentation(decorator)
            depth = balance(decorator)
            # Walk any multiline decorator and additional stacked decorators
            # before the function at the same indentation.
            for def_index in range(index + 1, len(group)):
                source = masked[def_index]
                if not source.strip():
                    continue
                if depth > 0 or (indentation(source) == indent and source.lstrip().startswith("@")):
                    depth += balance(source)
                    continue
                match = re.match(r"^\s*(?:async\s+)?def\s+([A-Za-z_]\w*)\s*\(", source)
                if not match or indentation(source) != indent:
                    break
                # The function signature may span lines. Skip calls in its
                # defaults are not evidence of a skip in the fixture body.
                # Find the closing parameter parenthesis before looking at a
                # possible one-line body. The body may itself open a call.
                header_depth = 1
                header_end = def_index
                end_match = None
                for header_index in range(def_index, len(group)):
                    header = masked[header_index]
                    start = match.end() if header_index == def_index else 0
                    for offset in range(start, len(header)):
                        char = header[offset]
                        if char == "(":
                            header_depth += 1
                        elif char == ")":
                            header_depth -= 1
                            if header_depth == 0:
                                header_end = header_index
                                end_match = re.match(r"\s*(?:->[^:]+)?\s*:", header[offset + 1:])
                                if end_match:
                                    body_start = offset + 1 + end_match.end()
                                break
                    if header_depth == 0:
                        break
                if not end_match:
                    break
                end_source = masked[header_end][body_start:]
                if group[header_end].kind == "add" and skip_call.search(end_source):
                    names.add(match.group(1))
                body_depth = max(0, balance(end_source))
                for body_index in range(header_end + 1, len(group)):
                    body = masked[body_index]
                    if not body.strip():
                        continue
                    if body_depth == 0 and indentation(body) <= indent:
                        break
                    if group[body_index].kind == "add" and skip_call.search(body):
                        names.add(match.group(1))
                        break
                    body_depth = max(0, body_depth + balance(body))
                break
    return names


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


def playwright_fixme_replacement_lines(lines: Iterable[DiffLine], code: Code) -> set[DiffLine]:
    """Recognize direct test -> test.fixme without guessing custom helper calls."""
    result: set[DiffLine] = set()
    for (path, _), group in _hunks(lines).items():
        if PurePosixPath(path.lower()).suffix not in _JS_EXTENSIONS:
            continue
        for region in _regions(group):
            old = [x for x in region if x.kind == "delete"]
            new = [x for x in region if x.kind == "add"]
            if len(old) != 1 or len(new) != 1:
                continue
            before, after = old[0], new[0]
            if (re.match(r"^\s*test\s*\(", code(before, "delete"))
                    and re.match(r"^\s*test\.fixme\s*\(", code(after, "add"))
                    and re.sub(r"^(\s*test)\.fixme", r"\1", after.content) == before.content):
                result.add(after)
    return result


def preserved_dotnet_skip_reason_lines(lines: Iterable[DiffLine], code: Code) -> set[DiffLine]:
    """An already non-null xUnit Skip string changed to a different reason.

    Require one changed attribute, identical other arguments, and the same
    visible following declaration. Never pair skips across test declarations.
    """
    pattern = re.compile(r'^(\s*\[\s*(?:Fact|Theory)\s*\([^\n]*?\bSkip\s*=\s*)'
                         r'("(?:\\.|[^"\\])*"|[A-Za-z_]\w*(?:\.[A-Za-z_]\w*)*)'
                         r'(\s*(?:,|\))[^\n]*\]\s*)$')
    result: set[DiffLine] = set()
    for (path, _), group in _hunks(lines).items():
        if not path.lower().endswith(".cs"):
            continue
        for region in _regions(group):
            if len(region) != 2 or [x.kind for x in region] != ["delete", "add"]:
                continue
            old, new = region
            a, b = pattern.fullmatch(old.content), pattern.fullmatch(new.content)
            if not a or not b or a.group(1, 3) != b.group(1, 3):
                continue
            if not a.group(2).startswith('"') or a.group(2) == '""':
                continue
            if not re.match(r"^\s*\[\s*(?:Fact|Theory)\b", code(old, "delete")) or not re.match(
                    r"^\s*\[\s*(?:Fact|Theory)\b", code(new, "add")):
                continue
            following = group[group.index(new) + 1:]
            for line in following:
                if line.kind != "context":
                    break
                if line.content.strip().startswith("[") or not line.content.strip():
                    continue
                if re.match(r"^\s*(?:public|private|protected|internal)\s+.*\w+\s*\(", code(line, "add")):
                    result.add(new)
                break
    return result


def dotnet_contextual_skip_reassignments(lines: Iterable[DiffLine], code: Code) -> set[DiffLine]:
    """Detect an unchanged skip attribute attached to another existing test.

    Git can align an identical attribute as context when the surrounding
    declarations are rearranged. Require visible distinct existing methods
    and a plain Fact/Theory at the destination in the old side.
    """
    def attachments(group: list[DiffLine], side: str) -> list[tuple[DiffLine, str, bool]]:
        out = []
        for i, line in enumerate(group):
            text = code(line, side)
            if not re.match(r"^\s*\[\s*(?:Fact|Theory)\b", text):
                continue
            skipped = bool(re.search(r"\bSkip\s*=", text))
            if not skipped and not re.fullmatch(r"\s*\[\s*(?:Fact|Theory)\s*\]\s*", text):
                continue
            for following in group[i + 1:]:
                method = code(following, side).strip()
                if not method or method.startswith("["):
                    continue
                if re.match(r"^(?:public|private|protected|internal)\s+.*\w+\s*\(", method):
                    out.append((line, following.content.strip(), skipped))
                break
        return out

    result = set()
    for (path, _), group in _hunks(lines).items():
        if not path.lower().endswith(".cs"):
            continue
        old = attachments([x for x in group if x.kind != "add"], "delete")
        new = attachments([x for x in group if x.kind != "delete"], "add")
        plain_old = {method for _, method, skipped in old if not skipped}
        plain_new = {method for _, method, skipped in new if not skipped}
        for line, method, skipped in new:
            if (line.kind != "context" or not skipped or method not in plain_old
                    or sum(m == method for _, m, _ in old) != 1
                    or sum(m == method for _, m, _ in new) != 1):
                continue
            if any(x == line and old_method != method and old_method in plain_new
                   and old_skipped for x, old_method, old_skipped in old):
                result.add(line)
    return result
