import unittest

from test_integrity_guard.diff_parser import parse_unified_diff


class TimestampedNullPathTests(unittest.TestCase):
    def test_timestamped_new_file_headers_keep_new_path(self):
        diff = (
            "diff --git a/tests/test_new.py b/tests/test_new.py\n"
            "--- /dev/null\t2026-12-22 10:00:00 +0000\n"
            "+++ b/tests/test_new.py\t2026-12-22 10:00:00 +0000\n"
            "@@ -0,0 +1 @@\n"
            "+def test_new():\n"
        )
        parsed = parse_unified_diff(diff)
        self.assertEqual(len(parsed), 1)
        self.assertEqual(parsed[0].path, "tests/test_new.py")

    def test_timestamped_deleted_file_headers_keep_old_path(self):
        diff = (
            "diff --git a/tests/test_old.py b/tests/test_old.py\n"
            "--- a/tests/test_old.py\t2026-12-22 10:00:00 +0000\n"
            "+++ /dev/null\t2026-12-22 10:00:00 +0000\n"
            "@@ -1 +0,0 @@\n"
            "-def test_old():\n"
        )
        parsed = parse_unified_diff(diff)
        self.assertEqual(len(parsed), 1)
        self.assertEqual(parsed[0].path, "tests/test_old.py")


if __name__ == "__main__":
    unittest.main()
