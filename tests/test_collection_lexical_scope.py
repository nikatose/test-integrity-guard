"""Pytest collection signals must refer to executable code and local imports."""

import unittest

from test_integrity_guard.analyzers import analyze_diff
from test_integrity_guard.diff_parser import parse_unified_diff


def _new(path, lines):
    return (
        f"diff --git a/{path} b/{path}\n"
        f"--- /dev/null\n+++ b/{path}\n"
        f"@@ -0,0 +1,{len(lines)} @@\n"
        + "".join("+" + line + "\n" for line in lines)
    )


def _analyze(diff):
    return analyze_diff(parse_unified_diff(diff))


class CollectionLexicalScopeTests(unittest.TestCase):
    def test_duplicate_test_definitions_in_documentation_are_inert(self):
        diff = _new("tests/test_card.py", [
            'EXAMPLE = """',
            "def test_card():",
            "    assert charge()",
            "def test_card():",
            "    assert refund()",
            '"""',
        ])
        self.assertEqual(_analyze(diff), [])

    def test_documented_definition_does_not_shadow_real_test(self):
        diff = _new("tests/test_card.py", [
            "def test_card():",
            "    assert charge()",
            'EXAMPLE = """',
            "def test_card():",
            "    assert refund()",
            '"""',
        ])
        self.assertEqual(_analyze(diff), [])

    def test_real_duplicate_after_documentation_is_reported(self):
        diff = _new("tests/test_card.py", [
            'EXAMPLE = """',
            "def test_card():",
            "    assert charge()",
            '"""',
            "def test_card():",
            "    assert charge()",
            "def test_card():",
            "    pass",
        ])
        findings = _analyze(diff)
        self.assertEqual([(f.rule_id, f.line) for f in findings], [("TIG003", 7)])

    def test_collection_opt_out_inside_documentation_is_inert(self):
        diff = _new("tests/test_card.py", [
            'EXAMPLE = """',
            "__test__ = False",
            "class TestCard:",
            "    __test__ = False",
            "test_card.__test__ = False",
            '"""',
        ])
        self.assertEqual(_analyze(diff), [])

    def test_real_collection_opt_out_after_documentation_is_reported(self):
        diff = _new("tests/test_card.py", [
            'EXAMPLE = """',
            "__test__ = False",
            '"""',
            "__test__ = False",
        ])
        findings = _analyze(diff)
        self.assertEqual([(f.rule_id, f.line) for f in findings], [("TIG003", 4)])

    def test_skip_import_and_call_inside_documentation_are_inert(self):
        diff = _new("tests/test_card.py", [
            'EXAMPLE = """',
            "from pytest import skip",
            "skip(allow_module_level=True)",
            '"""',
        ])
        self.assertEqual(_analyze(diff), [])

    def test_documented_pytest_import_does_not_assign_actual_skip_alias(self):
        diff = _new("tests/test_card.py", [
            'EXAMPLE = """',
            "from pytest import skip",
            '"""',
            "from project_helpers import skip",
            "skip(allow_module_level=True)",
        ])
        self.assertEqual(_analyze(diff), [])

    def test_pytest_skip_import_in_different_file_does_not_assign_alias(self):
        diff = _new("tests/test_first.py", ["from pytest import skip"]) + _new(
            "tests/test_second.py", [
                "from project_helpers import skip",
                "skip(allow_module_level=True)",
            ],
        )
        self.assertEqual(_analyze(diff), [])

    def test_other_import_rebinding_skip_in_same_file_is_not_pytest_skip(self):
        diff = _new("tests/test_card.py", [
            "from pytest import skip",
            "from project_helpers import skip",
            "skip(allow_module_level=True)",
        ])
        self.assertEqual(_analyze(diff), [])

    def test_pytest_import_after_skip_call_does_not_bind_earlier_call(self):
        diff = _new("tests/test_card.py", [
            "from project_helpers import skip",
            "skip(allow_module_level=True)",
            "from pytest import skip",
        ])
        self.assertEqual(_analyze(diff), [])

    def test_real_imported_skip_stays_reported_in_same_file(self):
        diff = _new("tests/test_card.py", [
            "from pytest import skip as skip_module",
            "skip_module(allow_module_level=True)",
        ])
        findings = _analyze(diff)
        self.assertEqual([(f.rule_id, f.line) for f in findings], [("TIG003", 2)])


if __name__ == "__main__":
    unittest.main()
