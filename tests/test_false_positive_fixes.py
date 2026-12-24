import unittest

from test_integrity_guard.analyzers import analyze_diff
from test_integrity_guard.diff_parser import parse_unified_diff


def rules(*lines):
    old = sum(line[0] in " -" for line in lines)
    new = sum(line[0] in " +" for line in lines)
    diff = f"--- a/tests/test_a.py\n+++ b/tests/test_a.py\n@@ -1,{old} +1,{new} @@\n" + "\n".join(lines)
    diff = "diff --git a/tests/test_a.py b/tests/test_a.py\n" + diff
    return sorted({f.rule_id for f in analyze_diff(parse_unified_diff(diff))})


class FalsePositiveFixTests(unittest.TestCase):
    def test_model_fit_is_not_a_focused_test(self):
        self.assertEqual(rules("+    model.fit(X, y)"), [])

    def test_custom_decorators(self):
        self.assertEqual(rules('+@skip_unless_feature("x")'), ["TIG003"])
        self.assertEqual(rules('+@xfail_xp_backends("cupy")'), ["TIG005"])

    def test_pure_rename_and_added_message(self):
        self.assertEqual(rules("-def test_a():", "+def test_b():", "     assert f()"), [])
        self.assertEqual(rules("-    assert x == 5", "+    assert x == 5, 'why'"), [])

    def test_real_changes_are_still_reported(self):
        self.assertEqual(rules("-def test_a():", "+def helper():"), ["TIG001"])
        self.assertEqual(rules("-    assert x == 5", "+    assert True"), ["TIG002"])
        self.assertEqual(rules("-    assert x == 5", "+        assert x == 5, 'why'"), ["TIG002"])
