"""Describe visible assertion replacements without claiming equivalent coverage."""
from __future__ import annotations

import ast
import math
import re
from collections import defaultdict
from pathlib import PurePosixPath
from typing import Callable

from .models import DiffLine
from .signals import _JS_TEST_EXTENSIONS

ASSERTION_CHANGED = "An assertion was changed; review the new expectation."


def _root(expr: ast.AST) -> str | None:
    while isinstance(expr, (ast.Attribute, ast.Subscript)):
        expr = expr.value
    if isinstance(expr, ast.Call):
        return _root(expr.func)
    return expr.id if isinstance(expr, ast.Name) else None


def _python_check(text: str) -> tuple[str, str] | None:
    try:
        body = ast.parse(text.strip()).body
    except (SyntaxError, ValueError, RecursionError):
        return None
    if len(body) != 1:
        return None
    stmt = body[0]
    if isinstance(stmt, ast.Assert):
        expr = stmt.test
        if not isinstance(expr, ast.Compare) or len(expr.ops) != 1:
            return None
        received = _root(expr.left)
        if received is None and isinstance(expr.ops[0], (ast.In, ast.NotIn)):
            received = _root(expr.comparators[0])
    elif (isinstance(stmt, ast.Expr) and isinstance(stmt.value, ast.Call)
          and isinstance(stmt.value.func, ast.Attribute)
          and isinstance(stmt.value.func.value, ast.Name)
          and stmt.value.func.value.id == "self"
          and stmt.value.func.attr in {"assertEqual", "assertNotEqual", "assertSequenceEqual",
                                      "assertDictEqual", "assertListEqual"}
          and len(stmt.value.args) >= 2):
        received = _root(stmt.value.args[0])
    else:
        return None
    # Do not call a constant-to-constant comparison a replacement.
    return ("python", received) if received and received not in {"True", "False", "None"} else None


def _javascript_check(text: str) -> tuple[str, str] | None:
    # Focus on explicit equality/relational expectations with identifiable
    # receivers. Unknown matchers or trivially true checks stay unpaired.
    m = re.fullmatch(
        r"\s*(?:await\s+)?expect\(\s*([A-Za-z_$][\w$]*(?:\.[A-Za-z_$][\w$]*)*(?:\([^;]*?\))?)\s*\)"
        r"\.(?:(?:resolves|rejects)\.)?(?:toBe|toEqual|toStrictEqual|toBeGreaterThan|toBeLessThan|"
        r"toBeGreaterThanOrEqual|toBeLessThanOrEqual)\(.+\)\s*;?\s*",
        text,
    )
    if m is None:
        node = re.fullmatch(
            r"\s*(?:await\s+)?assert\.(equal|strictEqual|deepEqual|deepStrictEqual)\((.+)\)\s*;?\s*",
            text,
        )
        if node:
            from .assertion_rules import _split_call_arguments
            args = _split_call_arguments(node.group(2))
            if len(args) >= 2:
                received = re.match(r"\s*\(*\s*([A-Za-z_$][\w$]*)", args[0])
                if received and received.group(1) not in {"true", "false", "null", "undefined", "NaN"}:
                    return "javascript:" + node.group(1), received.group(1)
        return None
    root = re.match(r"[A-Za-z_$][\w$]*", m.group(1))
    if root is None or root.group() in {"true", "false", "null", "undefined", "NaN"}:
        return None
    return "javascript", root.group()


def _other_check(text: str, suffix: str) -> tuple[str, str] | None:
    from .assertion_rules import _split_call_arguments
    if suffix == ".php":
        match = re.fullmatch(r"\s*expect\((.+)\)->(toBe|toEqual|toContain)\((.+)\)\s*;\s*", text)
        if match and "->and(" not in text and re.search(r"\$[A-Za-z_]\w*", match.group(1)):
            return "php:" + match.group(2), match.group(1)
        return None
    if suffix == ".java":
        match = re.fullmatch(r"\s*(?:Assertions\.)?(assertEquals|assertNotEquals)\((.+)\)\s*;\s*", text)
        position = 1
    elif suffix == ".rs":
        match = re.fullmatch(r"\s*(assert_eq|assert_ne)!\((.+)\)\s*;\s*", text)
        position = 0
    else:
        return None
    if match:
        args = _split_call_arguments(match.group(2))
        if len(args) >= 2:
            value = args[position].strip()
            if re.match(r"[A-Za-z_]\w*", value) and value not in {"true", "false", "null", "None"}:
                return suffix + ":" + match.group(1), value
    return None


def changed_assertions(
    lines: list[DiffLine], code: Callable[[DiffLine], str], excluded: set[DiffLine],
) -> dict[DiffLine, DiffLine]:
    """Pair only unique, direct replacements within the same changed region.

    This is wording evidence, not proof of preserved behavior. The existing
    weakening and last-check rules still decide severity independently.
    """
    def key(line: DiffLine) -> tuple[str, str] | None:
        # The caller supplies a lexical mask; never pair multiline literal text.
        if not code(line).strip():
            return None
        suffix = PurePosixPath(line.path.lower()).suffix
        if suffix == ".py":
            return _python_check(line.content)
        if suffix in _JS_TEST_EXTENSIONS:
            return _javascript_check(line.content)
        return _other_check(line.content, suffix)

    result: dict[DiffLine, DiffLine] = {}
    groups: dict[tuple[str, int | None], list[DiffLine]] = defaultdict(list)
    for line in lines:
        groups[line.path, line.hunk_id].append(line)
    for group in groups.values():
        region: list[DiffLine] = []
        for line in [*group, None]:
            if line is not None and line.kind != "context":
                region.append(line)
                continue
            keys = {item: key(item) for item in region}
            old = [item for item in region if item.kind == "delete" and keys[item]]
            new = [item for item in region if item.kind == "add" and keys[item]]
            # Other executable edits may move checks into another test or
            # change execution. Only allow a visible for-loop introduction
            # containing exactly one replacement as a special wording case.
            other = [item for item in region if not keys[item] and code(item).strip()]
            loop = (
                len(other) == 1 and other[0].kind == "add"
                and re.match(r"^\s*for\s+.+:\s*$", other[0].content)
                and len(old) == len(new) == 1
                and len(new[0].content) - len(new[0].content.lstrip())
                > len(other[0].content) - len(other[0].content.lstrip())
            )
            if not other or loop:
                old_by_key: dict = defaultdict(list)
                new_by_key: dict = defaultdict(list)
                for candidate in old:
                    old_by_key[keys[candidate]].append(candidate)
                for candidate in new:
                    new_by_key[keys[candidate]].append(candidate)
                for identity, same_old in old_by_key.items():
                    same_new = new_by_key.get(identity, [])
                    if len(same_old) == len(same_new) == 1 and same_old[0] not in excluded:
                        result[same_old[0]] = same_new[0]
            region = []
    return result


def widened_numeric_bound(old: DiffLine, new: DiffLine) -> bool:
    """A lower lower-bound or higher upper-bound accepts more numeric values."""
    def parse(line: DiffLine) -> tuple[str, ast.cmpop, int | float] | None:
        if not line.path.lower().endswith(".py"):
            return None
        try:
            body = ast.parse(line.content.strip()).body
            if len(body) != 1 or not isinstance(body[0], ast.Assert):
                return None
            expr = body[0].test
            if not isinstance(expr, ast.Compare) or len(expr.ops) != 1:
                return None
            value = ast.literal_eval(expr.comparators[0])
        except (SyntaxError, ValueError, TypeError, RecursionError):
            return None
        if type(value) not in (int, float):
            return None
        if isinstance(value, float) and not math.isfinite(value):
            return None
        return ast.dump(expr.left), expr.ops[0], value

    before, after = parse(old), parse(new)
    if before is None or after is None or before[0] != after[0]:
        return False
    return (
        isinstance(before[1], (ast.Gt, ast.GtE))
        and isinstance(after[1], (ast.Gt, ast.GtE)) and after[2] < before[2]
        or isinstance(before[1], (ast.Lt, ast.LtE))
        and isinstance(after[1], (ast.Lt, ast.LtE)) and after[2] > before[2]
    )
