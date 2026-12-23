import unittest

from test_integrity_guard.analyzers import analyze_diff
from test_integrity_guard.diff_parser import parse_unified_diff


class MultilineBlockCommentTests(unittest.TestCase):
    def analyze(self, path, hunk_header, lines):
        diff = (
            f"diff --git a/{path} b/{path}\n"
            f"--- a/{path}\n+++ b/{path}\n"
            + hunk_header + "\n"
            + "".join(lines)
        )
        return analyze_diff(parse_unified_diff(diff))

    def test_ignores_removed_go_assertion_inside_block_comment(self):
        findings = self.analyze("pkg/payment_test.go", "@@ -1,3 +0,0 @@", [
            "-/*\n",
            "-    assert.Equal(t, 1, 1)\n",
            "-*/\n",
        ])
        self.assertNotIn("TIG002", [item.rule_id for item in findings])

    def test_ignores_added_go_skip_inside_block_comment(self):
        findings = self.analyze("pkg/payment_test.go", "@@ -0,0 +1,3 @@", [
            "+/*\n",
            '+    t.Skip("not an active skip")\n',
            "+*/\n",
        ])
        self.assertNotIn("TIG003", [item.rule_id for item in findings])

    def test_tracks_nested_rust_block_comments(self):
        findings = self.analyze("tests/payment_test.rs", "@@ -1,6 +0,0 @@", [
            "-/* outer comment\n",
            "- /* nested comment\n",
            "- assert_eq!(actual, expected);\n",
            "- */\n",
            "- assert!(still_inside_outer_comment);\n",
            "-*/\n",
        ])
        self.assertNotIn("TIG002", [item.rule_id for item in findings])


if __name__ == "__main__":
    unittest.main()
