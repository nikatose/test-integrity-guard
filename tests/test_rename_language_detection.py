import unittest

from test_integrity_guard.analyzers import analyze_diff
from test_integrity_guard.diff_parser import parse_unified_diff


class RenameLanguageDetectionTests(unittest.TestCase):
    def analyze(self, old_path, new_path, removed_line):
        diff = f"""diff --git a/{old_path} b/{new_path}
similarity index 90%
rename from {old_path}
rename to {new_path}
--- a/{old_path}
+++ b/{new_path}
@@ -1 +0,0 @@
-{removed_line}
"""
        return analyze_diff(parse_unified_diff(diff))

    def test_ruby_test_definition_uses_original_extension_after_rename(self):
        findings = self.analyze(
            "tests/legacy_spec.rb", "src/legacy_spec.txt", "def test_legacy"
        )
        self.assertIn("TIG001", [finding.rule_id for finding in findings])

    def test_ruby_assertion_uses_original_extension_after_rename(self):
        findings = self.analyze(
            "tests/legacy_spec.rb", "src/legacy_spec.txt", "assert_equal 1, result"
        )
        self.assertIn("TIG002", [finding.rule_id for finding in findings])

    def test_java_junit3_definition_uses_original_extension_after_rename(self):
        findings = self.analyze(
            "tests/LegacyTest.java", "src/LegacyTest.txt",
            "public void testLegacy() {"
        )
        self.assertIn("TIG001", [finding.rule_id for finding in findings])

    def test_kotlin_assertion_uses_original_extension_after_rename(self):
        findings = self.analyze(
            "tests/LegacyTest.kt", "src/LegacyTest.txt", "result shouldBe expected"
        )
        self.assertIn("TIG002", [finding.rule_id for finding in findings])

    def test_csharp_expected_exception_uses_original_extension_after_rename(self):
        findings = self.analyze(
            "tests/LegacyTest.cs", "src/LegacyTest.txt",
            "[ExpectedException(typeof(InvalidOperationException))]"
        )
        self.assertIn("TIG002", [finding.rule_id for finding in findings])


if __name__ == "__main__":
    unittest.main()
