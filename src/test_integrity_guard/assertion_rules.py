"""Recognize a small set of unambiguous assertion weakenings."""

from __future__ import annotations

import ast
import json
import math
import re
from collections import Counter
from decimal import Decimal, InvalidOperation
from pathlib import PurePosixPath

from .models import DiffLine

_COMPARISON = re.compile(r"^\s*assert\s+(.+?)\s*(>=|<=|>|<)\s*(.+?)\s*$")
_PY_ASSERT_BARE = re.compile(r"^\s*assert\s+(.+?)\s*$")
_PY_ASSERT_NOT_NONE = re.compile(r"^\s*assert\s+(.+?)\s+is\s+not\s+None\s*$")
_RAISES = re.compile(
    r"^(\s*(?:with\s+)?(?:pytest\.)?raises|"
    r"\s*(?:with\s+)?(?:self\.)?assertRaises(?:Regex)?)"
    r"\(\s*([A-Za-z_][A-Za-z0-9_.]*)(.*)$"
)
_UNORDERED_METHOD = re.compile(
    r"^(\s*(?:self\.)?assert)(Greater|Less)(Equal)?\((.*)\)\s*$"
)
# Jest and Vitest share these matcher APIs. Keep the received expression identical
# before reporting a change, and limit findings to clear matcher weakenings.
_JS_EXPECT = re.compile(
    r"^(\s*expect\(.+\)\.)(toStrictEqual|toEqual|toMatchObject|toBe|toThrow)\((.*)\)(;?)\s*$"
)
_JS_EXPECT_REPLACEMENT = re.compile(
    r"^(\s*expect\(.+\)\.)(toEqual|toMatchObject|toBeTruthy|toBeDefined|toBeFalsy|toThrow)\((.*)\)(;?)\s*$"
)
_JS_RELATIONAL = re.compile(
    r"^(\s*expect\(.+\)\.)(toBeGreaterThan|toBeLessThan)\((.*)\)(;?)\s*$"
)
_JS_RELATIONAL_REPLACEMENT = re.compile(
    r"^(\s*expect\(.+\)\.)(toBeGreaterThanOrEqual|toBeLessThanOrEqual)\((.*)\)(;?)\s*$"
)
_JUNIT_EQUALS = re.compile(
    r"^(\s*(?:(?:Assertions|Assert)\.)?assertEquals)\((.*)\)\s*;?\s*$"
)
_JUNIT_NOT_NULL = re.compile(
    r"^(\s*(?:(?:Assertions|Assert)\.)?assertNotNull)\((.*)\)\s*;?\s*$"
)
_JUNIT_THROWS = re.compile(
    r"^(\s*(?:(?:Assertions|Assert)\.)?assertThrows)\(\s*"
    r"([A-Za-z_$][A-Za-z0-9_$.]*)(\.class|::class\.java)(\s*,.*)\)\s*;?\s*$"
)
_CSHARP_EQUAL = re.compile(
    r"^(\s*Assert\.)(?:Equal|AreEqual)\((.*)\)\s*;?\s*$"
)
_CSHARP_NOT_NULL = re.compile(
    r"^(\s*Assert\.)(?:NotNull|IsNotNull)\((.*)\)\s*;?\s*$"
)
_CSHARP_THROWS = re.compile(
    r"^(\s*Assert\.)(Throws|ThrowsAsync|ThrowsException|ThrowsExceptionAsync)"
    r"<([A-Za-z_][A-Za-z0-9_.]*)>\((.*)\)\s*;?\s*$"
)
_NUNIT_EQUAL = re.compile(
    r"^(\s*Assert\.That)\((.*),\s*Is\.EqualTo\((.*)\)\)\s*;?\s*$"
)
_NUNIT_NOT_NULL = re.compile(
    r"^(\s*Assert\.That)\((.*),\s*Is\.Not\.Null\)\s*;?\s*$"
)

_KOTLIN_THROWS = re.compile(
    r"^(\s*(?:(?:Assertions|Assert)\.)?assertThrows)<([A-Za-z_$][A-Za-z0-9_$.]*)>\s*\{(.*)\}\s*$"
)


def _generic_type_argument_close(arguments: str, start: int) -> int | None:
    """Return the matching '>' for a likely generic argument list."""
    if start == 0 or start + 1 >= len(arguments):
        return None
    if arguments[start - 1].isspace() or arguments[start + 1].isspace():
        return None
    if not (arguments[start - 1].isalnum() or arguments[start - 1] in "_$.)]>"):
        return None
    if not (arguments[start + 1].isalnum() or arguments[start + 1] in "_$?@"):
        return None

    depth = 1
    quote: str | None = None
    escaped = False
    for index in range(start + 1, len(arguments)):
        char = arguments[index]
        if quote is not None:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == quote:
                quote = None
            continue
        if char in {"'", '"'}:
            quote = char
        elif char == "<":
            depth += 1
        elif char == ">":
            depth -= 1
            if depth == 0:
                following = index + 1
                while following < len(arguments) and arguments[following].isspace():
                    following += 1
                if following == len(arguments) or arguments[following] in "([.,:)]}":
                    return index
                return None
        elif char in ";=|&":
            return None
    return None


def _split_call_arguments(arguments: str) -> list[str]:
    """Split call arguments at top-level commas, including generic type lists."""
    parts: list[str] = []
    start = 0
    depth = 0
    angle_depth = 0
    generic_closers: set[int] = set()
    quote: str | None = None
    escaped = False

    for index, char in enumerate(arguments):
        if quote is not None:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == quote:
                quote = None
            continue
        if char in {"'", '"'}:
            quote = char
        elif char == "<" and _generic_type_argument_close(arguments, index) is not None:
            angle_depth += 1
            generic_closers.add(_generic_type_argument_close(arguments, index))
        elif char == ">" and angle_depth and index in generic_closers:
            angle_depth -= 1
        elif char in "([{":
            depth += 1
        elif char in ")]}":
            depth -= 1
        elif char == "," and depth == 0 and angle_depth == 0:
            parts.append(arguments[start:index].strip())
            start = index + 1

    parts.append(arguments[start:].strip())
    return parts


def _approx_tolerance(statement: str) -> tuple[str, str, float] | None:
    """Only a single explicit numeric pytest.approx tolerance on an equality."""
    if len(statement) > 4096 or not statement.lstrip().startswith("assert "):
        return None
    try:
        body = ast.parse(statement.strip()).body
    except (SyntaxError, ValueError, RecursionError):
        return None
    if len(body) != 1 or not isinstance(body[0], ast.Assert):
        return None
    comparison = body[0].test
    if not isinstance(comparison, ast.Compare) or len(comparison.ops) != 1 or not isinstance(comparison.ops[0], ast.Eq):
        return None
    call = comparison.comparators[0]
    if (not isinstance(call, ast.Call) or not isinstance(call.func, ast.Attribute)
            or call.func.attr != "approx" or not isinstance(call.func.value, ast.Name)
            or call.func.value.id != "pytest" or len(call.args) != 1):
        return None
    tol = [k for k in call.keywords if k.arg in {"abs", "rel"}]
    if len(tol) != 1 or any(k.arg is None for k in call.keywords):
        return None
    keyword = tol[0]
    value = keyword.value
    if not isinstance(value, ast.Constant) or type(value.value) not in {int, float}:
        return None
    try:
        number = float(value.value)
    except OverflowError:
        return None
    if not math.isfinite(number) or number < 0:
        return None
    keyword.value = ast.Constant(value=0)
    return ast.dump(body[0]), keyword.arg, number


def _python_approx_weakening(old: str, new: str) -> str | None:
    before, after = _approx_tolerance(old), _approx_tolerance(new)
    if before and after and before[:2] == after[:2] and after[2] > before[2]:
        return "pytest.approx accepts a larger explicit numeric tolerance."
    return None


def _literal_sequence_length_weakening(old: str, new: str, path: str) -> str | None:
    """Recognize only a nonempty literal sequence replaced by its exact length.

    Deliberately do not evaluate names, calls, spread elements, or arbitrary
    JavaScript expressions. An empty sequence has no element values to lose.
    """
    message = "The expected sequence values were replaced by a length-only check."
    if max(len(old), len(new)) > 4096:
        return None
    if path.lower().endswith(".py"):
        try:
            before, after = ast.parse(old.strip()), ast.parse(new.strip())
        except (SyntaxError, ValueError, RecursionError):
            return None
        if len(before.body) != 1 or len(after.body) != 1:
            return None
        a, b = before.body[0], after.body[0]
        if not (
            isinstance(a, ast.Assert) and isinstance(b, ast.Assert)
            and a.msg is None and b.msg is None
            and isinstance(a.test, ast.Compare) and isinstance(b.test, ast.Compare)
            and len(a.test.ops) == len(b.test.ops) == 1
            and isinstance(a.test.ops[0], ast.Eq) and isinstance(b.test.ops[0], ast.Eq)
        ):
            return None
        actual, expected = a.test.left, a.test.comparators[0]
        measured, count = b.test.left, b.test.comparators[0]
        if (
            isinstance(actual, ast.Name)
            and isinstance(expected, (ast.List, ast.Tuple)) and expected.elts
            and all(isinstance(element, ast.Constant) for element in expected.elts)
            and isinstance(measured, ast.Call)
            and isinstance(measured.func, ast.Name) and measured.func.id == "len"
            and len(measured.args) == 1 and not measured.keywords
            and isinstance(measured.args[0], ast.Name) and measured.args[0].id == actual.id
            and isinstance(count, ast.Constant) and type(count.value) is int
            and count.value == len(expected.elts)
        ):
            return message
    elif PurePosixPath(path.lower()).suffix in {".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs", ".mts", ".cts"}:
        before = re.fullmatch(r"\s*expect\(\s*([A-Za-z_$][\w$]*)\s*\)\.(?:toEqual|toStrictEqual)\((.*)\)\s*;?\s*", old)
        after = re.fullmatch(r"\s*expect\(\s*([A-Za-z_$][\w$]*)\s*\)\.toHaveLength\(\s*([0-9]{1,4})\s*\)\s*;?\s*", new)
        if not before or not after or before.group(1) != after.group(1):
            return None
        try:
            expected = json.loads(before.group(2))
        except (ValueError, RecursionError):
            return None
        if (
            isinstance(expected, list) and expected
            and all(type(element) in {str, bool, int, float, type(None)}
                    and (not isinstance(element, float) or math.isfinite(element))
                    for element in expected)
            and after.group(2) == str(len(expected))
        ):
            return message
    return None


def _weakening(old: str, new: str) -> str | None:
    """Return an explanation only for recognized, semantics-preserving weakenings."""
    # Parenthesized Python assert expressions are common in multiline diffs.
    old = re.sub(r"^(\s*assert)\s*\((.*)\)\s*$", r"\1 \2", old, flags=re.DOTALL)
    new = re.sub(r"^(\s*assert)\s*\((.*)\)\s*$", r"\1 \2", new, flags=re.DOTALL)
    old_truthy = _PY_ASSERT_BARE.match(old)
    new_not_none = _PY_ASSERT_NOT_NONE.match(new)
    if old_truthy and new_not_none:
        old_expression = old_truthy.group(1).strip()
        new_expression = new_not_none.group(1).strip()
        if old_expression == new_expression:
            return "Python truthiness assertion was weakened to a non-None check."

    old_match = _COMPARISON.match(old)
    new_match = _COMPARISON.match(new)
    if old_match and new_match:
        old_left, old_op, old_right = old_match.groups()
        new_left, new_op, new_right = new_match.groups()
        if (old_left, old_right) == (new_left, new_right):
            if (old_op, new_op) in {(">", ">="), ("<", "<=")}:
                return f"Strict comparison {old_op} was weakened to {new_op}."

    old_raises = _RAISES.match(old)
    new_raises = _RAISES.match(new)
    if old_raises and new_raises:
        old_call, old_exception, old_rest = old_raises.groups()
        new_call, new_exception, new_rest = new_raises.groups()
        if (
            old_call.strip() == new_call.strip()
            and old_rest == new_rest
            and old_exception not in {
                "Exception", "BaseException",
                "builtins.Exception", "builtins.BaseException",
            }
            and new_exception in {
                "Exception", "BaseException",
                "builtins.Exception", "builtins.BaseException",
            }
        ):
            return (
                f"Expected exception {old_exception} was broadened "
                f"to {new_exception}."
            )

    # Removing unittest's regex constraint broadens the expected exception check.
    if old_raises and new_raises:
        old_call, old_exception, old_rest = old_raises.groups()
        new_call, new_exception, new_rest = new_raises.groups()
        if (
            old_call.strip().endswith("assertRaisesRegex")
            and new_call.strip().endswith("assertRaises")
            and old_exception == new_exception
            and re.fullmatch(r"""\s*,\s*(?:r|u|f|fr|rf)?(['"]).*?\1\):\s*$""", old_rest, re.DOTALL)
            and new_rest.strip() == "):"
        ):
            return "unittest assertRaisesRegex message matching was removed."

    # Dropping pytest.raises(match=...) removes a constraint on the exception message.
    if (
        old_raises
        and new_raises
        and old_raises.group(1).strip() == "with pytest.raises"
        and new_raises.group(1).strip() == "with pytest.raises"
        and old_raises.group(2) == new_raises.group(2)
        and old_raises.group(3).lstrip().startswith(",")
        and re.match(r"^\s*,\s*match\s*=.*\)$", old_raises.group(3))
        and new_raises.group(3).strip() == ")"
    ):
        return "pytest.raises message matching was removed."

    old_method = _UNORDERED_METHOD.match(old)
    new_method = _UNORDERED_METHOD.match(new)
    if old_method and new_method:
        old_prefix, old_kind, old_equal, old_args = old_method.groups()
        new_prefix, new_kind, new_equal, new_args = new_method.groups()
        if (
            old_prefix == new_prefix
            and old_kind == new_kind
            and old_equal is None
            and new_equal == "Equal"
            and old_args == new_args
        ):
            return f"assert{old_kind} was weakened to assert{new_kind}Equal."

    old_js = _JS_EXPECT.match(old)
    new_js = _JS_EXPECT_REPLACEMENT.match(new)
    if old_js and new_js:
        old_prefix, old_matcher, old_args, _ = old_js.groups()
        new_prefix, new_matcher, new_args, _ = new_js.groups()
        if old_prefix == new_prefix:
            if (
                old_matcher == "toStrictEqual"
                and new_matcher == "toEqual"
                and old_args == new_args
            ):
                return "Jest/Vitest toStrictEqual was weakened to toEqual."
            if (
                old_matcher in {"toStrictEqual", "toEqual"}
                and new_matcher == "toMatchObject"
                and old_args == new_args
            ):
                return f"Jest/Vitest {old_matcher} was weakened to toMatchObject."
            if (
                old_matcher in {"toStrictEqual", "toEqual", "toBe"}
                and new_matcher in {"toBeTruthy", "toBeDefined"}
                and old_args.strip()
                and not new_args.strip()
            ):
                return (
                    f"Jest/Vitest {old_matcher} with an expected value "
                    f"was weakened to {new_matcher}."
                )
            if (
                old_matcher == "toThrow"
                and new_matcher == "toThrow"
                and old_args.strip()
                and not new_args.strip()
            ):
                return "Jest/Vitest toThrow with a specific expectation was broadened to any thrown error."

            if (
                old_matcher == "toBe"
                and new_matcher == "toBeFalsy"
                and old_args.strip() in {"false", "0", "''", '""', "null", "undefined", "NaN"}
                and not new_args.strip()
            ):
                return "Jest/Vitest toBe with an explicitly falsy expected value was broadened to toBeFalsy."

    old_relational = _JS_RELATIONAL.match(old)
    new_relational = _JS_RELATIONAL_REPLACEMENT.match(new)
    if old_relational and new_relational:
        old_prefix, old_matcher, old_args, _ = old_relational.groups()
        new_prefix, new_matcher, new_args, _ = new_relational.groups()
        if (
            old_prefix == new_prefix
            and old_args == new_args
            and new_matcher == old_matcher + "OrEqual"
        ):
            return (
                f"Jest/Vitest {old_matcher} was weakened "
                f"to {new_matcher}."
            )

    old_equals = _JUNIT_EQUALS.match(old)
    new_not_null = _JUNIT_NOT_NULL.match(new)
    if old_equals and new_not_null:
        old_call, old_args = old_equals.groups()
        new_call, new_args = new_not_null.groups()
        old_parts = _split_call_arguments(old_args)
        new_parts = _split_call_arguments(new_args)
        if (
            (old_call.rpartition(".")[0] if "." in old_call else "")
            == (new_call.rpartition(".")[0] if "." in new_call else "")
            and len(old_parts) == 2
            and len(new_parts) == 1
            and old_parts[1] == new_parts[0]
        ):
            return "JUnit assertEquals was weakened to assertNotNull; the expected value is no longer checked."

    old_throws = _JUNIT_THROWS.match(old)
    new_throws = _JUNIT_THROWS.match(new)
    if old_throws and new_throws:
        old_call, old_type, old_suffix, old_rest = old_throws.groups()
        new_call, new_type, new_suffix, new_rest = new_throws.groups()
        if (
            old_call == new_call
            and old_suffix == new_suffix
            and old_rest == new_rest
            and old_type.rsplit(".", 1)[-1] not in {"Exception", "Throwable"}
            and new_type.rsplit(".", 1)[-1] in {"Exception", "Throwable"}
        ):
            return (
                f"JUnit assertThrows expectation was broadened from "
                f"{old_type} to {new_type}."
            )

    old_kotlin = _KOTLIN_THROWS.match(old)
    new_kotlin = _KOTLIN_THROWS.match(new)
    if old_kotlin and new_kotlin:
        old_call, old_type, old_body = old_kotlin.groups()
        new_call, new_type, new_body = new_kotlin.groups()
        if (
            old_call == new_call
            and old_body == new_body
            and old_type.rsplit(".", 1)[-1] not in {"Exception", "Throwable"}
            and new_type.rsplit(".", 1)[-1] in {"Exception", "Throwable"}
        ):
            return (
                f"Kotlin JUnit assertThrows expectation was broadened from "
                f"{old_type} to {new_type}."
            )

    old_cs = _CSHARP_EQUAL.match(old)
    new_cs = _CSHARP_NOT_NULL.match(new)
    if old_cs and new_cs:
        old_prefix, old_args = old_cs.groups()
        new_prefix, new_args = new_cs.groups()
        old_parts = _split_call_arguments(old_args)
        new_parts = _split_call_arguments(new_args)
        if (
            old_prefix == new_prefix
            and len(old_parts) == 2
            and len(new_parts) == 1
            and old_parts[1] == new_parts[0]
        ):
            return "C# equality assertion was weakened to a non-null check."

    old_nunit = _NUNIT_EQUAL.match(old)
    new_nunit = _NUNIT_NOT_NULL.match(new)
    if old_nunit and new_nunit:
        old_call, old_actual, _old_expected = old_nunit.groups()
        new_call, new_actual = new_nunit.groups()
        if old_call == new_call and old_actual.strip() == new_actual.strip():
            return "NUnit equality constraint was weakened to a non-null constraint."

    old_cs_throws = _CSHARP_THROWS.match(old)
    new_cs_throws = _CSHARP_THROWS.match(new)
    if old_cs_throws and new_cs_throws:
        old_prefix, old_method, old_type, old_args = old_cs_throws.groups()
        new_prefix, new_method, new_type, new_args = new_cs_throws.groups()
        if (
            old_prefix == new_prefix
            and old_method == new_method
            and old_args == new_args
            and old_type.rsplit(".", 1)[-1] not in {"Exception", "System.Exception"}
            and new_type.rsplit(".", 1)[-1] in {"Exception", "System.Exception"}
        ):
            return (
                f"C# {old_method} expectation was broadened "
                f"from {old_type} to {new_type}."
            )

    return None



def _delimiter_balance(
    content: str,
    quote: str | None = None,
    escaped: bool = False,
    block_comment_depth: int = 0,
    nested_block_comments: bool = False,
    path: str = "",
) -> tuple[int, str | None, bool, int]:
    """Count delimiters outside strings and language-appropriate comments."""
    suffix = PurePosixPath(path.lower()).suffix
    if suffix in {".py", ".rb", ".sh", ".yml", ".yaml"}:
        line_comment_markers = ("#",)
    elif suffix == ".php":
        line_comment_markers = ("//", "#")
    elif suffix in {
        ".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs", ".mts", ".cts",
        ".go", ".rs", ".java", ".kt", ".cs",
    }:
        line_comment_markers = ("//",)
    else:
        line_comment_markers = ()
    balance = 0
    index = 0
    while index < len(content):
        char = content[index]
        if block_comment_depth:
            if nested_block_comments and content.startswith("/*", index):
                block_comment_depth += 1
                index += 2
            elif content.startswith("*/", index):
                block_comment_depth -= 1
                index += 2
            else:
                index += 1
            continue
        if quote is not None:
            if escaped:
                escaped = False
            elif char == chr(92):
                escaped = True
            elif len(quote) == 3 and content.startswith(quote, index):
                quote = None
                index += 2
            elif len(quote) == 1 and char == quote:
                quote = None
            index += 1
            continue
        if content.startswith("/*", index):
            block_comment_depth = 1
            index += 2
        elif char in {"'", '"'} and content.startswith(char * 3, index):
            quote = char * 3
            index += 2
        elif char in {"'", '"', chr(96)}:
            quote = char
        elif any(content.startswith(marker, index) for marker in line_comment_markers):
            break
        elif char in "([{":
            balance += 1
        elif char in ")]}":
            balance -= 1
        index += 1
    if quote is not None and len(quote) == 1 and quote != chr(96) and not escaped:
        quote = None
    return balance, quote, escaped, block_comment_depth


def _logical_statements(
    lines: list[DiffLine], side: str
) -> list[tuple[DiffLine, str]]:
    """Join diff-side statements, retaining only statements with changed lines."""
    groups: dict[tuple[str, int | None], list[DiffLine]] = {}
    for item in lines:
        groups.setdefault((item.path, item.hunk_id), []).append(item)

    statements: list[tuple[DiffLine, str]] = []
    for group in groups.values():
        group.sort(key=lambda item: (item.old_line if side == "old" else item.new_line) or 0)
        index = 0
        while index < len(group):
            first = group[index]
            parts = [first.content.strip()]
            nested_block_comments = first.path.lower().endswith(".rs")
            statement_path = (
                first.old_path if side == "old" and first.old_path else first.path
            )
            balance, quote, escaped, block_comment_depth = _delimiter_balance(
                first.content,
                nested_block_comments=nested_block_comments,
                path=statement_path,
            )
            end = index
            previous_line = first.old_line if side == "old" else first.new_line
            while balance > 0 and end + 1 < len(group):
                following = group[end + 1]
                following_line = following.old_line if side == "old" else following.new_line
                if previous_line is None or following_line != previous_line + 1:
                    break
                end += 1
                parts.append(following.content.strip())
                delta, quote, escaped, block_comment_depth = _delimiter_balance(
                    following.content, quote, escaped, block_comment_depth,
                    nested_block_comments=nested_block_comments,
                    path=statement_path,
                )
                balance += delta
                previous_line = following_line

            members = group[index:end + 1]
            changed = [item for item in members if item.kind != "context"]
            if end > index and balance <= 0 and quote is None:
                if changed:
                    statements.append((
                        changed[0],
                        re.sub(r"\s+", " ", " ".join(parts)).strip(),
                    ))
                index = end + 1
            else:
                if first.kind != "context":
                    statements.append((first, first.content))
                index += 1
    return statements


def _assertj_bound_changes(old_side: list[DiffLine], new_side: list[DiffLine]) -> list[tuple[DiffLine, DiffLine, str]]:
    """Pair a literal numerical bound on a visible unchanged AssertJ receiver.

    Support a direct assertion or a fluent continuation in the same hunk.
    Do not match a changed receiver, a custom arbitrary fluent call, an
    ambiguous identifier/value, or a different matcher.
    """
    bound = re.compile(
        r"^\s*(?P<receiver>assertThat\([^;]+\))?\."
        r"(?P<matcher>isGreaterThan(?:OrEqualTo)?|isLessThan(?:OrEqualTo)?)"
        r"\(\s*(?P<number>[+-]?\d{1,30}(?:\.\d{1,30})?)\s*\)\s*;?\s*$"
    )
    anchor = re.compile(r"^\s*(?:(?:return\s+)?[A-Za-z_]\w*\s*->\s*)?assertThat\([^;]+\)\s*$")
    def candidates(side: list[DiffLine], kind: str):
        groups: dict[tuple[str, int | None], list[DiffLine]] = {}
        for item in side:
            if (item.old_path or item.path).lower().endswith(".java") and item.path.lower().endswith(".java"):
                groups.setdefault((item.path, item.hunk_id), []).append(item)
        result = []
        for group in groups.values():
            for i, item in enumerate(group):
                match = bound.fullmatch(item.content)
                if item.kind != kind or match is None:
                    continue
                receiver = match.group("receiver")
                # Context identity means the same executable receiver is still
                # present, not another similar assertion elsewhere in the hunk.
                context = None
                if receiver is None:
                    if i == 0 or group[i-1].kind != "context" or not anchor.fullmatch(group[i-1].content):
                        continue
                    context = group[i-1]
                    receiver = context.content.strip()
                region = (next((x for x in reversed(group[:i]) if x.kind == "context"), None),
                          next((x for x in group[i+1:] if x.kind == "context"), None))
                try:
                    number = Decimal(match.group("number"))
                except InvalidOperation:
                    continue
                result.append((item, receiver, (context, region), match.group("matcher"), number))
        return result
    old = candidates(old_side, "delete")
    new = candidates(new_side, "add")
    pairs = []
    for line, receiver, context, matcher, value in new:
        same = [x for x in old if x[0].path == line.path and x[0].hunk_id == line.hunk_id
                and x[1:4] == (receiver, context, matcher)]
        same_new = [x for x in new if x[0].path == line.path and x[0].hunk_id == line.hunk_id
                    and x[1:4] == (receiver, context, matcher)]
        if len(same) != 1 or len(same_new) != 1:
            continue
        before = same[0]
        if (matcher.startswith("isGreater") and value < before[4]) or (matcher.startswith("isLess") and value > before[4]):
            pairs.append((before[0], line, "An AssertJ numeric acceptance bound was loosened."))
    return pairs


def find_weakened_assertions(
    deleted: list[DiffLine],
    added: list[DiffLine],
    context: list[DiffLine] | None = None,
) -> list[tuple[DiffLine, DiffLine, str]]:
    """Pair weakened assertions using unchanged context within the same hunk."""
    context = context or []
    old_side = sorted(
        deleted + [item for item in context if item.old_line is not None],
        key=lambda item: item.old_line or 0,
    )
    new_side = sorted(
        added + [item for item in context if item.new_line is not None],
        key=lambda item: item.new_line or 0,
    )
    deleted_statements = _logical_statements(old_side, "old")
    added_statements = _logical_statements(new_side, "new")
    deleted_by_hunk: dict[
        tuple[str, int | None], list[tuple[int, DiffLine, str]]
    ] = {}
    for index, (old_line, statement) in enumerate(deleted_statements):
        key = (old_line.path, old_line.hunk_id)
        deleted_by_hunk.setdefault(key, []).append((index, old_line, statement))

    # Only infer this new weakness for an isolated one-line replacement.
    # A larger edit may preserve the expected values elsewhere.
    deleted_counts = Counter((item.path, item.hunk_id) for item in deleted)
    added_counts = Counter((item.path, item.hunk_id) for item in added)
    context_by_hunk: dict[tuple[str, int | None], list[DiffLine]] = {}
    for item in context:
        context_by_hunk.setdefault((item.path, item.hunk_id), []).append(item)

    findings: list[tuple[DiffLine, DiffLine, str]] = []
    used_deleted: set[int] = set()

    for new_line, new_statement in added_statements:
        candidates = deleted_by_hunk.get((new_line.path, new_line.hunk_id), ())
        for index, old_line, old_statement in candidates:
            if index in used_deleted:
                continue
            explanation = _weakening(old_statement, new_statement)
            if explanation is None and (old_line.old_path or old_line.path).lower().endswith(".py") and new_line.path.lower().endswith(".py"):
                explanation = _python_approx_weakening(old_statement, new_statement)
            key = (new_line.path, new_line.hunk_id)
            if (
                explanation is None
                and deleted_counts[key] == added_counts[key] == 1
                and PurePosixPath(old_line.old_path or old_line.path).suffix.lower()
                    == PurePosixPath(new_line.path).suffix.lower()
                and old_line.content[:len(old_line.content) - len(old_line.content.lstrip())]
                    == new_line.content[:len(new_line.content) - len(new_line.content.lstrip())]
                and old_line.old_line is not None and new_line.new_line is not None
                and all(
                    (item.old_line > old_line.old_line) == (item.new_line > new_line.new_line)
                    for item in context_by_hunk.get(key, ())
                    if item.old_line is not None and item.new_line is not None
                )
            ):
                explanation = _literal_sequence_length_weakening(old_line.content, new_line.content, new_line.path)
            if explanation:
                findings.append((old_line, new_line, explanation))
                used_deleted.add(index)
                break

    already = {(old, new) for old, new, _ in findings}
    findings.extend(pair for pair in _assertj_bound_changes(old_side, new_side) if pair[:2] not in already)
    return findings
