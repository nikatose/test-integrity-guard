import unittest

from test_integrity_guard.analyzers import analyze_diff
from test_integrity_guard.diff_parser import parse_unified_diff
from test_integrity_guard.rust_rules import preserved_rust_parameterization_lines


class RustParameterizationMoveTests(unittest.TestCase):
    def analyze(self, diff):
        return analyze_diff(parse_unified_diff(diff))

    def test_preserves_values_moved_out_of_inline_rust_signature(self):
        diff = (
            "diff --git a/tests/queue.rs b/tests/queue.rs\n"
            "--- a/tests/queue.rs\n+++ b/tests/queue.rs\n"
            "@@ -1,4 +1,6 @@\n"
            " #[rstest]\n"
            "-fn random_changes_with_late_merges(#[values(false, true)] long_keys: bool) {\n"
            "+fn random_changes_with_late_merges(\n"
            "+    #[values(false, true)] long_keys: bool,\n"
            "+) {\n"
            "     assert!(long_keys);\n"
            " }\n"
        )
        findings = self.analyze(diff)
        self.assertNotIn("TIG007", [item.rule_id for item in findings])

    def test_changed_rust_parameter_values_remain_visible(self):
        diff = (
            "diff --git a/tests/queue.rs b/tests/queue.rs\n"
            "--- a/tests/queue.rs\n+++ b/tests/queue.rs\n"
            "@@ -1,3 +1,3 @@\n"
            " #[rstest]\n"
            "-    #[values(0, 1, 2)] seed: u64,\n"
            "+    #[values(0, 1)] seed: u64,\n"
            " fn mixed_ops(seed: u64) {\n"
        )
        self.assertIn("TIG007", [item.rule_id for item in self.analyze(diff)])

    def test_changed_parameter_name_is_not_treated_as_a_move(self):
        diff = (
            "diff --git a/tests/queue.rs b/tests/queue.rs\n"
            "--- a/tests/queue.rs\n+++ b/tests/queue.rs\n"
            "@@ -1,3 +1,3 @@\n"
            " #[rstest]\n"
            "-    #[values(false, true)] enabled: bool,\n"
            "+    #[values(false, true)] disabled: bool,\n"
            " fn mixed_ops(value: bool) {\n"
        )
        self.assertIn("TIG007", [item.rule_id for item in self.analyze(diff)])

    def test_preserves_values_moved_between_rust_test_files(self):
        diff = (
            "diff --git a/tests/old_queue.rs b/tests/old_queue.rs\n"
            "--- a/tests/old_queue.rs\n+++ /dev/null\n"
            "@@ -1,2 +0,0 @@\n"
            "-#[values(0, 1, 2)] seed: u64,\n"
            "-fn mixed_ops(seed: u64) { assert!(seed < 3); }\n"
            "diff --git a/tests/new_queue.rs b/tests/new_queue.rs\n"
            "--- /dev/null\n+++ b/tests/new_queue.rs\n"
            "@@ -0,0 +1,2 @@\n"
            "+#[values(0, 1, 2)] seed: u64,\n"
            "+fn mixed_ops(seed: u64) { assert!(seed < 3); }\n"
        )
        findings = self.analyze(diff)
        self.assertNotIn("TIG007", [item.rule_id for item in findings])

    def test_duplicate_removed_markers_need_duplicate_replacements(self):
        diff = (
            "diff --git a/tests/queue.rs b/tests/queue.rs\n"
            "--- a/tests/queue.rs\n+++ b/tests/queue.rs\n"
            "@@ -1,3 +1,2 @@\n"
            "-#[values(false, true)] enabled: bool,\n"
            "-#[values(false, true)] enabled: bool,\n"
            "+#[values(false, true)] enabled: bool,\n"
            " fn mixed_ops(value: bool) {\n"
        )
        findings = [item for item in self.analyze(diff) if item.rule_id == "TIG007"]
        self.assertEqual(len(findings), 1)


    def test_nested_array_values_are_not_matched_from_truncated_attributes(self):
        diff = (
            "diff --git a/tests/queue.rs b/tests/queue.rs\\n"
            "--- a/tests/queue.rs\\n+++ b/tests/queue.rs\\n"
            "@@ -1,3 +1,3 @@\\n"
            " #[rstest]\\n"
            "-    #[values([1, 2], [3, 4])] pair: (Vec<i32>, Vec<i32>),\\n"
            "+    #[values([1, 2], [3, 5])] pair: (Vec<i32>, Vec<i32>),\\n"
            " fn mixed_ops(pair: (Vec<i32>, Vec<i32>)) {\\n"
        )
        lines = parse_unified_diff(diff)
        deleted = [item for item in lines if item.kind == "delete"]
        added = [item for item in lines if item.kind == "add"]
        self.assertEqual(len(deleted), 1)
        self.assertEqual(len(added), 1)
        self.assertEqual(preserved_rust_parameterization_lines(deleted, added), set())
        self.assertIn("TIG007", [item.rule_id for item in self.analyze(diff)])


if __name__ == "__main__":
    unittest.main()
