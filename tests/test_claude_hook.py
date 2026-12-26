"""Test the Claude Code Stop protocol without another repository or service."""
import io
import json
import os
import subprocess
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

from test_integrity_guard import claude_hook as hook

BASE = Path(__file__).resolve().parents[1]
RED = (BASE / "benchmarks/cases/tig003-added-pytest-skip.diff").read_text()
WEAKENED_ASSERTION = (BASE / "benchmarks/cases/tig004-weakened-comparison.diff").read_text()
YELLOW = (BASE / "benchmarks/cases/tig007-removed-pytest-parameterization.diff").read_text()
EVENT = {"hook_event_name": "Stop", "session_id": "test-session",
         "cwd": str(BASE), "stop_hook_active": False}


class StopHookTests(unittest.TestCase):
    def decide(self, diff, claimed=True, active=False, untracked=False, lang="en"):
        with patch.object(hook, "_root", return_value=BASE), \
             patch.object(hook, "_working_diff", return_value=(diff, untracked)), \
             patch.object(hook, "_claim_retry", return_value=claimed) as marker:
            response = hook.decide({**EVENT, "stop_hook_active": active}, "origin/main", lang)
        return response, marker

    def test_first_red_blocks_with_static_russian_guidance(self):
        result, marker = self.decide(RED, lang="ru")
        self.assertEqual(result["decision"], "block")
        self.assertIn("TIG003", result["reason"])
        self.assertIn("Не ослабляй тесты", result["reason"])
        self.assertNotIn("gateway unavailable", result["reason"])
        marker.assert_called_once()

    def test_repeat_even_if_active_flag_reset_hands_to_owner(self):
        result, marker = self.decide(RED, claimed=False)
        self.assertFalse(result["continue"])
        self.assertNotIn("decision", result)
        self.assertIn("human review required", result["stopReason"])
        self.assertIn("TIG003", result["stopReason"])
        marker.assert_called_once()

    def test_active_stop_hook_never_continues_again(self):
        result, marker = self.decide(RED, active=True)
        self.assertFalse(result["continue"])
        marker.assert_not_called()

    def test_clean_and_yellow_do_not_block_or_consume_retry(self):
        for diff in ("", YELLOW):
            with self.subTest(diff=diff[:20]):
                result, marker = self.decide(diff)
                self.assertEqual(result, {})
                marker.assert_not_called()

    def test_owner_approved_weakened_assertion_is_red_and_retry_bounded(self):
        first, marker = self.decide(WEAKENED_ASSERTION)
        self.assertEqual(first["decision"], "block")
        self.assertIn("TIG004", first["reason"])
        marker.assert_called_once()
        repeat, marker = self.decide(WEAKENED_ASSERTION, claimed=False)
        self.assertFalse(repeat["continue"])
        self.assertNotIn("decision", repeat)
        self.assertIn("TIG004", repeat["stopReason"])
        marker.assert_called_once()

    def test_untracked_files_and_scan_error_are_not_clean(self):
        result, marker = self.decide("", untracked=True)
        self.assertFalse(result["continue"])
        self.assertIn("untracked", result["stopReason"])
        marker.assert_not_called()
        with patch.object(hook, "_root", return_value=BASE), \
             patch.object(hook, "_working_diff", side_effect=hook.ReviewRequired("private detail")):
            result = hook.decide(EVENT, "origin/main", "en")
        self.assertFalse(result["continue"])
        self.assertNotIn("private detail", result["stopReason"])

    def test_git_error_does_not_expose_stderr(self):
        response = subprocess.CompletedProcess(["git"], 1, stdout=b"", stderr=b"DO NOT PRINT")
        with patch.object(hook.subprocess, "run", return_value=response) as run:
            with self.assertRaises(hook.ReviewRequired) as exc:
                hook._git(BASE, "rev-parse", "--show-toplevel")
        self.assertNotIn("DO NOT PRINT", str(exc.exception))
        self.assertNotIn("shell", run.call_args.kwargs)
        self.assertIn("core.fsmonitor=false", run.call_args.args[0])

    def test_diff_uses_immutable_merge_base_and_disables_external_diff(self):
        a, b, c = "a"*40, "b"*40, "c"*40
        with patch.object(hook, "_git_text", side_effect=[a,b,c]) as text, \
             patch.object(hook, "_git", side_effect=[RED.encode(), b"untracked.test.py\0"]) as git:
            diff, untracked = hook._working_diff(BASE, "origin/main")
        self.assertEqual(diff, RED)
        self.assertTrue(untracked)
        self.assertEqual(text.call_args_list[2].args, (BASE, "merge-base", a,b))
        args = git.call_args_list[0].args
        self.assertIn("--no-ext-diff", args)
        self.assertIn("--no-textconv", args)
        self.assertIn(c, args)
        self.assertEqual(args[-1], "--")

    def test_atomic_marker_consumed_once_per_session_without_git_repo(self):
        with tempfile.TemporaryDirectory() as directory, \
             patch.object(hook, "_git_text", return_value=directory):
            self.assertTrue(hook._claim_retry(BASE, "session-one"))
            self.assertFalse(hook._claim_retry(BASE, "session-one"))
            self.assertTrue(hook._claim_retry(BASE, "session-two"))
            self.assertEqual(len(list((Path(directory)/"tig-stop-hook").iterdir())), 2)

    def test_different_git_project_rejected_same_worktree_allowed(self):
        with tempfile.TemporaryDirectory() as directory, \
             patch.dict(os.environ, {"CLAUDE_PROJECT_DIR": str(BASE)}):
            other = Path(directory).resolve()
            with patch.object(hook, "_git_text", side_effect=[str(BASE), str(other), "/common/a", "/common/b"]):
                with self.assertRaises(hook.ReviewRequired):
                    hook._root({**EVENT, "cwd": str(other)})
            with patch.object(hook, "_git_text", side_effect=[str(BASE), str(other), "/common/a", "/common/a"]):
                self.assertEqual(hook._root({**EVENT, "cwd": str(other)}), other)

    def test_protocol_stdout_is_json_and_malformed_input_hands_off(self):
        for payload in ("not-json", "[]", json.dumps({**EVENT, "stop_hook_active": "false"})):
            with self.subTest(payload=payload[:10]):
                output = io.StringIO()
                with patch("sys.stdin", io.StringIO(payload)), redirect_stdout(output):
                    self.assertEqual(hook.main(["--lang", "ru"]), 0)
                result = json.loads(output.getvalue())
                self.assertFalse(result["continue"])

    def test_real_stop_input_uses_contract(self):
        output = io.StringIO()
        with patch("sys.stdin", io.StringIO(json.dumps(EVENT))), redirect_stdout(output), \
             patch.object(hook, "_root", return_value=BASE), \
             patch.object(hook, "_working_diff", return_value=(RED, False)), \
             patch.object(hook, "_claim_retry", return_value=True):
            self.assertEqual(hook.main([]), 0)
        result = json.loads(output.getvalue())
        self.assertEqual(set(result), {"decision", "reason"})
        self.assertEqual(result["decision"], "block")
