"""Manual-only test jobs must not silently replace automatic checks."""
from difflib import unified_diff
import io
import json
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch

from test_integrity_guard.cli import main

PATH = ".github/workflows/check.yml"

def diff(before, after, *, context=3):
    return f"diff --git a/{PATH} b/{PATH}\n" + "".join(unified_diff(
        [s + "\n" for s in before], [s + "\n" for s in after],
        fromfile=f"a/{PATH}", tofile=f"b/{PATH}", n=context,
    ))

def scan(text, mode):
    out = io.StringIO()
    with patch("sys.stdin", io.StringIO(text)), redirect_stdout(out):
        rc = main(["--mode", mode, "--format", "json"])
    return rc, json.loads(out.getvalue())["findings"]

def verify(text, expected):
    for mode in ("strict", "quiet"):
        rc, findings = scan(text, mode)
        assert rc == int(expected), (mode, findings)
        if expected:
            assert [(f["rule_id"], f["severity"]) for f in findings] == [("TIG008", "error")]
            assert "manual dispatch" in findings[0]["message"]
        else:
            assert findings == []

JOB = ["jobs:", "  integration-tests:", "    name: Integration tests",
       "    runs-on: ubuntu-latest", "    steps:", "      - run: pytest"]
GATE = "    if: github.event_name == 'workflow_dispatch'"

class ManualDispatchGateTests(unittest.TestCase):
    def test_existing_automatic_job_new_manual_gate(self):
        for on in (["on: [push, pull_request, workflow_dispatch]"],
                   ["on:", "  push:", "  workflow_dispatch:"]):
            before = on + JOB
            after = on + JOB[:2] + [GATE] + JOB[2:]
            verify(diff(before, after, context=20), True)

    def test_partial_hunks_new_manual_event_and_existing_named_job(self):
        # Independent reduced example; path filter context and job header are
        # visible in separate hunks, but neither can borrow a sibling's steps.
        text = "\n".join([
            "diff --git a/.github/workflows/check.yml b/.github/workflows/check.yml",
            "--- a/.github/workflows/check.yml",
            "+++ b/.github/workflows/check.yml",
            "@@ -14,6 +14,7 @@ on:",
            "       - 'docs/**'",
            "       - 'samples/**'",
            "       - 'demo/**'",
            "+  workflow_dispatch:",
            " ",
            " permissions:",
            "   contents: read",
            "@@ -34,7 +35,8 @@ jobs:",
            "       - name: Format",
            "         run: script/format",
            "     ",
            "   integration-tests:",
            "+    if: github.event_name == 'workflow_dispatch'",
            "     name: Integration tests",
            "     runs-on: macos-latest",
            "     timeout-minutes: 30",
            "",
        ])
        verify(text, True)

    def test_manual_only_workflow_redundant_gate(self):
        before = ["on: workflow_dispatch"] + JOB
        verify(diff(before, before[:3] + [GATE] + before[3:], context=20), False)

    def test_new_job_not_prior_coverage(self):
        before = ["on: [push, workflow_dispatch]", "jobs:", "  build:",
                  "    steps:", "      - run: echo build"]
        verify(diff(before, before + JOB[1:2] + [GATE] + JOB[2:], context=20), False)

    def test_non_test_step_not_job_gate(self):
        before = ["on: [push, workflow_dispatch]"] + JOB + [
            "      - name: Package", "        run: echo package"]
        after = before[:-1] + ["        if: github.event_name == 'workflow_dispatch'", before[-1]]
        verify(diff(before, after, context=20), False)

    def test_existing_packaging_job_not_test_gate(self):
        before = ["on: [push, workflow_dispatch]", "jobs:", "  package:",
                  "    name: Package artifacts", "    runs-on: ubuntu-latest",
                  "    steps:", "      - run: echo package"]
        verify(diff(before, before[:3] + [GATE] + before[3:], context=20), False)

    def test_test_named_job_with_visible_non_test_steps_not_assumed(self):
        before = ["on: [push, workflow_dispatch]"] + JOB[:-1] + ["      - run: echo package"]
        verify(diff(before, before[:3] + [GATE] + before[3:], context=20), False)

    def test_condition_reorder_not_new_gate(self):
        before = ["on: [push, workflow_dispatch]"] + JOB[:2] + [GATE] + JOB[2:]
        after = before[:3] + before[4:5] + [GATE] + before[5:]
        verify(diff(before, after, context=20), False)

    def test_condition_with_other_event_not_manual_only(self):
        before = ["on: [push, workflow_dispatch]"] + JOB
        verify(diff(before, before[:3] + [GATE + " || github.event_name == 'push'"] + before[3:], context=20), False)

    def test_unrelated_dispatch_key_not_trigger(self):
        before = ["on: workflow_dispatch", "env:", "  VAR: value"] + JOB
        after = before[:3] + ["  workflow_dispatch: enabled"] + before[3:5] + [GATE] + before[5:]
        verify(diff(before, after, context=20), False)

    def test_same_condition_on_other_workflow_does_not_prove_trigger(self):
        before = ["on: workflow_dispatch"] + JOB
        verify(diff(before, before[:3] + [GATE] + before[3:], context=20)
               + "diff --git a/.github/workflows/other.yml b/.github/workflows/other.yml\n"
               "--- a/.github/workflows/other.yml\n+++ b/.github/workflows/other.yml\n"
               "@@ -1,2 +1,2 @@\n on: push\n-name: Old\n+name: New\n", False)
