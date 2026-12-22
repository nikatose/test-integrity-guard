import unittest

from test_integrity_guard.analyzers import analyze_diff
from test_integrity_guard.diff_parser import parse_unified_diff


class AnalyzerLexicalFalsePositiveTests(unittest.TestCase):
    def analyze(self, path, changed_line):
        diff = (
            f"diff --git a/{path} b/{path}\n"
            f"--- a/{path}\n+++ b/{path}\n"
            "@@ -1,0 +2 @@\n"
            f"+{changed_line}\n"
        )
        return analyze_diff(parse_unified_diff(diff))

    def test_ignores_skip_signal_inside_javascript_template_literal(self):
        signal = "test" + ".skip"
        findings = self.analyze(
            "src/payment.test.js",
            f"const docs = `{signal}('temporarily disabled')`;",
        )
        self.assertEqual(findings, [])

    def test_ignores_skip_signal_in_trailing_python_comment(self):
        signal = "pytest" + ".skip"
        findings = self.analyze(
            "tests/test_payment.py",
            f"value = 1  # {signal}('temporary')",
        )
        self.assertEqual(findings, [])

    def test_ignores_skip_signal_in_trailing_javascript_comment(self):
        signal = "test" + ".skip"
        findings = self.analyze(
            "src/payment.test.js",
            f"const value = 1; // {signal}('temporary')",
        )
        self.assertEqual(findings, [])

    def test_keeps_skip_call_outside_trailing_comment(self):
        signal = "test" + ".skip"
        findings = self.analyze(
            "src/payment.test.js",
            f"{signal}('temporary', () => {{}}); // explanation",
        )
        self.assertEqual([item.rule_id for item in findings], ["TIG003"])


if __name__ == "__main__":
    unittest.main()
