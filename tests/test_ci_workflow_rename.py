"""Regression tests for workflow path metadata, including hunkless renames."""
import io
import json
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch

from test_integrity_guard.cli import main


def rename_diff(old, new, hunk=""):
    return (
        f"diff --git a/{old} b/{new}\n"
        f"similarity index {'90' if hunk else '100'}%\n"
        f"rename from {old}\n"
        f"rename to {new}\n"
        + hunk
    )


class CIWorkflowRenameTests(unittest.TestCase):
    def scan(self, diff, mode):
        output = io.StringIO()
        with patch("sys.stdin", io.StringIO(diff)), redirect_stdout(output):
            rc = main(["--mode", mode, "--format", "json"])
        return rc, json.loads(output.getvalue())["findings"]

    def assert_blocked(self, diff, old):
        for mode in ("strict", "quiet"):
            with self.subTest(mode=mode):
                rc, findings = self.scan(diff, mode)
                self.assertEqual(rc, 1)
                self.assertIn(("TIG008", old, "error"),
                              [(f["rule_id"], f["path"], f["severity"]) for f in findings])

    def assert_clean(self, diff):
        for mode in ("strict", "quiet"):
            with self.subTest(mode=mode):
                self.assertEqual(self.scan(diff, mode), (0, []))

    def test_pure_rename_disables_ci_workflow(self):
        old = ".github/workflows/ci.yaml"
        self.assert_blocked(rename_diff(old, old + ".disabled"), old)

    def test_rename_with_changes_disables_test_workflow(self):
        old = ".github/workflows/unit-tests.yml"
        new = old + ".disabled"
        hunk = f"--- a/{old}\n+++ b/{new}\n@@ -1 +1,2 @@\n name: Unit\n+# paused\n"
        self.assert_blocked(rename_diff(old, new, hunk), old)

    def test_move_out_of_workflow_directory_disables_regression_workflow(self):
        old = ".github/workflows/regression.yml"
        self.assert_blocked(rename_diff(old, ".github/archive/regression.yml"), old)

    def test_active_workflow_rename_is_clean(self):
        self.assert_clean(rename_diff(".github/workflows/tests.yml",
                                      ".github/workflows/checks.yaml"))

    def test_restore_disabled_workflow_is_clean(self):
        self.assert_clean(rename_diff(".github/workflows/ci.yml.disabled",
                                      ".github/workflows/ci.yml"))

    def test_non_ci_named_workflow_has_no_test_evidence(self):
        self.assert_clean(rename_diff(".github/workflows/publish.yml",
                                      ".github/workflows/publish.yml.disabled"))

    def test_nested_example_is_not_active_workflow(self):
        self.assert_clean(rename_diff("docs/.github/workflows/ci.yml",
                                      "docs/.github/workflows/ci.yml.disabled"))

    def test_unpaired_rename_metadata_cannot_disable_other_file(self):
        diff = ("diff --git a/.github/workflows/ci.yml b/.github/workflows/a.yml\n"
                "rename from .github/workflows/ci.yml\n"
                "diff --git a/docs/a.txt b/docs/b.txt\n"
                "rename to docs/b.txt\n")
        self.assert_clean(diff)

    def test_non_test_name_substring_is_not_evidence(self):
        self.assert_clean(rename_diff(".github/workflows/latest.yaml",
                                      ".github/workflows/latest.yaml.disabled"))
