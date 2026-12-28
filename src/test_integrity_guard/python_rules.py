"""Python-specific checks that compare syntax instead of raw text."""

from __future__ import annotations

import ast
import re
from collections.abc import Callable
from difflib import SequenceMatcher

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



def moved_test_lines(
    deleted: list[DiffLine], added: list[DiffLine], context: list[DiffLine],
    mask_line: Callable[[DiffLine, str], str],
    *, exact_body: bool = False,
) -> set[DiffLine]:
    """Pair Python tests moved between files without hiding removed assertions.

    A definition is paired only with a same-named, same-signature test in a
    different file whose changed body has at least 50% line similarity.
    Only the definition and exactly matching body lines are preserved, so a
    removed assertion remains visible to TIG002. Both headers must be
    actual changes, not pre-existing definitions or text inside literals.
    The whole-file policy can require all original body lines to survive
    exactly, rather than rely on the general similarity threshold.
    """
    function_start = re.compile(
        r"^(\s*)(?:(?:async\s+)?def\s+[A-Za-z_]\w*|class\s+[A-Za-z_]\w*)\b"
    )

    def blocks(
        items: list[DiffLine], *, old: bool
    ) -> list[tuple[str, str, DiffLine, tuple[tuple[str, bool], ...], tuple[DiffLine, ...]]]:
        grouped: dict[tuple[str, int | None], list[DiffLine]] = {}
        for item in items:
            path = (item.old_path or item.path) if old else item.path
            if path.lower().endswith(".py"):
                grouped.setdefault((path, item.hunk_id), []).append(item)

        found = []
        side = "delete" if old else "add"
        for (path, _), unsorted_group in grouped.items():
            line_number = (lambda item: item.old_line) if old else (lambda item: item.new_line)
            group = sorted(unsorted_group, key=lambda item: line_number(item) or 0)
            for index, item in enumerate(group):
                definition = _DEF.match(mask_line(item, side))
                if item.kind != side or definition is None:
                    continue
                indent = len(definition.group(1))
                end = len(group)
                for following in range(index + 1, len(group)):
                    code = mask_line(group[following], side)
                    nested = function_start.match(code)
                    if exact_body and code.strip() and len(code) - len(code.lstrip()) <= indent:
                        end = following
                        break
                    if nested is not None and len(nested.group(1)) <= indent:
                        end = following
                        break

                body = [
                    (
                        (
                            line.content if exact_body else re.sub(r"\s+", " ", line.content.strip()),
                            bool(mask_line(line, side).strip()),
                        ),
                        line,
                    )
                    for line in group[index + 1:end]
                    if line.content.strip() and not line.content.lstrip().startswith("#")
                ]
                header = item.content if exact_body else re.sub(r"\s+", " ", item.content.strip())
                found.append(
                    (
                        path,
                        header,
                        item,
                        tuple(value for value, _ in body),
                        tuple(line for _, line in body),
                    )
                )
        return found

    old_blocks = blocks(deleted + context, old=True)
    new_blocks = blocks(added + context, old=False)
    used_new: set[int] = set()
    kept: set[DiffLine] = set()

    for old_path, old_header, old_definition, old_body, old_lines in old_blocks:
        candidates = []
        for index, (new_path, new_header, _, new_body, _) in enumerate(new_blocks):
            if index in used_new or new_path == old_path or new_header != old_header:
                continue
            matcher = SequenceMatcher(None, old_body, new_body, autojunk=False)
            score = matcher.ratio()
            if exact_body:
                if sum(size for _, _, size in matcher.get_matching_blocks()) != len(old_body):
                    continue
            elif score < 0.5:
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
    """Report added returns reachable before an assertion or explicit skip.

    Each diff hunk is parsed independently. Returns are evaluated with
    path-sensitive state: a check in one branch cannot protect a return in
    another branch. Incomplete or syntactically invalid hunks are ignored
    rather than guessed at.
    """
    findings: list[Finding] = []
    groups: dict[tuple[str, int | None], list[DiffLine]] = {}
    for item in lines:
        if item.path.endswith(".py") and item.kind != "delete":
            groups.setdefault(_hunk(item), []).append(item)

    def is_check_call(node: ast.AST) -> bool:
        if not isinstance(node, ast.Call):
            return False
        try:
            name = ast.unparse(node.func).rsplit(".", 1)[-1]
        except (AttributeError, ValueError):
            return False
        return (
            name.startswith("assert")
            or name.endswith("assert_close")
            or name in {"raises", "skip", "skipTest", "fail"}
        )

    def contains_check(node: ast.AST) -> bool:
        if isinstance(node, ast.Assert):
            return True
        if isinstance(node, ast.Raise):
            return isinstance(node.exc, ast.Call) and (
                ast.unparse(node.exc.func).endswith("AssertionError")
            )

        # A check inside a deferred expression has not run merely because
        # the enclosing assignment or expression was evaluated.
        def executed_check(child: ast.AST) -> bool:
            if isinstance(child, (ast.Lambda, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                return False
            if is_check_call(child):
                return True
            if isinstance(child, ast.IfExp):
                # The condition always runs; only one value branch runs.
                return executed_check(child.test)
            if isinstance(child, ast.BoolOp):
                # Only the first operand is guaranteed to run.
                return bool(child.values) and executed_check(child.values[0])
            if isinstance(child, ast.Compare):
                # The left side and first comparator always run; later
                # comparators are short-circuited after a failed comparison.
                return executed_check(child.left) or (
                    bool(child.comparators) and executed_check(child.comparators[0])
                )
            if isinstance(child, (ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp)):
                # The outer iterable is evaluated, but the body may run zero times.
                if (
                    isinstance(child, (ast.ListComp, ast.SetComp, ast.DictComp))
                    and len(child.generators) == 1
                    and isinstance(child.generators[0].iter, (ast.List, ast.Tuple, ast.Set))
                    and child.generators[0].iter.elts
                    and not child.generators[0].ifs
                ):
                    if isinstance(child, ast.DictComp):
                        return executed_check(child.key) or executed_check(child.value)
                    return executed_check(child.elt)
                return bool(child.generators) and executed_check(child.generators[0].iter)
            return any(executed_check(grandchild) for grandchild in ast.iter_child_nodes(child))

        return executed_check(node)

    def expected_exception_returns(
        statements: list[ast.stmt], line_map: dict[int, DiffLine],
    ) -> set[int]:
        """Recognize the complete new-test idiom: call, expected exception, fail otherwise."""
        if not line_map or any(
            line.kind != "add" or line.old_path is not None for line in line_map.values()
        ) or line_map[1].new_line != 1:
            return set()
        result: set[int] = set()
        # Do not accept broad catches, assertion errors or a return followed
        # by an unreachable raise inside the handler.
        for statement, following in zip(statements, statements[1:]):
            if not (
                isinstance(statement, ast.Try) and not statement.orelse
                and not statement.finalbody and len(statement.handlers) == 1
                and len(statement.body) == 1
                and isinstance(following, ast.Raise)
                and isinstance(following.exc, ast.Call)
                and isinstance(following.exc.func, ast.Name)
                and following.exc.func.id == "AssertionError"
            ):
                continue
            handler = statement.handlers[0]
            if not (
                isinstance(handler.type, ast.Name)
                and handler.type.id in {"ValueError", "TypeError", "KeyError", "IndexError", "LookupError",
                                        "RuntimeError", "FileNotFoundError", "ZeroDivisionError",
                                        "NotImplementedError", "OverflowError"}
                and len(handler.body) == 1
                and isinstance(handler.body[0], ast.Return)
                and handler.body[0].value is None
            ):
                continue
            call = statement.body[0]
            if isinstance(call, ast.Expr) and isinstance(call.value, ast.Call) and not contains_check(call):
                result.add(handler.body[0].lineno)
        return result

    def flow(
        statements: list[ast.stmt],
        states: set[bool],
        line_map: dict[int, DiffLine],
        exception_returns: set[int],
    ) -> set[bool]:
        active = set(states)
        for statement in statements:
            if not active:
                break
            next_states: set[bool] = set()
            for checked in active:
                if isinstance(statement, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                    next_states.add(checked)
                elif isinstance(statement, ast.Return):
                    item = line_map.get(statement.lineno)
                    if item is not None and item.kind == "add" and statement.lineno not in exception_returns and not checked and not contains_check(statement):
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
                elif isinstance(statement, ast.Assert):
                    next_states.add(True)
                elif isinstance(statement, (ast.Expr, ast.Assign, ast.AnnAssign, ast.AugAssign, ast.Raise)) and contains_check(statement):
                    next_states.add(True)
                elif isinstance(statement, ast.If):
                    next_states.update(flow(statement.body, {checked}, line_map, exception_returns))
                    if statement.orelse:
                        next_states.update(flow(statement.orelse, {checked}, line_map, exception_returns))
                    else:
                        next_states.add(checked)
                elif isinstance(statement, (ast.For, ast.AsyncFor, ast.While)):
                    # A loop may execute zero times; checks inside it do not
                    # protect code after the loop on every path.
                    next_states.add(checked)
                    next_states.update(flow(statement.body, {checked}, line_map, exception_returns))
                    if statement.orelse:
                        next_states.update(flow(statement.orelse, {checked}, line_map, exception_returns))
                elif isinstance(statement, (ast.With, ast.AsyncWith)):
                    with_check = any(
                        contains_check(item.context_expr)
                        for item in statement.items
                    )
                    next_states.update(
                        flow(statement.body, {checked or with_check}, line_map, exception_returns)
                    )
                elif isinstance(statement, (ast.Try, getattr(ast, "TryStar", ast.Try))):
                    body_states = flow(statement.body, {checked}, line_map, exception_returns)
                    if statement.orelse:
                        body_states = flow(statement.orelse, body_states, line_map, exception_returns)
                    next_states.update(body_states)
                    for handler in statement.handlers:
                        next_states.update(flow(handler.body, {checked}, line_map, exception_returns))
                    if statement.finalbody:
                        next_states = flow(statement.finalbody, next_states, line_map, exception_returns)
                elif isinstance(statement, ast.Match):
                    matched_states: set[bool] = set()
                    for case in statement.cases:
                        matched_states.update(flow(case.body, {checked}, line_map, exception_returns))
                    # A match without a wildcard may not execute any case.
                    if not any(
                        isinstance(case.pattern, ast.MatchAs) and case.pattern.name is None
                        for case in statement.cases
                    ):
                        matched_states.add(checked)
                    next_states.update(matched_states)
                else:
                    next_states.add(checked)
            active = next_states
        return active

    def visit_scope(statements: list[ast.stmt], line_map: dict[int, DiffLine]) -> None:
        for statement in statements:
            if isinstance(statement, ast.ClassDef):
                visit_scope(statement.body, line_map)
            elif isinstance(statement, (ast.FunctionDef, ast.AsyncFunctionDef)):
                if statement.name.startswith("test"):
                    flow(statement.body, {False}, line_map, expected_exception_returns(statement.body, line_map))

    for group in groups.values():
        source_lines = [item for item in group if item.kind in {"add", "context"}]
        if not source_lines:
            continue
        try:
            tree = ast.parse("\n".join(item.content for item in source_lines))
        except SyntaxError:
            continue
        line_map = {index: item for index, item in enumerate(source_lines, start=1)}
        visit_scope(tree.body, line_map)

    return findings
