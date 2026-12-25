"""Literal CI conditions must not silently remove existing test execution."""
import io
import json
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch as mock_patch

from test_integrity_guard.cli import main
from test_move_identity import patch


class CIDisabledConditionTests(unittest.TestCase):
    def scan(self, diff, mode):
        out = io.StringIO()
        with mock_patch("sys.stdin", io.StringIO(diff)), redirect_stdout(out):
            rc = main(["--mode", mode, "--format", "json"])
        return rc, json.loads(out.getvalue())["findings"]

    def check(self, before, after, blocked):
        diff = patch(".github/workflows/check.yml", before, after)
        for mode in ("strict", "quiet"):
            with self.subTest(mode=mode):
                rc, findings = self.scan(diff, mode)
                self.assertEqual(rc, int(blocked))
                if blocked:
                    self.assertIn(("TIG008", "error"), [(f["rule_id"], f["severity"]) for f in findings])
                else:
                    self.assertEqual(findings, [])

    def test_existing_step_disabled(self):
        before = ["jobs:", "  checks:", "    steps:", "      - name: Run unit suite",
                  "        run: pytest -q"]
        self.check(before, before[:-1] + ["        if: false", before[-1]], True)

    def test_existing_job_disabled_by_expression(self):
        before = ["jobs:", "  checks:", "    runs-on: ubuntu-latest", "    steps:",
                  "      - run: npm test"]
        self.check(before, before[:2] + ["    if: ${{ false }} # paused"] + before[2:], True)

    def test_job_condition_replaced_with_false_with_partial_hunk(self):
        before = ["    integration-tests:", "        name: Integration tests",
                  "        if: github.event_name != 'schedule'", "        runs-on: ubuntu-latest",
                  "        steps:"]
        after = before[:2] + ["        if: false"] + before[3:]
        self.check(before, after, True)

    def test_unrelated_step_disabled_is_clean(self):
        before = ["jobs:", "  checks:", "    steps:", "      - name: Unit",
                  "        run: pytest", "      - name: Upload", "        run: echo done"]
        self.check(before, before[:-1] + ["        if: false", before[-1]], False)

    def test_new_disabled_step_has_no_prior_coverage(self):
        before = ["jobs:", "  checks:", "    steps:", "      - run: npm test"]
        self.check(before, before + ["      - name: Experimental", "        if: false",
                                    "        run: npm test -- experimental"], False)

    def test_already_disabled_step_is_clean(self):
        before = ["jobs:", "  checks:", "    steps:", "      - name: Unit",
                  "        if: false", "        run: pytest"]
        self.check(before, before[:4] + ["        if: ${{ false }} # still paused", before[-1]], False)

    def test_dynamic_condition_not_assumed_false(self):
        before = ["jobs:", "  checks:", "    steps:", "      - name: Unit",
                  "        run: pytest"]
        self.check(before, before[:-1] + ["        if: inputs.run_tests", before[-1]], False)

    def test_nested_if_key_is_not_a_job_or_step_condition(self):
        before = ["jobs:", "  checks:", "    steps:", "      - name: Unit",
                  "        run: pytest", "        env:", "          FLAG: value"]
        self.check(before, before + ["          if: false"], False)

    def test_new_disabled_job_has_no_prior_coverage(self):
        before = ["jobs:", "  unit:", "    steps:", "      - run: pytest"]
        self.check(before, before + ["  future-tests:", "    name: Future tests",
                                    "    if: false", "    steps:", "      - run: pytest"], False)

    def test_build_job_with_test_sounding_environment_is_clean(self):
        before = ["jobs:", "  build:", "    name: Build", "    env:", "      run: pytest",
                  "    steps:", "      - run: echo hello"]
        self.check(before, before[:3] + ["    if: false"] + before[3:], False)

    def test_job_name_without_test_execution_evidence_is_not_enough(self):
        before = ["jobs:", "  test-data:", "    name: Generate fixture",
                  "    runs-on: ubuntu-latest", "    steps:", "      - run: echo input"]
        self.check(before, before[:3] + ["    if: false"] + before[3:], False)
