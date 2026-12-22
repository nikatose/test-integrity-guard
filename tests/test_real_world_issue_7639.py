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

        findings = analyze_diff(parse_unified_diff(diff))

        # Known baseline limitation: this refactor strengthens the test by
        # requiring the exception, but the line-based rule sees a removed assert.
        self.assertEqual([item.rule_id for item in findings], ["TIG002"])
