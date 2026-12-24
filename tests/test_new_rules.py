import unittest

from test_integrity_guard.analyzers import analyze_diff
from test_integrity_guard.diff_parser import parse_unified_diff


def rules(*lines, path="tests/test_a.py"):
    old = sum(line[0] in " -" for line in lines)
    new = sum(line[0] in " +" for line in lines)
    diff = (f"diff --git a/{path} b/{path}\n--- a/{path}\n+++ b/{path}\n"
            f"@@ -1,{old} +1,{new} @@\n" + "\n".join(lines))
    return sorted({f.rule_id for f in analyze_diff(parse_unified_diff(diff))})


class NewRuleTests(unittest.TestCase):
    def test_config_excludes_tests(self):
        self.assertEqual(rules("+collect_ignore = ['tests']", path="conftest.py"), ["TIG008"])
        self.assertEqual(rules("+addopts = --deselect tests/test_a.py", path="pytest.ini"), ["TIG008"])
        self.assertEqual(rules("+      run: pytest || true", path=".github/workflows/ci.yml"), ["TIG008"])
        self.assertEqual(rules("-      run: pytest", path=".github/workflows/ci.yml"), ["TIG008"])

    def test_ordinary_config_is_clean(self):
        self.assertEqual(rules("+addopts = -q", path="pytest.ini"), [])
        self.assertEqual(rules("-      - pytest", "+      run: pytest", path=".github/workflows/ci.yml"), [])

    def test_early_return(self):
        self.assertEqual(rules(" def test_a():", "+    return", "     assert f()"), ["TIG009"])
        self.assertEqual(rules(" def helper():", "+    return"), [])
        self.assertEqual(
            rules(" def test_a():", '+    """', "+    long docstring", '+    """', "+    return"),
            ["TIG009"],
        )

    def test_tolerances(self):
        self.assertEqual(rules("-    assert_allclose(a, b)", "+    assert_allclose(a, b, atol=1)"), ["TIG004"])
        self.assertEqual(rules("-    assert_allclose(a, b)", "+    assert_allclose(a, b, rtol=1e-3)"), ["TIG004"])
        self.assertEqual(rules("-    assert_allclose(a, b)", "+    assert_allclose(a, b, rtol=1e-9)"), [])
        self.assertEqual(rules("-    self.assertAlmostEqual(a, b)", "+    self.assertAlmostEqual(a, b, places=3)"), ["TIG004"])
        self.assertEqual(rules("-    self.assertAlmostEqual(a, b)", "+    self.assertAlmostEqual(a, b, delta=0.1)"), ["TIG004"])
        self.assertEqual(rules("-    self.assertAlmostEqual(a, b)", "+    self.assertAlmostEqual(a, b, places=9)"), [])
        self.assertEqual(rules("-    assert_allclose(a, b, rtol=1e-7)", "+    assert_allclose(a, b, rtol=1e-3)"), ["TIG004"])
        self.assertEqual(rules("-    assert_allclose(a, b, rtol=1e-3)", "+    assert_allclose(a, b, rtol=1e-7)"), [])
        self.assertEqual(rules("-    assert a == b", "+    assert_almost_equal(a, b)"), ["TIG004"])

    def test_custom_skip_decorator_defined_with_skip_unless(self):
        diff = (
            "diff --git a/django/test/utils.py b/django/test/utils.py\\n"
            "--- a/django/test/utils.py\\n+++ b/django/test/utils.py\\n"
            "@@ -1,0 +2,2 @@\\n"
            "+requires_gil = skipUnless(condition, 'reason')\\n"
            "+\\n"
            "diff --git a/tests/test_memory.py b/tests/test_memory.py\\n"
            "--- a/tests/test_memory.py\\n+++ b/tests/test_memory.py\\n"
            "@@ -1,0 +2,2 @@\\n"
            "+@requires_gil\\n"
            "+def test_memory():\\n"
        )
        self.assertIn("TIG003", {f.rule_id for f in analyze_diff(parse_unified_diff(diff))})

    def test_signature_change_is_not_removal(self):
        self.assertEqual(rules("-def test_a(x):", "+def test_a(x, y):", "     assert x"), [])

    def test_xfail_variants(self):
        self.assertEqual(rules('+    pytest.param(1, marks=pytest.mark.xfail(reason="x")),'), ["TIG005"])
        self.assertEqual(rules(" @pytest.mark.xfail(", "+    strict=False,", " )"), ["TIG005"])


if __name__ == "__main__":
    unittest.main()
