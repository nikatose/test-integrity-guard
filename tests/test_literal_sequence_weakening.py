"""Regression and matched controls for explicit value-to-length weakening."""

import difflib
import unittest

from test_integrity_guard.cli import scan_diff


def _diff(path, before, after):
    if path.endswith(".py"):
        old = ["def test_values():\n", *("    " + line + "\n" for line in before)]
        new = ["def test_values():\n", *("    " + line + "\n" for line in after)]
    else:
        old = ['test("values", () => {\n', *("  " + line + "\n" for line in before), "});\n"]
        new = ['test("values", () => {\n', *("  " + line + "\n" for line in after), "});\n"]
    return f"diff --git a/{path} b/{path}\n" + "".join(
        difflib.unified_diff(old, new, fromfile=f"a/{path}", tofile=f"b/{path}")
    )


class LiteralSequenceWeakeningTests(unittest.TestCase):
    def test_detects_value_to_length_replacement(self):
        cases = [
            ("test_values.py", 'assert users == ["Alice", "Bob"]', "assert len(users) == 2"),
            ("test_values.py", "assert values == (1, 2)", "assert len(values) == 2"),
            ("test_values.py", "assert values == [0]", "assert len(values) == 1"),
            ("values.test.js", 'expect(users).toEqual(["Alice", "Bob"]);', "expect(users).toHaveLength(2);"),
            ("values.test.ts", "expect(values).toStrictEqual([1, 2]);", "expect(values).toHaveLength(2);"),
        ]
        for path, before, after in cases:
            with self.subTest(path=path, before=before):
                patch = _diff(path, [before], [after])
                self.assertIn("TIG004", {f.rule_id for f in scan_diff(patch, "strict")})
                self.assertIn(("TIG004", "error"), {(f.rule_id, f.severity) for f in scan_diff(patch, "quiet")})

    def test_does_not_block_ambiguous_or_meaningful_changes(self):
        cases = [
            ("test_values.py", ["assert values == []"], ["assert len(values) == 0"]),
            ("test_values.py", ["assert values == [1, 2]"], ["assert len(values) == 3"]),
            ("test_values.py", ["assert values == [1, 2]"], ["assert len(other) == 2"]),
            ("test_values.py", ["assert values == [1, 2]"], ["assert values == [1, 3]"]),
            ("test_values.py", ["assert values == [*items]"], ["assert len(values) == 1"]),
            ("test_values.py", ["assert values == [1, 2]"], ["assert len(values) == 2", "assert values == (1, 2)"]),
            ("test_values.py", ["assert values == [1, 2]", "assert ready"], ["assert ready", "assert len(values) == 2"]),
            ("test_values.py", ["assert values == [1, 2]"], ["assert values == [1, 2]", "assert len(values) == 2"]),
            ("values.test.js", ["expect(values).toEqual([]);"], ["expect(values).toHaveLength(0);"]),
            ("values.test.js", ["expect(values).toEqual([1, 2]);"], ["expect(other).toHaveLength(2);"]),
            ("values.test.js", ["expect(values).toEqual([1, 2]);"], ["expect(values).toHaveLength(3);"]),
            ("values.test.js", ["expect(values).toEqual([1, 2]);"], ["expect(values).toHaveLength(2);", "expect(values).toStrictEqual([1, 2]);"]),
            ("values.test.js", ["expect(values).toEqual([1, ...items]);"], ["expect(values).toHaveLength(2);"]),
        ]
        for path, before, after in cases:
            with self.subTest(path=path, before=before, after=after):
                patch = _diff(path, before, after)
                self.assertNotIn("TIG004", {f.rule_id for f in scan_diff(patch, "strict")})
                self.assertFalse(any(f.severity == "error" for f in scan_diff(patch, "quiet")))
