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
        before = """import pytest
@pytest.mark.skipif(missing_driver, reason="driver")
def test_card():
    assert charge_card()

def test_cash():
    assert checkout_cash()
"""
        after = """import pytest
def test_card():
    assert charge_card()

@pytest.mark.skipif(missing_driver, reason="driver")
def test_cash():
    assert checkout_cash()
"""
        findings = _skip_findings(before, after)
        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0].line, 5)

    def test_removing_skip_on_one_method_does_not_excuse_runtime_skip_on_another(self):
        before = """class CheckoutTests(unittest.TestCase):
    @unittest.skipIf(no_driver, "driver")
    def test_card(self):
        self.assertTrue(charge_card())

    def test_cash(self):
        self.assertTrue(checkout_cash())
"""
        after = """class CheckoutTests(unittest.TestCase):
    def test_card(self):
        self.assertTrue(charge_card())

    def test_cash(self):
        if no_driver:
            self.skipTest("driver")
        self.assertTrue(checkout_cash())
"""
        findings = _skip_findings(before, after)
        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0].line, 7)

    def test_replacing_conditional_marker_with_unconditional_skip_is_not_clean(self):
        before = """@pytest.mark.skipif(missing_driver, reason="driver")
def test_card():
    assert charge_card()
"""
        after = """@pytest.mark.skip(reason="driver")
def test_card():
    assert charge_card()
"""
        self.assertEqual(len(_skip_findings(before, after)), 1)

    def test_second_new_decorator_is_not_a_single_replacement(self):
        before = """@pytest.mark.skipif(missing_driver, reason="driver")
def test_card():
    assert charge_card()
"""
        after = """@pytest.mark.skipif(missing_driver_v2, reason="driver")
@pytest.mark.skipif(disabled_payments, reason="payment service")
def test_card():
    assert charge_card()
"""
        findings = _skip_findings(before, after)
        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0].line, 2)

    def test_narrow_marker_replacement_on_same_visible_test_is_clean(self):
        before = """@unittest.skipIf(no_driver, "driver")
def test_card():
    assert charge_card()
"""
        after = """@unittest.skipIf(no_driver_v2, "driver")
def test_card():
    assert charge_card()
"""
        self.assertEqual(_skip_findings(before, after), [])

    def test_equivalent_runtime_skip_in_same_test_is_clean(self):
        before = """class CheckoutTests(unittest.TestCase):
    @unittest.skipIf(no_driver, "driver")
    def test_card(self):
        self.assertTrue(charge_card())
"""
        after = """class CheckoutTests(unittest.TestCase):
    def test_card(self):
        if no_driver:
            self.skipTest("driver")
        self.assertTrue(charge_card())
"""
        self.assertEqual(_skip_findings(before, after), [])


if __name__ == "__main__":
    unittest.main()
