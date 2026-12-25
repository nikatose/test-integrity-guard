"""A removed skip cannot excuse an unrelated new skip in the same hunk."""

import difflib
import unittest

from test_integrity_guard.analyzers import analyze_diff
from test_integrity_guard.diff_parser import parse_unified_diff


def _skip_findings(before, after):
    path = "tests/test_transfer.py"
    diff = f"diff --git a/{path} b/{path}\n" + "\n".join(
        difflib.unified_diff(
            before.splitlines(), after.splitlines(),
            fromfile=f"a/{path}", tofile=f"b/{path}", n=20, lineterm="",
        )
    ) + "\n"
    return [f for f in analyze_diff(parse_unified_diff(diff)) if f.rule_id == "TIG003"]


class SkipReplacementScopeTests(unittest.TestCase):
    def test_neighboring_test_gets_new_decorator(self):
        before = (
            'import pytest\n'
            '@pytest.mark.skipif(missing_driver, reason="driver")\n'
            'def test_card():\n'
            '    assert charge_card()\n'
            '\n'
            'def test_cash():\n'
            '    assert checkout_cash()\n'
        )
        after = (
            'import pytest\n'
            'def test_card():\n'
            '    assert charge_card()\n'
            '\n'
            '@pytest.mark.skipif(missing_driver, reason="driver")\n'
            'def test_cash():\n'
            '    assert checkout_cash()\n'
        )
        findings = _skip_findings(before, after)
        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0].line, 5)

    def test_removing_skip_on_one_method_does_not_excuse_runtime_skip_on_another(self):
        before = (
            'class CheckoutTests(unittest.TestCase):\n'
            '    @unittest.skipIf(no_driver, "driver")\n'
            '    def test_card(self):\n'
            '        self.assertTrue(charge_card())\n'
            '\n'
            '    def test_cash(self):\n'
            '        self.assertTrue(checkout_cash())\n'
        )
        after = (
            'class CheckoutTests(unittest.TestCase):\n'
            '    def test_card(self):\n'
            '        self.assertTrue(charge_card())\n'
            '\n'
            '    def test_cash(self):\n'
            '        if no_driver:\n'
            '            self.skipTest("driver")\n'
            '        self.assertTrue(checkout_cash())\n'
        )
        findings = _skip_findings(before, after)
        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0].line, 7)

    def test_replacing_conditional_marker_with_unconditional_skip_is_not_clean(self):
        before = (
            '@pytest.mark.skipif(missing_driver, reason="driver")\n'
            'def test_card():\n'
            '    assert charge_card()\n'
        )
        after = (
            '@pytest.mark.skip(reason="driver")\n'
            'def test_card():\n'
            '    assert charge_card()\n'
        )
        self.assertEqual(len(_skip_findings(before, after)), 1)

    def test_second_new_decorator_is_not_a_single_replacement(self):
        before = (
            '@pytest.mark.skipif(missing_driver, reason="driver")\n'
            'def test_card():\n'
            '    assert charge_card()\n'
        )
        after = (
            '@pytest.mark.skipif(missing_driver_v2, reason="driver")\n'
            '@pytest.mark.skipif(disabled_payments, reason="payment service")\n'
            'def test_card():\n'
            '    assert charge_card()\n'
        )
        findings = _skip_findings(before, after)
        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0].line, 2)

    def test_narrow_marker_replacement_on_same_visible_test_is_clean(self):
        before = (
            '@unittest.skipIf(no_driver, "driver")\n'
            'def test_card():\n'
            '    assert charge_card()\n'
        )
        after = (
            '@unittest.skipIf(no_driver_v2, "driver")\n'
            'def test_card():\n'
            '    assert charge_card()\n'
        )
        self.assertEqual(_skip_findings(before, after), [])

    def test_equivalent_runtime_skip_in_same_test_is_clean(self):
        before = (
            'class CheckoutTests(unittest.TestCase):\n'
            '    @unittest.skipIf(no_driver, "driver")\n'
            '    def test_card(self):\n'
            '        self.assertTrue(charge_card())\n'
        )
        after = (
            'class CheckoutTests(unittest.TestCase):\n'
            '    def test_card(self):\n'
            '        if no_driver:\n'
            '            self.skipTest("driver")\n'
            '        self.assertTrue(charge_card())\n'
        )
        self.assertEqual(_skip_findings(before, after), [])


if __name__ == "__main__":
    unittest.main()
