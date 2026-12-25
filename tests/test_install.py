"""Installer preview/creation controls without creating any Git repository."""
import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

from test_integrity_guard import install

SHA = "b"*40


class InstallerTests(unittest.TestCase):
    def test_workflow_is_pr_only_pinned_and_least_privilege(self):
        workflow = install.github_workflow(SHA, "ru")
        self.assertIn("pull_request:", workflow)
        self.assertNotIn("pull_request_target", workflow)
        self.assertIn("contents: read", workflow)
        self.assertIn("pull-requests: write", workflow)
        self.assertNotIn("contents: write", workflow)
        self.assertNotIn("issues: write", workflow)
        self.assertIn("persist-credentials: false", workflow)
        self.assertIn("@"+SHA, workflow)
        self.assertIn("python -I -m test_integrity_guard.pr_review --lang ru", workflow)
        with self.assertRaises(ValueError):
            install.github_workflow("v0.4.0", "en")

    def test_hook_settings_are_structured_args(self):
        command = "/trusted path/tig-claude-hook"
        settings = json.loads(install.claude_settings(command, "origin/main", "ru"))
        h = settings["hooks"]["Stop"][0]["hooks"][0]
        self.assertEqual(h["command"], command)
        self.assertEqual(h["args"], ["--base-ref", "origin/main", "--lang", "ru"])

    def invoke(self, root, *extra):
        text = io.StringIO()
        with patch.object(install, "_project_root", return_value=root), redirect_stdout(text):
            code = install.main(["--target", "ci", "--scanner-ref", SHA, *extra])
        return code, text.getvalue()

    def test_default_preview_writes_nothing(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            code, text = self.invoke(root)
            self.assertEqual(code, 0)
            self.assertIn("Planned new file", text)
            self.assertEqual(list(root.iterdir()), [])

    def test_apply_creates_exclusively_and_repeat_preserves_file(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            code, text = self.invoke(root, "--apply")
            self.assertEqual(code, 0)
            target = root / ".github/workflows/test-integrity-guard.yml"
            self.assertEqual(target.read_text(), install.github_workflow(SHA,"en"))
            original = target.read_bytes()
            code, text = self.invoke(root, "--apply")
            self.assertEqual(code, 2)
            self.assertEqual(target.read_bytes(), original)
            self.assertIn("will not be overwritten", text)

    def test_conflicting_hook_file_prevents_any_writes(self):
        with tempfile.TemporaryDirectory() as directory, tempfile.TemporaryDirectory() as trusted:
            root = Path(directory).resolve()
            executable = Path(trusted) / "tig-claude-hook"
            executable.write_text("not executed")
            executable.chmod(0o700)
            settings = root / ".claude/settings.local.json"
            settings.parent.mkdir()
            settings.write_text('{"existing":true}')
            output = io.StringIO()
            with patch.object(install, "_project_root", return_value=root), redirect_stdout(output):
                code = install.main(["--scanner-ref", SHA, "--hook-command", str(executable), "--apply"])
            self.assertEqual(code, 2)
            self.assertEqual(settings.read_text(), '{"existing":true}')
            self.assertFalse((root/".github").exists())

    def test_symlink_parent_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory, tempfile.TemporaryDirectory() as outside:
            root = Path(directory).resolve()
            (root / ".github").symlink_to(outside, target_is_directory=True)
            code, _ = self.invoke(root, "--apply")
            self.assertEqual(code, 2)
            self.assertEqual(list(Path(outside).iterdir()), [])

    def test_executable_inside_project_is_not_trusted(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            local = root/"tig-claude-hook"
            local.write_text("not executed")
            local.chmod(0o700)
            with self.assertRaises(ValueError):
                install._make_plan(root, "claude", None, "origin/main", "ru", str(local))

    def test_invalid_ref_no_write(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            with patch.object(install, "_project_root", return_value=root), redirect_stdout(io.StringIO()):
                code = install.main(["--target","ci","--scanner-ref","main","--apply"])
            self.assertEqual(code, 2)
            self.assertEqual(list(root.iterdir()), [])
