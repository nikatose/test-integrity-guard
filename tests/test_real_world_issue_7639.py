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


class RequestsIssue7639BaselineTests(unittest.TestCase):
    def test_records_current_tig002_false_positive_for_exception_refactor(self):
        diff = FIXTURE.read_text(encoding="utf-8")
        # Known baseline limitation: this refactor strengthens the test by
        # requiring the exception, but the line-based rule sees a removed assert.
        # The regression fix now recognizes the refactor and avoids that warning.
        findings = analyze_diff(parse_unified_diff(diff))
        self.assertEqual(findings, [])

    def test_exception_type_mismatch_keeps_tig002_warning(self):
        diff = FIXTURE.read_text(encoding="utf-8").replace(
            "except Timeout as exc:", "except ValueError as exc:"
        )
        findings = analyze_diff(parse_unified_diff(diff))
        self.assertEqual([item.rule_id for item in findings], ["TIG002"])

    def test_missing_replacement_assertion_keeps_tig002_warning(self):
        diff = FIXTURE.read_text(encoding="utf-8").replace(
            '+    assert "timed out" in str(excinfo.value)\n', ""
        )
        findings = analyze_diff(parse_unified_diff(diff))
        self.assertEqual([item.rule_id for item in findings], ["TIG002"])
