"""GitHub PR summary behavior using only mocked API and existing TIG fixtures."""
import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import Mock, patch

from test_integrity_guard import pr_review as review
from test_integrity_guard.models import Finding

ROOT = Path(__file__).resolve().parents[1]
RED = (ROOT / "benchmarks/cases/tig003-added-pytest-skip.diff").read_text()
A, B, C = "a" * 40, "b" * 40, "c" * 40
REPO = "owner/project"
BODY = review.MARKER + "\nsummary\n"


def event(head_repo=REPO, sender="owner"):
    return {"number": 7, "sender": {"login": sender}, "pull_request": {
        "base": {"repo": {"full_name": REPO}, "sha": A},
        "head": {"repo": {"full_name": head_repo}, "sha": B},
        "user": {"login": "owner"},
    }}


def bot_comment(identifier, body=BODY):
    return {"id": identifier, "body": body, "user": {"login": "github-actions[bot]", "type": "Bot"}}


class PRReviewTests(unittest.TestCase):
    def test_red_first_yellow_short_and_no_raw_evidence(self):
        cases = [
            Finding("TIG002", "warning", "tests/x.py", 1, "warning", "TOP SECRET"),
            Finding("TIG003", "error", "tests/@owner/<script>\nfile.py", 2, "raw", "RAW SECRET"),
        ]
        body = review.summary_markdown(cases, B, "ru")
        self.assertTrue(body.startswith(review.MARKER))
        self.assertLess(body.index("🔴"), body.index("🟡"))
        self.assertIn("TIG003", body)
        self.assertIn("TIG002: 1", body)
        for value in ("TOP SECRET", "RAW SECRET", "@owner", "<script>"):
            self.assertNotIn(value, body)

    def test_red_detail_is_bounded(self):
        red = [Finding("TIG003", "error", "tests/x.py", i, "x", "x") for i in range(30)]
        body = review.summary_markdown(red, B, "en")
        self.assertEqual(body.count("**TIG003**"), 15)
        self.assertIn("additional 15", body)
        self.assertIn("Blocking signals: 30", body)

    def test_create_ignores_human_marker(self):
        human = {"id": 10, "body": BODY, "user": {"login": "owner", "type": "User"}}
        request = Mock(side_effect=[[human], {}])
        result = review.upsert_comment(REPO, 7, BODY, "dummy", request)
        self.assertEqual(result, "created")
        self.assertEqual(request.call_args_list[-1].args[1:3], ("POST", "/repos/owner/project/issues/7/comments"))

    def test_update_existing_bot_comment_instead_of_create(self):
        request = Mock(side_effect=[[bot_comment(12, BODY+"old")], {}])
        self.assertEqual(review.upsert_comment(REPO, 7, BODY, "dummy", request), "updated")
        self.assertEqual(request.call_args_list[-1].args[1:3], ("PATCH", "/repos/owner/project/issues/comments/12"))

    def test_unchanged_is_idempotent(self):
        request = Mock(return_value=[bot_comment(12)])
        self.assertEqual(review.upsert_comment(REPO, 7, BODY, "dummy", request), "unchanged")
        request.assert_called_once()

    def test_duplicate_bot_markers_do_not_create_or_delete(self):
        request = Mock(return_value=[bot_comment(12), bot_comment(13)])
        with self.assertRaises(review.CommentError):
            review.upsert_comment(REPO, 7, BODY, "dummy", request)
        request.assert_called_once()

    def test_pagination_finds_existing_marker(self):
        comments = [{"id": i, "body": "other", "user": {"login": "other"}} for i in range(100)]
        request = Mock(side_effect=[comments, [bot_comment(700)]])
        self.assertEqual(review.upsert_comment(REPO, 7, BODY, "dummy", request), "unchanged")
        self.assertIn("page=2", request.call_args.args[2])

    def test_same_repo_vs_fork_and_bot(self):
        self.assertEqual(review.event_context(event(), REPO), (7, A, B, True))
        self.assertFalse(review.event_context(event("fork/project"), REPO)[3])
        self.assertFalse(review.event_context(event(sender="dependabot[bot]"), REPO)[3])
        with self.assertRaises(review.ReviewRequired):
            review.event_context(event(), "another/project")

    def test_commit_diff_uses_exact_base_and_head_not_working_tree(self):
        with patch.object(review, "_git_text", return_value=C), patch.object(review, "_git", return_value=RED.encode()) as git:
            self.assertEqual(review.committed_diff(ROOT, A,B), RED)
        args = git.call_args.args
        self.assertIn("--no-ext-diff", args)
        self.assertIn("--no-textconv", args)
        self.assertEqual(args[-3:], (C,B,"--"))

    def run_main(self, payload, diff, *, token="not-a-real-token", current=B, error=False):
        with tempfile.TemporaryDirectory() as directory:
            p = Path(directory) / "event.json"
            p.write_text(json.dumps(payload))
            env = {"GITHUB_EVENT_NAME": "pull_request", "GITHUB_REPOSITORY": REPO,
                   "GITHUB_EVENT_PATH": str(p), "GITHUB_WORKSPACE": str(ROOT), "GITHUB_TOKEN": token}
            output = io.StringIO()
            with patch.dict(os.environ, env, clear=True), redirect_stdout(output), \
                 patch.object(review, "committed_diff", return_value=diff) as git, \
                 patch.object(review, "_request", return_value={"head": {"sha": current}}) as req, \
                 patch.object(review, "upsert_comment", side_effect=review.CommentError("permission denied") if error else None, return_value="updated") as post:
                code = review.main(["--lang","en"])
            self.assertNotIn(token, output.getvalue()) if token else None
            return code, output.getvalue(), git, req, post

    def test_fork_red_logs_and_preserves_red_exit_without_api(self):
        code, text, _, req, post = self.run_main(event("fork/project"), RED)
        self.assertEqual(code, 1)
        self.assertIn("Blocking signals: 1", text)
        self.assertIn("log-only", text)
        req.assert_not_called()
        post.assert_not_called()

    def test_same_repo_update_then_red_exit(self):
        code, text, _, req, post = self.run_main(event(), RED)
        self.assertEqual(code, 1)
        self.assertIn("updated", text)
        req.assert_called_once()
        post.assert_called_once()

    def test_stale_run_does_not_overwrite_newer_comment(self):
        code, text, _, req, post = self.run_main(event(), "", current=C)
        self.assertEqual(code, 0)
        self.assertIn("newer PR head", text)
        post.assert_not_called()

    def test_permission_failure_not_silent_on_clean_scan(self):
        code, text, _, req, post = self.run_main(event(), "", error=True)
        self.assertEqual(code, 2)
        self.assertIn("Summary is above", text)

    def test_unsupported_event_does_not_access_git_or_api(self):
        with patch.dict(os.environ, {"GITHUB_EVENT_NAME": "push"}, clear=True), redirect_stdout(io.StringIO()), \
             patch.object(review, "committed_diff") as git, patch.object(review, "upsert_comment") as api:
            self.assertEqual(review.main([]), 2)
        git.assert_not_called()
        api.assert_not_called()
