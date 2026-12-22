import unittest

from test_integrity_guard.analyzers import analyze_diff
from test_integrity_guard.diff_parser import parse_unified_diff


class JestAssertionCountGuardTests(unittest.TestCase):
    def test_reports_removed_assertion_count_guards(self):
        for call in ("expect.assertions(2);", "expect.hasAssertions();"):
            with self.subTest(call=call):
                diff = (
                    "diff --git a/tests/payment.test.js b/tests/payment.test.js\n"
                    "--- a/tests/payment.test.js\n+++ b/tests/payment.test.js\n"
                    "@@ -1 +0,0 @@\n"
                    f"-  {call}\n"
                )
                findings = analyze_diff(parse_unified_diff(diff))
                self.assertIn("TIG002", [item.rule_id for item in findings])

    def test_ignores_assertion_count_guard_mentioned_in_string(self):
        diff = (
            "diff --git a/tests/payment.test.js b/tests/payment.test.js\n"
            "--- a/tests/payment.test.js\n+++ b/tests/payment.test.js\n"
            "@@ -1 +0,0 @@\n"
            "-  const example = 'expect.assertions(2)';\n"
        )
        self.assertEqual(analyze_diff(parse_unified_diff(diff)), [])


if __name__ == "__main__":
    unittest.main()
