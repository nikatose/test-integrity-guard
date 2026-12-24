import unittest

from test_integrity_guard.analyzers import analyze_diff
from test_integrity_guard.diff_parser import parse_unified_diff


class PhpUnitDefinitionTests(unittest.TestCase):
    def test_reports_removed_phpunit_test_method(self):
        diff = (
            "diff --git a/tests/PaymentTest.php b/tests/PaymentTest.php\n"
            "--- a/tests/PaymentTest.php\n+++ b/tests/PaymentTest.php\n"
            "@@ -1 +0,0 @@\n"
            "-    public function testPayment(): void {\n"
        )
        findings = analyze_diff(parse_unified_diff(diff))
        self.assertIn("TIG001", [item.rule_id for item in findings])

    def test_reports_removed_fully_qualified_phpunit_test_attribute(self):
        diff = (
            "diff --git a/tests/PaymentTest.php b/tests/PaymentTest.php\n"
            "--- a/tests/PaymentTest.php\n+++ b/tests/PaymentTest.php\n"
            "@@ -1 +0,0 @@\n"
            "-    #[\\PHPUnit\\Framework\\Attributes\\Test]\n"
        )
        findings = analyze_diff(parse_unified_diff(diff))
        self.assertIn("TIG001", [item.rule_id for item in findings])


if __name__ == "__main__":
    unittest.main()
