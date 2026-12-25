"""Changes limited to pytest's trailing report-summary option preserve tests."""
import unittest

from test_integrity_guard.analyzers import analyze_diff
from test_integrity_guard.diff_parser import parse_unified_diff
from test_move_identity import patch


class CIPytestReportingTests(unittest.TestCase):
    def scan(self, old, new):
        diff = patch(".github/workflows/checks.yml",
                     ["jobs:", "  checks:", "    steps:", "      - run: " + old],
                     ["jobs:", "  checks:", "    steps:", "      - run: " + new])
        return [f for f in analyze_diff(parse_unified_diff(diff)) if f.rule_id == "TIG008"]

    def test_added_reporting_flag_is_clean(self):
        self.assertEqual(self.scan("python -m pytest -q --timeout 60",
                                   "python -m pytest -q --timeout 60 -rs"), [])

    def test_changed_summary_option_is_clean(self):
        self.assertEqual(self.scan("pytest -q -rf", "pytest -q -r A"), [])

    def test_removed_reporting_flag_is_clean(self):
        self.assertEqual(self.scan("python3 -m pytest tests/unit -r fE",
                                   "python3 -m pytest tests/unit"), [])

    def test_filtering_change_still_reports(self):
        self.assertTrue(self.scan("pytest -q -rs", "pytest -q -k smoke -rs"))

    def test_failure_suppression_still_reports(self):
        self.assertTrue(self.scan("pytest -q -rs", "pytest -q -rs || true"))

    def test_report_like_positional_argument_is_not_normalized(self):
        self.assertTrue(self.scan("pytest -- -rs", "pytest --"))

    def test_other_runner_is_not_normalized(self):
        self.assertTrue(self.scan("npm test -rs", "npm test"))

    def test_compound_command_not_inferred_equivalent(self):
        self.assertTrue(self.scan("pytest -q && echo ready", "pytest -q && echo -rs"))
