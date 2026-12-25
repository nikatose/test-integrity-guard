"""Narrow CI gate loss patterns, with conservative clean controls."""
import io
import json
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch as mock_patch

from test_integrity_guard.cli import main
from test_move_identity import patch


class CIGateNarrowingTests(unittest.TestCase):
    def check(self, old, new, blocked, path=".github/workflows/ci.yml"):
        diff = patch(path, old, new)
        for mode in ("strict", "quiet"):
            with self.subTest(mode=mode):
                output = io.StringIO()
                with mock_patch("sys.stdin", io.StringIO(diff)), redirect_stdout(output):
                    result = main(["--mode", mode, "--format", "json"])
                findings = json.loads(output.getvalue())["findings"]
                self.assertEqual(result, int(blocked))
                if blocked:
                    self.assertTrue(any(f["rule_id"] == "TIG008" for f in findings))
                else:
                    self.assertFalse(findings)

    def test_test_dependency_removed_from_existing_job(self):
        before = ["jobs:", "  publish:", "    needs: [build, unit-tests]",
                  "    runs-on: ubuntu-latest"]
        self.check(before, before[:2] + ["    needs: [build]"] + before[3:], True)

    def test_partial_job_dependency_loss(self):
        before = ["  release:", "    needs: integration-tests", "    runs-on: ubuntu-latest"]
        self.check(before, before[:1] + ["    needs: []"] + before[2:], True)

    def test_complete_dependency_line_removed(self):
        before = ["jobs:", "  release:", "    needs: unit-tests", "    runs-on: ubuntu-latest"]
        self.check(before, before[:2] + before[3:], True)

    def test_dynamic_dependency_cannot_be_inferred(self):
        before = ["jobs:", "  release:", "    needs: [build, unit-tests]", "    runs-on: ubuntu-latest"]
        self.check(before, before[:2] + ["    needs: ${{ inputs.required }}"] + before[3:], False)

    def test_dependency_reorder_or_test_replacement_is_clean(self):
        before = ["jobs:", "  release:", "    needs: [build, unit-tests]",
                  "    runs-on: ubuntu-latest"]
        for value in ("[unit-tests, build]", "[build, integration-tests]"):
            self.check(before, before[:2] + ["    needs: " + value] + before[3:], False)

    def test_non_test_dependency_or_nested_key_is_clean(self):
        before = ["jobs:", "  release:", "    needs: [build, package]", "    runs-on: ubuntu-latest",
                  "    env:", "      needs: [unit-tests, build]"]
        self.check(before, before[:2] + ["    needs: [build]"] + before[3:], False)
        self.check(before, before[:-1] + ["      needs: [build]"], False)

    def test_static_os_family_removed_from_existing_test_matrix(self):
        before = ["jobs:", "  tests:", "    strategy:", "      matrix:",
                  "        os: [ubuntu-latest, windows-latest, windows-11-arm]",
                  "    runs-on: ${{ matrix.os }}"]
        self.check(before, before[:4] + ["        os: [ubuntu-latest]"] + before[5:], True)

    def test_partial_test_matrix_os_family_removed(self):
        before = ["  unit-tests:", "    strategy:", "      matrix:",
                  "        os: ['ubuntu-latest', 'macos-14']", "    runs-on: ${{ matrix.os }}"]
        self.check(before, before[:3] + ["        os: ['ubuntu-latest']"] + before[4:], True)

    def test_os_revision_replacement_and_dynamic_matrix_are_clean(self):
        before = ["jobs:", "  tests:", "    strategy:", "      matrix:",
                  "        os: [ubuntu-latest, windows-2022]",
                  "    runs-on: ${{ matrix.os }}"]
        self.check(before, before[:4] + ["        os: [ubuntu-latest, windows-2025]"] + before[5:], False)
        self.check(before, before[:4] + ["        os: ${{ fromJSON(inputs.os) }}"] + before[5:], False)

    def test_non_test_matrix_and_unrelated_axis_are_clean(self):
        before = ["jobs:", "  package:", "    strategy:", "      matrix:",
                  "        os: [ubuntu-latest, windows-latest]", "    runs-on: ${{ matrix.os }}"]
        self.check(before, before[:4] + ["        os: [ubuntu-latest]"] + before[5:], False)
        before = ["jobs:", "  tests:", "    strategy:", "      matrix:", "        live: [true, false]",
                  "    runs-on: ubuntu-latest"]
        self.check(before, before[:4] + ["        live: [false]"] + before[5:], False)

    def test_existing_test_job_gets_additional_required_label(self):
        before = ["jobs:", "  integration-tests:",
                  "    if: ${{ needs.prepare.outputs.enabled == 'true' }}",
                  "    runs-on: ubuntu-latest"]
        after = before[:2] + ["    if: >-", "      ${{",
                             "        needs.prepare.outputs.enabled == 'true' &&",
                             "        contains(github.event.pull_request.labels.*.name, 'run-suite')",
                             "      }}"] + before[3:]
        self.check(before, after, True)

    def test_partial_job_single_line_label_gate(self):
        before = ["  tests:", "    if: ${{ inputs.enabled }}", "    runs-on: ubuntu-latest"]
        self.check(before, before[:1] + [
            "    if: ${{ inputs.enabled && contains(github.event.pull_request.labels.*.name, 'reviewed') }}"]
            + before[2:], True)

    def test_or_condition_and_unrelated_job_are_clean(self):
        before = ["jobs:", "  tests:", "    if: ${{ inputs.enabled }}", "    runs-on: ubuntu-latest"]
        label = "contains(github.event.pull_request.labels.*.name, 'run-suite')"
        self.check(before, before[:2] + ["    if: ${{ inputs.enabled || " + label + " }}"] + before[3:], False)
        before[1] = "  publish:"
        self.check(before, before[:2] + ["    if: ${{ inputs.enabled && " + label + " }}"] + before[3:], False)

    def test_new_test_job_with_label_has_no_lost_coverage(self):
        before = ["jobs:", "  build:", "    runs-on: ubuntu-latest"]
        self.check(before, before + ["  future-tests:", "    runs-on: ubuntu-latest",
            "    if: ${{ inputs.enabled && contains(github.event.pull_request.labels.*.name, 'run-suite') }}"], False)
