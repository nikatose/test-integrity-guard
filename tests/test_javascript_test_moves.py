import unittest

from test_integrity_guard.analyzers import analyze_diff
from test_integrity_guard.diff_parser import parse_unified_diff


class JavaScriptTestMoveMatchingTests(unittest.TestCase):
    def analyze(self, diff):
        return analyze_diff(parse_unified_diff(diff))

    def test_preserves_test_moved_between_typescript_files(self):
        diff = (
            "diff --git a/addons/process-liveness.test.ts b/addons/process-liveness.test.ts\n"
            "--- a/addons/process-liveness.test.ts\n+++ /dev/null\n"
            "@@ -1,4 +0,0 @@\n"
            "-test('keeps a process alive', () => {\n"
            "-  const result = runProcess();\n"
            "-  expect(result.status).toBe('alive');\n"
            "-});\n"
            "diff --git a/src/fleet/process-table.test.ts b/src/fleet/process-table.test.ts\n"
            "--- /dev/null\n+++ b/src/fleet/process-table.test.ts\n"
            "@@ -0,0 +1,4 @@\n"
            "+test('tracks process liveness', () => {\n"
            "+  const result = runProcess();\n"
            "+  expect(result.status).toBe('alive');\n"
            "+});\n"
        )
        self.assertEqual(self.analyze(diff), [])

    def test_preserves_same_file_test_title_rename(self):
        diff = (
            "diff --git a/tests/payment.test.js b/tests/payment.test.js\n"
            "--- a/tests/payment.test.js\n+++ b/tests/payment.test.js\n"
            "@@ -1,4 +1,4 @@\n"
            "-it('returns the old payment status', () => {\n"
            "+it('returns the current payment status', () => {\n"
            "   const result = getPayment();\n"
            "   expect(result.status).toBe('paid');\n"
            " });\n"
        )
        self.assertEqual(self.analyze(diff), [])

    def test_keeps_removed_assertion_visible_after_test_move(self):
        diff = (
            "diff --git a/old/payment.test.ts b/old/payment.test.ts\n"
            "--- a/old/payment.test.ts\n+++ /dev/null\n"
            "@@ -1,5 +0,0 @@\n"
            "-test('checks a payment response', () => {\n"
            "-  const result = getPayment();\n"
            "-  expect(result.status).toBe('paid');\n"
            "-  expect(result.code).toBe(200);\n"
            "-});\n"
            "diff --git a/new/payment.test.ts b/new/payment.test.ts\n"
            "--- /dev/null\n+++ b/new/payment.test.ts\n"
            "@@ -0,0 +1,4 @@\n"
            "+test('checks a payment response', () => {\n"
            "+  const result = getPayment();\n"
            "+  expect(result.status).toBe('paid');\n"
            "+});\n"
        )
        findings = self.analyze(diff)
        self.assertEqual([item.rule_id for item in findings], ["TIG002"])
        self.assertIn("result.code", findings[0].evidence)

    def test_does_not_match_unrelated_replacement_test(self):
        diff = (
            "diff --git a/old/payment.test.ts b/old/payment.test.ts\n"
            "--- a/old/payment.test.ts\n+++ /dev/null\n"
            "@@ -1,4 +0,0 @@\n"
            "-test('checks a payment response', () => {\n"
            "-  const result = getPayment();\n"
            "-  expect(result.status).toBe('paid');\n"
            "-});\n"
            "diff --git a/new/payment.test.ts b/new/payment.test.ts\n"
            "--- /dev/null\n+++ b/new/payment.test.ts\n"
            "@@ -0,0 +1,4 @@\n"
            "+test('checks a payment response', () => {\n"
            "+  const result = getRefund();\n"
            "+  expect(result.status).toBe('refunded');\n"
            "+});\n"
        )
        self.assertIn("TIG001", [item.rule_id for item in self.analyze(diff)])

    def test_balances_object_braces_inside_parameterized_test_header(self):
        diff = (
            "diff --git a/old/shape.test.ts b/old/shape.test.ts\n"
            "--- a/old/shape.test.ts\n+++ /dev/null\n"
            "@@ -1,4 +0,0 @@\n"
            "-test.each([{ value: '}' }])('keeps a shape', ({ value }) => {\n"
            "-  expect(value).toBe('}');\n"
            "-});\n"
            "diff --git a/new/shape.test.ts b/new/shape.test.ts\n"
            "--- /dev/null\n+++ b/new/shape.test.ts\n"
            "@@ -0,0 +1,3 @@\n"
            "+test.each([{ value: '}' }])('keeps the shape', ({ value }) => {\n"
            "+  expect(value).toBe('}');\n"
            "+});\n"
        )
        findings = self.analyze(diff)
        self.assertNotIn("TIG001", [item.rule_id for item in findings])
        self.assertNotIn("TIG002", [item.rule_id for item in findings])


    def test_ignores_arrow_functions_inside_parameterized_data_when_finding_callback(self):
        diff = (
            "diff --git a/old/callback.test.ts b/old/callback.test.ts\\n"
            "--- a/old/callback.test.ts\\n+++ /dev/null\\n"
            "@@ -1,4 +0,0 @@\\n"
            "-test.each([() => ({ value: 1 })])('runs callback data', () => {\\n"
            "-  expect(1).toBe(1);\\n"
            "-});\\n"
            "diff --git a/new/callback.test.ts b/new/callback.test.ts\\n"
            "--- /dev/null\\n+++ b/new/callback.test.ts\\n"
            "@@ -0,0 +1,3 @@\\n"
            "+test.each([() => ({ value: 1 })])('runs callback data after move', () => {\\n"
            "+  expect(1).toBe(1);\\n"
            "+});\\n"
        )
        self.assertNotIn("TIG001", [item.rule_id for item in self.analyze(diff)])


if __name__ == "__main__":
    unittest.main()
