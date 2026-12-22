import unittest

from test_integrity_guard.analyzers import analyze_diff
from test_integrity_guard.diff_parser import parse_unified_diff


class GoTestifyAssertionTests(unittest.TestCase):
    def analyze(self, diff):
        return analyze_diff(parse_unified_diff(diff))

    def test_reports_removed_testify_assert_and_require_calls(self):
        for call in ("assert.NoError(t, err)", "require.Equal(t, expected, actual)"):
            with self.subTest(call=call):
                diff = (
                    "diff --git a/pkg/payment_test.go b/pkg/payment_test.go\n"
                    "--- a/pkg/payment_test.go\n+++ b/pkg/payment_test.go\n"
                    "@@ -1 +0,0 @@\n"
                    f"-{call}\n"
                )
                self.assertIn("TIG002", [item.rule_id for item in self.analyze(diff)])

    def test_ignores_testify_like_calls_in_production_file(self):
        diff = (
            "diff --git a/pkg/payment.go b/pkg/payment.go\n"
            "--- a/pkg/payment.go\n+++ b/pkg/payment.go\n"
            "@@ -1 +0,0 @@\n"
            "-assert.NoError(t, err)\n"
        )
        self.assertEqual(self.analyze(diff), [])


if __name__ == "__main__":
    unittest.main()
