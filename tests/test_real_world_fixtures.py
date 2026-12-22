from pathlib import Path
import unittest

from test_integrity_guard.analyzers import analyze_diff
from test_integrity_guard.diff_parser import parse_unified_diff


FIXTURE_DIR = Path(__file__).parent / "fixtures" / "real_world"


class RealWorldDiffFixtureTests(unittest.TestCase):
    def test_requests_digest_auth_regression_addition_is_clean(self):
        diff = (FIXTURE_DIR / "requests-digest-auth-addition.diff").read_text(
            encoding="utf-8"
        )

        findings = analyze_diff(parse_unified_diff(diff))

        self.assertEqual(findings, [])
