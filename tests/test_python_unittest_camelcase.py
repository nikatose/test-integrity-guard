import unittest

from test_integrity_guard.analyzers import analyze_diff
from test_integrity_guard.diff_parser import parse_unified_diff


class PythonUnittestCamelCaseTests(unittest.TestCase):
    def test_reports_removed_camelcase_unittest_method(self):
        diff = (
            "diff --git a/tests/test_payment.py b/tests/test_payment.py\n"
            "--- a/tests/test_payment.py\n+++ b/tests/test_payment.py\n"
            "@@ -1 +0,0 @@\n"
            "-    def testPayment(self):\n"
        )
        findings = analyze_diff(parse_unified_diff(diff))
        self.assertIn("TIG001", [item.rule_id for item in findings])

    def test_does_not_treat_arbitrary_test_prefix_as_camelcase_method(self):
        diff = (
            "diff --git a/tests/test_payment.py b/tests/test_payment.py\n"
            "--- a/tests/test_payment.py\n+++ b/tests/test_payment.py\n"
            "@@ -1 +0,0 @@\n"
            "-    def testimony(self):\n"
        )
        self.assertEqual(analyze_diff(parse_unified_diff(diff)), [])


if __name__ == "__main__":
    unittest.main()
