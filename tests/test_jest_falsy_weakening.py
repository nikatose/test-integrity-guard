import unittest

from test_integrity_guard.assertion_rules import _weakening
from test_integrity_guard.analyzers import analyze_diff
from test_integrity_guard.diff_parser import parse_unified_diff


class JestFalsyWeakeningTests(unittest.TestCase):
    def test_false_expectation_weakened_to_falsy(self):
        message = _weakening("expect(result).toBe(false)", "expect(result).toBeFalsy()")
        self.assertIn("toBeFalsy", message)

    def test_zero_expectation_weakened_to_falsy(self):
        message = _weakening("expect(count).toBe(0)", "expect(count).toBeFalsy()")
        self.assertIn("toBeFalsy", message)

    def test_truthy_expected_value_is_not_misreported_as_falsy_weakening(self):
        self.assertIsNone(_weakening("expect(status).toBe(200)", "expect(status).toBeFalsy()"))

    def test_analyzer_emits_tig004_for_falsy_weakening(self):
        diff = (
            "diff --git a/src/payment.test.js b/src/payment.test.js\n"
            "--- a/src/payment.test.js\n+++ b/src/payment.test.js\n"
            "@@ -1 +1 @@\n"
            "-expect(result).toBe(false)\n"
            "+expect(result).toBeFalsy()\n"
        )
        findings = analyze_diff(parse_unified_diff(diff))
        self.assertEqual([item.rule_id for item in findings], ["TIG004"])


if __name__ == "__main__":
    unittest.main()
