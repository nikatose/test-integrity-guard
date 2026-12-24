import unittest

from test_integrity_guard.analyzers import analyze_diff
from test_integrity_guard.diff_parser import parse_unified_diff


class LanguageScopedTestDefinitionTests(unittest.TestCase):
    def analyze(self, path, line):
        diff = (
            f"diff --git a/{path} b/{path}\n"
            f"--- a/{path}\n+++ b/{path}\n"
            "@@ -1 +0,0 @@\n"
            f"-{line}\n"
        )
        return analyze_diff(parse_unified_diff(diff))

    def test_does_not_treat_java_test_helper_call_as_test_definition(self):
        self.assertEqual(self.analyze("src/PaymentTest.java", "        test();"), [])

    def test_does_not_treat_python_test_helper_call_as_test_definition(self):
        self.assertEqual(self.analyze("tests/test_payment.py", "    test()"), [])

    def test_keeps_javascript_test_declarations(self):
        findings = self.analyze("src/payment.test.js", "test('payment', () => {})")
        self.assertEqual([finding.rule_id for finding in findings], ["TIG001"])

    def test_keeps_ruby_rspec_examples(self):
        findings = self.analyze("spec/payment_spec.rb", "it 'charges a card' do")
        self.assertEqual([finding.rule_id for finding in findings], ["TIG001"])


if __name__ == "__main__":
    unittest.main()
