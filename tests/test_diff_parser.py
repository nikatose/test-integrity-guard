import unittest

from test_integrity_guard.diff_parser import parse_unified_diff


class ParseUnifiedDiffTests(unittest.TestCase):
    def test_tracks_added_deleted_and_context_lines(self):
        diff = """diff --git a/tests/test_demo.py b/tests/test_demo.py
index 1111111..2222222 100644
--- a/tests/test_demo.py
+++ b/tests/test_demo.py
@@ -1,3 +1,3 @@
 def test_old():
-    assert old()
+    assert new()
     helper()
"""
        parsed = parse_unified_diff(diff)

        self.assertEqual([item.kind for item in parsed], ["context", "delete", "add", "context"])
        self.assertEqual(parsed[1].old_line, 2)
        self.assertEqual(parsed[2].new_line, 2)
        self.assertEqual(parsed[0].path, "tests/test_demo.py")
        self.assertEqual({item.hunk_id for item in parsed}, {0})

    def test_assigns_distinct_ids_to_separate_hunks(self):
        diff = """diff --git a/tests/test_demo.py b/tests/test_demo.py
--- a/tests/test_demo.py
+++ b/tests/test_demo.py
@@ -10 +10,0 @@
-    assert value > 0
@@ -11,0 +11 @@
+    assert value >= 0
"""
        parsed = parse_unified_diff(diff)
        self.assertEqual([item.hunk_id for item in parsed], [0, 1])

    def test_ignores_file_headers_outside_hunks(self):
        parsed = parse_unified_diff("--- a/file.py\n+++ b/file.py\n")
        self.assertEqual(parsed, [])

    def test_handles_new_file(self):
        diff = """diff --git a/tests/test_new.py b/tests/test_new.py
new file mode 100644
--- /dev/null
+++ b/tests/test_new.py
@@ -0,0 +1,2 @@
+def test_new():
+    pass
"""
        parsed = parse_unified_diff(diff)
        self.assertEqual(len(parsed), 2)
        self.assertTrue(all(item.path == "tests/test_new.py" for item in parsed))


    def test_handles_paths_with_spaces_in_git_headers(self):
        diff = """diff --git "a/tests/test payment.py" "b/tests/test payment.py"
--- "a/tests/test payment.py"
+++ "b/tests/test payment.py"
@@ -1 +0,0 @@
-    assert amount > 0
"""
        parsed = parse_unified_diff(diff)
        self.assertEqual(len(parsed), 1)
        self.assertEqual(parsed[0].path, "tests/test payment.py")

    def test_handles_quoted_path_in_new_file_header(self):
        diff = """diff --git "a/tests/test payment.py" "b/tests/test payment.py"
new file mode 100644
--- /dev/null
+++ "b/tests/test payment.py"
@@ -0,0 +1 @@
+def test_payment():
"""
        parsed = parse_unified_diff(diff)
        self.assertEqual(len(parsed), 1)
        self.assertEqual(parsed[0].path, "tests/test payment.py")

if __name__ == "__main__":
    unittest.main()
