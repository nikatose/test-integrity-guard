"""Python-specific checks that compare syntax instead of raw text."""

from __future__ import annotations

import ast
import re

from .models import DiffLine, Finding

_DEF = re.compile(r"^(\s*)(?:async\s+)?def\s+(test\w*)\s*\(")
_TOLERANCES = {"atol", "rtol", "delta", "abs", "rel"}
_DIGITS = {"places", "decimal"}


def _hunk(item: DiffLine) -> tuple[str, int | None]:
    return item.path, item.hunk_id


def _call(content: str) -> ast.Call | None:
    try:
        node = ast.parse(content.strip()).body[0]
    except (SyntaxError, IndexError):
        return None
    if isinstance(node, ast.Expr) and isinstance(node.value, ast.Call):
        name = ast.unparse(node.value.func).rsplit(".", 1)[-1]
        if name.startswith("assert") or name.endswith("assert_close"):
            return node.value
    return None


def redefined_tests(deleted: list[DiffLine], added: list[DiffLine]) -> set[DiffLine]:
    """Deleted `def test_x` lines whose hunk defines the same test again."""
    new = {
        (_hunk(item), match.groups())
        for item in added
        if (match := _DEF.match(item.content))
    }
    return {
        item
        for item in deleted
        if item.path.endswith(".py")
        and (match := _DEF.match(item.content))
        and (_hunk(item), match.groups()) in new
    }


def _number(node: ast.expr) -> float | None:
    """Return a numeric literal, including a unary sign, without evaluating code."""
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)) and not isinstance(node.value, bool):
        return float(node.value)
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
        value = _number(node.operand)
        if value is not None:
            return value if isinstance(node.op, ast.UAdd) else -value
    return None


_DEFAULTS: dict[str, dict[str, float | None]] = {
    # NumPy's assert_allclose defaults: rtol=1e-7, atol=0.
    "assert_allclose": {"rtol": 1e-7, "atol": 0.0},
    # NumPy's decimal-based assertion helpers.
    "assert_almost_equal": {"decimal": 7},
    "assert_array_almost_equal": {"decimal": 6},
    # unittest.TestCase.assertAlmostEqual defaults to places=7 and no delta.
    "assertAlmostEqual": {"places": 7, "delta": None},
}


def _loosened(old: ast.Call, new: ast.Call) -> str | None:
    before = {k.arg: k.value for k in old.keywords}
    function = ast.unparse(old.func).rsplit(".", 1)[-1]
    defaults = _DEFAULTS.get(function, {})
    for keyword in new.keywords:
        name, value = keyword.arg, keyword.value
        if name not in _TOLERANCES | _DIGITS:
            continue
        current = _number(value)
        if current is None:
            continue
        previous = before.get(name)
        if previous is None:
            if name not in defaults:
                continue
            default = defaults[name]
            if default is None:
                weaker = current > 0
            elif name in _DIGITS:
                weaker = current < default
            else:
                weaker = current > default
        else:
            prior = _number(previous)
            if prior is None:
                continue
            weaker = current < prior if name in _DIGITS else current > prior
        if weaker:
            return f"The {name} tolerance of an assertion was loosened."
    return None

def compare_assertion_calls(
    deleted: list[DiffLine], added: list[DiffLine]
) -> tuple[list[tuple[DiffLine, DiffLine, str]], set[DiffLine]]:
    """Pair one-line assertion calls with the same function and arguments.

    Returns weakened pairs and every old line that still has its check.
    """
    weakened: list[tuple[DiffLine, DiffLine, str]] = []
    kept: set[DiffLine] = set()
    used: set[DiffLine] = set()
    for old in deleted:
        if not old.path.endswith(".py"):
            continue
        indent = len(old.content) - len(old.content.lstrip())
        candidates = [
            item for item in added
            if _hunk(item) == _hunk(old) and item not in used
            and len(item.content) - len(item.content.lstrip()) == indent
        ]
        exact = re.match(r"^\s*assert\s+(.+?)\s*==\s*(.+?)\s*$", old.content)
        before = _call(old.content)
        for item in candidates:
            after = _call(item.content)
            if after is None:
                continue
            args = [ast.dump(arg) for arg in after.args]
            name = ast.unparse(after.func).rsplit(".", 1)[-1]
            reason = None
            if exact and "almost" in name.lower():
                try:
                    wanted = [ast.dump(ast.parse(part, mode="eval").body) for part in exact.groups()]
                except SyntaxError:
                    continue
                if args[:2] != wanted:
                    continue
                reason = "An exact equality assertion became approximate."
            elif before is not None and [ast.dump(a) for a in before.args] == args:
                old_name = ast.unparse(before.func).rsplit(".", 1)[-1]
                if old_name == "assertEqual" and name == "assertAlmostEqual":
                    reason = "assertEqual became assertAlmostEqual."
                elif old_name != name:
                    continue
                else:
                    reason = _loosened(before, after)
            else:
                continue
            used.add(item)
            kept.add(old)
            if reason:
                weakened.append((old, item, reason))
            break
    return weakened, kept


def messages_moved_to_match(deleted: list[DiffLine], added: list[DiffLine]) -> set[DiffLine]:
    """`assert "text" in str(err.value)` folded into `pytest.raises(match=...)`."""
    kept: set[DiffLine] = set()
    for old in deleted:
        found = re.match(r"^\s*assert\s+(['\"])(.+?)\1\s+in\s+str\(\w+\.value\)\s*$", old.content)
        if found and any(
            _hunk(item) == _hunk(old)
            and "pytest.raises(" in item.content
            and "match=" in item.content
            and found.group(2) in item.content
            for item in added
        ):
            kept.add(old)
    return kept


def relaxed_xfail(lines: list[DiffLine]) -> list[Finding]:
    """`strict=False` added inside an existing xfail marker."""
    markers = {_hunk(i) for i in lines if i.kind == "context" and "mark.xfail(" in i.content}
    return [
        Finding("TIG005", "warning", item.path, item.new_line,
                "An expected-failure marker was made non-strict.", item.content.strip())
        for item in lines
        if item.kind == "add" and _hunk(item) in markers
        and re.match(r"^\s*strict\s*=\s*False\b", item.content)
    ]


def early_returns(lines: list[DiffLine]) -> list[Finding]:
    """A bare `return` added as the first statement of a test."""
    findings: list[Finding] = []
    previous: DiffLine | None = None
    docstring_quote: str | None = None
    for item in lines:
        if item.kind == "delete":
            continue
        if docstring_quote is not None:
            if docstring_quote in item.content:
                docstring_quote = None
            continue
        if (
            item.kind == "add" and previous is not None and _hunk(previous) == _hunk(item)
            and item.path.endswith(".py") and _DEF.match(previous.content)
            and re.match(r"^\s+return(?:\s+None)?\s*(?:#.*)?$", item.content)
        ):
            findings.append(
                Finding("TIG009", "error", item.path, item.new_line,
                        "A test now returns before doing anything.", item.content.strip())
            )
        stripped = item.content.strip()
        docstring = re.match(r"""^(?:[rubfRUBF]{0,2})?(['"]{3})""", stripped)
        if previous is not None and _DEF.match(previous.content) and docstring:
            quote = docstring.group(1)
            if stripped.count(quote) < 2:
                docstring_quote = quote
            continue
        if stripped and not stripped.startswith("#"):
            previous = item
    return findings
