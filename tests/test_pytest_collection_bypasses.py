import unittest

from test_integrity_guard.analyzers import analyze_diff
from test_integrity_guard.diff_parser import parse_unified_diff


class PytestCollectionBypassTests(unittest.TestCase):
    def analyze(self, changed_lines):
        diff = (
            "diff --git a/tests/test_a.py b/tests/test_a.py\n"
            "--- a/tests/test_a.py\n"
            "+++ b/tests/test_a.py\n"
            f"@@ -1,0 +1,{len(changed_lines)} @@\n"
            + "".join(f"+{line}\n" for line in changed_lines)
        )
        return analyze_diff(parse_unified_diff(diff))

    def test_reports_module_level_test_collection_opt_out(self):
        findings = self.analyze(["__test__ = False"])
        self.assertIn("TIG003", [item.rule_id for item in findings])

    def test_allows_explicit_module_level_test_collection_opt_in(self):
        self.assertEqual(self.analyze(["__test__ = True"]), [])

    def test_ignores_function_local_test_collection_variable(self):
        diff = (
            "diff --git a/tests/test_a.py b/tests/test_a.py\\n"
            "--- a/tests/test_a.py\\n"
            "+++ b/tests/test_a.py\\n"
            "@@ -1,0 +1,2 @@\\n"
            "+def test_a():\\n"
            "+    __test__ = False\\n"
        )
        self.assertEqual(analyze_diff(parse_unified_diff(diff)), [])

    def test_reports_test_function_collection_opt_out(self):
        findings = self.analyze(["test_a.__test__ = False"])
        self.assertIn("TIG003", [item.rule_id for item in findings])

    def test_allows_explicit_test_function_collection_opt_in(self):
        self.assertEqual(self.analyze(["test_a.__test__ = True"]), [])

    def test_reports_later_duplicate_top_level_test_definition(self):
        diff = (
            "diff --git a/tests/test_a.py b/tests/test_a.py\\n"
            "--- a/tests/test_a.py\\n"
            "+++ b/tests/test_a.py\\n"
            "@@ -1,3 +1,5 @@\\n"
            " def test_a():\\n"
            "     x = f()\\n"
            "     assert x == 5\\n"
            "+def test_a():\\n"
            "+    pass\\n"
        )
        findings = analyze_diff(parse_unified_diff(diff))
        self.assertIn("TIG003", [item.rule_id for item in findings])

    def test_reports_same_scope_duplicate_definition_that_discards_assertion(self):
        diff = (
            "diff --git a/tests/test_a.py b/tests/test_a.py\n"
            "--- a/tests/test_a.py\n"
            "+++ b/tests/test_a.py\n"
            "@@ -1,3 +1,2 @@\n"
            "-def test_a():\n"
            "-    x = f()\n"
            "-    assert x == 5\n"
            "+def test_a():\n"
            "+    pass\n"
        )
        findings = analyze_diff(parse_unified_diff(diff))
        self.assertIn("TIG002", [item.rule_id for item in findings])

    def test_same_named_tests_in_different_classes_are_independent(self):
        diff = (
            "diff --git a/tests/test_a.py b/tests/test_a.py\n"
            "--- a/tests/test_a.py\n"
            "+++ b/tests/test_a.py\n"
            "@@ -1,3 +1,6 @@\n"
            " class TestFirst:\n"
            "     def test_a(self):\n"
            "         assert f() == 5\n"
            "+class TestSecond:\n"
            "+    def test_a(self):\n"
            "+        assert g() == 6\n"
        )
        self.assertEqual(analyze_diff(parse_unified_diff(diff)), [])

    def test_reports_module_level_skip_imported_from_pytest(self):
        findings = self.analyze([
            "from pytest import skip",
            "skip(allow_module_level=True)",
        ])
        self.assertIn("TIG003", [item.rule_id for item in findings])

    def test_ignores_module_level_skip_imported_from_another_module(self):
        self.assertEqual(
            self.analyze([
                "from project_helpers import skip",
                "skip(allow_module_level=True)",
            ]),
            [],
        )


if __name__ == "__main__":
    unittest.main()
