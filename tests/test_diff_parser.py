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


    def test_decodes_git_octal_utf8_path_escapes(self):
        diff = (
            'diff --git "a/tests/test caf\\303\\251.py" "b/tests/test caf\\303\\251.py"\n'
            '--- "a/tests/test caf\\303\\251.py"\n'
            '+++ "b/tests/test caf\\303\\251.py"\n'
            '@@ -1 +0,0 @@\n'
            '-    assert result\n'
        )
        parsed = parse_unified_diff(diff)
        self.assertEqual(len(parsed), 1)
        self.assertEqual(parsed[0].path, "tests/test café.py")

    def test_handles_deleted_file_with_quoted_utf8_path(self):
        diff = (
            'diff --git "a/tests/test caf\\303\\251 payment.py" "b/tests/test caf\\303\\251 payment.py"\n'
            'deleted file mode 100644\n'
            '--- "a/tests/test caf\\303\\251 payment.py"\n'
            '+++ /dev/null\n'
            '@@ -1 +0,0 @@\n'
            '-def test_payment():\n'
        )
        parsed = parse_unified_diff(diff)
        self.assertEqual(len(parsed), 1)
        self.assertEqual(parsed[0].path, "tests/test café payment.py")
        self.assertEqual(parsed[0].kind, "delete")

    def test_ignores_timestamps_in_unified_file_headers(self):
        diff = (
            "--- a/tests/test_demo.py\t2026-12-22 10:00:00 +0000\n"
            "+++ b/tests/test_demo.py\t2026-12-22 10:00:00 +0000\n"
            "@@ -1 +0,0 @@\n"
            "-    assert result\n"
        )
        parsed = parse_unified_diff(diff)
        self.assertEqual(len(parsed), 1)
        self.assertEqual(parsed[0].path, "tests/test_demo.py")

    def test_handles_crlf_input(self):
        diff = (
            "diff --git a/tests/test_demo.py b/tests/test_demo.py\r\n"
            "--- a/tests/test_demo.py\r\n"
            "+++ b/tests/test_demo.py\r\n"
            "@@ -1 +1,0 @@\r\n"
            "-    assert result\r\n"
        )
        parsed = parse_unified_diff(diff)
        self.assertEqual(len(parsed), 1)
        self.assertEqual(parsed[0].content, "    assert result")
        self.assertEqual(parsed[0].old_line, 1)

    def test_handles_deleted_file(self):
        diff = """diff --git a/tests/test_old.py b/tests/test_old.py
deleted file mode 100644
--- a/tests/test_old.py
+++ /dev/null
@@ -1 +0,0 @@
-def test_old():
"""
        parsed = parse_unified_diff(diff)
        self.assertEqual(len(parsed), 1)
        self.assertEqual(parsed[0].path, "tests/test_old.py")
        self.assertEqual(parsed[0].kind, "delete")

    def test_uses_new_path_for_renamed_file(self):
        diff = """diff --git a/tests/test_old.py b/tests/test_new.py
similarity index 90%
rename from tests/test_old.py
rename to tests/test_new.py
--- a/tests/test_old.py
+++ b/tests/test_new.py
@@ -1 +1,0 @@
-def test_old():
"""
        parsed = parse_unified_diff(diff)
        self.assertEqual(len(parsed), 1)
        self.assertEqual(parsed[0].path, "tests/test_new.py")
        self.assertEqual(parsed[0].old_path, "tests/test_old.py")

    def test_resets_hunk_ids_for_each_file(self):
        diff = """diff --git a/tests/test_a.py b/tests/test_a.py
--- a/tests/test_a.py
+++ b/tests/test_a.py
@@ -1 +1,0 @@
-assert first
diff --git a/tests/test_b.py b/tests/test_b.py
--- a/tests/test_b.py
+++ b/tests/test_b.py
@@ -1 +1,0 @@
-assert second
"""
        parsed = parse_unified_diff(diff)
        self.assertEqual([item.hunk_id for item in parsed], [0, 0])
        self.assertEqual([item.path for item in parsed], ["tests/test_a.py", "tests/test_b.py"])

    def test_ignores_binary_diff_without_text_hunks(self):
        diff = """diff --git a/tests/test_binary.py b/tests/test_binary.py
index 1111111..2222222 100644
Binary files a/tests/test_binary.py and b/tests/test_binary.py differ
"""
        self.assertEqual(parse_unified_diff(diff), [])


    def test_parses_added_source_line_that_looks_like_file_header(self):
        diff = """diff --git a/tests/test_demo.py b/tests/test_demo.py
--- a/tests/test_demo.py
+++ b/tests/test_demo.py
@@ -1,0 +1 @@
+++ added source text
"""
        parsed = parse_unified_diff(diff)
        self.assertEqual([(item.kind, item.content) for item in parsed], [("add", "++ added source text")])

    def test_parses_deleted_source_line_that_looks_like_file_header(self):
        diff = """diff --git a/tests/test_demo.py b/tests/test_demo.py
--- a/tests/test_demo.py
+++ b/tests/test_demo.py
@@ -1 +0,0 @@
--- removed source text
"""
        parsed = parse_unified_diff(diff)
        self.assertEqual([(item.kind, item.content) for item in parsed], [("delete", "-- removed source text")])


    def test_stops_parsing_after_declared_hunk_line_counts(self):
        diff = """diff --git a/tests/test_demo.py b/tests/test_demo.py
--- a/tests/test_demo.py
+++ b/tests/test_demo.py
@@ -1,0 +1,1 @@
+assert included
+assert outside_declared_hunk
"""
        parsed = parse_unified_diff(diff)
        self.assertEqual([(item.kind, item.content) for item in parsed], [("add", "assert included")])

    def test_tracks_context_and_changes_with_declared_hunk_counts(self):
        diff = """diff --git a/tests/test_demo.py b/tests/test_demo.py
--- a/tests/test_demo.py
+++ b/tests/test_demo.py
@@ -1,2 +1,2 @@
 context
-assert old
+assert new
"""
        parsed = parse_unified_diff(diff)
        self.assertEqual(
            [(item.kind, item.old_line, item.new_line) for item in parsed],
            [("context", 1, 1), ("delete", 2, None), ("add", None, 2)],
        )

    def test_ignores_content_after_malformed_hunk_header(self):
        diff = (
            "diff --git a/tests/test_demo.py b/tests/test_demo.py\n"
            "--- a/tests/test_demo.py\n+++ b/tests/test_demo.py\n"
            "@@ malformed @@\n"
            "-assert not parsed\n"
        )
        self.assertEqual(parse_unified_diff(diff), [])

    def test_malformed_hunk_header_clears_previous_hunk_state(self):
        diff = """diff --git a/tests/test_demo.py b/tests/test_demo.py
--- a/tests/test_demo.py
+++ b/tests/test_demo.py
@@ -1 +1 @@
-assert before
@@ malformed @@
-assert must_not_be_parsed
@@ -3 +3 @@
+assert after
"""
        parsed = parse_unified_diff(diff)
        self.assertEqual(
            [(item.kind, item.content, item.hunk_id) for item in parsed],
            [("delete", "assert before", 0), ("add", "assert after", 1)],
        )


if __name__ == "__main__":
    unittest.main()
