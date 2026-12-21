import unittest

from test_integrity_guard.analyzers import analyze_diff
from test_integrity_guard.assertion_rules import _weakening
from test_integrity_guard.diff_parser import parse_unified_diff


class WeakenedAssertionTests(unittest.TestCase):
    def test_strict_comparison_becoming_inclusive_is_detected(self):
        message = _weakening("assert balance > 0", "assert balance >= 0")
        self.assertIn("weakened", message)

    def test_unrelated_comparison_is_not_reported(self):
        self.assertIsNone(_weakening("assert balance > 0", "assert balance >= 1"))

    def test_expected_exception_broadened_to_exception_is_detected(self):
        message = _weakening(
            "with pytest.raises(ValueError):",
            "with pytest.raises(Exception):",
        )
        self.assertIn("broadened", message)

    def test_exception_narrowing_is_not_reported(self):
        self.assertIsNone(
            _weakening(
                "with pytest.raises(Exception):",
                "with pytest.raises(ValueError):",
            )
        )

    def test_unittest_comparison_helper_is_detected(self):
        message = _weakening(
            "self.assertGreater(actual, 10)",
            "self.assertGreaterEqual(actual, 10)",
        )
        self.assertIn("weakened", message)

    def test_analyzer_emits_tig004_instead_of_tig002(self):
        diff = (
            "diff --git a/tests/test_balance.py b/tests/test_balance.py\n"
            "--- a/tests/test_balance.py\n"
            "+++ b/tests/test_balance.py\n"
            "@@ -1 +1 @@\n"
            "-    assert balance > 0\n"
            "+    assert balance >= 0\n"
        )
        findings = analyze_diff(parse_unified_diff(diff))
        self.assertEqual([item.rule_id for item in findings], ["TIG004"])
        self.assertEqual(findings[0].line, 1)

    def test_assertions_in_separate_hunks_are_not_paired(self):
        diff = (
            "diff --git a/tests/test_balance.py b/tests/test_balance.py\n"
            "--- a/tests/test_balance.py\n"
            "+++ b/tests/test_balance.py\n"
            "@@ -10 +10,0 @@\n"
            "-    assert balance > 0\n"
            "@@ -11,0 +11 @@\n"
            "+    assert balance >= 0\n"
        )
        findings = analyze_diff(parse_unified_diff(diff))
        self.assertEqual([item.rule_id for item in findings], ["TIG002"])
