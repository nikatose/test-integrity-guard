import io
import json
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest.mock import patch

from test_integrity_guard.cli import main


class CliTests(unittest.TestCase):
    def test_clean_diff_returns_zero(self):
        output = io.StringIO()
        with patch("sys.stdin", io.StringIO("")), redirect_stdout(output):
            exit_code = main([])
        self.assertEqual(exit_code, 0)
        self.assertIn("No test-integrity issues", output.getvalue())

    def test_findings_return_one_and_json_is_machine_readable(self):
        diff = (
            "diff --git a/tests/test_demo.py b/tests/test_demo.py\n"
            "--- a/tests/test_demo.py\n"
            "+++ b/tests/test_demo.py\n"
            "@@ -1 +0,0 @@\n"
            "-    assert result == expected\n"
        )
        output = io.StringIO()
        with patch("sys.stdin", io.StringIO(diff)), redirect_stdout(output):
            exit_code = main(["--format", "json"])

        payload = json.loads(output.getvalue())
        self.assertEqual(exit_code, 1)
        self.assertEqual(payload["summary"]["total"], 1)
        self.assertEqual(payload["findings"][0]["rule_id"], "TIG002")

    def test_missing_file_returns_two(self):
        errors = io.StringIO()
        with redirect_stderr(errors):
            exit_code = main(["definitely-not-a-real-diff-file.patch"])
        self.assertEqual(exit_code, 2)
        self.assertIn("cannot read diff", errors.getvalue())


if __name__ == "__main__":
    unittest.main()
