import unittest

from test_integrity_guard.analyzers import analyze_diff
from test_integrity_guard.diff_parser import parse_unified_diff
from test_integrity_guard.javascript_rules import _EXPECT_START, preserved_await_javascript_assertions


class AwaitExpectAssertionMatchingTests(unittest.TestCase):
    def analyze(self, old, new):
        diff = (
            "diff --git a/tests/payment.test.ts b/tests/payment.test.ts\n"
            "--- a/tests/payment.test.ts\n+++ b/tests/payment.test.ts\n"
            f"@@ -1,{len(old)} +1,{len(new)} @@\n"
            + "".join("-" + line + "\n" for line in old)
            + "".join("+" + line + "\n" for line in new)
        )
        return analyze_diff(parse_unified_diff(diff))

    def test_preserves_multiline_await_expect_when_matcher_and_expected_value_survive(self):
        findings = self.analyze(
            ['  await expect(service.plan(input)).resolves.toEqual({ status: "ready" });'],
            [
                "  await expect(",
                "    service.plan(input, onProgress)",
                '  ).resolves.toEqual({ status: "ready" });',
            ],
        )
        self.assertNotIn("TIG002", [item.rule_id for item in findings])

    def test_changed_expected_value_remains_visible(self):
        findings = self.analyze(
            ['  await expect(service.plan(input)).resolves.toEqual({ status: "ready" });'],
            ['  await expect(service.plan(input)).resolves.toEqual({ status: "failed" });'],
        )
        self.assertIn("TIG002", [item.rule_id for item in findings])

    def test_changed_matcher_remains_visible(self):
        findings = self.analyze(
            ['  await expect(service.plan(input)).resolves.toEqual({ status: "ready" });'],
            ['  await expect(service.plan(input)).resolves.toBeTruthy();'],
        )
        self.assertIn("TIG002", [item.rule_id for item in findings])

    def test_whitespace_inside_expected_string_is_not_normalized(self):
        findings = self.analyze(
            ['  await expect(service.name()).resolves.toBe("a b");'],
            ['  await expect(service.name()).resolves.toBe("ab");'],
        )
        self.assertIn("TIG002", [item.rule_id for item in findings])

    def test_regex_expectations_are_left_unmatched_conservatively(self):
        findings = self.analyze(
            ["  await expect(service.name()).resolves.toMatch(/a b/);"],
            ["  await expect(service.name()).resolves.toMatch(/ab/);"],
        )
        self.assertIn("TIG002", [item.rule_id for item in findings])


    def test_changed_received_expression_to_constant_is_not_preserved(self):
        findings = self.analyze(
            ['  await expect(service.plan(input)).resolves.toEqual({ status: "ready" });'],
            ['  await expect(true).resolves.toEqual({ status: "ready" });'],
        )
        self.assertIn("TIG002", [item.rule_id for item in findings])

    def test_changed_existing_string_argument_is_not_preserved(self):
        findings = self.analyze(
            ['  await expect(service.plan("user")).resolves.toEqual({ status: "ready" });'],
            ['  await expect(service.plan("admin")).resolves.toEqual({ status: "ready" });'],
        )
        self.assertIn("TIG002", [item.rule_id for item in findings])


    def test_helper_pairs_same_suffix_with_appended_call_argument(self):
        old = ['  await expect(service.plan(input)).resolves.toEqual({ status: "ready" });']
        new = [
            "  await expect(",
            "    service.plan(input, onProgress)",
            '  ).resolves.toEqual({ status: "ready" });',
        ]
        diff = (
            "diff --git a/tests/payment.test.ts b/tests/payment.test.ts\n"
            "--- a/tests/payment.test.ts\n+++ b/tests/payment.test.ts\n"
            f"@@ -1,{len(old)} +1,{len(new)} @@\n"
            + "".join("-" + line + "\n" for line in old)
            + "".join("+" + line + "\n" for line in new)
        )
        lines = parse_unified_diff(diff)
        deleted = [item for item in lines if item.kind == "delete"]
        added = [item for item in lines if item.kind == "add"]
        self.assertEqual(len(deleted), 1)
        self.assertEqual(len(added), 3)
        self.assertEqual(deleted[0].path, added[0].path)
        self.assertEqual(deleted[0].hunk_id, added[0].hunk_id)
        self.assertIsNotNone(_EXPECT_START.match(deleted[0].content))
        self.assertIsNotNone(_EXPECT_START.match(added[0].content))
        kept = preserved_await_javascript_assertions(deleted, added, [], lambda item: item.content)
        self.assertEqual(kept, {deleted[0]}, msg=f"deleted={deleted!r}; added={added!r}; kept={kept!r}")


if __name__ == "__main__":
    unittest.main()
