import unittest

from test_integrity_guard.analyzers import analyze_diff
from test_integrity_guard.diff_parser import parse_unified_diff


class TestNGExpectedExceptionTests(unittest.TestCase):
    def analyze(self, line):
        diff = (
            "diff --git a/src/test/java/PaymentTest.java b/src/test/java/PaymentTest.java\\n"
            "--- a/src/test/java/PaymentTest.java\\n"
            "+++ b/src/test/java/PaymentTest.java\\n"
            "@@ -1 +0,0 @@\\n"
            f"-{line}\\n"
        )
        return analyze_diff(parse_unified_diff(diff))

    def test_reports_removed_expect_throws(self):
        findings = self.analyze(
            "Assert.expectThrows(IllegalArgumentException.class, () -> service.run());"
        )
        self.assertIn("TIG002", [item.rule_id for item in findings])

    def test_ignores_expect_throws_mentioned_in_string(self):
        findings = self.analyze(
            'String docs = "Assert.expectThrows(Exception.class, action)";'
        )
        self.assertEqual(findings, [])
