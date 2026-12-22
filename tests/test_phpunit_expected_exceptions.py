import unittest

from test_integrity_guard.analyzers import analyze_diff
from test_integrity_guard.diff_parser import parse_unified_diff


class PhpUnitExpectedExceptionTests(unittest.TestCase):
    def test_reports_removed_expected_exception_checks(self):
        for call in (
            "$this->expectException(RuntimeException);",
            "$this->expectExceptionCode(404);",
            "$this->expectExceptionMessage('not found');",
            "$this->expectExceptionMessageRegExp('/not found/');",
        ):
            with self.subTest(call=call):
                diff = (
                    "diff --git a/tests/PaymentTest.php b/tests/PaymentTest.php\n"
                    "--- a/tests/PaymentTest.php\n+++ b/tests/PaymentTest.php\n"
                    "@@ -1 +0,0 @@\n"
                    f"-        {call}\n"
                )
                findings = analyze_diff(parse_unified_diff(diff))
                self.assertIn("TIG002", [item.rule_id for item in findings])

    def test_ignores_expected_exception_mentioned_in_string(self):
        diff = (
            "diff --git a/tests/PaymentTest.php b/tests/PaymentTest.php\n"
            "--- a/tests/PaymentTest.php\n+++ b/tests/PaymentTest.php\n"
            "@@ -1 +0,0 @@\n"
            "-        $message = '$this->expectException(RuntimeException)';\n"
        )
        self.assertEqual(analyze_diff(parse_unified_diff(diff)), [])


if __name__ == "__main__":
    unittest.main()
