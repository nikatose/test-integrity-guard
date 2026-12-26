"""Recognize preserved test behavior, skip scopes and contextual assertion loss."""

from __future__ import annotations

import ast
import io
import re
import textwrap
import tokenize
from pathlib import PurePosixPath

from .lexical import _mask_multiline_literals, _without_quoted_strings
from .models import DiffLine
from .signals import _ASSERTION, _JS_TEST_EXTENSIONS, _SKIP, _is_test_path


_EXCEPTION_HANDLER = re.compile(
    r"^\s*except\s+([A-Za-z_][A-Za-z0-9_.]*)\s+as\s+([A-Za-z_][A-Za-z0-9_]*)\s*:"
)
_PYTEST_RAISES_CONTEXT = re.compile(
    r"^\s*with\s+pytest\.raises\(\s*([A-Za-z_][A-Za-z0-9_.]*)\s*\)"
    r"\s+as\s+([A-Za-z_][A-Za-z0-9_]*)\s*:"
)


def _preserved_exception_assertions(
    deleted: list[DiffLine], added: list[DiffLine]
) -> set[DiffLine]:
    """Recognize assertions moved from an except handler into pytest.raises."""
    deleted_by_hunk: dict[tuple[str, int | None], list[DiffLine]] = {}
    added_by_hunk: dict[tuple[str, int | None], list[DiffLine]] = {}
    for item in deleted:
        deleted_by_hunk.setdefault((item.path, item.hunk_id), []).append(item)
    for item in added:
        added_by_hunk.setdefault((item.path, item.hunk_id), []).append(item)

    preserved: set[DiffLine] = set()
    for key, old_lines in deleted_by_hunk.items():
        new_lines = added_by_hunk.get(key, ())
        handlers = [
            match.groups()
            for item in old_lines
            if (match := _EXCEPTION_HANDLER.match(item.content))
        ]
        contexts = [
            match.groups()
            for item in new_lines
            if (match := _PYTEST_RAISES_CONTEXT.match(item.content))
        ]
        for old_exception, old_name in handlers:
            for new_exception, new_name in contexts:
                if old_exception != new_exception:
                    continue
                old_assertions = [
                    item
                    for item in old_lines
                    if _ASSERTION.search(item.content)
                    and re.search(rf"\b{re.escape(old_name)}\b", item.content)
                ]
                new_assertions = [
                    item
                    for item in new_lines
                    if _ASSERTION.search(item.content)
                    and re.search(rf"\b{re.escape(new_name)}\.value\b", item.content)
                ]
                for old_assertion in old_assertions:
                    # Treat the refactor as preserved only when the assertion
                    # itself is unchanged apart from the exception variable.
                    equivalent = re.sub(
                        rf"\b{re.escape(old_name)}\b",
                        f"{new_name}.value",
                        old_assertion.content,
                    ).strip()
                    if any(item.content.strip() == equivalent for item in new_assertions):
                        preserved.add(old_assertion)
    return preserved


_PY_DEF = re.compile(r"^(\s*(?:async\s+)?def\s+)(test\w*)(\s*\(.*)$")


def _unchanged_apart_from_name_or_message(
    deleted: list[DiffLine], added: list[DiffLine]
) -> set[DiffLine]:
    """Return deleted lines whose replacement keeps the same check.

    Covers a test renamed with nothing else changed in its hunk, and an
    assert that only gained or changed its message. Indentation must match.
    """
    def message_free(content: str) -> tuple[str, str] | None:
        code = content.strip()
        if not code.startswith("assert "):
            return None
        try:
            node = ast.parse(code).body[0]
        except SyntaxError:
            return None
        if not isinstance(node, ast.Assert):
            return None
        return content[: len(content) - len(content.lstrip())], ast.dump(node.test)

    kept: set[DiffLine] = set()
    used: set[DiffLine] = set()
    for old in deleted:
        if not old.path.endswith(".py"):
            continue
        hunk = (old.path, old.hunk_id)
        new_lines = [item for item in added if (item.path, item.hunk_id) == hunk]
        old_lines = [item for item in deleted if (item.path, item.hunk_id) == hunk]
        old_def = _PY_DEF.match(old.content)
        if old_def and len(old_lines) == 1 and len(new_lines) == 1:
            new_def = _PY_DEF.match(new_lines[0].content)
            if new_def and old_def.group(1, 3) == new_def.group(1, 3):
                kept.add(old)
            continue
        key = message_free(old.content)
        if key is None:
            continue
        for item in new_lines:
            if item not in used and message_free(item.content) == key:
                kept.add(old)
                used.add(item)
                break
    return kept


def _preserved_javascript_assertions(
    deleted: list[DiffLine], added: list[DiffLine]
) -> set[DiffLine]:
    """Keep a changed matcher from being misreported as a removed assertion."""
    matcher = re.compile(r"^\s*expect\((.+?)\)\.(?:not\.)?[A-Za-z_$][A-Za-z0-9_$]*\s*\(")
    kept: set[DiffLine] = set()
    for old in deleted:
        if PurePosixPath(old.path.lower()).suffix not in _JS_TEST_EXTENSIONS:
            continue
        old_match = matcher.match(old.content)
        if old_match is None:
            continue
        indent = len(old.content) - len(old.content.lstrip())
        for new in added:
            if (
                (new.path, new.hunk_id) == (old.path, old.hunk_id)
                and len(new.content) - len(new.content.lstrip()) == indent
                and (new_match := matcher.match(new.content))
                and new_match.group(1).strip() == old_match.group(1).strip()
            ):
                kept.add(old)
                break
    return kept


def _shadowed_top_level_test_lines(
    lines: list[DiffLine], masks: dict[tuple[DiffLine, str], str],
) -> set[DiffLine]:
    """Find added top-level test definitions that shadow an earlier test."""
    by_path: dict[str, list[DiffLine]] = {}
    for item in lines:
        if item.kind in {"add", "context"} and item.path.endswith(".py"):
            by_path.setdefault(item.path, []).append(item)

    findings: set[DiffLine] = set()
    definition = re.compile(r"^(?:async\s+)?def\s+(test\w*)\s*\(")
    for items in by_path.values():
        seen: set[str] = set()
        for item in sorted(items, key=lambda line: line.new_line or 0):
            source = masks.get((item, "add"), item.content)
            if source[:1].isspace():
                continue
            match = definition.match(source)
            if match is None:
                continue
            name = match.group(1)
            if item.kind == "add" and name in seen:
                findings.add(item)
            seen.add(name)
    return findings


def _preserved_javascript_test_title_renames(
    deleted: list[DiffLine],
    added: list[DiffLine],
) -> set[DiffLine]:
    """Preserve a JS/TS test whose only changed line is its description."""
    kept: set[DiffLine] = set()
    grouped_deleted: dict[tuple[str, int | None], list[DiffLine]] = {}
    grouped_added: dict[tuple[str, int | None], list[DiffLine]] = {}
    for item in deleted:
        if PurePosixPath(item.path.lower()).suffix in _JS_TEST_EXTENSIONS:
            grouped_deleted.setdefault((item.path, item.hunk_id), []).append(item)
    for item in added:
        if PurePosixPath(item.path.lower()).suffix in _JS_TEST_EXTENSIONS:
            grouped_added.setdefault((item.path, item.hunk_id), []).append(item)

    title_pattern = re.compile(
        r"""^(\s*(?:it|specify|test|describe|context|suite)(?:\.(?:only|skip))?\s*\()\s*(?:'(?:\\.|[^'])*'|"(?:\\.|[^"])*"|\x60(?:\\.|[^\x60])*\x60)"""
    )
    for key, old_lines in grouped_deleted.items():
        new_lines = grouped_added.get(key, [])
        if len(old_lines) != 1 or len(new_lines) != 1:
            continue
        old, new = old_lines[0], new_lines[0]
        old_match = title_pattern.match(old.content)
        new_match = title_pattern.match(new.content)
        if old_match is None or new_match is None:
            continue
        old_code = re.sub(r"\s+", " ", old_match.group(1) + "<title>" + old.content[old_match.end():].strip())
        new_code = re.sub(r"\s+", " ", new_match.group(1) + "<title>" + new.content[new_match.end():].strip())
        if old_code == new_code:
            kept.add(old)
    return kept



def _pytest_collection_opt_out_lines(
    lines: list[DiffLine], masks: dict[tuple[DiffLine, str], str],
) -> set[DiffLine]:
    """Find added module-, class-, or function-level pytest collection opt-outs."""
    by_path: dict[str, list[DiffLine]] = {}
    for item in lines:
        if item.kind in {"add", "context"} and item.path.endswith(".py"):
            by_path.setdefault(item.path, []).append(item)

    findings: set[DiffLine] = set()
    class_definition = re.compile(r"^\s*class\s+[A-Za-z_]\w*\b")
    for items in by_path.values():
        class_indents: list[int] = []
        for item in sorted(items, key=lambda line: line.new_line or 0):
            raw = item.content
            source = masks.get((item, "add"), raw)
            stripped = raw.lstrip()
            if not source.strip() or not stripped:
                continue
            indent = len(raw) - len(stripped)
            while class_indents and indent <= class_indents[-1]:
                class_indents.pop()
            if class_definition.match(source):
                class_indents.append(indent)
                continue
            if item.kind != "add":
                continue
            try:
                statements = ast.parse(stripped).body
            except SyntaxError:
                continue
            for statement in statements:
                if not isinstance(statement, (ast.Assign, ast.AnnAssign)):
                    continue
                targets = statement.targets if isinstance(statement, ast.Assign) else [statement.target]
                value = statement.value
                if not isinstance(value, ast.Constant) or value.value is not False:
                    continue
                for target in targets:
                    module_opt_out = indent == 0 and isinstance(target, ast.Name) and target.id == "__test__"
                    class_opt_out = (
                        bool(class_indents)
                        and indent == class_indents[-1] + 4
                        and isinstance(target, ast.Name)
                        and target.id == "__test__"
                    )
                    function_opt_out = (
                        indent == 0
                        and isinstance(target, ast.Attribute)
                        and target.attr == "__test__"
                        and isinstance(target.value, ast.Name)
                        and target.value.id.startswith("test")
                    )
                    if module_opt_out or class_opt_out or function_opt_out:
                        findings.add(item)
                        break
    return findings


def _preserved_reformatted_assertions(
    deleted: list[DiffLine], added: list[DiffLine]
) -> set[DiffLine]:
    """Preserve assertion checks rewritten only by whitespace or line wrapping."""
    def groups(items: list[DiffLine], kind: str) -> list[list[DiffLine]]:
        grouped: dict[tuple[str, int | None], list[DiffLine]] = {}
        for item in items:
            number = item.old_line if kind == "delete" else item.new_line
            if item.kind == kind and number is not None:
                grouped.setdefault((item.path, item.hunk_id), []).append(item)
        result: list[list[DiffLine]] = []
        for values in grouped.values():
            ordered = sorted(values, key=lambda item: (item.old_line if kind == "delete" else item.new_line) or 0)
            current: list[DiffLine] = []
            previous: int | None = None
            for item in ordered:
                number = item.old_line if kind == "delete" else item.new_line
                if current and number != (previous or 0) + 1:
                    result.append(current)
                    current = []
                current.append(item)
                previous = number
            if current:
                result.append(current)
        return result

    def signature(block: list[DiffLine]) -> tuple[str, object] | None:
        path = block[0].path.lower()
        source = "\n".join(item.content for item in block)
        if path.endswith(".py"):
            try:
                tokens = [
                    (token.type, token.string)
                    for token in tokenize.generate_tokens(io.StringIO(textwrap.dedent(source)).readline)
                    if token.type not in {
                        tokenize.NL, tokenize.NEWLINE, tokenize.INDENT,
                        tokenize.DEDENT, tokenize.ENDMARKER,
                    }
                ]
            except (tokenize.TokenError, IndentationError):
                return None
            if not any(kind == tokenize.NAME and value in {"assert", "self"} for kind, value in tokens):
                return None
            if (
                len(tokens) >= 3
                and tokens[0] == (tokenize.NAME, "assert")
                and tokens[1] == (tokenize.OP, "(")
                and tokens[-1] == (tokenize.OP, ")")
            ):
                tokens = [tokens[0], *tokens[2:-1]]
            return ("python", tuple(tokens))
        if path.endswith(".rs"):
            source = re.sub(r"\b(?:std|core)::(?=assert_(?:eq|ne)!)", "", source)
            tokens = re.findall(
                r'"(?:\\.|[^"\\])*"|\'(?:(?:\\.)|[^\'\\])*\'|[A-Za-z_][A-Za-z0-9_]*|\d+(?:\.\d+)?|::|=>|==|!=|<=|>=|&&|\|\||[^\s]',
                source,
            )
            if not any(token in {"assert_eq", "assert_ne", "assert"} for token in tokens):
                return None
            return ("rust", tuple(tokens))
        return None

    old_groups = groups(deleted, "delete")
    new_groups = groups(added, "add")
    new_signatures = {value for block in new_groups if (value := signature(block)) is not None}
    preserved: set[DiffLine] = set()
    for block in old_groups:
        value = signature(block)
        if value is not None and value in new_signatures:
            for item in block:
                if re.search(r"\bassert\b|\bassert(?:_eq|_ne)?\s*!|\bassert[A-Z]\w*\s*\(", item.content):
                    preserved.add(item)
    return preserved


def _pytest_module_skip_lines(
    lines: list[DiffLine], masks: dict[tuple[DiffLine, str], str],
) -> set[DiffLine]:
    """Find visible top-level skip calls imported directly from pytest in this file."""
    by_path: dict[str, list[DiffLine]] = {}
    for item in lines:
        if item.kind in {"add", "context"} and item.path.endswith(".py"):
            by_path.setdefault(item.path, []).append(item)

    findings: set[DiffLine] = set()
    for items in by_path.values():
        aliases: set[str] = set()
        for item in sorted(items, key=lambda line: line.new_line or 0):
            if item.content[:1].isspace() or not masks.get((item, "add"), item.content).strip():
                continue
            # A visible top-level definition may rebind a previously
            # imported skip alias, even when the hunk ends at its header.
            definition = re.match(r"^(?:(?:async\s+)?def|class)\s+([A-Za-z_]\w*)\b", item.content)
            if definition:
                aliases.discard(definition.group(1))
            try:
                statements = ast.parse(item.content).body
            except SyntaxError:
                continue
            for statement in statements:
                if isinstance(statement, (ast.ImportFrom, ast.Import)):
                    for alias in statement.names:
                        name = alias.asname or alias.name.split(".")[0]
                        aliases.discard(name)
                        if isinstance(statement, ast.ImportFrom) and statement.module == "pytest" and alias.name == "skip":
                            aliases.add(name)
                    continue
                if isinstance(statement, (ast.Assign, ast.AnnAssign)):
                    targets = statement.targets if isinstance(statement, ast.Assign) else [statement.target]
                    aliases.difference_update(
                        node.id for target in targets for node in ast.walk(target)
                        if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store)
                    )
                    continue
                if item.kind != "add" or not isinstance(statement, ast.Expr) or not isinstance(statement.value, ast.Call):
                    continue
                call = statement.value
                if not isinstance(call.func, ast.Name) or call.func.id not in aliases:
                    continue
                if any(
                    keyword.arg == "allow_module_level"
                    and isinstance(keyword.value, ast.Constant)
                    and keyword.value.value is True
                    for keyword in call.keywords
                ):
                    findings.add(item)
    return findings


def _preserved_python_skip_replacements(
    lines: list[DiffLine],
    masks: dict[tuple[DiffLine, str], str],
) -> set[DiffLine]:
    """Keep local skip refactors, never borrow a removed skip from another test.

    Scope is proven by the same visible definition on both sides of a hunk.
    For line-only decorator replacements without a visible definition, allow
    only the same marker in the same contiguous edit block. Runtime refactors
    require a visible enclosing definition.
    """
    groups: dict[tuple[str, int | None], list[DiffLine]] = {}
    for item in lines:
        if item.path.endswith(".py") and (item.old_path in (None, item.path)):
            groups.setdefault((item.path, item.hunk_id), []).append(item)

    def indentation(code: str) -> int:
        return len(code.expandtabs(8)) - len(code.expandtabs(8).lstrip())

    def marker(code: str) -> str | None:
        match = re.match(r"^\s*@([A-Za-z_]\w*(?:\.[A-Za-z_]\w*)*)\s*(?:\(|$)", code)
        return match.group(1) if match else None

    definition = re.compile(r"^\s*(?:(?:async\s+)?def|class)\s+[A-Za-z_]\w*\b")
    kept: set[DiffLine] = set()
    for group in groups.values():
        def code(item: DiffLine, side: str) -> str:
            return _without_quoted_strings(masks.get((item, side), item.content), item.path)

        def scope(item: DiffLine, side: str, side_lines: list[DiffLine]) -> DiffLine | None:
            index = side_lines.index(item)
            source = code(item, side)
            indent = indentation(source)
            if marker(source):
                # A decorator belongs to the next same-level definition.
                for other in side_lines[index + 1:]:
                    candidate = code(other, side)
                    if not candidate.strip() or indentation(candidate) > indent:
                        continue
                    if indentation(candidate) != indent:
                        return None
                    if definition.match(candidate):
                        return other
                    if candidate.lstrip().startswith("@"):
                        continue
                    return None
            elif source.strip().startswith("self.skipTest("):
                # Find the nearest enclosing visible def, walking out of
                # nested conditionals but not across another lexical scope.
                for other in reversed(side_lines[:index]):
                    candidate = code(other, side)
                    if not candidate.strip() or indentation(candidate) >= indent:
                        continue
                    if definition.match(candidate):
                        return other if re.match(r"^\s*(?:async\s+)?def\b", candidate) else None
                    if indentation(candidate) == 0 and not candidate.rstrip().endswith(":"):
                        return None
            return None

        old_side = [item for item in group if item.kind != "add"]
        new_side = [item for item in group if item.kind != "delete"]
        removed = [item for item in old_side
                   if item.kind == "delete" and _SKIP.search(code(item, "delete"))]
        added = [item for item in new_side
                 if item.kind == "add" and _SKIP.search(code(item, "add"))]
        if not removed or not added:
            continue

        edit_blocks: dict[DiffLine, int] = {}
        block = 0
        for item in group:
            if item.kind == "context":
                block += 1
            else:
                edit_blocks[item] = block

        consumed: set[DiffLine] = set()
        for new in added:
            new_code = code(new, "add")
            new_marker = marker(new_code)
            new_scope = scope(new, "add", new_side)
            if new_marker and not new_code.rstrip().endswith("("):
                for old in removed:
                    old_code = code(old, "delete")
                    if old in consumed or marker(old_code) != new_marker:
                        continue
                    old_scope = scope(old, "delete", old_side)
                    same_scope = old_scope is not None and old_scope == new_scope
                    same_edit = (
                        old_scope is None and new_scope is None
                        and edit_blocks[old] == edit_blocks[new]
                        and indentation(old_code) == indentation(new_code)
                    )
                    if same_scope or same_edit:
                        kept.add(new)
                        consumed.add(old)
                        break
            elif new_code.strip().startswith("self.skipTest(") and new_scope is not None:
                # Keep same-test decorator-to-runtime guard refactors covered
                # by the existing benchmark. This does not prove arbitrary
                # guard conditions equivalent.
                for old in removed:
                    old_code = code(old, "delete")
                    if (
                        marker(old_code) in {"unittest.skipIf", "unittest.skipUnless"}
                        or old_code.strip().startswith("self.skipTest(")
                    ) and scope(old, "delete", old_side) == new_scope:
                        kept.add(new)
                        break
    return kept


def _contextual_assertion_losses(
    lines: list[DiffLine],
    masks: dict[tuple[DiffLine, str], str] | None = None,
) -> set[DiffLine]:
    """Recognize direct wrapping of existing checks in inert text.

    Require an unchanged, visible test header, a matched pair of standalone
    added delimiters, and unchanged intervening lines. Do not infer a wrapper
    spanning omitted hunks or treat newly written examples as lost checks.
    """
    if masks is None:
        masks = _mask_multiline_literals(lines)
    groups: dict[tuple[str, int | None], list[DiffLine]] = {}
    for item in lines:
        if (
            _is_test_path(item.path)
            and (item.old_path is None or item.old_path == item.path)
            and PurePosixPath(item.path.lower()).suffix in _JS_TEST_EXTENSIONS | {".py"}
        ):
            groups.setdefault((item.path, item.hunk_id), []).append(item)

    lost: set[DiffLine] = set()
    for (path, _), group in groups.items():
        python = path.lower().endswith(".py")
        delimiters = {"'" * 3: "'" * 3, '"' * 3: '"' * 3} if python else {"/*": "*/"}
        header = (
            re.compile(r"^\s*(?:async\s+)?def\s+test(?:_\w*|[A-Z]\w*)\s*\([^)]*\)\s*:\s*$")
            if python else
            re.compile(r"^\s*(?:it|specify|test)\s*\(.*(?:=>|function\s*\()[^{]*\{\s*$")
        )
        for index, opening in enumerate(group):
            delimiter = opening.content.strip()
            if opening.kind != "add" or delimiter not in delimiters:
                continue
            end = index + 1
            while end < len(group) and group[end].kind == "context":
                end += 1
            if (
                end == index + 1 or end == len(group)
                or group[end].kind != "add"
                or group[end].content.strip() != delimiters[delimiter]
            ):
                continue
            indent = len(opening.content) - len(opening.content.lstrip())
            # Stop at a visible dedent/closing brace rather than guessing scope.
            anchor = None
            for item in reversed(group[:index]):
                if item.kind == "add":
                    continue
                old_code = masks.get((item, "delete"), item.content)
                if not old_code.strip():
                    continue
                item_indent = len(item.content) - len(item.content.lstrip())
                if item_indent < indent:
                    if (
                        item.kind == "context"
                        and header.match(item.content)
                        and header.match(old_code)
                        and header.match(masks.get((item, "add"), item.content))
                    ):
                        anchor = item
                    break
                if not python and item.content.strip() in {"}", "});", "})"}:
                    break
            if anchor is None:
                continue
            for item in group[index + 1:end]:
                old_code = masks.get((item, "delete"), "")
                new_code = masks.get((item, "add"), item.content)
                if python:
                    check = re.match(r"^\s*assert\s+|^\s*\w+(?:\.\w+)*\.assert\w+\s*\(", old_code)
                else:
                    check = re.match(r"^\s*(?:await\s+)?(?:expect\s*\(|assert(?:\s*\(|\.\w+\s*\())", old_code)
                if check and not new_code.strip():
                    lost.add(item)
    return lost
