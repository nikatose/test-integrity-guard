import unittest

from test_integrity_guard.analyzers import analyze_diff
from test_integrity_guard.diff_parser import parse_unified_diff


class FocusedParameterizedTests(unittest.TestCase):
    def analyze(self, diff):
        return analyze_diff(parse_unified_diff(diff))

    def test_reports_focused_parameterized_jest_and_vitest_tests(self):
        for call in ("test", "it", "describe"):
            with self.subTest(call=call):
                diff = (
                    "diff --git a/src/payment.test.js b/src/payment.test.js\n"
                    "--- a/src/payment.test.js\n+++ b/src/payment.test.js\n"
                    "@@ -1,0 +2 @@\n"
                    f"+{call}.only.each([[1, 2]])('case', value => {{}})\n"
                )
                self.assertIn("TIG006", [item.rule_id for item in self.analyze(diff)])

    def test_ignores_parameterized_test_only_in_production_file(self):
        diff = (
            "diff --git a/src/payment.js b/src/payment.js\n"
            "--- a/src/payment.js\n+++ b/src/payment.js\n"
            "@@ -1,0 +2 @@\n"
            "+test" + ".only.each([[1, 2]])('case', value => {})\n"
        )
        self.assertEqual(self.analyze(diff), [])


if __name__ == "__main__":
    unittest.main()
