import unittest

from test_integrity_guard.analyzers import analyze_diff
from test_integrity_guard.diff_parser import parse_unified_diff


class PhpUnitDataProviderTests(unittest.TestCase):
    def test_reports_removed_phpunit_data_provider(self):
        diff = (
            "diff --git a/tests/PaymentTest.php b/tests/PaymentTest.php\n"
            "--- a/tests/PaymentTest.php\n+++ b/tests/PaymentTest.php\n"
            "@@ -1 +0,0 @@\n"
            "-    #[DataProvider('paymentCases')]\n"
        )
        findings = analyze_diff(parse_unified_diff(diff))
        self.assertIn("TIG007", [item.rule_id for item in findings])

    def test_reports_removed_external_phpunit_data_provider(self):
        diff = (
            "diff --git a/tests/PaymentTest.php b/tests/PaymentTest.php\n"
            "--- a/tests/PaymentTest.php\n+++ b/tests/PaymentTest.php\n"
            "@@ -1 +0,0 @@\n"
            "-    #[DataProviderExternal(PaymentCases::class, 'cases')]\n"
        )
        findings = analyze_diff(parse_unified_diff(diff))
        self.assertIn("TIG007", [item.rule_id for item in findings])

    def test_reports_removed_fully_qualified_phpunit_data_provider(self):
        diff = (
            "diff --git a/tests/PaymentTest.php b/tests/PaymentTest.php\n"
            "--- a/tests/PaymentTest.php\n+++ b/tests/PaymentTest.php\n"
            "@@ -1 +0,0 @@\n"
            "-    #[\\PHPUnit\\Framework\\Attributes\\DataProvider('paymentCases')]\n"
        )
        findings = analyze_diff(parse_unified_diff(diff))
        self.assertIn("TIG007", [item.rule_id for item in findings])

    def test_reports_removed_fully_qualified_external_phpunit_data_provider(self):
        diff = (
            "diff --git a/tests/PaymentTest.php b/tests/PaymentTest.php\n"
            "--- a/tests/PaymentTest.php\n+++ b/tests/PaymentTest.php\n"
            "@@ -1 +0,0 @@\n"
            "-    #[\\PHPUnit\\Framework\\Attributes\\DataProviderExternal(PaymentCases::class, 'cases')]\n"
        )
        findings = analyze_diff(parse_unified_diff(diff))
        self.assertIn("TIG007", [item.rule_id for item in findings])


if __name__ == "__main__":
    unittest.main()
