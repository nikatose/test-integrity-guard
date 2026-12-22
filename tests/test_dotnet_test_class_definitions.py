import unittest

from test_integrity_guard.analyzers import analyze_diff
from test_integrity_guard.diff_parser import parse_unified_diff


class DotNetTestClassDefinitionTests(unittest.TestCase):
    def test_reports_removed_class_with_tests_suffix(self):
        diff = (
            "diff --git a/tests/PaymentTests.cs b/tests/PaymentTests.cs\n"
            "--- a/tests/PaymentTests.cs\n+++ b/tests/PaymentTests.cs\n"
            "@@ -1 +0,0 @@\n"
            "-public class PaymentTests\n"
        )
        findings = analyze_diff(parse_unified_diff(diff))
        self.assertIn("TIG001", [item.rule_id for item in findings])

    def test_reports_removed_class_with_test_suffix(self):
        diff = (
            "diff --git a/tests/PaymentTest.cs b/tests/PaymentTest.cs\n"
            "--- a/tests/PaymentTest.cs\n+++ b/tests/PaymentTest.cs\n"
            "@@ -1 +0,0 @@\n"
            "-public class PaymentTest\n"
        )
        findings = analyze_diff(parse_unified_diff(diff))
        self.assertIn("TIG001", [item.rule_id for item in findings])


if __name__ == "__main__":
    unittest.main()
