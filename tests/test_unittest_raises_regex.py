import unittest

from test_integrity_guard.assertion_rules import _weakening
from test_integrity_guard.analyzers import analyze_diff
from test_integrity_guard.diff_parser import parse_unified_diff


class UnittestRaisesRegexWeakeningTests(unittest.TestCase):
    def test_context_manager_regex_constraint_removed(self):
        message = _weakening(
            'with self.assertRaisesRegex(ValueError, "invalid"):',
            "with self.assertRaises(ValueError):",
        )
        self.assertIn("message matching was removed", message)

    def test_analyzer_emits_tig004(self):
        diff = (
            "diff --git a/tests/test_payment.py b/tests/test_payment.py\\n"
            "--- a/tests/test_payment.py\\n+++ b/tests/test_payment.py\\n"
            "@@ -1 +1 @@\\n"
            '-with self.assertRaisesRegex(ValueError, "invalid"):\\n'
            "+with self.assertRaises(ValueError):\\n"
        )
        findings = analyze_diff(parse_unified_diff(diff))
        self.assertEqual([item.rule_id for item in findings], ["TIG004"])

    def test_changed_exception_type_is_not_reported(self):
        self.assertIsNone(
            _weakening(
                'with self.assertRaisesRegex(ValueError, "invalid"):',
                "with self.assertRaises(TypeError):",
            )
        )

    def test_changed_executable_call_is_not_reported(self):
        self.assertIsNone(
            _weakening(
                'self.assertRaisesRegex(ValueError, "invalid", parse, "x")',
                'self.assertRaises(ValueError, parse, "y")',
            )
        )


if __name__ == "__main__":
    unittest.main()
