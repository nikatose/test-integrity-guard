import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

from test_integrity_guard.cli import main


class CliTests(unittest.TestCase):
    def test_clean_diff_returns_zero(self):
        output = io.StringIO()
        with patch("sys.stdin", io.StringIO("")), redirect_stdout(output):
            exit_code = main([])
        self.assertEqual(exit_code, 0)
        self.assertIn("No test-integrity issues", output.getvalue())

    def test_clean_json_output_has_empty_findings(self):
        output = io.StringIO()
        with patch("sys.stdin", io.StringIO("")), redirect_stdout(output):
            exit_code = main(["--format", "json"])
        self.assertEqual(exit_code, 0)
        self.assertEqual(json.loads(output.getvalue()), {
            "findings": [],
            "summary": {"total": 0, "by_rule": {}, "by_severity": {}},
        })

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
        self.assertEqual(payload["summary"]["by_rule"], {"TIG002": 1})
        self.assertEqual(payload["summary"]["by_severity"], {"warning": 1})
        self.assertEqual(payload["findings"][0]["rule_id"], "TIG002")

    def test_fail_on_none_keeps_findings_non_fatal(self):
        diff = (
            "diff --git a/tests/test_demo.py b/tests/test_demo.py\n"
            "--- a/tests/test_demo.py\n+++ b/tests/test_demo.py\n"
            "@@ -1 +0,0 @@\n"
            "-    assert result == expected\n"
        )
        output = io.StringIO()
        with patch("sys.stdin", io.StringIO(diff)), redirect_stdout(output):
            exit_code = main(["--fail-on", "none"])
        self.assertEqual(exit_code, 0)
        self.assertIn("TIG002", output.getvalue())

    def test_fail_on_error_ignores_warning_findings(self):
        diff = (
            "diff --git a/tests/test_demo.py b/tests/test_demo.py\n"
            "--- a/tests/test_demo.py\n+++ b/tests/test_demo.py\n"
            "@@ -1 +0,0 @@\n"
            "-    assert result == expected\n"
        )
        output = io.StringIO()
        with patch("sys.stdin", io.StringIO(diff)), redirect_stdout(output):
            exit_code = main(["--fail-on", "error"])
        self.assertEqual(exit_code, 0)

    def test_findings_are_rendered_in_text_mode(self):
        diff = (
            "diff --git a/tests/test_demo.py b/tests/test_demo.py\n"
            "--- a/tests/test_demo.py\n+++ b/tests/test_demo.py\n"
            "@@ -1 +0,0 @@\n"
            "-    assert result == expected\n"
        )
        output = io.StringIO()
        with patch("sys.stdin", io.StringIO(diff)), redirect_stdout(output):
            exit_code = main([])
        self.assertEqual(exit_code, 1)
        self.assertIn("WARNING TIG002 tests/test_demo.py:1", output.getvalue())
        self.assertIn("assert result == expected", output.getvalue())

    def test_repeated_same_rule_findings_in_one_file_are_grouped_in_text(self):
        diff = (
            "diff --git a/tests/test_demo.py b/tests/test_demo.py\n"
            "--- a/tests/test_demo.py\n+++ b/tests/test_demo.py\n"
            "@@ -1,2 +0,0 @@\n"
            "-    assert first == expected\n"
            "-    assert second == expected\n"
        )
        output = io.StringIO()
        with patch("sys.stdin", io.StringIO(diff)), redirect_stdout(output):
            exit_code = main([])
        self.assertEqual(exit_code, 1)
        self.assertIn("2 occurrences", output.getvalue())
        self.assertEqual(output.getvalue().count("WARNING TIG002"), 1)

    def test_repeated_findings_remain_individual_in_json(self):
        diff = (
            "diff --git a/tests/test_demo.py b/tests/test_demo.py\n"
            "--- a/tests/test_demo.py\n+++ b/tests/test_demo.py\n"
            "@@ -1,2 +0,0 @@\n"
            "-    assert first == expected\n"
            "-    assert second == expected\n"
        )
        output = io.StringIO()
        with patch("sys.stdin", io.StringIO(diff)), redirect_stdout(output):
            exit_code = main(["--format", "json"])
        payload = json.loads(output.getvalue())
        self.assertEqual(exit_code, 1)
        self.assertEqual(payload["summary"]["total"], 2)
        self.assertEqual(len(payload["findings"]), 2)

    def test_missing_file_returns_two(self):
        errors = io.StringIO()
        with redirect_stderr(errors):
            exit_code = main(["definitely-not-a-real-diff-file.patch"])
        self.assertEqual(exit_code, 2)
        self.assertIn("cannot read diff", errors.getvalue())

    def test_unreadable_path_returns_two(self):
        with tempfile.TemporaryDirectory() as directory:
            missing = Path(directory) / "missing.patch"
            errors = io.StringIO()
            with redirect_stderr(errors):
                exit_code = main([str(missing)])
        self.assertEqual(exit_code, 2)
        self.assertIn("cannot read diff", errors.getvalue())


    def test_version_flag_prints_package_version(self):
        from test_integrity_guard import __version__

        output = io.StringIO()
        with redirect_stdout(output):
            with self.assertRaises(SystemExit) as raised:
                main(["--version"])

        self.assertEqual(raised.exception.code, 0)
        self.assertEqual(output.getvalue().strip(), f"test-integrity-guard {__version__}")


    def test_reads_multi_file_diff_from_disk_and_returns_json_findings(self):
        removed_assertion = (
            "diff --git a/tests/test_payment.py b/tests/test_payment.py\n"
            "--- a/tests/test_payment.py\n"
            "+++ b/tests/test_payment.py\n"
            "@@ -1 +0,0 @@\n"
            "-    assert payment.status == 'paid'\n"
        )
        skip_call = "pytest." + "skip("
        added_skip = (
            "diff --git a/tests/test_refund.py b/tests/test_refund.py\n"
            "--- a/tests/test_refund.py\n"
            "+++ b/tests/test_refund.py\n"
            "@@ -1,0 +2 @@\n"
            f"+    {skip_call}'temporarily disabled')\n"
        )
        with tempfile.TemporaryDirectory() as directory:
            diff_path = Path(directory) / "changes.patch"
            diff_path.write_text(removed_assertion + added_skip, encoding="utf-8")
            output = io.StringIO()
            with redirect_stdout(output):
                exit_code = main([str(diff_path), "--format", "json"])

        payload = json.loads(output.getvalue())
        self.assertEqual(exit_code, 1)
        self.assertEqual(payload["summary"]["total"], 2)
        self.assertEqual(payload["summary"]["by_rule"], {"TIG002": 1, "TIG003": 1})
        self.assertEqual(
            {finding["path"] for finding in payload["findings"]},
            {"tests/test_payment.py", "tests/test_refund.py"},
        )


if __name__ == "__main__":
    unittest.main()
