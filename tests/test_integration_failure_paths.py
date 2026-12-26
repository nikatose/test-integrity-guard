"""Exercise entry points and error paths without real credentials or a Claude host."""
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

from test_integrity_guard import claude_hook, install, pr_review

ROOT = Path(__file__).resolve().parents[1]
SHA = "a" * 40
EVENT = {"hook_event_name": "Stop", "cwd": str(ROOT), "session_id": "synthetic",
         "stop_hook_active": False}


class HookErrorTests(unittest.TestCase):
    def test_oversized_and_deep_stop_payload_handoff(self):
        for payload in (" " * (claude_hook._INPUT_MAX + 1), "[" * 2000 + "]" * 2000):
            with self.subTest(size=len(payload)):
                out = io.StringIO()
                with patch("sys.stdin", io.StringIO(payload)), redirect_stdout(out):
                    status = claude_hook.main([])
                self.assertEqual(status, 0)
                self.assertFalse(json.loads(out.getvalue())["continue"])
                self.assertNotIn("Traceback", out.getvalue())

    def test_missing_project_env_and_relative_event_cwd_are_not_clean(self):
        for event in (EVENT, {**EVENT, "cwd": "."}):
            with patch.dict(os.environ, {"CLAUDE_PROJECT_DIR": ""}):
                result = claude_hook.decide(event, "origin/main", "en")
            self.assertFalse(result["continue"])
            self.assertIn("human review required", result["stopReason"])

    def test_git_timeout_and_oversized_output_require_review(self):
        timeout = subprocess.TimeoutExpired(["git"], 1)
        result = subprocess.CompletedProcess(["git"], 0, stdout=b"x" * 100, stderr=b"")
        with patch.object(claude_hook.subprocess, "run", side_effect=timeout):
            with self.assertRaises(claude_hook.ReviewRequired):
                claude_hook._git(ROOT, "diff")
        with patch.object(claude_hook, "_DIFF_MAX", 50), patch.object(
            claude_hook.subprocess, "run", return_value=result
        ):
            with self.assertRaises(claude_hook.ReviewRequired):
                claude_hook._git(ROOT, "diff")

    def test_invalid_base_is_never_passed_to_git(self):
        with patch.object(claude_hook, "_git_text") as git:
            with self.assertRaises(claude_hook.ReviewRequired):
                claude_hook._working_diff(ROOT, "--output=invalid")
            git.assert_not_called()

    def test_malformed_or_opaque_diff_needs_owner_not_fake_clean(self):
        for diff in ("not a patch", "\x00",
                     "diff --git a/tests/test_a.py b/tests/test_a.py\nBinary files a/tests/test_a.py and b/tests/test_a.py differ\n"):
            with patch.object(claude_hook, "_root", return_value=ROOT), patch.object(
                claude_hook, "_working_diff", return_value=(diff, False)
            ), patch.object(claude_hook, "_claim_retry") as claim:
                r = claude_hook.decide(EVENT, SHA, "ru")
            self.assertFalse(r["continue"])
            self.assertIn("решение владельца", r["stopReason"])
            claim.assert_not_called()


class PrReviewFailureTests(unittest.TestCase):
    @staticmethod
    def payload():
        return {"number": 3, "pull_request": {"base": {"repo": {"full_name": "owner/repo"}, "sha": SHA},
                "head": {"repo": {"full_name": "owner/repo"}, "sha": SHA}, "user": {"login": "owner"}}}

    def run_review(self, payload, diff, token=""):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "event.json"
            path.write_text(json.dumps(payload))
            env = {"GITHUB_EVENT_NAME": "pull_request", "GITHUB_REPOSITORY": "owner/repo",
                   "GITHUB_EVENT_PATH": str(path), "GITHUB_WORKSPACE": str(ROOT), "GITHUB_TOKEN": token}
            output = io.StringIO()
            with patch.dict(os.environ, env, clear=True), redirect_stdout(output), patch.object(
                pr_review, "committed_diff", return_value=diff
            ) as git, patch.object(pr_review, "_request") as api, patch.object(pr_review, "upsert_comment") as post:
                status = pr_review.main([])
            api.assert_not_called()
            post.assert_not_called()
            return status, output.getvalue(), git

    def test_malformed_event_never_touches_git_or_api(self):
        payload = self.payload()
        payload["pull_request"]["head"]["sha"] = "not-immutable"
        status, output, git = self.run_review(payload, "")
        self.assertEqual(status, 2)
        self.assertIn("human review required", output)
        git.assert_not_called()

    def test_invalid_diff_is_not_a_clean_comment(self):
        status, output, git = self.run_review(self.payload(), "not a patch")
        self.assertEqual(status, 2)
        self.assertIn("human review required", output)
        self.assertNotIn("No blocking signals", output)
        git.assert_called_once()

    def test_missing_token_on_same_repo_clean_still_requires_review(self):
        status, output, _ = self.run_review(self.payload(), "")
        self.assertEqual(status, 2)
        self.assertIn("comment token unavailable", output)

    def test_fork_clean_does_not_require_write_token(self):
        payload = self.payload()
        payload["pull_request"]["head"]["repo"]["full_name"] = "fork/repo"
        status, output, _ = self.run_review(payload, "")
        self.assertEqual(status, 0)
        self.assertIn("log-only", output)


class EntrypointTests(unittest.TestCase):
    def test_module_exit_codes_and_json(self):
        from test_integrity_guard import __version__
        proc = subprocess.run([sys.executable, "-m", "test_integrity_guard", "--version"],
                              cwd=ROOT, capture_output=True, text=True, timeout=10)
        self.assertEqual(proc.returncode, 0)
        self.assertIn(__version__, proc.stdout)
        red = (ROOT / "examples/weakened-test.diff").read_text()
        for diff, expected in (("", 0), (red, 1), ("not a patch", 2)):
            proc = subprocess.run([sys.executable, "-m", "test_integrity_guard", "--mode", "quiet", "--format", "json"],
                                  cwd=ROOT, input=diff, capture_output=True, text=True, timeout=10)
            self.assertEqual(proc.returncode, expected)
            self.assertNotIn("Traceback", proc.stderr)
            if expected < 2:
                self.assertEqual(bool(json.loads(proc.stdout)["findings"]), expected == 1)
            else:
                self.assertEqual(proc.stdout, "")

    def test_installer_refuses_symlink_final_target_and_keeps_contents(self):
        with tempfile.TemporaryDirectory() as directory, tempfile.TemporaryDirectory() as outside:
            root = Path(directory).resolve()
            target = Path(outside) / "settings.yml"
            target.write_text("original")
            path = root / ".github/workflows/test-integrity-guard.yml"
            path.parent.mkdir(parents=True)
            path.symlink_to(target)
            out = io.StringIO()
            with patch.object(install, "_project_root", return_value=root), redirect_stdout(out):
                status = install.main(["--target", "ci", "--scanner-ref", SHA, "--apply"])
            self.assertEqual(status, 2)
            self.assertEqual(target.read_text(), "original")
            self.assertTrue(path.is_symlink())


if __name__ == "__main__":
    unittest.main()
