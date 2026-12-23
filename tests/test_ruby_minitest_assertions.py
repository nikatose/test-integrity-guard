import unittest

from test_integrity_guard.analyzers import analyze_diff
from test_integrity_guard.diff_parser import parse_unified_diff


class RubyMinitestAssertionTests(unittest.TestCase):
    def analyze_removed_assertion(self, assertion):
        diff = (
            "diff --git a/test/payment_test.rb b/test/payment_test.rb\n"
            "--- a/test/payment_test.rb\n+++ b/test/payment_test.rb\n"
            "@@ -1 +0,0 @@\n"
            f"-{assertion}\n"
        )
        return analyze_diff(parse_unified_diff(diff))

    def test_detects_removed_assert_equal(self):
        findings = self.analyze_removed_assertion("assert_equal 200, response.status")
        self.assertIn("TIG002", [item.rule_id for item in findings])

    def test_detects_removed_assert_raises(self):
        findings = self.analyze_removed_assertion("assert_raises(ArgumentError) { parse(input) }")
        self.assertIn("TIG002", [item.rule_id for item in findings])

    def test_detects_removed_refute(self):
        findings = self.analyze_removed_assertion("refute_empty errors")
        self.assertIn("TIG002", [item.rule_id for item in findings])

    def test_detects_added_minitest_skip(self):
        diff = (
            "diff --git a/test/payment_test.rb b/test/payment_test.rb\n"
            "--- a/test/payment_test.rb\n+++ b/test/payment_test.rb\n"
            "@@ -1,0 +2 @@\n"
            "+skip 'requires external service'\n"
        )
        findings = analyze_diff(parse_unified_diff(diff))
        self.assertIn("TIG003", [item.rule_id for item in findings])

    def test_ignores_minitest_skip_mentioned_in_string(self):
        diff = (
            "diff --git a/test/payment_test.rb b/test/payment_test.rb\n"
            "--- a/test/payment_test.rb\n+++ b/test/payment_test.rb\n"
            "@@ -1,0 +2 @@\n"
            "+message = 'skip requires external service'\n"
        )
        self.assertEqual(analyze_diff(parse_unified_diff(diff)), [])

    def test_does_not_apply_ruby_assertion_pattern_to_python(self):
        diff = (
            "diff --git a/tests/test_payment.py b/tests/test_payment.py\n"
            "--- a/tests/test_payment.py\n+++ b/tests/test_payment.py\n"
            "@@ -1 +0,0 @@\n"
            "-assert_equal(1, 1)\n"
        )
        findings = analyze_diff(parse_unified_diff(diff))
        self.assertNotIn("TIG002", [item.rule_id for item in findings])


if __name__ == "__main__":
    unittest.main()
