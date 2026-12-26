import io
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from contextlib import redirect_stdout, redirect_stderr
from unittest.mock import patch

from test_integrity_guard.local_check import main, working_diff

class LocalCheckTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.git("init", "-q")
        self.git("config", "user.name", "TIG demo")
        self.git("config", "user.email", "demo@example.invalid")
        self.file = self.root / "test_total.py"
        self.original = "def test_total():\n    assert 2 + 3 == 5\n"
        self.file.write_text(self.original)
        (self.root / ".gitignore").write_text("ignored/\n")
        self.git("add", ".")
        self.git("commit", "-qm", "baseline")

    def git(self, *args):
        return subprocess.run(["git", "-C", str(self.root), *args], check=True,
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE).stdout

    def check(self, *args, cwd=None):
        out, err = io.StringIO(), io.StringIO()
        with patch("pathlib.Path.cwd", return_value=cwd or self.root), redirect_stdout(out), redirect_stderr(err):
            code = main(["check", "--lang", "ru", *args])
        return code, out.getvalue(), err.getvalue()

    def test_clean_and_new_test(self):
        self.assertEqual(self.check()[0], 0)
        sub = self.root / "sub"
        sub.mkdir()
        (sub / "test_новый файл.py").write_text("def test_new():\n    assert 1 == 1")
        diff, staged = working_diff(sub)
        self.assertIn("new file mode", diff)
        self.assertIn("+    assert 1 == 1", diff)
        self.assertEqual(staged, "")
        result = self.check(cwd=sub)
        self.assertEqual(result[0], 0, result)
        self.assertIn("Подозрительных", result[1])
        self.assertEqual(self.git("diff", "--cached"), b"")

    def test_unstaged_and_staged_removal(self):
        self.file.write_text("def test_total():\n    pass\n")
        self.assertEqual(self.check()[0], 1)
        self.git("add", "test_total.py")
        self.assertEqual(self.check()[0], 1)
        # Worktree restored, staged deletion remains a real risk.
        self.file.write_text(self.original)
        status = self.git("status", "--porcelain")
        rc, out, err = self.check("--format", "json")
        self.assertEqual(rc, 1, err)
        self.assertIn("TIG002", [f["rule_id"] for f in json.loads(out)["findings"]])
        self.assertEqual(status, self.git("status", "--porcelain"))

    def test_new_configuration_is_scanned(self):
        (self.root / "pytest.ini").write_text("[pytest]\naddopts = --ignore=tests\n")
        rc, out, err = self.check("--format", "json")
        self.assertEqual(rc, 1, err)
        self.assertIn("TIG008", [f["rule_id"] for f in json.loads(out)["findings"]])
        diff, _ = working_diff(self.root)
        self.assertIn("+addopts = --ignore=tests", diff)

    def test_untracked_symlink_refuses_clean(self):
        (self.root / "test_link.py").symlink_to(self.file)
        rc, out, err = self.check()
        self.assertEqual(rc, 2)
        self.assertEqual(out, "")
        self.assertIn("ОШИБКА", err)

    def test_ignored_files_are_not_scanned(self):
        (self.root / "ignored").mkdir()
        (self.root / "ignored" / "bad.py").write_bytes(b"\xff")
        self.assertEqual(self.check()[0], 0)

    def test_binary_test_and_invalid_utf8_are_not_clean(self):
        file = self.root / "test_other.py"
        file.write_bytes(b"\x00\x01")
        self.assertEqual(self.check()[0], 2)
        file.write_bytes(b"\xff")
        self.assertEqual(self.check()[0], 2)

    def test_non_git_returns_two(self):
        with tempfile.TemporaryDirectory() as d:
            rc, out, err = self.check(cwd=Path(d))
        self.assertEqual(rc, 2)
        self.assertEqual(out, "")
        self.assertIn("ОШИБКА", err)
