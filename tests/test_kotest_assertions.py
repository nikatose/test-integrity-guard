import unittest

from test_integrity_guard.analyzers import analyze_diff
from test_integrity_guard.diff_parser import parse_unified_diff


class KotestAssertionTests(unittest.TestCase):
    def analyze(self, line):
        diff = (
            "diff --git a/src/test/kotlin/PaymentSpec.kt b/src/test/kotlin/PaymentSpec.kt\n"
            "--- a/src/test/kotlin/PaymentSpec.kt\n"
            "+++ b/src/test/kotlin/PaymentSpec.kt\n"
            "@@ -1 +0,0 @@\n"
            f"-{line}\n"
        )
        return analyze_diff(parse_unified_diff(diff))

    def test_reports_removed_infix_equality_assertion(self):
        findings = self.analyze("result shouldBe expected")
        self.assertIn("TIG002", [item.rule_id for item in findings])

    def test_reports_removed_exception_assertion(self):
        findings = self.analyze("shouldThrow<IllegalArgumentException> { service.run() }")
        self.assertIn("TIG002", [item.rule_id for item in findings])

    def test_ignores_assertion_name_inside_string(self):
        findings = self.analyze('val docs = "result shouldBe expected"')
        self.assertEqual(findings, [])
