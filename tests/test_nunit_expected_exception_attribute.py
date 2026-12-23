import unittest

from test_integrity_guard.analyzers import analyze_diff
from test_integrity_guard.diff_parser import parse_unified_diff


class NUnitExpectedExceptionAttributeTests(unittest.TestCase):
    def analyze(self, line):
        diff = (
            "diff --git a/tests/PaymentTests.cs b/tests/PaymentTests.cs\n"
            "--- a/tests/PaymentTests.cs\n"
            "+++ b/tests/PaymentTests.cs\n"
            "@@ -1 +0,0 @@\n"
            f"-{line}\n"
        )
        return analyze_diff(parse_unified_diff(diff))

    def test_reports_removed_expected_exception_attribute(self):
        findings = self.analyze("[ExpectedException(typeof(InvalidOperationException))]")
        self.assertIn("TIG002", [item.rule_id for item in findings])

    def test_reports_attribute_suffix(self):
        findings = self.analyze("[ExpectedExceptionAttribute(typeof(InvalidOperationException))]")
        self.assertIn("TIG002", [item.rule_id for item in findings])

    def test_ignores_attribute_name_inside_string(self):
        findings = self.analyze('var docs = "[ExpectedException(typeof(Exception))]";')
        self.assertEqual(findings, [])
