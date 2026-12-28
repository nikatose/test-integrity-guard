"""Owner-approved default-mode migration without weakening explicit Strict."""
import io
import json
import os
import re
import subprocess
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

from test_integrity_guard.cli import main

ROOT = Path(__file__).resolve().parents[1]
YELLOW = (
    "diff --git a/tests/test_amount.py b/tests/test_amount.py\n"
    "--- a/tests/test_amount.py\n+++ b/tests/test_amount.py\n"
    "@@ -1,3 +1,2 @@\n def test_amount():\n"
    "-    assert amount == expected\n     assert status == 'ok'\n"
)
RED = (
    "diff --git a/tests/test_amount.py b/tests/test_amount.py\n"
    "--- a/tests/test_amount.py\n+++ b/tests/test_amount.py\n"
    "@@ -1,2 +1,2 @@\n def test_amount():\n"
    "-    assert amount > 5\n+    assert amount >= 5\n"
)


class DefaultModeTests(unittest.TestCase):
    def scan(self, diff, *opts):
        out = io.StringIO()
        with patch("sys.stdin", io.StringIO(diff)), redirect_stdout(out):
            rc = main(["--format", "json", *opts])
        return rc, json.loads(out.getvalue())

    def test_default_matches_quiet_on_warning_and_red(self):
        for diff, code, severity in ((YELLOW, 0, "warning"), (RED, 1, "error")):
            with self.subTest(code=code):
                result = self.scan(diff)
                self.assertEqual(result, self.scan(diff, "--mode", "quiet"))
                self.assertEqual(result[0], code)
                self.assertEqual(result[1]["summary"]["by_severity"], {severity: 1})
                self.assertEqual(self.scan(diff, "--mode", "strict")[0], 1)

    def test_legacy_explicit_threshold_selects_strict(self):
        for threshold in ("warning", "error", "none"):
            with self.subTest(threshold=threshold):
                self.assertEqual(self.scan(RED, "--fail-on", threshold),
                                 self.scan(RED, "--mode", "strict", "--fail-on", threshold))
        self.assertEqual(self.scan(RED, "--mode", "quiet", "--fail-on", "none")[0], 1)
        self.assertEqual(self.scan(YELLOW, "--fail-on", "warning")[0], 1)

    def test_action_defaults_and_actual_shell_command(self):
        action = (ROOT / "action.yml").read_text()
        mode = re.search(r"(?m)^  mode:\n(?:    [^\n]*\n)*?    default: (\w+)", action).group(1)
        threshold = re.search(r"(?m)^  fail-on:\n(?:    [^\n]*\n)*?    default: (\w+)", action).group(1)
        self.assertEqual(mode, "quiet")
        self.assertEqual(threshold, "error")  # preserve action threshold compatibility
        script = "\n".join(line[8:] for line in action.split("      run: |\n", 1)[1].splitlines())
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            env = dict(os.environ, GIT_AUTHOR_NAME="TIG test", GIT_AUTHOR_EMAIL="tig@example.invalid",
                       GIT_COMMITTER_NAME="TIG test", GIT_COMMITTER_EMAIL="tig@example.invalid")

            def git(*args):
                return subprocess.run(["git", *args], cwd=root, env=env, check=True,
                                      capture_output=True, text=True).stdout.strip()

            git("init", "-q")
            path = root / "tests/test_amount.py"
            path.parent.mkdir()
            path.write_text("def test_amount():\n    assert amount == expected\n    assert status == 'ok'\n")
            git("add", ".")
            git("commit", "-qm", "baseline")
            base = git("rev-parse", "HEAD")
            path.write_text("def test_amount():\n    assert status == 'ok'\n")
            git("add", ".")
            git("commit", "-qm", "changed check")

            def action_scan(selected, fail_on):
                return subprocess.run(["bash", "-c", script], cwd=root,
                                      env=dict(env, BASE=base, MODE=selected, FAIL_ON=fail_on,
                                               SCANNER=str(ROOT / "src")),
                                      capture_output=True, text=True)

            quiet = action_scan(mode, threshold)
            strict = action_scan("strict", "warning")
            self.assertEqual(quiet.returncode, 0, quiet.stderr)
            self.assertEqual(strict.returncode, 1, strict.stderr)
            self.assertIn("::warning", quiet.stdout)
            self.assertIn("TIG002", quiet.stdout)
            path.write_text("def test_amount():\n    pass\n")
            git("add", ".")
            git("commit", "-qm", "remove last check")
            red = action_scan(mode, threshold)
            self.assertEqual(red.returncode, 1, red.stderr)
            self.assertIn("::error", red.stdout)
