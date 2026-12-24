import unittest

from test_integrity_guard.analyzers import analyze_diff
from test_integrity_guard.diff_parser import parse_unified_diff


class PytestModuleSkipTests(unittest.TestCase):
    def analyze(self, diff):
        return analyze_diff(parse_unified_diff(diff))

    def test_reports_module_level_pytest_skip_assignment(self):
        for marker in ("pytest.mark.skip", "pytest.mark.skipif"):
            with self.subTest(marker=marker):
                diff = (
                    "diff --git a/tests/test_payment.py b/tests/test_payment.py\n"
                    "--- a/tests/test_payment.py\n+++ b/tests/test_payment.py\n"
                    "@@ -1,0 +2 @@\n"
                    f"+pytestmark = {marker}(reason='environment unavailable')\n"
                )
                self.assertIn("TIG003", [item.rule_id for item in self.analyze(diff)])

    def test_reports_module_level_skip_inside_pytestmark_list(self):
        diff = (
            "diff --git a/tests/test_payment.py b/tests/test_payment.py\n"
            "--- a/tests/test_payment.py\n+++ b/tests/test_payment.py\n"
            "@@ -1,0 +2 @@\n"
            "+pytestmark = [pytest.mark.skip(reason='environment unavailable')]\n"
        )
        self.assertIn("TIG003", [item.rule_id for item in self.analyze(diff)])

    def test_reports_pytest_importorskip(self):
        diff = (
            "diff --git a/tests/test_payment.py b/tests/test_payment.py\n"
            "--- a/tests/test_payment.py\n+++ b/tests/test_payment.py\n"
            "@@ -1,0 +2 @@\n"
            "+pytest.importorskip('optional_backend')\n"
        )
        self.assertIn("TIG003", [item.rule_id for item in self.analyze(diff)])

    def test_ignores_importorskip_mentioned_in_string(self):
        diff = (
            "diff --git a/tests/test_payment.py b/tests/test_payment.py\n"
            "--- a/tests/test_payment.py\n+++ b/tests/test_payment.py\n"
            "@@ -1,0 +2 @@\n"
            "+message = \"pytest.importorskip('optional_backend')\"\n"
        )
        self.assertEqual(self.analyze(diff), [])

    def test_ignores_pytest_skip_marker_mentioned_in_assignment_string(self):
        diff = (
            "diff --git a/tests/test_payment.py b/tests/test_payment.py\n"
            "--- a/tests/test_payment.py\n+++ b/tests/test_payment.py\n"
            "@@ -1,0 +2 @@\n"
            "+marker_name = 'pytest.mark.skip'\n"
        )
        self.assertEqual(self.analyze(diff), [])



    def test_reports_multiline_pytestmark_list_skip_marker(self):
        diff = (
            "diff --git a/tests/test_payment.py b/tests/test_payment.py\n"
            "--- a/tests/test_payment.py\n+++ b/tests/test_payment.py\n"
            "@@ -1,0 +2,4 @@\n"
            "+pytestmark = [\n"
            "+    pytest.mark.slow,\n"
            "+    pytest.mark.skip(reason='environment unavailable'),\n"
            "+]\n"
        )
        self.assertIn("TIG003", [item.rule_id for item in self.analyze(diff)])


    def test_reports_skip_added_to_existing_multiline_pytestmark_list(self):
        diff = (
            "diff --git a/tests/test_payment.py b/tests/test_payment.py\\n"
            "--- a/tests/test_payment.py\\n+++ b/tests/test_payment.py\\n"
            "@@ -1,3 +1,4 @@\\n"
            " pytestmark = [\\n"
            "     pytest.mark.slow,\\n"
            "+    pytest.mark.skip(reason='environment unavailable'),\\n"
            " ]\\n"
        )
        self.assertIn("TIG003", [item.rule_id for item in self.analyze(diff)])

    def test_ignores_skip_text_in_existing_pytestmark_list_string(self):
        diff = (
            "diff --git a/tests/test_payment.py b/tests/test_payment.py\\n"
            "--- a/tests/test_payment.py\\n+++ b/tests/test_payment.py\\n"
            "@@ -1,3 +1,4 @@\\n"
            " pytestmark = [\\n"
            "     pytest.mark.slow,\\n"
            "+    'pytest.mark.skip',\\n"
            " ]\\n"
        )
        self.assertEqual(self.analyze(diff), [])

if __name__ == "__main__":
    unittest.main()
