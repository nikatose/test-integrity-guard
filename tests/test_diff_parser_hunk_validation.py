import unittest

from test_integrity_guard.diff_parser import parse_unified_diff


class MalformedHunkBodyTests(unittest.TestCase):
    def test_unexpected_line_invalidates_remaining_hunk(self):
        diff = """diff --git a/tests/test_demo.py b/tests/test_demo.py
--- a/tests/test_demo.py
+++ b/tests/test_demo.py
@@ -1,2 +1,2 @@
 context
not-a-diff-body-line
-assert must_not_be_parsed
+assert also_must_not_be_parsed
"""
        parsed = parse_unified_diff(diff)
        self.assertEqual(
            [(item.kind, item.content) for item in parsed],
            [("context", "context")],
        )

    def test_change_exceeding_declared_side_count_invalidates_hunk(self):
        diff = """diff --git a/tests/test_demo.py b/tests/test_demo.py
--- a/tests/test_demo.py
+++ b/tests/test_demo.py
@@ -1,1 +1,0 @@
+unexpected addition
-assert must_not_be_parsed
"""
        parsed = parse_unified_diff(diff)
        self.assertEqual(parsed, [])


if __name__ == "__main__":
    unittest.main()
