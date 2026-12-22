import unittest

from test_integrity_guard.assertion_rules import _weakening


class UnittestRaisesRegexWeakeningTests(unittest.TestCase):
    def test_context_manager_regex_constraint_removed(self):
        message = _weakening(
            'with self.assertRaisesRegex(ValueError, "invalid"):',
            "with self.assertRaises(ValueError):",
        )
        self.assertIn("message matching was removed", message)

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
