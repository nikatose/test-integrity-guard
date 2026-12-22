import unittest

from test_integrity_guard.analyzers import analyze_diff
from test_integrity_guard.diff_parser import parse_unified_diff


class RubyMinitestDefinitionTests(unittest.TestCase):
    def test_reports_removed_classic_minitest_test_method(self):
        diff = (
            "diff --git a/test/payment_test.rb b/test/payment_test.rb\n"
            "--- a/test/payment_test.rb\n+++ b/test/payment_test.rb\n"
            "@@ -1 +0,0 @@\n"
            "-  def test_payment_authorization\n"
        )
        findings = analyze_diff(parse_unified_diff(diff))
        self.assertIn("TIG001", [item.rule_id for item in findings])


if __name__ == "__main__":
    unittest.main()
