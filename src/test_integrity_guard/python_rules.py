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
        previous = before.get(name)
        current = _number(value)
        if current is None:
            if previous is None and name == "atol" and defaults.get(name) == 0:
                return "An absolute tolerance was added to an assertion."
            continue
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


def stricter_assertions(
    deleted: list[DiffLine], added: list[DiffLine]
) -> set[DiffLine]:
    """Recognize numeric comparison edits that make a Python assert stricter."""
    def comparison(content: str) -> tuple[str, str, float] | None:
        try:
            node = ast.parse(content.strip()).body[0]
        except (SyntaxError, IndexError):
            return None
        if not isinstance(node, ast.Assert) or not isinstance(node.test, ast.Compare):
            return None
        if len(node.test.ops) != 1 or len(node.test.comparators) != 1:
            return None
        value = _number(node.test.comparators[0])
        if value is None:
            return None
        op = type(node.test.ops[0]).__name__
        if op not in {"Gt", "GtE", "Lt", "LtE"}:
            return None
        return ast.dump(node.test.left), op, value

    kept: set[DiffLine] = set()
    for old in deleted:
        before = comparison(old.content)
        if before is None:
            continue
        for new in added:
            if (new.path, new.hunk_id) != (old.path, old.hunk_id):
                continue
            after = comparison(new.content)
            if after is None or before[0] != after[0]:
                continue
            old_op, new_op = before[1], after[1]
            if old_op in {"Gt", "GtE"} and new_op in {"Gt", "GtE"}:
                stricter = after[2] > before[2] or (
                    after[2] == before[2] and old_op == "GtE" and new_op == "Gt"
                )
            elif old_op in {"Lt", "LtE"} and new_op in {"Lt", "LtE"}:
                stricter = after[2] < before[2] or (
                    after[2] == before[2] and old_op == "LtE" and new_op == "Lt"
                )
            else:
                stricter = False
            if stricter:
                kept.add(old)
                break
    return kept


def loosened_tolerance_assignments(
    deleted: list[DiffLine], added: list[DiffLine]
) -> list[tuple[DiffLine, DiffLine, str]]:
    """Detect increased numeric values assigned to variables named as tolerances."""
    def assignment(content: str) -> tuple[str, ast.expr] | None:
        try:
            node = ast.parse(content.strip()).body[0]
        except (SyntaxError, IndexError):
            return None
        if not isinstance(node, ast.Assign) or len(node.targets) != 1:
            return None
        if not isinstance(node.targets[0], ast.Name) or node.targets[0].id not in _TOLERANCES | _DIGITS:
            return None
        return node.targets[0].id, node.value

    def shape_and_numbers(node: ast.expr) -> tuple[str, list[float]]:
        class Normalize(ast.NodeTransformer):
            def visit_Constant(self, item: ast.Constant) -> ast.expr:
                if isinstance(item.value, (int, float)) and not isinstance(item.value, bool):
                    return ast.copy_location(ast.Constant(value=0), item)
                return item
        normalized = Normalize().visit(ast.fix_missing_locations(ast.parse(ast.unparse(node), mode="eval").body))
        numbers = [
            float(item.value) for item in ast.walk(node)
            if isinstance(item, ast.Constant) and isinstance(item.value, (int, float))
            and not isinstance(item.value, bool)
        ]
        return ast.dump(normalized, include_attributes=False), numbers

    old_by_hunk: dict[tuple[str, int | None, str], list[tuple[DiffLine, ast.expr]]] = {}
    for item in deleted:
        found = assignment(item.content)
        if found:
            old_by_hunk.setdefault((item.path, item.hunk_id, found[0]), []).append((item, found[1]))
    findings: list[tuple[DiffLine, DiffLine, str]] = []
    used: set[DiffLine] = set()
    for item in added:
        found = assignment(item.content)
        if found is None:
            continue
        name, value = found
        for old, previous in old_by_hunk.get((item.path, item.hunk_id, name), []):
            if old in used:
                continue
            old_shape, old_numbers = shape_and_numbers(previous)
            new_shape, new_numbers = shape_and_numbers(value)
            if old_shape != new_shape or len(old_numbers) != len(new_numbers) or not old_numbers:
                continue
            if name in _DIGITS:
                weaker = any(n < o for o, n in zip(old_numbers, new_numbers)) and not any(
                    n > o for o, n in zip(old_numbers, new_numbers)
                )
            else:
                weaker = any(n > o for o, n in zip(old_numbers, new_numbers)) and not any(
                    n < o for o, n in zip(old_numbers, new_numbers)
                )
            if weaker:
                findings.append((old, item, f"The {name} tolerance assigned by a test was increased."))
                used.add(old)
                break
    return findings


def messages_moved_to_match(deleted: list[DiffLine], added: list[DiffLine]) -> set[DiffLine]:
    """`assert "text" in str(err.value)` folded into `pytest.raises(match=...)`."""
    kept: set[DiffLine] = set()
    for old in deleted:
        found = re.match(r"^\s*assert\s+(['\"])(.+?)\1\s+in\s+str\(\w+\.value\)\s*$", old.content)
        if found and any(
            item.path == old.path
            and "pytest.raises(" in item.content
            and "match=" in item.content
            and found.group(2) in item.content
            for item in added
        ):
            kept.add(old)
    return kept


def preserved_pytest_raises_contexts(
    deleted: list[DiffLine], added: list[DiffLine]
) -> set[DiffLine]:
    """Preserve an exception assertion when its message check moves into match=."""
    old_pattern = re.compile(
        r"^\s*with\s+pytest\.raises\(\s*([A-Za-z_][A-Za-z0-9_.]*)\s*\)"
    )
    new_pattern = re.compile(
        r"^\s*with\s+pytest\.raises\(\s*([A-Za-z_][A-Za-z0-9_.]*)\s*,\s*match\s*="
    )
    kept: set[DiffLine] = set()
    for old in deleted:
        before = old_pattern.match(old.content)
        if before is None:
            continue
        if any(
            item.path == old.path
            and (after := new_pattern.match(item.content))
            and after.group(1) == before.group(1)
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
    """Report a bare return before a test reaches any assertion or explicit skip."""
    findings: list[Finding] = []
    current_key: tuple[str, int | None] | None = None
    test_indent: int | None = None
    nested_indent: int | None = None
    has_check = False
    first_body_statement = False
    docstring_quote: str | None = None

    def reset(key: tuple[str, int | None] | None = None) -> None:
        nonlocal current_key, test_indent, nested_indent, has_check
        nonlocal first_body_statement, docstring_quote
        current_key = key
        test_indent = None
        nested_indent = None
        has_check = False
        first_body_statement = False
        docstring_quote = None

    def is_check(content: str) -> bool:
        stripped = content.strip()
        return bool(
            re.match(r"^assert\b", stripped)
            or re.search(r"\b(?:self|cls)\.assert[A-Za-z0-9_]*\s*\(", stripped)
            or re.search(r"\bassertRaises\s*\(", stripped)
            or re.search(r"\bpytest\.(?:raises|fail|skip)\s*\(", stripped)
            or re.search(r"\bself\.skipTest\s*\(", stripped)
            or re.match(r"^raise\s+AssertionError\b", stripped)
            or _call(content)
        )

    for item in lines:
        if item.kind == "delete":
            continue
        key = _hunk(item)
        if key != current_key:
            reset(key)
        stripped = item.content.strip()
        if not stripped or stripped.startswith("#"):
            continue

        if docstring_quote is not None:
            if docstring_quote in item.content:
                docstring_quote = None
            continue

        definition = re.match(r"^(\s*)(?:async\s+)?(def|class)\s+([A-Za-z_]\w*)\s*\(", item.content)
        if definition is not None:
            indent = len(definition.group(1))
            if test_indent is not None and nested_indent is not None and indent <= nested_indent:
                nested_indent = None
            if test_indent is not None and indent > test_indent:
                nested_indent = indent
                continue
            if test_indent is not None and indent <= test_indent:
                reset(key)
            test_definition = _DEF.match(item.content)
            if test_definition is not None:
                test_indent = len(test_definition.group(1))
                has_check = False
                first_body_statement = True
                continue
            continue

        if test_indent is None:
            continue

        indent = len(item.content) - len(item.content.lstrip(" "))
        if nested_indent is not None:
            if indent > nested_indent:
                continue
            nested_indent = None
        if indent <= test_indent:
            continue

        if first_body_statement:
            first_body_statement = False
            docstring = re.match(r"""^(?:[rubfRUBF]{0,2})?(['"]{3})""", stripped)
            if docstring is not None:
                quote = docstring.group(1)
                if stripped.count(quote) < 2:
                    docstring_quote = quote
                continue

        if (
            item.kind == "add"
            and item.path.endswith(".py")
            and not has_check
            and re.match(r"^\s+return(?:\s+None)?\s*(?:#.*)?$", item.content)
        ):
            findings.append(
                Finding(
                    "TIG009",
                    "error",
                    item.path,
                    item.new_line,
                    "A test now returns before reaching an assertion or explicit skip.",
                    item.content.strip(),
                )
            )
        if is_check(item.content):
            has_check = True

    return findings
