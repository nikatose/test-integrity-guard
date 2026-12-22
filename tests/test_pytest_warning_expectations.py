import unittest

from test_integrity_guard.analyzers import analyze_diff
from test_integrity_guard.diff_parser import parse_unified_diff


class PytestWarningExpectationTests(unittest.TestCase):
    def test_reports_removed_warning_expectations(self):
        for expression in ("pytest.warns(DeprecationWarning)", "pytest.deprecated_call()"):
            with self.subTest(expression=expression):
                diff = (
                    "diff --git a/tests/test_warning.py b/tests/test_warning.py\n"
                    "--- a/tests/test_warning.py\n+++ b/tests/test_warning.py\n"
                    "@@ -1 +0,0 @@\n"
                    f"-with {expression}:\n"
                )
                findings = analyze_diff(parse_unified_diff(diff))
                self.assertIn("TIG002", [item.rule_id for item in findings])

    def test_ignores_warning_expectation_in_string(self):
        diff = (
            "diff --git a/tests/test_warning.py b/tests/test_warning.py\n"
            "--- a/tests/test_warning.py\n+++ b/tests/test_warning.py\n"
            "@@ -1 +0,0 @@\n"
            "-message = 'pytest.warns(DeprecationWarning)'\n"
        )
        self.assertEqual(analyze_diff(parse_unified_diff(diff)), [])


if __name__ == "__main__":
    unittest.main()
