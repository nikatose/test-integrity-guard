import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from test_integrity_guard.cli import main


class CliTests(unittest.TestCase):
    def test_reads_diff_from_stdin_by_default(self):
        diff = (
            "diff --git a/tests/test_payment.py b/tests/test_payment.py\n"
            "--- a/tests/test_payment.py\n+++ b/tests/test_payment.py\n"
            "@@ -1 +0,0 @@\n"
            "-    assert payment.valid\n"
        )
        stdout = io.StringIO()
        with patch("sys.stdin", io.StringIO(diff)), patch("sys.stdout", stdout):
            exit_code = main([])
        self.assertEqual(exit_code, 1)
        self.assertIn("TIG002", stdout.getvalue())

    def test_json_output_has_findings_and_summary(self):
        diff = (
            "diff --git a/tests/test_payment.py b/tests/test_payment.py\n"
            "--- a/tests/test_payment.py\n+++ b/tests/test_payment.py\n"
            "@@ -1 +1 @@\n"
            "-    assert payment.total > 0\n"
            "+    assert payment.total >= 0\n"
        )
        stdout = io.StringIO()
        with patch("sys.stdin", io.StringIO(diff)), patch("sys.stdout", stdout):
            exit_code = main(["--format", "json"])
        payload = json.loads(stdout.getvalue())
        self.assertEqual(exit_code, 1)
        self.assertEqual(payload["summary"], {"total": 1})
        self.assertEqual(payload["findings"][0]["rule_id"], "TIG004")

    def test_clean_json_output_returns_zero(self):
        stdout = io.StringIO()
        with patch("sys.stdin", io.StringIO("")), patch("sys.stdout", stdout):
            exit_code = main(["--format", "json"])
        self.assertEqual(exit_code, 0)
        self.assertEqual(json.loads(stdout.getvalue()), {
            "findings": [],
            "summary": {"total": 0},
        })

    def test_missing_diff_file_returns_input_error(self):
        with tempfile.TemporaryDirectory() as directory:
            missing = Path(directory) / "missing.diff"
            stderr = io.StringIO()
            with patch("sys.stderr", stderr):
                exit_code = main([str(missing)])
        self.assertEqual(exit_code, 2)
        self.assertIn("error: cannot read diff:", stderr.getvalue())


if __name__ == "__main__":
    unittest.main()
