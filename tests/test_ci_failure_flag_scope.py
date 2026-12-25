import unittest

from test_integrity_guard.analyzers import analyze_diff
from test_integrity_guard.diff_parser import parse_unified_diff
from test_move_identity import patch


class CIFailureFlagScopeTests(unittest.TestCase):
    def scan(self, diff):
        return [f for f in analyze_diff(parse_unified_diff(diff)) if f.rule_id == "TIG008"]

    def test_job_level_github_failure_flag_detects_visible_tests(self):
        before = ["jobs:", "  unit:", "    runs-on: ubuntu-latest",
                  "    steps:", "      - run: pytest"]
        after = before[:2] + ["    continue-on-error: true"] + before[2:]
        self.assertEqual(len(self.scan(patch(".github/workflows/ci.yml", before, after))), 1)

    def test_job_level_flag_on_unrelated_build_is_clean(self):
        before = ["jobs:", "  unit:", "    steps:", "      - run: pytest",
                  "  build:", "    steps:", "      - run: npm build"]
        after = before[:5] + ["    continue-on-error: true"] + before[5:]
        self.assertEqual(self.scan(patch(".github/workflows/ci.yml", before, after)), [])

    def test_id_first_step_cannot_inherit_previous_test_step(self):
        before = ["jobs:", "  unit:", "    steps:", "      - name: Tests",
                  "        run: pytest", "      - id: docs", "        run: echo ready"]
        after = before + ["        continue-on-error: true"]
        self.assertEqual(self.scan(patch(".github/workflows/ci.yml", before, after)), [])

    def test_failure_flag_can_be_first_step_key(self):
        before = ["jobs:", "  unit:", "    steps:", "      - run: pytest"]
        after = before[:-1] + ["      - continue-on-error: true", "        run: pytest"]
        self.assertIn("error", [f.severity for f in self.scan(patch(".github/workflows/ci.yml", before, after))])

    def test_yaml_boolean_with_inline_comment_is_detected(self):
        before = ["jobs:", "  unit:", "    steps:", "      - name: Tests", "        run: pytest"]
        after = before + ["        continue-on-error: true # temporary"]
        self.assertEqual(len(self.scan(patch(".github/workflows/ci.yml", before, after))), 1)
        before = ["unit:", "  script:", "    - pytest"]
        after = before + ["  allow_failure: TRUE # temporary"]
        self.assertEqual(len(self.scan(patch(".gitlab-ci.yml", before, after))), 1)

    def test_hunk_gap_cannot_establish_github_step_scope(self):
        diff = (
            "diff --git a/.github/workflows/ci.yml b/.github/workflows/ci.yml\n"
            "--- a/.github/workflows/ci.yml\n+++ b/.github/workflows/ci.yml\n"
            "@@ -10,2 +10,3 @@\n"
            "       - name: Tests\n"
            "         run: pytest\n"
            "+        timeout-minutes: 10\n"
            "@@ -50 +51,2 @@\n"
            "         run: echo ready\n"
            "+        continue-on-error: true\n"
        )
        self.assertEqual(self.scan(diff), [])

    def test_hunk_gap_cannot_establish_gitlab_job_scope(self):
        diff = (
            "diff --git a/.gitlab-ci.yml b/.gitlab-ci.yml\n"
            "--- a/.gitlab-ci.yml\n+++ b/.gitlab-ci.yml\n"
            "@@ -10,3 +10,4 @@\n"
            " unit:\n"
            "   script:\n"
            "     - pytest\n"
            "+  timeout: 10m\n"
            "@@ -50 +51,2 @@\n"
            "     - echo ready\n"
            "+  allow_failure: true\n"
        )
        self.assertEqual(self.scan(diff), [])

    def test_flag_in_nested_env_or_rules_is_not_unconditional_step_or_job_flag(self):
        before = ["jobs:", "  unit:", "    steps:", "      - name: Tests",
                  "        run: pytest", "        env:", "          OTHER: value"]
        after = before + ["          continue-on-error: true"]
        self.assertEqual(self.scan(patch(".github/workflows/ci.yml", before, after)), [])
        before = ["unit:", "  script:", "    - pytest", "  rules:", "    - if: $RUN_EXPERIMENTAL"]
        after = before + ["      allow_failure: true"]
        self.assertEqual(self.scan(patch(".gitlab-ci.yml", before, after)), [])

    def test_install_or_echo_only_step_is_not_a_test_step(self):
        for cmd in ("pip install pytest", "echo pytest"):
            before = ["jobs:", "  build:", "    steps:", "      - name: Setup", "        run: " + cmd]
            after = before + ["        continue-on-error: true"]
            with self.subTest(cmd=cmd):
                self.assertEqual(self.scan(patch(".github/workflows/ci.yml", before, after)), [])

    def test_colon_noop_ignores_test_failure(self):
        before = ["jobs:", "  unit:", "    steps:", "      - run: pytest"]
        after = before[:-1] + ["      - run: pytest || :"]
        findings = self.scan(patch(".github/workflows/ci.yml", before, after))
        self.assertIn("error", [f.severity for f in findings])

    def test_added_quoted_failure_example_is_not_executed(self):
        before = ["jobs:", "  build:", "    steps:", "      - run: echo ready"]
        after = before[:-1] + ["      - run: echo 'pytest || true'"]
        self.assertEqual(self.scan(patch(".github/workflows/ci.yml", before, after)), [])

    def test_job_flag_with_only_nested_env_run_key_is_clean(self):
        before = ["jobs:", "  build:", "    steps:", "      - name: Print",
                  "        env:", "          run: pytest", "        run: echo ready"]
        after = before[:2] + ["    continue-on-error: true"] + before[2:]
        self.assertEqual(self.scan(patch(".github/workflows/ci.yml", before, after)), [])

    def test_gitlab_indentless_script_list_still_detects_allow_failure(self):
        before = ["unit:", "  script:", "  - pytest"]
        after = before + ["  allow_failure: true"]
        self.assertEqual(len(self.scan(patch(".gitlab-ci.yml", before, after))), 1)

    def test_indentless_script_removal_still_detected(self):
        before = ["unit:", "  script:", "  - pytest", "  - echo ready"]
        after = ["unit:", "  script:", "  - echo ready"]
        self.assertEqual(len(self.scan(patch(".gitlab-ci.yml", before, after))), 1)
