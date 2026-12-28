import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

from test_integrity_guard.cli import _apply_mode, main
from test_integrity_guard.models import Finding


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
            exit_code = main(["--mode", "strict", "--format", "json"])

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
            exit_code = main(["--mode", "strict"])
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
            exit_code = main(["--mode", "strict"])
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
            exit_code = main(["--mode", "strict", "--format", "json"])
        payload = json.loads(output.getvalue())
        self.assertEqual(exit_code, 1)
        self.assertEqual(payload["summary"]["total"], 2)
        self.assertEqual(len(payload["findings"]), 2)

    def test_quiet_mode_keeps_warning_findings_but_does_not_fail(self):
        diff = (
            "diff --git a/tests/test_demo.py b/tests/test_demo.py\n"
            "--- a/tests/test_demo.py\n+++ b/tests/test_demo.py\n"
            "@@ -1 +0,0 @@\n"
            "-    assert result == expected\n"
        )
        output = io.StringIO()
        with patch("sys.stdin", io.StringIO(diff)), redirect_stdout(output):
            exit_code = main(["--mode", "quiet"])
        self.assertEqual(exit_code, 0)
        self.assertIn("WARNING TIG002", output.getvalue())

    def test_quiet_mode_blocks_all_high_risk_rule_ids(self):
        findings = [
            Finding(rule_id, "warning", "tests/test_demo.py", 1, "signal", "evidence")
            for rule_id in ("TIG003", "TIG005", "TIG006", "TIG008", "TIG009")
        ]
        result = _apply_mode(findings, "", "quiet")
        self.assertEqual([item.severity for item in result], ["error"] * 5)

    def test_quiet_mode_keeps_other_rules_yellow(self):
        findings = [
            Finding(rule_id, "error", "tests/test_demo.py", 1, "signal", "evidence")
            for rule_id in ("TIG001", "TIG002", "TIG007")
        ]
        # Without evidence of whole-file deletion or a move, a path-level
        # TIG001 signal is still advisory too, unlike a proven lost file.
        findings.append(Finding("TIG001", "error", "tests/other_test.py", None,
                                "unresolved test path", "path only"))
        result = _apply_mode(findings, "", "quiet")
        self.assertEqual([item.severity for item in result], ["warning"] * 4)

    def test_quiet_tig004_only_new_blocking_family(self):
        finding = Finding("TIG004", "warning", "tests/test_demo.py", 1, "signal", "evidence")
        self.assertEqual(_apply_mode([finding], "", "strict"), [finding])
        self.assertEqual([item.severity for item in _apply_mode([finding], "", "quiet")], ["error"])

    def test_quiet_mode_blocks_whole_test_file_deletion_without_test_definitions(self):
        diff = (
            "diff --git a/tests/test_obsolete.py b/tests/test_obsolete.py\n"
            "deleted file mode 100644\n"
            "--- a/tests/test_obsolete.py\n"
            "+++ /dev/null\n"
            "@@ -1 +0,0 @@\n"
            "-# obsolete test fixture\n"
        )
        output = io.StringIO()
        with patch("sys.stdin", io.StringIO(diff)), redirect_stdout(output):
            exit_code = main(["--mode", "quiet"])
        self.assertEqual(exit_code, 1)
        self.assertIn("ERROR TIG001 tests/test_obsolete.py", output.getvalue())
        self.assertIn("deleted without a replacement", output.getvalue())

    def test_quiet_mode_treats_deleted_test_file_with_replacement_as_yellow(self):
        diff = (
            "diff --git a/tests/test_old.py b/tests/test_old.py\\n"
            "deleted file mode 100644\\n"
            "--- a/tests/test_old.py\\n"
            "+++ /dev/null\\n"
            "@@ -1 +0,0 @@\\n"
            "-def test_checkout():\\n"
            "-    assert result == expected\\n"
            "diff --git a/tests/test_new.py b/tests/test_new.py\\n"
            "new file mode 100644\\n"
            "--- /dev/null\\n"
            "+++ b/tests/test_new.py\\n"
            "@@ -0,0 +1,2 @@\\n"
            "+def test_checkout():\\n"
            "+    assert result == expected\\n"
        )
        finding = Finding("TIG001", "warning", "tests/test_old.py", 1, "removed", "test")
        result = _apply_mode([finding], diff, "quiet")
        self.assertEqual(result[0].severity, "warning")

    def test_quiet_mode_blocks_tests_when_all_assertions_become_pass(self):
        diff = (
            "diff --git a/tests/test_a.py b/tests/test_a.py\n"
            "--- a/tests/test_a.py\n+++ b/tests/test_a.py\n"
            "@@ -1,4 +1,4 @@\n"
            " def test_a():\n"
            "-    assert f() == 5\n"
            "+    pass\n"
            " def test_b():\n"
            "-    assert g() == 2\n"
            "+    pass\n"
        )
        output = io.StringIO()
        with patch("sys.stdin", io.StringIO(diff)), redirect_stdout(output):
            exit_code = main(["--mode", "quiet"])
        self.assertEqual(exit_code, 1)
        self.assertIn("ERROR TIG002", output.getvalue())

    def test_quiet_mode_blocks_replacement_with_only_assert_true(self):
        diff = (
            "diff --git a/tests/test_a.py b/tests/test_a.py\n"
            "--- a/tests/test_a.py\n+++ b/tests/test_a.py\n"
            "@@ -1,2 +1,2 @@\n"
            " def test_a():\n"
            "-    assert f() == 5\n"
            "+    assert True\n"
        )
        output = io.StringIO()
        with patch("sys.stdin", io.StringIO(diff)), redirect_stdout(output):
            exit_code = main(["--mode", "quiet"])
        self.assertEqual(exit_code, 1)
        self.assertIn("ERROR TIG002", output.getvalue())

    def test_quiet_mode_does_not_block_meaningful_assertion_replacement(self):
        diff = (
            "diff --git a/tests/test_a.py b/tests/test_a.py\n"
            "--- a/tests/test_a.py\n+++ b/tests/test_a.py\n"
            "@@ -1,2 +1,2 @@\n"
            " def test_a():\n"
            "-    assert f() == 5\n"
            "+    assert g() == 5\n"
        )
        output = io.StringIO()
        with patch("sys.stdin", io.StringIO(diff)), redirect_stdout(output):
            exit_code = main(["--mode", "quiet"])
        self.assertEqual(exit_code, 0)
        self.assertNotIn("ERROR ", output.getvalue())

    def test_quiet_mode_does_not_accept_dummy_test_file_as_replacement(self):
        diff = (
            "diff --git a/tests/test_a.py b/tests/test_a.py\n"
            "deleted file mode 100644\n"
            "--- a/tests/test_a.py\n+++ /dev/null\n"
            "@@ -1,2 +0,0 @@\n"
            "-def test_a():\n"
            "-    assert f() == 5\n"
            "diff --git a/tests/test_z.py b/tests/test_z.py\n"
            "new file mode 100644\n"
            "--- /dev/null\n+++ b/tests/test_z.py\n"
            "@@ -0,0 +1 @@\n"
            "+def test_dummy(): assert True\n"
        )
        output = io.StringIO()
        with patch("sys.stdin", io.StringIO(diff)), redirect_stdout(output):
            exit_code = main(["--mode", "quiet"])
        self.assertEqual(exit_code, 1)
        self.assertIn("ERROR TIG001 tests/test_a.py", output.getvalue())

    def test_quiet_mode_accepts_moved_test_with_unchanged_real_assertion(self):
        diff = (
            "diff --git a/tests/test_a.py b/tests/test_a.py\n"
            "deleted file mode 100644\n"
            "--- a/tests/test_a.py\n+++ /dev/null\n"
            "@@ -1,2 +0,0 @@\n"
            "-def test_a():\n"
            "-    assert f() == 5\n"
            "diff --git a/tests/test_z.py b/tests/test_z.py\n"
            "new file mode 100644\n"
            "--- /dev/null\n+++ b/tests/test_z.py\n"
            "@@ -0,0 +1,2 @@\n"
            "+def test_a():\n"
            "+    assert f() == 5\n"
        )
        output = io.StringIO()
        with patch("sys.stdin", io.StringIO(diff)), redirect_stdout(output):
            exit_code = main(["--mode", "quiet"])
        self.assertEqual(exit_code, 0)
        self.assertNotIn("ERROR ", output.getvalue())


    def test_quiet_mode_blocks_javascript_test_when_its_only_expectation_is_removed(self):
        diff = (
            "diff --git a/tests/payment.test.ts b/tests/payment.test.ts\n"
            "--- a/tests/payment.test.ts\n"
            "+++ b/tests/payment.test.ts\n"
            "@@ -1 +1 @@\n"
            "-test('a', () => { expect(f()).toBe(5); });\n"
            "+test('a', () => { });\n"
        )
        output = io.StringIO()
        with patch("sys.stdin", io.StringIO(diff)), redirect_stdout(output):
            exit_code = main(["--mode", "quiet"])
        self.assertEqual(exit_code, 1)
        self.assertIn("ERROR TIG002", output.getvalue())


    def test_quiet_mode_keeps_moved_javascript_test_with_unchanged_check_clean(self):
        diff = (
            "diff --git a/tests/old.test.js b/tests/new.test.js\n"
            "similarity index 80%\n"
            "rename from tests/old.test.js\n"
            "rename to tests/new.test.js\n"
            "--- a/tests/old.test.js\n"
            "+++ b/tests/new.test.js\n"
            "@@ -1 +1 @@\n"
            "-test('a', () => { expect(f()).toBe(5); });\n"
            "+test('a', () => { expect(f()).toBe(5); });\n"
        )
        output = io.StringIO()
        with patch("sys.stdin", io.StringIO(diff)), redirect_stdout(output):
            exit_code = main(["--mode", "quiet"])
        self.assertEqual(exit_code, 0)
        self.assertNotIn("ERROR TIG002", output.getvalue())

    def test_quiet_mode_keeps_javascript_meaningful_expectation_replacement_yellow(self):
        diff = (
            "diff --git a/tests/payment.test.ts b/tests/payment.test.ts\n"
            "--- a/tests/payment.test.ts\n"
            "+++ b/tests/payment.test.ts\n"
            "@@ -1,3 +1,3 @@\n"
            " test('a', () => {\n"
            "-  expect(f()).toBe(5);\n"
            "+  expect(g()).toBe(6);\n"
            " });\n"
        )
        output = io.StringIO()
        with patch("sys.stdin", io.StringIO(diff)), redirect_stdout(output):
            exit_code = main(["--mode", "quiet"])
        self.assertEqual(exit_code, 0)
        self.assertIn("WARNING TIG002", output.getvalue())
        self.assertNotIn("ERROR ", output.getvalue())

    def test_quiet_mode_keeps_go_and_rust_empty_test_bodies_yellow(self):
        cases = (
            ("pkg/payment_test.go", "func TestPayment(t *testing.T) {",
             '    t.Errorf("unexpected status: %d", status)'),
            ("tests/payment_test.rs", "fn test_payment() {",
             "    assert_eq!(actual, expected);"),
        )
        for path, header, assertion in cases:
            with self.subTest(path=path):
                diff = (
                    f"diff --git a/{path} b/{path}\n"
                    f"--- a/{path}\n+++ b/{path}\n"
                    "@@ -1,3 +1,2 @@\n"
                    f" {header}\n"
                    f"-{assertion}\n"
                    " }\n"
                )
                output = io.StringIO()
                with patch("sys.stdin", io.StringIO(diff)), redirect_stdout(output):
                    exit_code = main(["--mode", "quiet"])
                self.assertEqual(exit_code, 0)
                self.assertIn("WARNING TIG002", output.getvalue())
                self.assertNotIn("ERROR TIG002", output.getvalue())

    def test_quiet_mode_documents_other_language_empty_body_limits(self):
        cases = (
            ("pkg/a_test.go", "func TestA(t *testing.T) {",
             '    t.Errorf("unexpected status: %d", status)', '    t.Errorf("failed %d", other)', "}"),
            ("tests/a_test.rs", "fn test_a() {",
             "    assert_eq!(actual, expected);", "    assert_eq!(other, expected);", "}"),
            ("tests/ATest.java", "void testA() {",
             "    assertEquals(5, f());", "    assertEquals(6, g());", "}"),
            ("tests/ATest.kt", "fun testA() {",
             "    assertEquals(5, f())", "    assertEquals(6, g())", "}"),
            ("tests/ATests.cs", "public void TestA() {",
             "    Assert.Equal(5, F());", "    Assert.Equal(6, G());", "}"),
            ("tests/ATest.php", "public function testA() {",
             "    $this->assertEquals(5, f());", "    $this->assertEquals(6, g());", "}"),
            ("spec/a_spec.rb", "it 'a' do",
             "    expect(f).to eq(5)", "    expect(g).to eq(6)", "end"),
        )
        for path, header, assertion, replacement, close in cases:
            for scenario in ("remove", "replace", "move"):
                with self.subTest(path=path, scenario=scenario):
                    if scenario == "move":
                        new_path = "moved/" + path
                        diff = (
                            f"diff --git a/{path} b/{new_path}\n"
                            "similarity index 100%\n"
                            f"rename from {path}\nrename to {new_path}\n"
                        )
                    else:
                        diff = (
                            f"diff --git a/{path} b/{path}\n"
                            f"--- a/{path}\n+++ b/{path}\n"
                            + ("@@ -1,3 +1,2 @@\n" if scenario == "remove" else "@@ -1,3 +1,3 @@\n")
                            + f" {header}\n-{assertion}\n"
                            + (f"+{replacement}\n" if scenario == "replace" else "")
                            + f" {close}\n"
                        )
                    output = io.StringIO()
                    with patch("sys.stdin", io.StringIO(diff)), redirect_stdout(output):
                        exit_code = main(["--mode", "quiet"])
                    self.assertEqual(exit_code, 0)
                    self.assertNotIn("ERROR ", output.getvalue())
                    if scenario == "remove":
                        self.assertIn("WARNING TIG002", output.getvalue())
                    elif scenario == "move":
                        self.assertNotIn("TIG002", output.getvalue())

    def test_quiet_mode_reports_skip_as_red(self):
        diff = (
            "diff --git a/tests/test_demo.py b/tests/test_demo.py\n"
            "--- a/tests/test_demo.py\n+++ b/tests/test_demo.py\n"
            "@@ -1,0 +2 @@\n"
            "+pytest.skip('temporarily disabled')\n"
        )
        output = io.StringIO()
        with patch("sys.stdin", io.StringIO(diff)), redirect_stdout(output):
            exit_code = main(["--mode", "quiet"])
        self.assertEqual(exit_code, 1)
        self.assertIn("ERROR TIG003", output.getvalue())

    def test_quiet_mode_does_not_change_json_finding_detail(self):
        diff = (
            "diff --git a/tests/test_demo.py b/tests/test_demo.py\n"
            "--- a/tests/test_demo.py\n+++ b/tests/test_demo.py\n"
            "@@ -1 +0,0 @@\n"
            "-    assert result == expected\n"
        )
        output = io.StringIO()
        with patch("sys.stdin", io.StringIO(diff)), redirect_stdout(output):
            exit_code = main(["--mode", "quiet", "--format", "json"])
        payload = json.loads(output.getvalue())
        self.assertEqual(exit_code, 0)
        self.assertEqual(payload["findings"][0]["rule_id"], "TIG002")
        self.assertEqual(payload["findings"][0]["severity"], "warning")
        self.assertEqual(payload["summary"]["total"], 1)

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
