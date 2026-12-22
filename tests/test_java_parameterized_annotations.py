import unittest

from test_integrity_guard.analyzers import analyze_diff
from test_integrity_guard.diff_parser import parse_unified_diff


class JavaParameterizedAnnotationTests(unittest.TestCase):
    def analyze_removed_annotation(self, annotation):
        diff = (
            "diff --git a/src/test/java/PaymentTest.java b/src/test/java/PaymentTest.java\n"
            "--- a/src/test/java/PaymentTest.java\n"
            "+++ b/src/test/java/PaymentTest.java\n"
            "@@ -1 +0,0 @@\n"
            f"-{annotation}\n"
        )
        return analyze_diff(parse_unified_diff(diff))

    def test_removed_parameterized_test_annotation_is_tig007(self):
        findings = self.analyze_removed_annotation("@ParameterizedTest")
        self.assertEqual([item.rule_id for item in findings], ["TIG007"])

    def test_removed_repeated_test_annotation_is_tig007(self):
        findings = self.analyze_removed_annotation("@RepeatedTest(5)")
        self.assertEqual([item.rule_id for item in findings], ["TIG007"])


if __name__ == "__main__":
    unittest.main()
