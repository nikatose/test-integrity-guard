import unittest

from test_integrity_guard.analyzers import find_moved_out_tests, with_severity
from test_integrity_guard.models import Finding


def rename(old, new):
    return f"diff --git a/{old} b/{new}\nsimilarity index 100%\nrename from {old}\nrename to {new}\n"


class SeverityAndMoveTests(unittest.TestCase):
    def test_skip_is_error_and_removed_assertion_is_warning(self):
        findings = [Finding(rule, "warning", "test_a.py", 1, "m", "e") for rule in ("TIG003", "TIG002")]
        self.assertEqual([f.severity for f in with_severity(findings)], ["error", "warning"])

    def test_move_out_of_tests_is_reported(self):
        findings = find_moved_out_tests(rename("tests/test_a.py", "helper.py"))
        self.assertEqual([(f.rule_id, f.severity) for f in findings], [("TIG001", "error")])

    def test_move_between_test_paths_is_clean(self):
        self.assertEqual(find_moved_out_tests(rename("tests/test_a.py", "tests/unit/test_a.py")), [])


if __name__ == "__main__":
    unittest.main()
