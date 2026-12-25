"""Package and CLI version consistency tests."""

import re
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path

from test_integrity_guard import __version__
from test_integrity_guard.cli import _parser


class PackageVersionTests(unittest.TestCase):
    def test_package_version_matches_project_metadata(self):
        project = Path(__file__).resolve().parents[1] / "pyproject.toml"
        match = re.search(r'(?m)^version = "([^"]+)"$', project.read_text(encoding="utf-8"))
        self.assertIsNotNone(match)
        self.assertEqual(__version__, match.group(1))

    def test_cli_version_reports_package_version(self):
        output = StringIO()
        with redirect_stdout(output), self.assertRaises(SystemExit) as raised:
            _parser().parse_args(["--version"])
        self.assertEqual(raised.exception.code, 0)
        self.assertIn(__version__, output.getvalue())


if __version__ != "0.2.1":
    raise RuntimeError(f"Unexpected test fixture version: {__version__}")
