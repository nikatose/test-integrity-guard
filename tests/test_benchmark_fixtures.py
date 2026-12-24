import unittest
from pathlib import Path

from test_integrity_guard.diff_parser import has_malformed_hunk

FIXTURES = Path(__file__).resolve().parents[1] / "benchmarks" / "fixtures"


class BenchmarkFixtureTests(unittest.TestCase):
    def test_every_fixture_has_consistent_hunks(self):
        broken = [p.name for p in FIXTURES.glob("*.diff") if has_malformed_hunk(p.read_text())]
        self.assertEqual(broken, [])
