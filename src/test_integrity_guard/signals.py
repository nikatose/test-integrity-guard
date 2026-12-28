"""Shared language signal patterns and test-path classification."""

from __future__ import annotations

import re
from pathlib import PurePosixPath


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
_TEST_DIRS = {"test", "tests", "__tests__", "spec", "e2e"}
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
    if PurePosixPath(filename).suffix in _JS_TEST_EXTENSIONS and (
        stem in {"test", "spec"} or stem.endswith(".e2e-spec")
    ):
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
