import unittest

from test_integrity_guard.diff_parser import parse_unified_diff


class NoNewlineMarkerTests(unittest.TestCase):
    def test_no_newline_marker_does_not_consume_hunk_line_counts(self):
        diff = (
            "diff --git a/tests/test_demo.py b/tests/test_demo.py\n"
            "--- a/tests/test_demo.py\n"
            "+++ b/tests/test_demo.py\n"
            "@@ -1 +1 @@\n"
            "-old line\n"
            "\\ No newline at end of file\n"
            "+new line\n"
        )
        parsed = parse_unified_diff(diff)
        self.assertEqual(
            [(item.kind, item.content) for item in parsed],
            [("delete", "old line"), ("add", "new line")],
        )


if __name__ == "__main__":
    unittest.main()
