import unittest

from test_integrity_guard.analyzers import analyze_diff
from test_integrity_guard.diff_parser import parse_unified_diff


class UnittestMockAssertionTests(unittest.TestCase):
    def analyze_removed_call(self, call):
        diff = (
            "diff --git a/tests/test_payment.py b/tests/test_payment.py\n"
            "--- a/tests/test_payment.py\n+++ b/tests/test_payment.py\n"
            "@@ -1 +0,0 @@\n"
            f"-mock.{call}\n"
        )
        return analyze_diff(parse_unified_diff(diff))

    def test_detects_removed_assert_called_once_with(self):
        findings = self.analyze_removed_call('assert_called_once_with("paid")')
        self.assertIn("TIG002", [item.rule_id for item in findings])

    def test_detects_removed_assert_not_called(self):
        findings = self.analyze_removed_call("assert_not_called()")
        self.assertIn("TIG002", [item.rule_id for item in findings])

    def test_detects_removed_assert_has_calls(self):
        findings = self.analyze_removed_call("assert_has_calls(expected_calls)")
        self.assertIn("TIG002", [item.rule_id for item in findings])


if __name__ == "__main__":
    unittest.main()
