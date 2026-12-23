"""Deterministic heuristics for suspicious test changes."""

from __future__ import annotations

import re
from collections.abc import Iterable
from pathlib import PurePosixPath

from .assertion_rules import find_weakened_assertions
from .models import DiffLine, Finding

_TEST_DEFINITION = re.compile(
    r"^\s*(?:(?:async\s+)?def\s+test_[A-Za-z0-9_]*\b|(?:async\s+)?def\s+test[A-Z][A-Za-z0-9_]*\b|"
    r"class\s+Test[A-Za-z0-9_]*\b|"
    r"func\s+Test[A-Z][A-Za-z0-9_]*\s*\(|"
    r"(?:it|specify|test|describe|context|suite)(?:\.(?:only|skip))?\s*\(|"
    r"""(?:it|specify|describe|context)\s+['"]""" + r"|"
    r"#\[\s*(?:(?:tokio)::)?test\s*\]|"
    r"fn\s+test_[A-Za-z0-9_]*\s*\(|"
    r"\[\s*(?:Fact|Theory|Test|TestCase|TestMethod)\s*\]|"
    r"@\s*(?:Test|ParameterizedTest|RepeatedTest|TestFactory|TestTemplate|Nested)\b)"
)
_JAVA_JUNIT3_TEST_DEFINITION = re.compile(
    r"^\s*public\s+void\s+test[A-Z][A-Za-z0-9_]*\s*\("
)

_DOTNET_TEST_CLASS_DEFINITION = re.compile(
    r"^\s*(?:(?:public|internal|sealed|abstract|partial|static)\s+)*class\s+[A-Za-z_][A-Za-z0-9_]*(?:Test|Tests)\b"
)
_PHP_TEST_DEFINITION = re.compile(
    r"^\s*(?:public\s+)?function\s+test[A-Za-z0-9_]*\s*\("
)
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

    r"\$this->markTestSkipped\s*\("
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
_PHP_DATA_PROVIDER = re.compile(r"^\s*#\[\s*DataProvider(?:External)?\s*\(")
_XFAIL = re.compile(
    r"@pytest\.mark\.xfail\b|\bpytest\.xfail\s*\(|"
    r"@unittest\.expectedFailure\b|\b(?:test|it)\.failing\s*\("
)
_FOCUSED = re.compile(r"\b(?:f(?:it|describe)|(?:it|specify|describe|context|suite)\.only|test\.(?:concurrent\.)?only|(?:test|it|describe)\.only\.each)\s*(?:\(|\x60)")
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


def _mask_javascript_regex_literals(code: str) -> str:
    """Mask JavaScript regex literals without confusing division operators."""
    chars = list(code)
    index = 0
    while index < len(code):
        if code[index] != "/" or code.startswith(("//", "/*"), index):
            index += 1
            continue
        previous = index - 1
        while previous >= 0 and code[previous].isspace():
            previous -= 1
        previous_char = code[previous] if previous >= 0 else ""
        previous_word_match = re.search(r"([A-Za-z_$][A-Za-z0-9_$]*)\s*$", code[:index])
        previous_word = previous_word_match.group(1) if previous_word_match else ""
        control_statement_close = False
        if previous_char == ")":
            depth = 1
            cursor = previous - 1
            while cursor >= 0 and depth:
                if code[cursor] == ")":
                    depth += 1
                elif code[cursor] == "(":
                    depth -= 1
                cursor -= 1
            if depth == 0:
                prefix = code[: cursor + 1]
                control_statement_close = bool(
                    re.search(r"\b(?:if|while|for|with|switch|catch)\s*$", prefix)
                )
        can_start_regex = (
            previous < 0
            or previous_char in "([{,:;=!?&|+-*%^~<>"
            or control_statement_close
            or previous_word in {
                "return", "throw", "case", "delete", "void", "typeof",
                "instanceof", "in", "of", "yield", "await", "else", "do", "finally",
            }
        )
        if not can_start_regex:
            index += 1
            continue
        cursor = index + 1
        escaped = False
        in_character_class = False
        while cursor < len(code) and code[cursor] not in "\r\n":
            char = code[cursor]
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == "[":
                in_character_class = True
            elif char == "]":
                in_character_class = False
            elif char == "/" and not in_character_class:
                cursor += 1
                while cursor < len(code) and code[cursor].isalpha():
                    cursor += 1
                for position in range(index, cursor):
                    chars[position] = " "
                index = cursor
                break
            cursor += 1
        else:
            index += 1
            continue
    return "".join(chars)



def _mask_csharp_interpolated_raw_strings(content: str) -> str:
    """Mask C# interpolated raw-string text while retaining expressions."""
    output = list(content)
    index = 0
    prefix_pattern = re.compile(r"(?<![A-Za-z0-9_$])(?P<dollars>\$+)(?P<quotes>\"{3,})")
    while index < len(content):
        prefix = prefix_pattern.match(content, index)
        if prefix is None:
            index += 1
            continue
        brace_count = len(prefix.group("dollars"))
        delimiter = prefix.group("quotes")
        cursor = prefix.end()
        for position in range(index, cursor):
            output[position] = " "
        while cursor < len(content):
            if content.startswith(delimiter, cursor):
                for position in range(cursor, cursor + len(delimiter)):
                    output[position] = " "
                cursor += len(delimiter)
                break
            opening = "{" * brace_count
            if content.startswith(opening, cursor):
                cursor += brace_count
                depth = 1
                quote: str | None = None
                escaped = False
                line_comment = False
                block_comment = False
                while cursor < len(content) and depth:
                    char = content[cursor]
                    next_pair = content[cursor:cursor + 2]
                    if line_comment:
                        if char == "\n":
                            line_comment = False
                    elif block_comment:
                        if next_pair == "*/":
                            block_comment = False
                            cursor += 2
                            continue
                    elif quote is not None:
                        if escaped:
                            escaped = False
                        elif char == "\\":
                            escaped = True
                        elif char == quote:
                            quote = None
                    elif next_pair == "//":
                        line_comment = True
                        cursor += 2
                        continue
                    elif next_pair == "/*":
                        block_comment = True
                        cursor += 2
                        continue
                    elif char in {"'", '"'}:
                        quote = char
                    elif char == "{":
                        depth += 1
                    elif char == "}":
                        if depth == 1 and content.startswith("}" * brace_count, cursor):
                            cursor += brace_count
                            depth = 0
                            break
                        depth -= 1
                    cursor += 1
                if depth:
                    cursor = len(content)
                continue
            output[cursor] = " "
            cursor += 1
        index = max(cursor, index + 1)
    return "".join(output)

def _mask_python_fstring_literals(content: str) -> str:
    """Mask f-string literal text while retaining executable replacement fields."""
    output = list(content)
    index = 0
    prefix_pattern = re.compile(r"(?i)(?<![A-Za-z0-9_])(?:fr|rf|f)(?=['\"])")
    while index < len(content):
        prefix = prefix_pattern.match(content, index)
        if prefix is None:
            index += 1
            continue
        quote_index = prefix.end()
        quote = content[quote_index]
        delimiter = quote * (3 if content.startswith(quote * 3, quote_index) else 1)
        cursor = quote_index + len(delimiter)
        for position in range(index, cursor):
            output[position] = " "
        while cursor < len(content):
            if content[cursor] == "\\":
                output[cursor] = " "
                if cursor + 1 < len(content):
                    output[cursor + 1] = " "
                cursor += 2
                continue
            if content.startswith(delimiter, cursor):
                for position in range(cursor, cursor + len(delimiter)):
                    output[position] = " "
                cursor += len(delimiter)
                break
            if content.startswith("{{", cursor) or content.startswith("}}", cursor):
                output[cursor] = output[cursor + 1] = " "
                cursor += 2
                continue
            if content[cursor] != "{":
                output[cursor] = " "
                cursor += 1
                continue
            depth = 1
            cursor += 1
            expression_quote: str | None = None
            escaped = False
            while cursor < len(content) and depth:
                char = content[cursor]
                if expression_quote is not None:
                    if escaped:
                        escaped = False
                    elif char == "\\":
                        escaped = True
                    elif char == expression_quote:
                        expression_quote = None
                elif char in {"'", '"'}:
                    expression_quote = char
                elif char == "{":
                    depth += 1
                elif char == "}":
                    depth -= 1
                cursor += 1
        index = max(cursor, index + 1)
    return "".join(output)


def _without_quoted_strings(content: str, path: str = "") -> str:
    """Mask single-line quoted strings before applying signal regexes.

    This is deliberately line-local and lightweight; it is not a language lexer.
    """
    masked: list[str] = []
    quote: str | None = None
    escaped = False
    for char in content:
        if quote is not None:
            masked.append(" ")
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == quote:
                quote = None
        elif char in {"'", '"', "`"}:
            quote = char
            masked.append(" ")
        else:
            masked.append(char)
    code = "".join(masked)
    suffix = PurePosixPath(path.lower()).suffix
    if suffix in {".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs", ".mts", ".cts"}:
        code = _mask_javascript_regex_literals(code)
    if suffix in {".py", ".rb", ".sh", ".yml", ".yaml"}:
        markers = ("#",)
    elif suffix == ".php":
        markers = ("//", "/*", "#")
    elif suffix in {
        ".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs", ".mts", ".cts",
        ".go", ".rs", ".java", ".kt", ".cs",
    }:
        markers = ("//", "/*")
    else:
        markers = ()
    positions = [position for marker in markers if (position := code.find(marker)) >= 0]
    return code[:min(positions)] if positions else code




def _mask_multiline_literals(
    lines: list[DiffLine],
) -> dict[tuple[DiffLine, str], str]:
    """Mask multiline Python strings and JavaScript template literals per diff side."""
    groups: dict[tuple[str, int | None], list[DiffLine]] = {}
    for item in lines:
        groups.setdefault((item.path, item.hunk_id), []).append(item)

    masked: dict[tuple[DiffLine, str], str] = {}
    for (path, _), group in groups.items():
        suffix = PurePosixPath(path.lower()).suffix
        is_python = suffix == ".py"
        is_ruby = suffix == ".rb"
        is_javascript = suffix in {".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs", ".mts", ".cts"}
        supports_block_comments = suffix in {
            ".php", ".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs", ".mts", ".cts",
            ".go", ".rs", ".java", ".kt", ".cs",
        }
        if not (is_python or is_ruby or is_javascript or supports_block_comments):
            continue
        if is_python or suffix in {".java", ".kt", ".cs"}:
            delimiters = ("'''", '"""')
        elif is_javascript or suffix == ".go":
            delimiters = (chr(96),)
        else:
            delimiters = ()

        for side in ("delete", "add"):
            active: str | None = None
            active_verbatim = False
            php_heredoc_label: str | None = None
            ruby_heredoc_label: tuple[str, bool] | None = None
            rust_raw_string_terminator: str | None = None
            csharp_raw_string_terminator: str | None = None
            block_comment_depth = 0
            template_expression_depths: list[int] = []
            csharp_interpolated_content: dict[DiffLine, str] = {}
            if suffix == ".cs":
                side_items = [
                    item for item in group if item.kind in {"context", side}
                ]
                joined_content = "\n".join(item.content for item in side_items)
                masked_content = _mask_csharp_interpolated_raw_strings(joined_content).split("\n")
                csharp_interpolated_content = dict(zip(side_items, masked_content))

            for item in group:
                if item.kind not in {"context", side}:
                    continue
                if is_python:
                    content = _mask_python_fstring_literals(item.content)
                elif suffix == ".cs":
                    content = csharp_interpolated_content.get(item, item.content)
                else:
                    content = item.content
                output: list[str] = []
                index = 0
                if suffix == ".cs" and csharp_raw_string_terminator is not None:
                    terminator_index = content.find(csharp_raw_string_terminator)
                    if terminator_index < 0:
                        masked[(item, side)] = " " * len(content)
                        continue
                    terminator_end = terminator_index + len(csharp_raw_string_terminator)
                    output.extend(" " for _ in content[:terminator_end])
                    csharp_raw_string_terminator = None
                    index = terminator_end
                if suffix == ".rs" and rust_raw_string_terminator is not None:
                    terminator_index = content.find(rust_raw_string_terminator)
                    if terminator_index < 0:
                        masked[(item, side)] = " " * len(content)
                        continue
                    terminator_end = terminator_index + len(rust_raw_string_terminator)
                    output.extend(" " for _ in content[:terminator_end])
                    rust_raw_string_terminator = None
                    index = terminator_end
                if suffix == ".rb" and ruby_heredoc_label is not None:
                    label, allow_indent = ruby_heredoc_label
                    prefix_pattern = r"^\s*" if allow_indent else r"^"
                    terminator = re.match(
                        prefix_pattern
                        + rf"{re.escape(label)}(?=\s*(?:;|,|\)|\]|\}}|$))",
                        content,
                    )
                    if terminator is None:
                        masked[(item, side)] = " " * len(content)
                        continue
                    output.extend(" " for _ in content[:terminator.end()])
                    ruby_heredoc_label = None
                    index = terminator.end()
                if suffix == ".php" and php_heredoc_label is not None:
                    terminator = re.match(
                        rf"^\s*{re.escape(php_heredoc_label)}(?=\s*(?:;|,|\)|\]|\}}|$))",
                        content,
                    )
                    if terminator is None:
                        masked[(item, side)] = " " * len(content)
                        continue
                    output.extend(" " for _ in content[:terminator.end()])
                    php_heredoc_label = None
                    index = terminator.end()
                short_quote: str | None = None
                escaped = False
                while index < len(content):
                    if active is not None:
                        escaped_backslashes = 0
                        cursor = index - 1
                        while cursor >= 0 and content[cursor] == chr(92):
                            escaped_backslashes += 1
                            cursor -= 1
                        if (
                            active == "`"
                            and content.startswith("${", index)
                            and escaped_backslashes % 2 == 0
                        ):
                            output.extend("  ")
                            index += 2
                            active = None
                            template_expression_depths.append(1)
                        elif active_verbatim:
                            if content.startswith('""', index):
                                output.extend("  ")
                                index += 2
                            elif content[index] == '"':
                                output.append(" ")
                                index += 1
                                active = None
                                active_verbatim = False
                            else:
                                output.append(" ")
                                index += 1
                        elif content.startswith(active, index):
                            output.extend(" " for _ in active)
                            index += len(active)
                            active = None
                        else:
                            output.append(" ")
                            index += 1
                        continue

                    if block_comment_depth:
                        if suffix == ".rs" and content.startswith("/*", index):
                            output.extend("  ")
                            index += 2
                            block_comment_depth += 1
                        elif content.startswith("*/", index):
                            output.extend("  ")
                            index += 2
                            block_comment_depth -= 1
                        else:
                            output.append(" ")
                            index += 1
                        continue

                    if short_quote is not None:
                        output.append(" ")
                        if escaped:
                            escaped = False
                        elif content[index] == chr(92):
                            escaped = True
                        elif content[index] == short_quote:
                            short_quote = None
                        index += 1
                        continue

                    if (is_python or is_ruby) and content[index] == "#":
                        output.extend(content[index:])
                        break
                    if is_javascript and content.startswith("//", index):
                        output.extend(content[index:])
                        break
                    if supports_block_comments and content.startswith("/*", index):
                        output.extend("  ")
                        index += 2
                        block_comment_depth = 1
                        continue

                    if is_javascript and template_expression_depths:
                        if content[index] == "{":
                            template_expression_depths[-1] += 1
                            output.append("{")
                            index += 1
                            continue
                        if content[index] == "}":
                            template_expression_depths[-1] -= 1
                            output.append(" ")
                            index += 1
                            if template_expression_depths[-1] == 0:
                                template_expression_depths.pop()
                                active = "`"
                            continue

                    if suffix == ".cs" and content[index] == '"':
                        quote_count = len(content[index:]) - len(content[index:].lstrip('"'))
                        if quote_count >= 3:
                            terminator = '"' * quote_count
                            start = index + quote_count
                            terminator_index = content.find(terminator, start)
                            if terminator_index < 0:
                                output.extend(" " for _ in content[index:])
                                csharp_raw_string_terminator = terminator
                                index = len(content)
                            else:
                                end = terminator_index + quote_count
                                output.extend(" " for _ in content[index:end])
                                index = end
                            continue

                    if suffix == ".rs" and content.startswith(("r", "br"), index):
                        raw_string = re.match(r"(?:br|r)(#+)?\"", content[index:])
                        previous = content[index - 1] if index else ""
                        if raw_string and (not previous or not (previous.isalnum() or previous == "_")):
                            hashes = raw_string.group(1) or ""
                            terminator = '"' + hashes
                            start = index + raw_string.end()
                            terminator_index = content.find(terminator, start)
                            if terminator_index < 0:
                                output.extend(" " for _ in content[index:])
                                rust_raw_string_terminator = terminator
                                index = len(content)
                            else:
                                end = terminator_index + len(terminator)
                                output.extend(" " for _ in content[index:end])
                                index = end
                            continue

                    if is_ruby and content.startswith("<<", index):
                        heredoc = re.match(
                            r"<<(?P<indent>[-~]?)(?P<quote>')(?P<label>[A-Za-z_][A-Za-z0-9_]*)'",
                            content[index:],
                        )
                        if heredoc and re.match(
                            r"\s*(?:[,;)]|\]|\}|$)", content[index + heredoc.end():]
                        ):
                            ruby_heredoc_label = (
                                heredoc.group("label"),
                                bool(heredoc.group("indent")),
                            )
                            output.extend(" " for _ in content[index:index + heredoc.end()])
                            index += heredoc.end()
                            continue

                    if suffix == ".php" and content.startswith("<<<", index):
                        heredoc = re.match(
                            r"""<<<\s*(?:(['"])([A-Za-z_][A-Za-z0-9_]*)\1|([A-Za-z_][A-Za-z0-9_]*))""",
                            content[index:],
                        )
                        if heredoc:
                            php_heredoc_label = heredoc.group(2) or heredoc.group(3)
                            output.extend(" " for _ in content[index:])
                            index = len(content)
                            continue

                    if suffix == ".cs" and content.startswith('@"', index):
                        output.extend("  ")
                        index += 2
                        active = '"'
                        active_verbatim = True
                        continue

                    delimiter = next(
                        (
                            candidate for candidate in delimiters
                            if content.startswith(candidate, index)
                            and (index == 0 or content[index - 1] != chr(92))
                        ),
                        None,
                    )
                    if delimiter is not None:
                        active = delimiter
                        output.extend(" " for _ in delimiter)
                        index += len(delimiter)
                    elif content[index] in {"'", '"'} and not is_ruby:
                        short_quote = content[index]
                        output.append(" ")
                        index += 1
                    else:
                        output.append(content[index])
                        index += 1

                masked[(item, side)] = "".join(output)
    return masked


def _is_comment_line(path: str, content: str) -> bool:
    """Return whether a changed source line is a full-line comment."""
    suffix = PurePosixPath(path.lower()).suffix
    stripped = content.lstrip()
    if not stripped:
        return False

    if suffix in {".py", ".rb", ".sh", ".yml", ".yaml"}:
        return stripped.startswith("#")
    if suffix == ".php":
        return stripped.startswith(("//", "/*", "*")) or (
            stripped.startswith("#") and not stripped.startswith("#[")
        )
    if suffix in {
        ".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs", ".mts", ".cts",
        ".go", ".rs", ".java", ".kt", ".cs",
    }:
        return stripped.startswith(("//", "/*", "<!--"))
    return False


def analyze_diff(lines: Iterable[DiffLine]) -> list[Finding]:
    """Return findings for changed lines in files recognized as test files."""
    all_lines = list(lines)
    multiline_masks = _mask_multiline_literals(all_lines)

    def definition_text(item: DiffLine) -> str:
        return multiline_masks.get((item, item.kind), item.content)

    def signal_text(item: DiffLine) -> str:
        return _without_quoted_strings(definition_text(item), item.path)

    changed = [
        item for item in all_lines
        if _is_test_path(item.path) and not _is_comment_line(item.path, item.content)
    ]
    deleted = [item for item in changed if item.kind == "delete"]
    added = [item for item in changed if item.kind == "add"]
    weakened = find_weakened_assertions(deleted, added)
    weakened_old = {old for old, _, _ in weakened}
    preserved_exception_assertions = _preserved_exception_assertions(deleted, added)
    multiline_pytestmark_skip_lines: set[DiffLine] = set()
    pytestmark_groups: dict[tuple[str, int | None], list[DiffLine]] = {}
    for candidate in added:
        pytestmark_groups.setdefault((candidate.path, candidate.hunk_id), []).append(candidate)
    for group in pytestmark_groups.values():
        in_pytestmark_list = False
        for candidate in group:
            code = signal_text(candidate)
            if re.search(r"\bpytestmark\s*=\s*\[", code):
                in_pytestmark_list = True
            elif in_pytestmark_list and re.search(r"\bpytest\.mark\.skip(?:if)?\b", code):
                multiline_pytestmark_skip_lines.add(candidate)
            if in_pytestmark_list and "]" in code:
                in_pytestmark_list = False

    findings: list[Finding] = []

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
        if item.kind == "delete" and (
            _TEST_DEFINITION.search(definition_text(item))
            or _PHP_TEST_DEFINITION.search(definition_text(item))
            or (
                PurePosixPath(item.path.lower()).suffix == ".java"
                and _JAVA_JUNIT3_TEST_DEFINITION.search(definition_text(item))
            )
            or (
                PurePosixPath(item.path.lower()).suffix == ".cs"
                and _DOTNET_TEST_CLASS_DEFINITION.search(definition_text(item))
            )
            or (
                PurePosixPath(item.path.lower()).suffix == ".rb"
                and _RUBY_TEST_DEFINITION.search(definition_text(item))
            )
        ):
            findings.append(
                Finding(
                    rule_id="TIG001",
                    severity="warning",
                    path=item.path,
                    line=item.old_line,
                    message="A test function or test class was removed.",
                    evidence=item.content.strip(),
                )
            )
        elif item.kind == "delete" and (
            _PARAMETERIZED_CASE.search(signal_text(item))
            or _PHP_DATA_PROVIDER.search(item.content)
        ):
            findings.append(
                Finding(
                    rule_id="TIG007",
                    severity="warning",
                    path=item.path,
                    line=item.old_line,
                    message="A parameterized test case or data-source marker was removed.",
                    evidence=item.content.strip(),
                )
            )
        elif (
            item.kind == "delete"
            and item not in weakened_old
            and item not in preserved_exception_assertions
            and (
                _ASSERTION.search(signal_text(item)) or
                _JS_ASSERTION_COUNT_GUARD.search(signal_text(item))
                or (
                    PurePosixPath(item.path.lower()).suffix == ".kt"
                    and _KOTLIN_ASSERTION.search(signal_text(item))
                )
                or (
                    PurePosixPath(item.path.lower()).suffix == ".cs"
                    and _CSHARP_EXPECTED_EXCEPTION.search(signal_text(item))
                )
                or (
                    PurePosixPath(item.path.lower()).suffix == ".rb"
                    and _RUBY_ASSERTION.search(signal_text(item))
                )
            )
        ):
            findings.append(
                Finding(
                    rule_id="TIG002",
                    severity="warning",
                    path=item.path,
                    line=item.old_line,
                    message="An assertion or expected-exception check was removed.",
                    evidence=item.content.strip(),
                )
            )
        elif item.kind == "add" and (_SKIP.search(signal_text(item)) or item in multiline_pytestmark_skip_lines):
            findings.append(
                Finding(
                    rule_id="TIG003",
                    severity="warning",
                    path=item.path,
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
                    path=item.path,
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
                    path=item.path,
                    line=item.new_line,
                    message="A test was marked as an expected failure.",
                    evidence=item.content.strip(),
                )
            )
        elif item.kind == "add" and _FOCUSED.search(signal_text(item)):
            findings.append(
                Finding(
                    rule_id="TIG006",
                    severity="warning",
                    path=item.path,
                    line=item.new_line,
                    message="A focused-test modifier was introduced; other tests may be excluded from the run.",
                    evidence=item.content.strip(),
                )
            )

    return findings
