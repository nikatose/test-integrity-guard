import unittest

from test_integrity_guard.analyzers import analyze_diff
from test_integrity_guard.diff_parser import parse_unified_diff


class AnalyzeDiffTests(unittest.TestCase):
    def analyze(self, diff):
        return analyze_diff(parse_unified_diff(diff))

    def test_reports_removed_test_definition(self):
        findings = self.analyze(
            "diff --git a/tests/test_a.py b/tests/test_a.py\n"
            "--- a/tests/test_a.py\n+++ b/tests/test_a.py\n"
            "@@ -1,2 +1 @@\n"
            "-def test_payment():\n"
            "     pass\n"
        )
        self.assertIn("TIG001", [finding.rule_id for finding in findings])

    def test_reports_removed_test_when_renamed_out_of_test_directory(self):
        diff = (
            "diff --git a/tests/test_old.py b/src/test_old.py\n"
            "similarity index 80%\n"
            "rename from tests/test_old.py\n"
            "rename to src/test_old.py\n"
            "--- a/tests/test_old.py\n"
            "+++ b/src/test_old.py\n"
            "@@ -1 +0,0 @@\n"
            "-def test_payment():\n"
        )
        findings = self.analyze(diff)
        self.assertEqual([item.rule_id for item in findings], ["TIG001"])
        self.assertEqual(findings[0].path, "tests/test_old.py")

    def detects_skip_when_file_is_renamed_into_test_directory(self):
        diff = (
            "diff --git a/src/payment.py b/tests/test_payment.py\n"
            "similarity index 80%\n"
            "rename from src/payment.py\n"
            "rename to tests/test_payment.py\n"
            "--- a/src/payment.py\n"
            "+++ b/tests/test_payment.py\n"
            "@@ -0,0 +1 @@\n"
            "+pytest.skip('temporarily disabled')\n"
        )
        findings = self.analyze(diff)
        self.assertEqual([item.rule_id for item in findings], ["TIG003"])
        self.assertEqual(findings[0].path, "tests/test_payment.py")


    def test_reports_removed_assertion(self):
        findings = self.analyze(
            "diff --git a/tests/test_a.py b/tests/test_a.py\n"
            "--- a/tests/test_a.py\n+++ b/tests/test_a.py\n"
            "@@ -1 +0,0 @@\n"
            "-    self.assertEqual(actual, expected)\n"
        )
        self.assertIn("TIG002", [finding.rule_id for finding in findings])
 
    def test_class_level_pytest_test_opt_out_is_reported(self):
        diff = (
            "diff --git a/tests/test_a.py b/tests/test_a.py\n"
            "--- a/tests/test_a.py\n+++ b/tests/test_a.py\n"
            "@@ -1,2 +1,3 @@\n"
            " class TestPayments:\n"
            "+    __test__ = False\n"
            "     def test_payment(self):\n"
        )
        self.assertEqual([item.rule_id for item in self.analyze(diff)], ["TIG003"])

    def test_function_local_pytest_opt_out_inside_class_is_clean(self):
        diff = (
            "diff --git a/tests/test_a.py b/tests/test_a.py\\n"
            "--- a/tests/test_a.py\\n+++ b/tests/test_a.py\\n"
            "@@ -1,2 +1,3 @@\\n"
            " class TestPayments:\\n"
            "     def test_payment(self):\\n"
            "+        __test__ = False\\n"
        )
        self.assertEqual(self.analyze(diff), [])

    def test_class_level_pytest_opt_out_does_not_hide_assertion_removal(self):
        diff = (
            "diff --git a/tests/test_a.py b/tests/test_a.py\n"
            "--- a/tests/test_a.py\n+++ b/tests/test_a.py\n"
            "@@ -1,4 +1,5 @@\n"
            " class TestPayments:\n"
            "+    __test__ = False\n"
            "     def test_payment(self):\n"
            "-        self.assertEqual(actual, expected)\n"
            "+        pass\n"
        )
        self.assertIn("TIG002", [item.rule_id for item in self.analyze(diff)])

    def test_renamed_javascript_test_title_with_unchanged_body_is_clean(self):
        diff = (
            "diff --git a/tests/payment.test.js b/tests/payment.test.js\n"
            "--- a/tests/payment.test.js\n+++ b/tests/payment.test.js\n"
            "@@ -1,3 +1,3 @@\n"
            "-it('charges the card', () => {\n"
            "+it('processes the payment', () => {\n"
            "  expect(result).toBe('paid');\n"
            "});\n"
        )
        self.assertEqual(self.analyze(diff), [])

    def test_renamed_javascript_test_title_does_not_hide_removed_assertion(self):
        diff = (
            "diff --git a/tests/payment.test.js b/tests/payment.test.js\n"
            "--- a/tests/payment.test.js\n+++ b/tests/payment.test.js\n"
            "@@ -1,3 +1,3 @@\n"
            "-it('charges the card', () => {\n"
            "+it('processes the payment', () => {\n"
            "-  expect(result).toBe('paid');\n"
            "+  expect(result).toBeTruthy();\n"
            "});\n"
        )
        self.assertIn("TIG004", [item.rule_id for item in self.analyze(diff)])

    def test_python_multiline_assertion_reformat_is_clean(self):
        diff = (
            "diff --git a/tests/test_payment.py b/tests/test_payment.py\n"
            "--- a/tests/test_payment.py\n+++ b/tests/test_payment.py\n"
            "@@ -1 +1,4 @@\n"
            "-    assert result == expected\n"
            "+    assert (\n"
            "+        result\n"
            "+        == expected\n"
            "+    )\n"
        )
        self.assertEqual(self.analyze(diff), [])

    def test_python_multiline_assertion_with_changed_expected_value_is_reported(self):
        diff = (
            "diff --git a/tests/test_payment.py b/tests/test_payment.py\n"
            "--- a/tests/test_payment.py\n+++ b/tests/test_payment.py\n"
            "@@ -1 +1,4 @@\n"
            "-    assert result == expected\n"
            "+    assert (\n"
            "+        result\n"
            "+        == fallback\n"
            "+    )\n"
        )
        self.assertIn("TIG002", [item.rule_id for item in self.analyze(diff)])

    def test_rust_assertion_reformat_is_clean(self):
        diff = (
            "diff --git a/tests/payment_test.rs b/tests/payment_test.rs\n"
            "--- a/tests/payment_test.rs\n+++ b/tests/payment_test.rs\n"
            "@@ -1 +1,4 @@\n"
            "-    assert_eq!(actual, expected);\n"
            "+    std::assert_eq!(\n"
            "+        actual,\n"
            "+        expected\n"
            "+    );\n"
        )
        self.assertEqual(self.analyze(diff), [])

    def test_rust_assertion_with_changed_expected_value_is_reported(self):
        diff = (
            "diff --git a/tests/payment_test.rs b/tests/payment_test.rs\n"
            "--- a/tests/payment_test.rs\n+++ b/tests/payment_test.rs\n"
            "@@ -1,2 +1,4 @@\n"
            "-    assert_eq!(actual, expected);\n"
            "+    assert_eq!(\n"
            "+        actual,\n"
            "+        fallback\n"
            "+    );\n"
        )
        self.assertIn("TIG002", [item.rule_id for item in self.analyze(diff)])

    def test_ignores_weakened_assertion_text_inside_python_multiline_string(self):
        diff = (
            "diff --git a/tests/test_text.py b/tests/test_text.py\n"
            "--- a/tests/test_text.py\n+++ b/tests/test_text.py\n"
            "@@ -1,3 +1,3 @@\n"
            'message = """\n'
            "-assert balance > 0\n"
            "+assert balance >= 0\n"
            '"""\n'
        )
        self.assertEqual(self.analyze(diff), [])

    def test_ignores_weakened_assertion_text_inside_javascript_template(self):
        diff = (
            "diff --git a/tests/test_text.test.js b/tests/test_text.test.js\n"
            "--- a/tests/test_text.test.js\n+++ b/tests/test_text.test.js\n"
            "@@ -1,3 +1,3 @@\n"
            "const message = `\n"
            "-assert balance > 0\n"
            "+assert balance >= 0\n"
            "`;\n"
        )
        self.assertEqual(self.analyze(diff), [])

    def test_ignores_weakened_assertion_text_inside_block_comment(self):
        diff = (
            "diff --git a/tests/test_text.test.js b/tests/test_text.test.js\n"
            "--- a/tests/test_text.test.js\n+++ b/tests/test_text.test.js\n"
            "@@ -1,3 +1,3 @@\n"
            "/*\n"
            "-assert balance > 0\n"
            "+assert balance >= 0\n"
            "*/\n"
        )
        self.assertEqual(self.analyze(diff), [])

    def test_reports_removed_javascript_expect_assertion(self):
        diff = (
            "diff --git a/src/payment.test.js b/src/payment.test.js\n"
            "--- a/src/payment.test.js\n+++ b/src/payment.test.js\n"
            "@@ -1 +0,0 @@\n"
            "-    expect(response.status).toBe(200)\n"
        )
        self.assertIn("TIG002", [item.rule_id for item in self.analyze(diff)])

    def test_reports_removed_go_testing_assertion(self):
        diff = (
            "diff --git a/pkg/payment_test.go b/pkg/payment_test.go\n"
            "--- a/pkg/payment_test.go\n+++ b/pkg/payment_test.go\n"
            "@@ -1 +0,0 @@\n"
            '-    t.Errorf("unexpected status: %d", status)\n'
        )
        self.assertIn("TIG002", [item.rule_id for item in self.analyze(diff)])

    def test_reports_removed_rspec_expectation(self):
        diff = (
            "diff --git a/spec/payment_spec.rb b/spec/payment_spec.rb\n"
            "--- a/spec/payment_spec.rb\n+++ b/spec/payment_spec.rb\n"
            "@@ -1 +0,0 @@\n"
            "-    expect(response.status).to eq(200)\n"
        )
        self.assertIn("TIG002", [item.rule_id for item in self.analyze(diff)])

    def test_reports_removed_junit_assertion(self):
        diff = (
            "diff --git a/src/PaymentTest.java b/src/PaymentTest.java\n"
            "--- a/src/PaymentTest.java\n+++ b/src/PaymentTest.java\n"
            "@@ -1 +0,0 @@\n"
            "-    assertEquals(200, response.status());\n"
        )
        self.assertIn("TIG002", [item.rule_id for item in self.analyze(diff)])

    def test_reports_added_skip_marker(self):
        findings = self.analyze(
            "diff --git a/tests/test_a.py b/tests/test_a.py\n"
            "--- a/tests/test_a.py\n+++ b/tests/test_a.py\n"
            "@@ -1,0 +2 @@\n"
            "+@pytest.mark.skip(reason='temporary')\n"
        )
        self.assertIn("TIG003", [finding.rule_id for finding in findings])

    def test_reports_pytest_xfail_marker(self):
        findings = self.analyze(
            "diff --git a/tests/test_a.py b/tests/test_a.py\n"
            "--- a/tests/test_a.py\n+++ b/tests/test_a.py\n"
            "@@ -1,0 +2 @@\n"
            "+@pytest.mark.xfail(reason='known issue')\n"
        )
        self.assertIn("TIG005", [finding.rule_id for finding in findings])

    def test_reports_pytest_xfail_call(self):
        findings = self.analyze(
            "diff --git a/tests/test_a.py b/tests/test_a.py\n"
            "--- a/tests/test_a.py\n+++ b/tests/test_a.py\n"
            "@@ -1,0 +2 @@\n"
            "+    pytest.xfail('known issue')\n"
        )
        self.assertIn("TIG005", [finding.rule_id for finding in findings])

    def test_reports_unittest_expected_failure_decorator(self):
        findings = self.analyze(
            "diff --git a/tests/test_a.py b/tests/test_a.py\n"
            "--- a/tests/test_a.py\n+++ b/tests/test_a.py\n"
            "@@ -1,0 +2 @@\n"
            "+@unittest.expectedFailure\n"
        )
        self.assertIn("TIG005", [finding.rule_id for finding in findings])

    def test_reports_jest_expected_failure_modifier(self):
        for call in ("test", "it"):
            with self.subTest(call=call):
                marker = call + ".fail" + "ing("
                diff = (
                    "diff --git a/src/payment.test.js b/src/payment.test.js\n"
                    "--- a/src/payment.test.js\n+++ b/src/payment.test.js\n"
                    "@@ -1,0 +2 @@\n"
                    "+" + marker + "'known regression', () => {})\n"
                )
                self.assertIn("TIG005", [item.rule_id for item in self.analyze(diff)])

    def test_ignores_test_skip_signal_inside_string_literal(self):
        diff = (
            "diff --git a/src/payment.test.js b/src/payment.test.js\n"
            "--- a/src/payment.test.js\n+++ b/src/payment.test.js\n"
            "@@ -1,0 +2 @@\n"
            '+    const documentation = "Use test.skip(\'reason\') to disable a test";\n'
        )
        self.assertEqual(self.analyze(diff), [])

    def test_ignores_assertion_signal_inside_string_literal(self):
        diff = (
            "diff --git a/tests/test_payment.py b/tests/test_payment.py\n"
            "--- a/tests/test_payment.py\n+++ b/tests/test_payment.py\n"
            "@@ -1 +0,0 @@\n"
            '-    message = "assert response.status_code == 200"\n'
        )
        self.assertEqual(self.analyze(diff), [])

    def test_still_detects_skip_call_with_quoted_reason(self):
        diff = (
            "diff --git a/src/payment.test.js b/src/payment.test.js\n"
            "--- a/src/payment.test.js\n+++ b/src/payment.test.js\n"
            "@@ -1,0 +2 @@\n"
            '+    test.skip("temporarily unavailable", () => {});\n'
        )
        self.assertIn("TIG003", [item.rule_id for item in self.analyze(diff)])

    def test_ignores_removed_assertion_in_python_comment(self):
        commented = "# " + "ass" + "ert amount > 0"
        diff = (
            "diff --git a/tests/test_payment.py b/tests/test_payment.py\n"
            "--- a/tests/test_payment.py\n+++ b/tests/test_payment.py\n"
            "@@ -1 +0,0 @@\n"
            f"-{commented}\n"
        )
        self.assertEqual(self.analyze(diff), [])

    def test_ignores_added_skip_call_in_javascript_comment(self):
        commented = "// " + "test" + ".skip('temporarily disabled')"
        diff = (
            "diff --git a/src/payment.test.js b/src/payment.test.js\n"
            "--- a/src/payment.test.js\n+++ b/src/payment.test.js\n"
            "@@ -1,0 +2 @@\n"
            f"+{commented}\n"
        )
        self.assertEqual(self.analyze(diff), [])

    def test_ignores_added_rust_ignore_attribute_in_comment(self):
        commented = "// #[" + "ignore]"
        diff = (
            "diff --git a/tests/payment_test.rs b/tests/payment_test.rs\n"
            "--- a/tests/payment_test.rs\n+++ b/tests/payment_test.rs\n"
            "@@ -1,0 +2 @@\n"
            f"+{commented}\n"
        )
        self.assertEqual(self.analyze(diff), [])


    def test_reports_assertion_on_rust_pointer_assignment_line(self):
        diff = (
            "diff --git a/tests/payment_test.rs b/tests/payment_test.rs\n"
            "--- a/tests/payment_test.rs\n+++ b/tests/payment_test.rs\n"
            "@@ -1 +0,0 @@\n"
            "-*ptr = assert!(condition);\n"
        )
        self.assertIn("TIG002", [item.rule_id for item in self.analyze(diff)])

    def test_ignores_assertion_removal_in_production_module(self):
        findings = self.analyze(
            "diff --git a/src/payment.py b/src/payment.py\n"
            "--- a/src/payment.py\n+++ b/src/payment.py\n"
            "@@ -1 +0,0 @@\n"
            "-    assert amount > 0\n"
        )
        self.assertEqual(findings, [])

    def test_ignores_skip_call_in_production_module(self):
        findings = self.analyze(
            "diff --git a/app/runner.js b/app/runner.js\n"
            "--- a/app/runner.js\n+++ b/app/runner.js\n"
            "@@ -1,0 +2 @@\n"
            "+test.skip('not a test file')\n"
        )
        self.assertEqual(findings, [])

    def test_ignores_xfail_marker_in_production_module(self):
        findings = self.analyze(
            "diff --git a/src/payment.py b/src/payment.py\n"
            "--- a/src/payment.py\n+++ b/src/payment.py\n"
            "@@ -1,0 +2 @@\n"
            "+@pytest.mark.xfail\n"
        )
        self.assertEqual(findings, [])

    def test_recognizes_conventional_test_filenames(self):
        paths = (
            "test_payment.py", "payment_test.py", "payment.test.ts",
            "payment.spec.tsx", "spec/payment_spec.rb",
            "packages/api/__tests__/payment.js", "pkg/foo_test.go",
            "src/PaymentTest.php", "src/PaymentTest.java", "src/worker.test.mjs",
            "src/worker.spec.cts",
        )
        for path in paths:
            with self.subTest(path=path):
                diff = (
                    f"diff --git a/{path} b/{path}\n"
                    f"--- a/{path}\n+++ b/{path}\n"
                    "@@ -1 +0,0 @@\n"
                    "-    assert amount > 0\n"
                )
                self.assertIn("TIG002", [item.rule_id for item in self.analyze(diff)])

    def test_does_not_treat_similarly_named_production_files_as_tests(self):
        for path in ("src/payment.py", "src/worker.mjs", "src/Payment.php"):
            with self.subTest(path=path):
                diff = (
                    f"diff --git a/{path} b/{path}\n"
                    f"--- a/{path}\n+++ b/{path}\n"
                    "@@ -1 +0,0 @@\n"
                    "-    assert amount > 0\n"
                )
                self.assertEqual(self.analyze(diff), [])


    def test_reports_removed_rust_test_attribute(self):
        diff = (
            "diff --git a/tests/payment_test.rs b/tests/payment_test.rs\n"
            "--- a/tests/payment_test.rs\n+++ b/tests/payment_test.rs\n"
            "@@ -1 +0,0 @@\n"
            "-#[test]\n"
        )
        self.assertIn("TIG001", [item.rule_id for item in self.analyze(diff)])

    def test_reports_removed_rust_assertion_macro(self):
        diff = (
            "diff --git a/tests/payment.rs b/tests/payment.rs\n"
            "--- a/tests/payment.rs\n+++ b/tests/payment.rs\n"
            "@@ -1 +0,0 @@\n"
            "-    assert_eq!(actual, expected);\n"
        )
        self.assertIn("TIG002", [item.rule_id for item in self.analyze(diff)])

    def test_reports_removed_tokio_test_attribute(self):
        diff = (
            "diff --git a/src/payment_test.rs b/src/payment_test.rs\n"
            "--- a/src/payment_test.rs\n+++ b/src/payment_test.rs\n"
            "@@ -1 +0,0 @@\n"
            "-#[tokio::test]\n"
        )
        self.assertIn("TIG001", [item.rule_id for item in self.analyze(diff)])

    def test_ignores_rust_assertion_in_production_module(self):
        diff = (
            "diff --git a/src/payment.rs b/src/payment.rs\n"
            "--- a/src/payment.rs\n+++ b/src/payment.rs\n"
            "@@ -1 +0,0 @@\n"
            "-    assert_eq!(actual, expected);\n"
        )
        self.assertEqual(self.analyze(diff), [])


    def test_reports_removed_xunit_fact_attribute(self):
        diff = (
            "diff --git a/tests/PaymentTests.cs b/tests/PaymentTests.cs\n"
            "--- a/tests/PaymentTests.cs\n+++ b/tests/PaymentTests.cs\n"
            "@@ -1 +0,0 @@\n"
            "-    [Fact]\n"
        )
        self.assertIn("TIG001", [item.rule_id for item in self.analyze(diff)])

    def test_reports_removed_nunit_test_attribute(self):
        diff = (
            "diff --git a/tests/PaymentTests.cs b/tests/PaymentTests.cs\n"
            "--- a/tests/PaymentTests.cs\n+++ b/tests/PaymentTests.cs\n"
            "@@ -1 +0,0 @@\n"
            "-    [Test]\n"
        )
        self.assertIn("TIG001", [item.rule_id for item in self.analyze(diff)])

    def test_reports_removed_csharp_assertion(self):
        diff = (
            "diff --git a/tests/PaymentTests.cs b/tests/PaymentTests.cs\n"
            "--- a/tests/PaymentTests.cs\n+++ b/tests/PaymentTests.cs\n"
            "@@ -1 +0,0 @@\n"
            "-        Assert.Equal(expected, actual);\n"
        )
        self.assertIn("TIG002", [item.rule_id for item in self.analyze(diff)])

    def test_ignores_csharp_assertion_in_non_test_file(self):
        diff = (
            "diff --git a/src/Payment.cs b/src/Payment.cs\n"
            "--- a/src/Payment.cs\n+++ b/src/Payment.cs\n"
            "@@ -1 +0,0 @@\n"
            "-        Assert.Equal(expected, actual);\n"
        )
        self.assertEqual(self.analyze(diff), [])


    def test_reports_removed_junit_kotlin_test_annotation(self):
        diff = (
            "diff --git a/src/PaymentTest.kt b/src/PaymentTest.kt\n"
            "--- a/src/PaymentTest.kt\n+++ b/src/PaymentTest.kt\n"
            "@@ -1 +0,0 @@\n"
            "-    @Test\n"
        )
        self.assertIn("TIG001", [item.rule_id for item in self.analyze(diff)])

    def test_reports_removed_kotlin_parameterized_test_annotation(self):
        diff = (
            "diff --git a/src/PaymentTest.kt b/src/PaymentTest.kt\n"
            "--- a/src/PaymentTest.kt\n+++ b/src/PaymentTest.kt\n"
            "@@ -1 +0,0 @@\n"
            "-    @ParameterizedTest\n"
        )
        self.assertIn("TIG001", [item.rule_id for item in self.analyze(diff)])

    def test_reports_removed_kotlin_assertion(self):
        diff = (
            "diff --git a/src/PaymentTest.kt b/src/PaymentTest.kt\n"
            "--- a/src/PaymentTest.kt\n+++ b/src/PaymentTest.kt\n"
            "@@ -1 +0,0 @@\n"
            "-        assertEquals(expected, actual)\n"
        )
        self.assertIn("TIG002", [item.rule_id for item in self.analyze(diff)])

    def test_ignores_kotlin_assertion_in_non_test_file(self):
        diff = (
            "diff --git a/src/Payment.kt b/src/Payment.kt\n"
            "--- a/src/Payment.kt\n+++ b/src/Payment.kt\n"
            "@@ -1 +0,0 @@\n"
            "-        assertEquals(expected, actual)\n"
        )
        self.assertEqual(self.analyze(diff), [])


    def test_reports_rust_ignore_attribute(self):
        diff = (
            "diff --git a/tests/payment_test.rs b/tests/payment_test.rs\n"
            "--- a/tests/payment_test.rs\n+++ b/tests/payment_test.rs\n"
            "@@ -1,0 +2 @@\n"
            "+#[" + "ignore]\n"
        )
        self.assertIn("TIG003", [item.rule_id for item in self.analyze(diff)])

    def test_reports_rust_ignore_attribute_with_reason(self):
        diff = (
            "diff --git a/tests/payment_test.rs b/tests/payment_test.rs\n"
            "--- a/tests/payment_test.rs\n+++ b/tests/payment_test.rs\n"
            "@@ -1,0 +2 @@\n"
            '+#[' + 'ignore = "requires external service"]' + "\n"
        )
        self.assertIn("TIG003", [item.rule_id for item in self.analyze(diff)])

    def test_reports_javascript_excluded_test_aliases(self):
        for call in ("xit", "xdescribe", "xcontext"):
            with self.subTest(call=call):
                diff = (
                    "diff --git a/src/payment.test.js b/src/payment.test.js\n"
                    "--- a/src/payment.test.js\n+++ b/src/payment.test.js\n"
                    "@@ -1,0 +2 @@\n"
                    f"+{call}('temporarily excluded', () => {{}})\n"
                )
                self.assertIn("TIG003", [item.rule_id for item in self.analyze(diff)])

    def test_reports_xunit_skip_attribute(self):
        diff = (
            "diff --git a/tests/PaymentTests.cs b/tests/PaymentTests.cs\n"
            "--- a/tests/PaymentTests.cs\n+++ b/tests/PaymentTests.cs\n"
            "@@ -1,0 +2 @@\n"
            '+    [Fact('
            'Skip = "temporarily unavailable")]' + "\n"
        )
        self.assertIn("TIG003", [item.rule_id for item in self.analyze(diff)])


    def test_reports_nunit_ignore_attribute(self):
        diff = (
            "diff --git a/tests/PaymentTests.cs b/tests/PaymentTests.cs\n"
            "--- a/tests/PaymentTests.cs\n+++ b/tests/PaymentTests.cs\n"
            "@@ -1,0 +2 @@\n"
            '+' + '    [Ig' + 'nore("temporarily unavailable")]' + "\n"
        )
        self.assertIn("TIG003", [item.rule_id for item in self.analyze(diff)])

    def test_reports_mstest_ignore_attribute(self):
        diff = (
            "diff --git a/tests/PaymentTests.cs b/tests/PaymentTests.cs\n"
            "--- a/tests/PaymentTests.cs\n+++ b/tests/PaymentTests.cs\n"
            "@@ -1,0 +2 @@\n"
            '+' + '    [Ig' + 'nore]' + "\n"
        )
        self.assertIn("TIG003", [item.rule_id for item in self.analyze(diff)])

    def test_reports_junit_disabled_annotation(self):
        diff = (
            "diff --git a/src/PaymentTest.java b/src/PaymentTest.java\n"
            "--- a/src/PaymentTest.java\n+++ b/src/PaymentTest.java\n"
            "@@ -1,0 +2 @@\n"
            '+' + '    @Dis' + 'abled("temporarily unavailable")' + "\n"
        )
        self.assertIn("TIG003", [item.rule_id for item in self.analyze(diff)])

    def test_reports_testng_ignore_annotation(self):
        diff = (
            "diff --git a/src/PaymentTest.java b/src/PaymentTest.java\n"
            "--- a/src/PaymentTest.java\n+++ b/src/PaymentTest.java\n"
            "@@ -1,0 +2 @@\n"
            '+' + '    @Ig' + 'nore' + "\n"
        )
        self.assertIn("TIG003", [item.rule_id for item in self.analyze(diff)])

    def test_reports_removed_pytest_parameterization(self):
        marker = "@pytest.mark." + "parametrize"
        diff = (
            "diff --git a/tests/test_payment.py b/tests/test_payment.py\n"
            "--- a/tests/test_payment.py\n+++ b/tests/test_payment.py\n"
            "@@ -1 +0,0 @@\n"
            f"-{marker}('amount', [10, 20, 30])\n"
        )
        self.assertIn("TIG007", [item.rule_id for item in self.analyze(diff)])

    def test_reports_removed_junit_data_source(self):
        marker = "@Csv" + "Source"
        diff = (
            "diff --git a/src/PaymentTest.java b/src/PaymentTest.java\n"
            "--- a/src/PaymentTest.java\n+++ b/src/PaymentTest.java\n"
            "@@ -1 +0,0 @@\n"
            "-    " + marker + "({\"10\", \"20\"})\n"
        )
        self.assertIn("TIG007", [item.rule_id for item in self.analyze(diff)])

    def test_reports_removed_xunit_inline_data(self):
        marker = "[Inline" + "Data("
        diff = (
            "diff --git a/tests/PaymentTests.cs b/tests/PaymentTests.cs\n"
            "--- a/tests/PaymentTests.cs\n+++ b/tests/PaymentTests.cs\n"
            "@@ -1 +0,0 @@\n"
            "-    " + marker + "10)]\n"
        )
        self.assertIn("TIG007", [item.rule_id for item in self.analyze(diff)])

    def test_reports_removed_nunit_test_case(self):
        diff = (
            "diff --git a/tests/PaymentTests.cs b/tests/PaymentTests.cs\n"
            "--- a/tests/PaymentTests.cs\n+++ b/tests/PaymentTests.cs\n"
            "@@ -1 +0,0 @@\n"
            '-' + '    [Test' + 'Case(10)]' + "\n"
        )
        self.assertIn("TIG007", [item.rule_id for item in self.analyze(diff)])

    def test_reports_removed_nunit_test_case_source(self):
        diff = (
            "diff --git a/tests/PaymentTests.cs b/tests/PaymentTests.cs\n"
            "--- a/tests/PaymentTests.cs\n+++ b/tests/PaymentTests.cs\n"
            "@@ -1 +0,0 @@\n"
            '-' + '    [Test' + 'CaseSource(nameof(Cases))]' + "\n"
        )
        self.assertIn("TIG007", [item.rule_id for item in self.analyze(diff)])

    def test_reports_removed_mstest_data_row(self):
        diff = (
            "diff --git a/tests/PaymentTests.cs b/tests/PaymentTests.cs\n"
            "--- a/tests/PaymentTests.cs\n+++ b/tests/PaymentTests.cs\n"
            "@@ -1 +0,0 @@\n"
            '-' + '    [Data' + 'Row(10)]' + "\n"
        )
        self.assertIn("TIG007", [item.rule_id for item in self.analyze(diff)])

    def test_reports_removed_mstest_dynamic_data(self):
        diff = (
            "diff --git a/tests/PaymentTests.cs b/tests/PaymentTests.cs\n"
            "--- a/tests/PaymentTests.cs\n+++ b/tests/PaymentTests.cs\n"
            "@@ -1 +0,0 @@\n"
            '-' + '    [Dyna' + 'micData(nameof(Cases))]' + "\n"
        )
        self.assertIn("TIG007", [item.rule_id for item in self.analyze(diff)])

    def test_ignores_parameterization_in_non_test_file(self):
        diff = (
            "diff --git a/src/payment.py b/src/payment.py\n"
            "--- a/src/payment.py\n+++ b/src/payment.py\n"
            "@@ -1 +0,0 @@\n"
            "-@pytest.mark." + "parametrize('amount', [10, 20])\n"
        )
        self.assertEqual(self.analyze(diff), [])

    def test_clean_change_has_no_findings(self):
        findings = self.analyze(
            "diff --git a/app.py b/app.py\n"
            "--- a/app.py\n+++ b/app.py\n"
            "@@ -1 +1 @@\n"
            "-return 1\n"
            "+return 2\n"
        )
        self.assertEqual(findings, [])


    def test_php_test_suffix_is_case_sensitive(self):
        diff = (
            "diff --git a/src/PaymentTest.php b/src/PaymentTest.php\n"
            "--- a/src/PaymentTest.php\n+++ b/src/PaymentTest.php\n"
            "@@ -1 +0,0 @@\n"
            "-    assert amount > 0\n"
        )
        self.assertIn("TIG002", [item.rule_id for item in self.analyze(diff)])

    def test_lowercase_java_test_suffix_is_not_assumed(self):
        diff = (
            "diff --git a/src/payment_service.java b/src/payment_service.java\n"
            "--- a/src/payment_service.java\n+++ b/src/payment_service.java\n"
            "@@ -1 +0,0 @@\n"
            "-    assert amount > 0\n"
        )
        self.assertEqual(self.analyze(diff), [])

    def test_lowercase_php_test_suffix_is_not_assumed(self):
        diff = (
            "diff --git a/src/payment_service.php b/src/payment_service.php\n"
            "--- a/src/payment_service.php\n+++ b/src/payment_service.php\n"
            "@@ -1 +0,0 @@\n"
            "-    assert amount > 0\n"
        )
        self.assertEqual(self.analyze(diff), [])

    def test_reports_focused_jest_test(self):
        findings = self.analyze(
            "diff --git a/src/payment.test.js b/src/payment.test.js\n"
            "--- a/src/payment.test.js\n+++ b/src/payment.test.js\n"
            "@@ -1,0 +2 @@\n"
            "+test" + ".only('charges a card', () => {})\n"
        )
        self.assertIn("TIG006", [item.rule_id for item in findings])

    def test_reports_focused_mocha_suite(self):
        findings = self.analyze(
            "diff --git a/tests/payment.spec.ts b/tests/payment.spec.ts\n"
            "--- a/tests/payment.spec.ts\n+++ b/tests/payment.spec.ts\n"
            "@@ -1,0 +2 @@\n"
            "+describe" + ".only('payments', () => {})\n"
        )
        self.assertIn("TIG006", [item.rule_id for item in findings])

    def test_reports_common_focused_test_aliases(self):
        focused_calls = (
            "fit", "fdescribe", "specify.only", "context.only",
            "test.concurrent.only",
        )
        for call in focused_calls:
            with self.subTest(call=call):
                diff = (
                    "diff --git a/src/payment.test.js b/src/payment.test.js\n"
                    "--- a/src/payment.test.js\n+++ b/src/payment.test.js\n"
                    "@@ -1,0 +2 @@\n"
                    f"+{call}('focused case', () => {{}})\n"
                )
                self.assertIn("TIG006", [item.rule_id for item in self.analyze(diff)])

    def test_ignores_focused_modifier_in_production_file(self):
        findings = self.analyze(
            "diff --git a/src/runner.js b/src/runner.js\n"
            "--- a/src/runner.js\n+++ b/src/runner.js\n"
            "@@ -1,0 +2 @@\n"
            "+test" + ".only('not a recognized test file')\n"
        )
        self.assertEqual(findings, [])

    def test_reports_removed_javascript_test_definition(self):
        diff = (
            "diff --git a/src/payment.test.js b/src/payment.test.js\n"
            "--- a/src/payment.test.js\n+++ b/src/payment.test.js\n"
            "@@ -1 +0,0 @@\n"
            "-it" + "('charges a card', () => {})\n"
        )
        self.assertIn("TIG001", [item.rule_id for item in self.analyze(diff)])

    def test_reports_removed_javascript_context_and_specify_aliases(self):
        for call in ("context", "specify"):
            with self.subTest(call=call):
                diff = (
                    "diff --git a/src/payment.test.js b/src/payment.test.js\n"
                    "--- a/src/payment.test.js\n+++ b/src/payment.test.js\n"
                    "@@ -1 +0,0 @@\n"
                    "-" + call + "('payment flow', () => {})\n"
                )
                self.assertIn("TIG001", [item.rule_id for item in self.analyze(diff)])

    def test_reports_removed_rspec_context_group(self):
        diff = (
            "diff --git a/spec/payment_spec.rb b/spec/payment_spec.rb\n"
            "--- a/spec/payment_spec.rb\n+++ b/spec/payment_spec.rb\n"
            "@@ -1 +0,0 @@\n"
            "-context 'payment flow' do\n"
        )
        self.assertIn("TIG001", [item.rule_id for item in self.analyze(diff)])

    def test_reports_removed_go_test_function(self):
        diff = (
            "diff --git a/pkg/payment_test.go b/pkg/payment_test.go\n"
            "--- a/pkg/payment_test.go\n+++ b/pkg/payment_test.go\n"
            "@@ -1 +0,0 @@\n"
            "-func TestPayment(t *testing.T) {}\n"
        )
        self.assertIn("TIG001", [item.rule_id for item in self.analyze(diff)])

    def test_reports_removed_ruby_spec_definition(self):
        diff = (
            "diff --git a/spec/payment_spec.rb b/spec/payment_spec.rb\n"
            "--- a/spec/payment_spec.rb\n+++ b/spec/payment_spec.rb\n"
            "@@ -1 +0,0 @@\n"
            "-it 'charges a card' do\n"
        )
        self.assertIn("TIG001", [item.rule_id for item in self.analyze(diff)])

    def test_reports_rspec_pending_example(self):
        diff = (
            "diff --git a/spec/payment_spec.rb b/spec/payment_spec.rb\n"
            "--- a/spec/payment_spec.rb\n+++ b/spec/payment_spec.rb\n"
            "@@ -1,0 +2 @@\n"
            "+    pen" + "ding('waiting for gateway fix')\n"
        )
        self.assertIn("TIG003", [item.rule_id for item in self.analyze(diff)])

    def test_reports_ruby_skip_call(self):
        diff = (
            "diff --git a/test/payment_test.rb b/test/payment_test.rb\n"
            "--- a/test/payment_test.rb\n+++ b/test/payment_test.rb\n"
            "@@ -1,0 +2 @@\n"
            "+    sk" + "ip('platform unavailable')\n"
        )
        self.assertIn("TIG003", [item.rule_id for item in self.analyze(diff)])


    def test_reports_phpunit_mark_test_skipped(self):
        diff = (
            "diff --git a/tests/PaymentTest.php b/tests/PaymentTest.php\n"
            "--- a/tests/PaymentTest.php\n+++ b/tests/PaymentTest.php\n"
            "@@ -1,0 +2 @@\n"
            "+        $this->markTest" + "Skipped('database unavailable');\n"
        )
        self.assertIn("TIG003", [item.rule_id for item in self.analyze(diff)])

    def test_ignores_phpunit_skip_call_in_production_file(self):
        diff = (
            "diff --git a/src/Payment.php b/src/Payment.php\n"
            "--- a/src/Payment.php\n+++ b/src/Payment.php\n"
            "@@ -1,0 +2 @@\n"
            "+        $this->markTest" + "Skipped('not a test file');\n"
        )
        self.assertEqual(self.analyze(diff), [])


    def test_ignores_skip_word_in_comment(self):
        diff = (
            "diff --git a/spec/payment_spec.rb b/spec/payment_spec.rb\n"
            "--- a/spec/payment_spec.rb\n+++ b/spec/payment_spec.rb\n"
            "@@ -1,0 +2 @@\n"
            "+    # skip this example when the gateway is offline\n"
        )
        self.assertEqual(self.analyze(diff), [])

    def test_ignores_skip_word_inside_string(self):
        diff = (
            "diff --git a/spec/payment_spec.rb b/spec/payment_spec.rb\n"
            "--- a/spec/payment_spec.rb\n+++ b/spec/payment_spec.rb\n"
            "@@ -1,0 +2 @@\n"
            "+    message = 'skip this step'\n"
        )
        self.assertEqual(self.analyze(diff), [])

    def test_ignores_pending_word_in_variable_name(self):
        diff = (
            "diff --git a/spec/payment_spec.rb b/spec/payment_spec.rb\n"
            "--- a/spec/payment_spec.rb\n+++ b/spec/payment_spec.rb\n"
            "@@ -1,0 +2 @@\n"
            "+    pending_status = 'review'\n"
        )
        self.assertEqual(self.analyze(diff), [])


    def test_recognizes_lowercase_java_test_suffix(self):
        from test_integrity_guard.analyzers import _is_test_path

        self.assertTrue(_is_test_path("src/paymenttest.java"))

    def test_recognizes_lowercase_php_test_suffix(self):
        from test_integrity_guard.analyzers import _is_test_path

        self.assertTrue(_is_test_path("src/paymenttest.php"))


    def test_reports_jest_todo_case(self):
        diff = (
            "diff --git a/src/payment.test.js b/src/payment.test.js\n"
            "--- a/src/payment.test.js\n+++ b/src/payment.test.js\n"
            "@@ -1,0 +2 @@\n"
            "+test" + ".todo('implement refunds')\n"
        )
        self.assertIn("TIG003", [item.rule_id for item in self.analyze(diff)])

    def test_reports_mocha_runtime_skip(self):
        diff = (
            "diff --git a/src/payment.spec.js b/src/payment.spec.js\n"
            "--- a/src/payment.spec.js\n+++ b/src/payment.spec.js\n"
            "@@ -1,0 +2 @@\n"
            "+this" + ".skip()\n"
        )
        self.assertIn("TIG003", [item.rule_id for item in self.analyze(diff)])

    def test_reports_removed_javascript_parameterized_cases(self):
        for call in ("test", "it", "describe"):
            with self.subTest(call=call):
                marker = call + ".ea" + "ch("
                diff = (
                    "diff --git a/src/payment.test.js b/src/payment.test.js\n"
                    "--- a/src/payment.test.js\n+++ b/src/payment.test.js\n"
                    "@@ -1 +0,0 @@\n"
                    "-" + marker + "[[10, 20]])('amount', amount => {})\n"
                )
                self.assertIn("TIG007", [item.rule_id for item in self.analyze(diff)])

    def test_reports_removed_jest_concurrent_parameterized_cases(self):
        for call in ("test", "it"):
            with self.subTest(call=call):
                marker = call + ".concurrent.ea" + "ch("
                diff = (
                    "diff --git a/src/payment.test.js b/src/payment.test.js\n"
                    "--- a/src/payment.test.js\n+++ b/src/payment.test.js\n"
                    "@@ -1 +0,0 @@\n"
                    "-" + marker + "[[10, 20]])('amount', amount => {})\n"
                )
                self.assertIn("TIG007", [item.rule_id for item in self.analyze(diff)])

    def test_ignores_javascript_parameterization_in_production_file(self):
        marker = "test.ea" + "ch("
        diff = (
            "diff --git a/src/payment.js b/src/payment.js\n"
            "--- a/src/payment.js\n+++ b/src/payment.js\n"
            "@@ -1 +0,0 @@\n"
            "-" + marker + "[[10, 20]])('amount', amount => {})\n"
        )
        self.assertEqual(self.analyze(diff), [])

    def test_reports_removed_unittest_subtest_case(self):
        marker = "self." + "subTest("
        diff = (
            "diff --git a/tests/test_payment.py b/tests/test_payment.py\n"
            "--- a/tests/test_payment.py\n+++ b/tests/test_payment.py\n"
            "@@ -1 +0,0 @@\n"
            "-        with " + marker + "amount=10):\n"
        )
        self.assertIn("TIG007", [item.rule_id for item in self.analyze(diff)])

    def test_reports_removed_junit_nested_container(self):
        diff = (
            "diff --git a/src/PaymentTest.java b/src/PaymentTest.java\n"
            "--- a/src/PaymentTest.java\n+++ b/src/PaymentTest.java\n"
            "@@ -1 +0,0 @@\n"
            "-    @Nested\n"
        )
        self.assertIn("TIG001", [item.rule_id for item in self.analyze(diff)])

    def test_reports_removed_kotlin_nested_container(self):
        diff = (
            "diff --git a/src/PaymentTest.kt b/src/PaymentTest.kt\n"
            "--- a/src/PaymentTest.kt\n+++ b/src/PaymentTest.kt\n"
            "@@ -1 +0,0 @@\n"
            "-    @Nested\n"
        )
        self.assertIn("TIG001", [item.rule_id for item in self.analyze(diff)])

    def test_reports_removed_rspec_example_in_spec_directory_without_suffix(self):
        diff = (
            "diff --git a/spec/payment.rb b/spec/payment.rb\n"
            "--- a/spec/payment.rb\n+++ b/spec/payment.rb\n"
            "@@ -1 +0,0 @@\n"
            "-it 'charges a card' do\n"
        )
        self.assertIn("TIG001", [item.rule_id for item in self.analyze(diff)])

    def test_ignores_rspec_like_file_outside_spec_directory(self):
        diff = (
            "diff --git a/src/specification/payment.rb b/src/specification/payment.rb\n"
            "--- a/src/specification/payment.rb\n+++ b/src/specification/payment.rb\n"
            "@@ -1 +0,0 @@\n"
            "-it 'charges a card' do\n"
        )
        self.assertEqual(self.analyze(diff), [])

    def test_reports_removed_rust_rstest_parameter_cases(self):
        for attribute in ("case(10)", "values(10, 20)", "matrix([1, 2])"):
            with self.subTest(attribute=attribute):
                diff = (
                    "diff --git a/tests/payment_test.rs b/tests/payment_test.rs\n"
                    "--- a/tests/payment_test.rs\n+++ b/tests/payment_test.rs\n"
                    "@@ -1 +0,0 @@\n"
                    f"-    #[{attribute}]\n"
                )
                self.assertIn("TIG007", [item.rule_id for item in self.analyze(diff)])

    def test_reports_parameterized_javascript_skip_modifiers(self):
        for call in ("test", "it", "describe"):
            with self.subTest(call=call):
                marker = call + ".skip." + "each("
                diff = (
                    "diff --git a/src/payment.test.js b/src/payment.test.js\n"
                    "--- a/src/payment.test.js\n+++ b/src/payment.test.js\n"
                    "@@ -1,0 +2 @@\n"
                    f"+{marker}[[10, 20]])('amount', amount => {{}})\n"
                )
                self.assertIn("TIG003", [item.rule_id for item in self.analyze(diff)])



    def test_reports_go_testing_skip_calls(self):
        for method in ("Skip", "Skipf", "SkipNow"):
            with self.subTest(method=method):
                call = "t." + method + "("
                diff = (
                    "diff --git a/pkg/payment_test.go b/pkg/payment_test.go\n"
                    "--- a/pkg/payment_test.go\n+++ b/pkg/payment_test.go\n"
                    "@@ -1,0 +2 @@\n"
                    "+    " + call + '"temporarily unavailable")\n'
                )
                self.assertIn("TIG003", [item.rule_id for item in self.analyze(diff)])

    def test_does_not_match_similarly_named_go_methods(self):
        diff = (
            "diff --git a/pkg/payment_test.go b/pkg/payment_test.go\n"
            "--- a/pkg/payment_test.go\n+++ b/pkg/payment_test.go\n"
            "@@ -1,0 +2 @@\n"
            "+    tracker.Skipped()\n"
        )
        self.assertEqual(self.analyze(diff), [])


    def test_reports_disabled_testng_annotation(self):
        for annotation in ("@Test(enabled = false)", "@Test( enabled=false, groups = {'slow'} )"):
            with self.subTest(annotation=annotation):
                diff = (
                    "diff --git a/src/PaymentTest.java b/src/PaymentTest.java\n"
                    "--- a/src/PaymentTest.java\n+++ b/src/PaymentTest.java\n"
                    "@@ -1,0 +2 @@\n"
                    "+    " + annotation + "\n"
                )
                self.assertIn("TIG003", [item.rule_id for item in self.analyze(diff)])

    def test_does_not_flag_enabled_testng_annotation(self):
        diff = (
            "diff --git a/src/PaymentTest.java b/src/PaymentTest.java\n"
            "--- a/src/PaymentTest.java\n+++ b/src/PaymentTest.java\n"
            "@@ -1,0 +2 @@\n"
            "+    @Test(enabled = true)\n"
        )
        self.assertEqual(self.analyze(diff), [])


    def test_reports_vitest_skip_if_declarations(self):
        for call in ("test", "it", "describe"):
            with self.subTest(call=call):
                modifier = call + ".skip" + "If(shouldSkip)("
                diff = (
                    "diff --git a/src/payment.test.ts b/src/payment.test.ts\n"
                    "--- a/src/payment.test.ts\n+++ b/src/payment.test.ts\n"
                    "@@ -1,0 +2 @@\n"
                    "+" + modifier + "'payment', () => {})\n"
                )
                self.assertIn("TIG003", [item.rule_id for item in self.analyze(diff)])

    def test_ignores_skip_if_like_identifier(self):
        diff = (
            "diff --git a/src/payment.test.ts b/src/payment.test.ts\n"
            "--- a/src/payment.test.ts\n+++ b/src/payment.test.ts\n"
            "@@ -1,0 +2 @@\n"
            "+const skipIfEnabled = true;\n"
        )
        self.assertEqual(self.analyze(diff), [])



    def test_does_not_flag_skip_assignment_as_test_skip(self):
        for path, statement in (
            ("tests/test_payment.py", "skip = False"),
            ("src/payment.test.js", "skip = false;"),
            ("test/payment_test.rb", "skip = false"),
            ("spec/payment_spec.rb", "pending = false"),
        ):
            with self.subTest(path=path, statement=statement):
                diff = (
                    f"diff --git a/{path} b/{path}\n"
                    f"--- a/{path}\n+++ b/{path}\n"
                    "@@ -1,0 +2 @@\n"
                    f"+    {statement}\n"
                )
                self.assertEqual(self.analyze(diff), [])

    def test_reports_rspec_pending_call(self):
        diff = (
            "diff --git a/spec/payment_spec.rb b/spec/payment_spec.rb\n"
            "--- a/spec/payment_spec.rb\n+++ b/spec/payment_spec.rb\n"
            "@@ -1,0 +2 @@\n"
            "+    pending 'waiting for gateway fix'\n"
        )
        self.assertIn("TIG003", [item.rule_id for item in self.analyze(diff)])



    def test_kotlin_test_path_requires_a_test_suffix_boundary(self):
        from test_integrity_guard.analyzers import _is_test_path

        self.assertTrue(_is_test_path("src/PaymentTest.kt"))
        self.assertTrue(_is_test_path("src/PaymentTests.kt"))
        self.assertTrue(_is_test_path("src/test.kt"))
        self.assertFalse(_is_test_path("src/Contest.kt"))

    def test_csharp_singular_test_file_name_is_recognized(self):
        from test_integrity_guard.analyzers import _is_test_path

        self.assertTrue(_is_test_path("src/PaymentTest.cs"))
        self.assertTrue(_is_test_path("src/PaymentTests.cs"))
        self.assertFalse(_is_test_path("src/Contest.cs"))



    def test_ignores_skip_marker_inside_rust_raw_string(self):
        diff = (
            "diff --git a/tests/payment_test.rs b/tests/payment_test.rs\n"
            "--- a/tests/payment_test.rs\n+++ b/tests/payment_test.rs\n"
            "@@ -1,0 +2 @@\n"
            '+    let docs = r#"#[ignore]"#;\n'
        )
        self.assertEqual(self.analyze(diff), [])

    def test_ignores_skip_marker_inside_multiline_rust_raw_string(self):
        diff = (
            "diff --git a/tests/payment_test.rs b/tests/payment_test.rs\n"
            "--- a/tests/payment_test.rs\n+++ b/tests/payment_test.rs\n"
            "@@ -1,0 +3 @@\n"
            '+    let docs = r##"\n'
            '+        #[ignore]\n'
            '+    "##;\n'
        )
        self.assertEqual(self.analyze(diff), [])

    def test_ignores_regex_literal_after_if_condition(self):
        diff = (
            "diff --git a/src/payment.test.js b/src/payment.test.js\n"
            "--- a/src/payment.test.js\n+++ b/src/payment.test.js\n"
            "@@ -1,0 +2 @@\n"
            "+    if (enabled) /test\\\\.skip\\\\(/.test(value);\n"
        )
        self.assertEqual(self.analyze(diff), [])

    def test_ignores_regex_literal_after_else_keyword(self):
        diff = (
            "diff --git a/src/payment.test.js b/src/payment.test.js\n"
            "--- a/src/payment.test.js\n+++ b/src/payment.test.js\n"
            "@@ -1,0 +2 @@\n"
            "+    else /test\\\\.skip\\\\(/.test(value);\n"
        )
        self.assertEqual(self.analyze(diff), [])

    def test_detects_real_skip_after_regex_in_control_statement(self):
        diff = (
            "diff --git a/src/payment.test.js b/src/payment.test.js\n"
            "--- a/src/payment.test.js\n+++ b/src/payment.test.js\n"
            "@@ -1,0 +2,2 @@\n"
            "+    if (enabled) /test\\\\.skip\\\\(/.test(value);\n"
            "+    test.skip('temporarily disabled');\n"
        )
        self.assertEqual([item.rule_id for item in self.analyze(diff)], ["TIG003"])

    def test_ignores_skip_signal_inside_javascript_regex_literal(self):
        diff = (
            "diff --git a/src/payment.test.js b/src/payment.test.js\n"
            "--- a/src/payment.test.js\n+++ b/src/payment.test.js\n"
            "@@ -1,0 +2 @@\n"
            "+    const pattern = /test\\.skip\\(/;\n"
        )
        self.assertEqual(self.analyze(diff), [])

    def test_detects_skip_call_after_javascript_regex_literal(self):
        diff = (
            "diff --git a/src/payment.test.js b/src/payment.test.js\n"
            "--- a/src/payment.test.js\n+++ b/src/payment.test.js\n"
            "@@ -1,0 +2,2 @@\n"
            "+    const pattern = /[a-z\\/]test\\.skip\\(/gi;\n"
            "+    test.skip('temporarily disabled');\n"
        )
        self.assertEqual([item.rule_id for item in self.analyze(diff)], ["TIG003"])

    def test_detects_skip_call_inside_python_fstring_expression(self):
        diff = (
            "diff --git a/tests/test_payment.py b/tests/test_payment.py\n"
            "--- a/tests/test_payment.py\n+++ b/tests/test_payment.py\n"
            "@@ -1,0 +2 @@\n"
            '+    message = f"{pytest.skip()}"\n'
        )
        self.assertEqual([item.rule_id for item in self.analyze(diff)], ["TIG003"])

    def test_ignores_skip_text_in_escaped_python_fstring_braces(self):
        diff = (
            "diff --git a/tests/test_payment.py b/tests/test_payment.py\n"
            "--- a/tests/test_payment.py\n+++ b/tests/test_payment.py\n"
            "@@ -1,0 +2 @@\n"
            '+    message = f"{{pytest.skip()}}"\n'
        )
        self.assertEqual(self.analyze(diff), [])

    def test_ignores_skip_signal_inside_csharp_raw_string_with_long_delimiter(self):
        diff = (
            "diff --git a/tests/PaymentTests.cs b/tests/PaymentTests.cs\n"
            "--- a/tests/PaymentTests.cs\n+++ b/tests/PaymentTests.cs\n"
            "@@ -1,0 +2 @@\n"
            '+    var docs = """"contains """ marker and test.skip()"""";\n'
        )
        self.assertEqual(self.analyze(diff), [])

    def test_ignores_skip_signal_inside_multiline_csharp_raw_string(self):
        diff = (
            "diff --git a/tests/PaymentTests.cs b/tests/PaymentTests.cs\n"
            "--- a/tests/PaymentTests.cs\n+++ b/tests/PaymentTests.cs\n"
            "@@ -1,0 +4 @@\n"
            '+    var docs = """"\n'
            '+        test.skip()\n'
            '+    """";\n'
        )
        self.assertEqual(self.analyze(diff), [])

    def test_reports_removed_additional_kotest_matchers(self):
        for assertion in (
            "result shouldBeGreaterThan 0",
            "result shouldBeLessThanOrEqualTo 10",
            "items shouldContainExactly listOf(1, 2)",
            "value shouldHaveLength 8",
            "shouldThrowExactly<IllegalStateException> { operation() }",
            "shouldThrowAny { operation() }",
        ):
            with self.subTest(assertion=assertion):
                diff = (
                    "diff --git a/tests/PaymentTest.kt b/tests/PaymentTest.kt\n"
                    "--- a/tests/PaymentTest.kt\n+++ b/tests/PaymentTest.kt\n"
                    "@@ -1 +0,0 @@\n"
                    f"-    {assertion}\n"
                )
                self.assertIn("TIG002", [item.rule_id for item in self.analyze(diff)])

    def test_phpunit_test_attribute_removal_is_detected(self):
        diff = (
            "diff --git a/tests/PaymentTest.php b/tests/PaymentTest.php\n"
            "--- a/tests/PaymentTest.php\n+++ b/tests/PaymentTest.php\n"
            "@@ -1 +0,0 @@\n"
            "-#[Test]\n"
        )
        findings = analyze_diff(parse_unified_diff(diff))
        self.assertEqual([item.rule_id for item in findings], ["TIG001"])
        self.assertEqual(findings[0].evidence, "#[Test]")


if __name__ == "__main__":
    unittest.main()
