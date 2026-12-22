import unittest

from test_integrity_guard.analyzers import analyze_diff
from test_integrity_guard.diff_parser import parse_unified_diff


class JavaJUnit3DefinitionTests(unittest.TestCase):
    def test_reports_removed_junit3_test_method(self):
        diff = (
            "diff --git a/src/PaymentTest.java b/src/PaymentTest.java\\n"
            "--- a/src/PaymentTest.java\\n+++ b/src/PaymentTest.java\\n"
            "@@ -1 +0,0 @@\\n"
            "-    public void testPaymentAuthorization() {\\n"
        )
        findings = analyze_diff(parse_unified_diff(diff))
        self.assertIn("TIG001", [item.rule_id for item in findings])


if __name__ == "__main__":
    unittest.main()
