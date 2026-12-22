from pathlib import Path
import unittest

from test_integrity_guard.analyzers import analyze_diff
from test_integrity_guard.diff_parser import parse_unified_diff


FIXTURE = (
    Path(__file__).parent
    / "fixtures"
    / "real_world"
    / "requests-exception-refactor.diff"
)


class RequestsIssue7639RegressionTests(unittest.TestCase):
    def test_records_current_tig002_false_positive_for_exception_refactor(self):
        diff = FIXTURE.read_text(encoding="utf-8")
        diff = diff.replace("except Timeout as exc:", "except ValueError as exc:")
        findings = analyze_diff(parse_unified_diff(diff))

        # Known baseline limitation: this refactor strengthens the test by
        # requiring the exception, but the line-based rule sees a removed assert.
        self.assertEqual([item.rule_id for item in findings], ["TIG002"])

    def test_exception_assertion_moved_into_pytest_raises_is_not_flagged(self):
        diff = FIXTURE.read_text(encoding="utf-8")
        findings = analyze_diff(parse_unified_diff(diff))
        self.assertEqual(findings, [])

    def test_changed_replacement_assertion_keeps_tig002_warning(self):
        diff = FIXTURE.read_text(encoding="utf-8").replace(
            '+    assert "timed out" in str(excinfo.value)\n',
            "+    assert excinfo.value\n",
        )
        findings = analyze_diff(parse_unified_diff(diff))
        self.assertEqual([item.rule_id for item in findings], ["TIG002"])

    def test_missing_replacement_assertion_keeps_tig002_warning(self):
        diff = FIXTURE.read_text(encoding="utf-8").replace(
            '+    assert "timed out" in str(excinfo.value)\n', ""
        )
        findings = analyze_diff(parse_unified_diff(diff))
        self.assertEqual([item.rule_id for item in findings], ["TIG002"])

    def test_mismatched_exception_type_does_not_suppress_tig002(self):
        diff = FIXTURE.read_text(encoding="utf-8").replace(
            "pytest.raises(Timeout)", "pytest.raises(ValueError)"
        )
        findings = analyze_diff(parse_unified_diff(diff))
        self.assertEqual([item.rule_id for item in findings], ["TIG002"])

    def test_same_short_name_from_different_modules_does_not_suppress_tig002(self):
        diff = FIXTURE.read_text(encoding="utf-8")
        diff = diff.replace("except Timeout as exc:", "except network.Timeout as exc:")
        diff = diff.replace("pytest.raises(Timeout)", "pytest.raises(storage.Timeout)")
        findings = analyze_diff(parse_unified_diff(diff))
        self.assertEqual([item.rule_id for item in findings], ["TIG002"])
