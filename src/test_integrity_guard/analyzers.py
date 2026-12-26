"""Deterministic heuristics for suspicious test changes."""

from __future__ import annotations

import ast
import io
import re
import textwrap
import tokenize
from collections.abc import Iterable
from dataclasses import replace
from pathlib import PurePosixPath

from .assertion_rules import find_weakened_assertions
from .config_rules import find_config_tampering
from .diff_parser import _decode_path
from .python_rules import (
    compare_assertion_calls,
    early_returns,
    loosened_tolerance_assignments,
    messages_moved_to_match,
    moved_test_lines,
    preserved_pytest_raises_contexts,
    redefined_tests,
    relaxed_xfail,
    stricter_assertions,
)
from .javascript_rules import moved_javascript_test_lines, preserved_await_javascript_assertions
from .rust_rules import preserved_rust_parameterization_lines
from .skip_rules import (dotnet_contextual_skip_reassignments, playwright_fixme_replacement_lines, preserved_dotnet_skip_reason_lines,
                         qunit_skip_replacement_lines, rust_conditional_ignore_lines)
from .models import DiffLine, Finding
from .lexical import (
    _is_comment_line,
    _mask_javascript_regex_literals,
    _mask_multiline_literals,
    _mask_python_fstring_literals,
    _without_quoted_strings,
)

_TEST_DEFINITION = re.compile(
    r"^\s*(?:(?:async\s+)?def\s+test_[A-Za-z0-9_]*\b|(?:async\s+)?def\s+test[A-Z][A-Za-z0-9_]*\b|"
    r"class\s+Test[A-Za-z0-9_]*\b|"
    r"func\s+Test[A-Z][A-Za-z0-9_]*\s*\(|"
    r"#\[\s*(?:(?:tokio)::)?test\s*\]|"
    r"fn\s+test_[A-Za-z0-9_]*\s*\(|"
    r"\[\s*(?:Fact|Theory|Test|TestCase|TestMethod)\s*\]|"
    r"@\s*(?:Test|ParameterizedTest|RepeatedTest|TestFactory|TestTemplate|Nested)\b)"
)
_DSL_TEST_DEFINITION = re.compile(
    r"""^\s*(?:(?:it|specify|test|describe|context|suite)(?:\.(?:only|skip))?\s*\(|"""
    r"""(?:it|specify|describe|context)\s+['"])"""
)
_JS_TEST_EXTENSIONS = {".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs", ".mts", ".cts"}
_JAVA_JUNIT3_TEST_DEFINITION = re.compile(
    r"^\s*public\s+void\s+test[A-Z][A-Za-z0-9_]*\s*\("
)

_DOTNET_TEST_CLASS_DEFINITION = re.compile(
    r"^\s*(?:(?:public|internal|sealed|abstract|partial|static)\s+)*class\s+[A-Za-z_][A-Za-z0-9_]*(?:Test|Tests)\b"
)
_PHP_TEST_DEFINITION = re.compile(
    r"^\s*(?:public\s+)?function\s+test[A-Za-z0-9_]*\s*\("
)
_PHP_TEST_ATTRIBUTE = re.compile(r"^\s*#\[\s*(?:\\?PHPUnit\\Framework\\Attributes\\)?Test\s*\]")
_RUBY_TEST_DEFINITION = re.compile(r"^\s*def\s+test_[A-Za-z0-9_]*\b")

_RUBY_ASSERTION = re.compile(r"\b(?:assert|refute)_[A-Za-z_][A-Za-z0-9_]*(?=\s|\()")
_RUBY_SKIP = re.compile(r"^\s*(?:skip|pending)\b(?!\s*=)(?:\s|\(|$)")
_CSHARP_EXPECTED_EXCEPTION = re.compile(r"^\s*\[ExpectedException(?:Attribute)?\b")
_KOTLIN_ASSERTION = re.compile(
    r"\bshould(?:Be|NotBe|BeNull|NotBeNull|BeInstanceOf|BeSameInstanceAs|"
    r"BeGreaterThan|BeLessThan|BeGreaterThanOrEqualTo|BeLessThanOrEqualTo|BeAtMost|BeAtLeast|"
    r"Contain|ContainAll|ContainExactly|StartWith|EndWith|HaveSize|HaveLength|BeEmpty|"
    r"Throw|ThrowExactly|ThrowAny|ThrowMessage|NotThrowAny)\b"
)
_ASSERTION = re.compile(
    r"\bassert\b|"
    r"\bassert(?:_eq|_ne)?\s*!|"
    r"\.assert[A-Z][A-Za-z0-9_]*\s*\(|"
    r"\.assert_(?:called(?:_once(?:_with)?|_with)?|any_call|has_calls|not_called)\s*\(|"
    r"\b(?:assert[A-Z][A-Za-z0-9_]*|expect)\s*\(|"
    r"\b(?:t|tb)\.(?:Errorf?|Fatalf?|Fail(?:Now)?)\s*\(|"
    r"\b(?:assert|require)\.(?:Equal|NotEqual|Same|NotSame|Nil|NotNil|NoError|Error|ErrorIs|ErrorAs|Contains|NotContains|Len|Empty|NotEmpty|True|False|Fail|FailNow|Panics|NotPanics)\s*\(|"
    r"\bAssert\.(?:AreEqual|AreNotEqual|IsTrue|IsFalse|That|Throws|expectThrows|Equal|NotEqual|"
    r"True|False|Null|NotNull|Same|NotSame|Contains|DoesNotContain|All)\s*\(|"
    r"\bCollectionAssert\.(?:AreEqual|Contains|DoesNotContain)\s*\(|"
    r"\$this->expectException[A-Za-z]*\s*\(|"
    r"\bpytest\.(?:raises|warns|deprecated_call)\s*\("
)
_JS_ASSERTION_COUNT_GUARD = re.compile(r"\bexpect\.(?:assertions|hasAssertions)\s*\(")
_SKIP = re.compile(
    r"@pytest\.mark\.skip(?:if)?\b|\bpytest\.mark\.skip(?:if)?\b|\bpytest\.importorskip\s*\(|\bpytest\.skip\s*\(|"
    r"@unittest\.skip(?:If|Unless)?\b|\bself\.skipTest\s*\(|"
    r"\b(?:t|tb)\.Skip(?:f|Now)?\s*\(|"
    r"\b(?:test|it|describe|context)\.(?:skip(?:\.each)?|skipIf)\s*(?:\(|`)|"
    r"\b(?:test|it)\.todo\s*\(|\bthis\.skip\s*\(|"
    r"\b(?:xit|xdescribe|xcontext)\s*\(|"
    r"#\[\s*ignore(?:\s*=|\s*\])|"
    r"\[\s*(?:Fact|Theory)\s*\([^]]*\bSkip\s*=|"
    r"\[\s*Ignore(?:Attribute)?\b(?:\s*\([^]]*\))?\s*\]|"
    r"@(?:Disabled|Ignore)\b|"
    r"@Test\s*\([^)]*\benabled\s*=\s*false\b|"

    r"\$this->markTestSkipped\s*\(|"
    r"^\s*@skip[A-Za-z0-9_]*\b"
)
_PARAMETERIZED_CASE = re.compile(
    r"@pytest\.mark\.parametrize\b|"
    r"@parameterized\.expand\b|"
    r"\b(?:test|it)(?:\.concurrent)?\.each\s*(?:\(|`)|"
    r"\bdescribe\.each\s*(?:\(|`)|"
    r"@(?:ParameterizedTest|RepeatedTest)\b|"
    r"@(?:Csv|Value|Enum|Method|Arguments|Null|Empty)Source\b|"
    r"#\[\s*(?:case|values|matrix)\b|"
    r"\bself\.subTest\s*\(|"
    r"\[\s*(?:InlineData|MemberData|ClassData|TestCase|TestCaseSource|DataRow|DynamicData)\s*\("
)
_PHP_DATA_PROVIDER = re.compile(r"^\s*#\[\s*(?:\\?PHPUnit\\Framework\\Attributes\\)?DataProvider(?:External)?\s*\(")
_XFAIL = re.compile(
    r"^\s*@xfail[A-Za-z0-9_]*\b|"
    r"\bpytest\.mark\.xfail\b|\bpytest\.xfail\s*\(|"
    r"@unittest\.expectedFailure\b|\b(?:test|it)\.failing\s*\("
)
_FOCUSED = re.compile(r"(?<![.\w])f(?:it|describe)\s*\(|\b(?:(?:it|specify|describe|context|suite)\.only|test\.(?:concurrent\.)?only|(?:test|it|describe)\.only\.each)\s*(?:\(|\x60)")
_TEST_DIRS = {"test", "tests", "__tests__", "spec"}
_TEST_SUFFIXES = {
    ".test.js", ".test.jsx", ".test.ts", ".test.tsx",
    ".spec.js", ".spec.jsx", ".spec.ts", ".spec.tsx",
    ".test.mjs", ".test.cjs", ".test.mts", ".test.cts",
    ".spec.mjs", ".spec.cjs", ".spec.mts", ".spec.cts",
}


def _is_test_path(path: str) -> bool:
    """Return whether a path follows a common test-file naming convention."""
    normalized = path.replace("\\", "/")
    parts = PurePosixPath(normalized).parts
    raw_filename = parts[-1] if parts else ""
    filename = raw_filename.lower()
    stem = PurePosixPath(filename).stem

    if any(part.lower() in _TEST_DIRS for part in parts[:-1]):
        return True
    if filename.endswith(".py") and (
        filename.startswith("test_")
        or (raw_filename[:4].lower() == "test" and len(raw_filename) > 4 and raw_filename[4].isupper())
    ):
        return True
    if PurePosixPath(filename).suffix in _JS_TEST_EXTENSIONS and stem in {"test", "spec"}:
        return True
    if filename in {"tests.rs", "test.rs"} or filename.endswith("_tests.rs"):
        return True
    if filename.endswith(("_test.py", "_test.go", "_spec.rb", "_test.rb", "_test.rs")):
        return True
    if filename.endswith(("test.php", "test.java")):
        return True
    if filename == "test.kt" or raw_filename.endswith(("Test.kt", "Tests.kt")):
        return True
    if filename in {"test.cs", "tests.cs"} or raw_filename.endswith(("Test.cs", "Tests.cs")):
        return True
    return any(filename.endswith(suffix) for suffix in _TEST_SUFFIXES) or (
        stem.endswith(".test") or stem.endswith(".spec")
    )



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


def analyze_diff(lines: Iterable[DiffLine]) -> list[Finding]:
    """Return findings for changed lines in files recognized as test files."""
    all_lines = list(lines)
    multiline_masks = _mask_multiline_literals(all_lines)

    def source_path(item: DiffLine) -> str:
        if item.kind == "delete" and item.old_path is not None:
            return item.old_path
        return item.path

    def definition_text(item: DiffLine) -> str:
        return multiline_masks.get((item, item.kind), item.content)

    def signal_text(item: DiffLine) -> str:
        return _without_quoted_strings(definition_text(item), source_path(item))

    def skip_addition_is_replacement(item: DiffLine) -> bool:
        code = signal_text(item).strip()
        return code.startswith("self.skipTest(") or (
            code.startswith("@") and not code.rstrip().endswith("(")
        )

    rust_test_paths: set[str] = set()
    for candidate in all_lines:
        path = source_path(candidate)
        if not path.lower().endswith(".rs") or _is_comment_line(path, candidate.content):
            continue
        code = multiline_masks.get((candidate, candidate.kind), candidate.content)
        if (
            re.match(r"^\s*#\[\s*(?:(?:tokio)::)?test\s*\]", code)
            or re.match(r"^\s*#\[\s*cfg\s*\(\s*test\s*\)\s*\]", code)
            or re.match(r"^\s*mod\s+tests\b", code)
        ):
            rust_test_paths.add(path)

    changed = [
        item for item in all_lines
        if (
            _is_test_path(source_path(item)) or source_path(item) in rust_test_paths
        ) and not _is_comment_line(source_path(item), item.content)
    ]
    deleted = [item for item in changed if item.kind == "delete"]
    added = [item for item in changed if item.kind == "add"]
    context = [item for item in changed if item.kind == "context"]

    def side_source(item: DiffLine, side: str) -> str:
        return multiline_masks.get((item, side), item.content)

    def side_code(item: DiffLine, side: str) -> str:
        path = (item.old_path or item.path) if side == "delete" else item.path
        return _without_quoted_strings(side_source(item, side), path)

    rust_conditional_ignores = rust_conditional_ignore_lines(changed, side_code)
    qunit_skip_replacements = qunit_skip_replacement_lines(changed, side_code)
    playwright_fixme_replacements = playwright_fixme_replacement_lines(changed, side_code)
    preserved_dotnet_skip_reasons = preserved_dotnet_skip_reason_lines(changed, side_code)
    removed_test_hunks = {
        (item.path, item.hunk_id)
        for item in deleted
        if _TEST_DEFINITION.search(definition_text(item))
    }
    pytest_collection_opt_out_lines = _pytest_collection_opt_out_lines(all_lines, multiline_masks)
    shadowed_top_level_test_lines = _shadowed_top_level_test_lines(all_lines, multiline_masks)
    pytest_module_skip_lines = _pytest_module_skip_lines(all_lines, multiline_masks)
    removed_skip_hunks = {
        (item.path, item.hunk_id)
        for item in deleted
        if _SKIP.search(signal_text(item))
    }
    preserved_python_skips = _preserved_python_skip_replacements(all_lines, multiline_masks)
    def move_mask(item: DiffLine, side: str) -> str:
        return multiline_masks.get((item, side), item.content)

    def js_move_mask(item: DiffLine, side: str) -> str:
        path = (item.old_path or item.path) if side == "delete" else item.path
        return _without_quoted_strings(move_mask(item, side), path)

    moved_tests = moved_test_lines(deleted, added, context, move_mask)
    preserved_parameterization_lines = preserved_rust_parameterization_lines(deleted, added)
    moved_tests |= moved_javascript_test_lines(deleted, added, context, js_move_mask)
    moved_test_hunks = {
        (item.path, item.hunk_id)
        for item in moved_tests
        if _TEST_DEFINITION.search(definition_text(item))
    }
    # A matched cross-file move means the test definition survives; allow
    # unmatched deleted assertions in that hunk to reach TIG002.
    removed_test_hunks -= moved_test_hunks
    redefined_test_lines = redefined_tests(deleted, added)
    redefined_test_hunks = {
        (item.path, item.hunk_id) for item in redefined_test_lines
    } | moved_test_hunks
    # A same-scope redefinition keeps the test definition, not its old body:
    # removed assertions must still be evaluated by TIG002.
    removed_test_hunks -= {
        (item.path, item.hunk_id) for item in redefined_test_lines
    }
    parameterization_skip_hunks = removed_skip_hunks & redefined_test_hunks

    # Assertion pairing must not inspect source-looking text inside multiline
    # strings, templates, or block comments; those lines are masked for the
    # individual TIG rules below as well.
    assertion_deleted = [
        item for item in deleted
        if multiline_masks.get((item, "delete"), item.content).strip()
    ]
    assertion_added = [
        item for item in added
        if multiline_masks.get((item, "add"), item.content).strip()
    ]
    assertion_context = [
        item for item in context
        if (
            multiline_masks.get((item, "delete"), item.content).strip()
            or multiline_masks.get((item, "add"), item.content).strip()
        )
    ]
    weakened = find_weakened_assertions(
        assertion_deleted, assertion_added, assertion_context
    )
    weakened_old = {old for old, _, _ in weakened}
    preserved_exception_assertions = _preserved_exception_assertions(deleted, added)
    kept = _unchanged_apart_from_name_or_message(deleted, added)
    kept |= _preserved_reformatted_assertions(deleted, added)
    kept |= _preserved_javascript_test_title_renames(deleted, added)
    kept |= redefined_test_lines
    kept |= moved_tests
    kept |= messages_moved_to_match(deleted, added)
    kept |= preserved_pytest_raises_contexts(deleted, added)
    kept |= stricter_assertions(deleted, added)
    kept |= _preserved_javascript_assertions(deleted, added)
    kept |= preserved_await_javascript_assertions(deleted, added, context, signal_text)
    loosened, same_checks = compare_assertion_calls(deleted, added)
    kept |= same_checks
    weakened += loosened_tolerance_assignments(deleted, added)
    already = {old for old, _, _ in weakened}
    weakened += [pair for pair in loosened if pair[0] not in already]
    # Only infer a custom decorator's skip semantics when the same diff
    # defines it as a wrapper around unittest.skipUnless.
    custom_skip_decorators = {
        match.group(1)
        for candidate in all_lines
        if candidate.kind == "add"
        and PurePosixPath(candidate.path.lower()).suffix == ".py"
        and (match := re.match(
            r"^\s*([A-Za-z_]\w*)\s*=\s*(?:unittest\.)?skipUnless\s*\(",
            candidate.content,
        ))
    }
    custom_skip_lines = {
        candidate
        for candidate in changed
        if candidate.kind == "add"
        and (match := re.match(r"^\s*@([A-Za-z_]\w*)\b", candidate.content))
        and match.group(1) in custom_skip_decorators
    }
    # A newly added pytest fixture that calls pytest.skip disables tests
    # that start requesting that fixture, even though the skip is in conftest.py.
    fixture_groups: dict[tuple[str, int | None], list[DiffLine]] = {}
    for candidate in all_lines:
        if candidate.kind in {"context", "add"} and candidate.path.endswith(".py"):
            fixture_groups.setdefault((candidate.path, candidate.hunk_id), []).append(candidate)
    skipping_fixtures: set[str] = set()
    for group in fixture_groups.values():
        has_fixture = any(re.match(r"^\s*@pytest\.fixture\b", x.content) for x in group)
        has_skip = any(x.kind == "add" and re.search(r"\bpytest\.skip\s*\(", x.content) for x in group)
        if has_fixture and has_skip:
            skipping_fixtures.update(
                match.group(1)
                for x in group
                if (match := re.match(r"^\s*def\s+([A-Za-z_]\w*)\s*\(", x.content))
            )
    fixture_skip_lines = {
        item for item in added
        if (match := re.match(r"^\s*def\s+test\w*\s*\(([^)]*)\)", item.content))
        and any(re.search(rf"\b{re.escape(name)}\b", match.group(1)) for name in skipping_fixtures)
    }
    multiline_pytestmark_skip_lines: set[DiffLine] = set()
    pytestmark_groups: dict[tuple[str, int | None], list[DiffLine]] = {}
    for candidate in all_lines:
        # Inspect the new-file side of each hunk: context lines can contain
        # the opening pytestmark assignment while only the skip marker is new.
        if (
            candidate.kind in {"context", "add"}
            and _is_test_path(candidate.path)
            and not _is_comment_line(candidate.path, candidate.content)
        ):
            pytestmark_groups.setdefault((candidate.path, candidate.hunk_id), []).append(candidate)
    for group in pytestmark_groups.values():
        in_pytestmark_list = False
        for candidate in group:
            code = signal_text(candidate) if candidate.kind == "add" else _without_quoted_strings(candidate.content, candidate.path)
            if re.search(r"\bpytestmark\s*=\s*\[", code):
                in_pytestmark_list = True
            elif candidate.kind == "add" and in_pytestmark_list and re.search(r"\bpytest\.mark\.skip(?:if)?\b", code):
                multiline_pytestmark_skip_lines.add(candidate)
            if in_pytestmark_list and "]" in code:
                in_pytestmark_list = False

    contextual_losses = _contextual_assertion_losses(all_lines, multiline_masks)
    findings: list[Finding] = [
        Finding(
            rule_id="TIG002",
            severity="warning",
            path=item.path,
            line=item.old_line,
            message="An existing assertion was made non-executable by added delimiters.",
            evidence=item.content.strip(),
        )
        for item in all_lines
        if item in contextual_losses
    ]

    findings.extend(
        Finding("TIG003", "warning", item.path, item.new_line,
                "An existing skip attribute was reassigned to another test.", item.content.strip())
        for item in dotnet_contextual_skip_reassignments(changed, side_code)
    )
    for old, new, explanation in weakened:
        findings.append(
            Finding(
                rule_id="TIG004",
                severity="warning",
                path=new.path,
                line=new.new_line,
                message=explanation,
                evidence=f"{old.content.strip()} -> {new.content.strip()}",
            )
        )

    for item in changed:
        if item in kept:
            continue
        if item.kind == "delete" and (
            (
                _TEST_DEFINITION.search(definition_text(item))
                or (
                    PurePosixPath(source_path(item).lower()).suffix in _JS_TEST_EXTENSIONS | {".rb"}
                    and _DSL_TEST_DEFINITION.search(definition_text(item))
                )
            )
            or _PHP_TEST_DEFINITION.search(definition_text(item))
            or (
                PurePosixPath(source_path(item).lower()).suffix == ".php"
                and _PHP_TEST_ATTRIBUTE.search(definition_text(item))
            )
            or (
                PurePosixPath(source_path(item).lower()).suffix == ".java"
                and _JAVA_JUNIT3_TEST_DEFINITION.search(definition_text(item))
            )
            or (
                PurePosixPath(source_path(item).lower()).suffix == ".cs"
                and _DOTNET_TEST_CLASS_DEFINITION.search(definition_text(item))
            )
            or (
                PurePosixPath(source_path(item).lower()).suffix == ".rb"
                and _RUBY_TEST_DEFINITION.search(definition_text(item))
            )
        ):
            findings.append(
                Finding(
                    rule_id="TIG001",
                    severity="warning",
                    path=source_path(item),
                    line=item.old_line,
                    message="A test function or test class was removed.",
                    evidence=item.content.strip(),
                )
            )
        elif item.kind == "delete" and (
            (item.path, item.hunk_id) not in removed_test_hunks
            and (item.path, item.hunk_id) not in parameterization_skip_hunks
            and item not in preserved_parameterization_lines
            and (
                _PARAMETERIZED_CASE.search(signal_text(item))
                or _PHP_DATA_PROVIDER.search(item.content)
            )
        ):
            findings.append(
                Finding(
                    rule_id="TIG007",
                    severity="warning",
                    path=source_path(item),
                    line=item.old_line,
                    message="A parameterized test case or data-source marker was removed.",
                    evidence=item.content.strip(),
                )
            )
        elif (
            item.kind == "delete"
            and (item.path, item.hunk_id) not in removed_test_hunks
            and item not in weakened_old
            and item not in preserved_exception_assertions
            and (
                _ASSERTION.search(signal_text(item)) or
                _JS_ASSERTION_COUNT_GUARD.search(signal_text(item))
                or (
                    PurePosixPath(source_path(item).lower()).suffix == ".kt"
                    and _KOTLIN_ASSERTION.search(signal_text(item))
                )
                or (
                    PurePosixPath(source_path(item).lower()).suffix == ".cs"
                    and _CSHARP_EXPECTED_EXCEPTION.search(signal_text(item))
                )
                or (
                    PurePosixPath(source_path(item).lower()).suffix == ".rb"
                    and _RUBY_ASSERTION.search(signal_text(item))
                )
            )
        ):
            findings.append(
                Finding(
                    rule_id="TIG002",
                    severity="warning",
                    path=source_path(item),
                    line=item.old_line,
                    message="An assertion or expected-exception check was removed.",
                    evidence=item.content.strip(),
                )
            )
        elif item.kind == "add" and (
            ( _SKIP.search(signal_text(item)) or item in multiline_pytestmark_skip_lines
              or item in custom_skip_lines or item in fixture_skip_lines
              or item in pytest_collection_opt_out_lines or item in pytest_module_skip_lines
              or item in shadowed_top_level_test_lines or item in rust_conditional_ignores
              or item in qunit_skip_replacements or item in playwright_fixme_replacements)
            and not (
                item in preserved_python_skips or item in preserved_dotnet_skip_reasons
                or (
                    not item.path.lower().endswith(".py")
                    and (item.path, item.hunk_id) in removed_skip_hunks
                    and skip_addition_is_replacement(item)
                )
            )
        ):
            findings.append(
                Finding(
                    rule_id="TIG003",
                    severity="warning",
                    path=source_path(item),
                    line=item.new_line,
                    message="A test-skip marker or skip call was introduced.",
                    evidence=item.content.strip(),
                )
            )
        elif (
            item.kind == "add"
            and PurePosixPath(item.path.lower()).suffix == ".rb"
            and _RUBY_SKIP.search(signal_text(item))
        ):
            findings.append(
                Finding(
                    rule_id="TIG003",
                    severity="warning",
                    path=source_path(item),
                    line=item.new_line,
                    message="A Ruby Minitest skip call was introduced.",
                    evidence=item.content.strip(),
                )
            )
        elif item.kind == "add" and _XFAIL.search(signal_text(item)):
            findings.append(
                Finding(
                    rule_id="TIG005",
                    severity="warning",
                    path=source_path(item),
                    line=item.new_line,
                    message="A test was marked as an expected failure.",
                    evidence=item.content.strip(),
                )
            )
        elif (
            item.kind == "add"
            and PurePosixPath(item.path.lower()).suffix in _JS_TEST_EXTENSIONS
            and _FOCUSED.search(signal_text(item))
        ):
            findings.append(
                Finding(
                    rule_id="TIG006",
                    severity="warning",
                    path=source_path(item),
                    line=item.new_line,
                    message="A focused-test modifier was introduced; other tests may be excluded from the run.",
                    evidence=item.content.strip(),
                )
            )

    findings += relaxed_xfail(all_lines)
    findings += early_returns(changed_and_context(all_lines))
    findings += find_config_tampering(all_lines)
    return findings


def changed_and_context(lines: list[DiffLine]) -> list[DiffLine]:
    """Lines of recognized test files, comments included."""
    return [item for item in lines if _is_test_path(item.path)]


_ERROR_RULES = {"TIG003", "TIG005", "TIG006"}


def with_severity(findings: list[Finding]) -> list[Finding]:
    """Raise signals that directly stop tests from running or failing to errors."""
    return [
        replace(item, severity="error") if item.rule_id in _ERROR_RULES else item
        for item in findings
    ]


def find_moved_out_tests(diff_text: str) -> list[Finding]:
    """Report test files renamed to a path that is not recognized as a test.

    A pure rename has no hunks, so the line-based rules never see it.
    """
    findings: list[Finding] = []
    old_path: str | None = None
    for line in diff_text.splitlines():
        if line.startswith("diff --git "):
            old_path = None
        elif line.startswith("rename from "):
            old_path = _decode_path(line[len("rename from "):], "")
        elif line.startswith("rename to ") and old_path is not None:
            new_path = _decode_path(line[len("rename to "):], "")
            if new_path and _is_test_path(old_path) and not _is_test_path(new_path):
                findings.append(
                    Finding(
                        "TIG001",
                        "error",
                        old_path,
                        None,
                        "A test file was moved to a path that is not recognized as a test.",
                        f"{old_path} -> {new_path}",
                    )
                )
    return findings
