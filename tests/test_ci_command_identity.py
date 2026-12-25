import unittest

from test_integrity_guard.analyzers import analyze_diff
from test_integrity_guard.diff_parser import parse_unified_diff
from test_move_identity import patch


class CICommandIdentityTests(unittest.TestCase):
    def scan(self, before, after, path=".github/workflows/ci.yml"):
        return [f for f in analyze_diff(parse_unified_diff(patch(path, before, after)))
                if f.rule_id == "TIG008"]

    def test_command_moved_to_different_job_is_not_assumed_equivalent(self):
        before = ["jobs:", "  unit:", "    steps:", "      - run: pytest",
                  "  experimental:", "    steps:", "      - run: echo ready"]
        after = ["jobs:", "  unit:", "    steps:", "      - run: echo ready",
                 "  experimental:", "    steps:", "      - run: echo ready",
                 "      - run: pytest"]
        self.assertEqual(len(self.scan(before, after)), 1)

    def test_one_added_command_cannot_replace_two_removed_runs(self):
        before = ["jobs:", "  unit:", "    steps:", "      - run: pytest",
                  "      - run: pytest"]
        after = ["jobs:", "  unit:", "    steps:", "      - run: |",
                 "          pytest"]
        self.assertEqual(len(self.scan(before, after)), 1)

    def test_added_matrix_value_is_not_a_replacement_command(self):
        before = ["jobs:", "  unit:", "    strategy:", "      matrix:",
                  "        package:", "          - ruff", "    steps:",
                  "      - run: pytest"]
        after = ["jobs:", "  unit:", "    strategy:", "      matrix:",
                 "        package:", "          - ruff", "          - pytest",
                 "    steps:", "      - run: echo done"]
        self.assertEqual(len(self.scan(before, after)), 1)

    def test_non_command_yaml_fields_are_clean(self):
        before = ["jobs:", "  unit:", "    env:", "      RUNNER_NAME: pytest",
                  "    steps:", "      - name: Run pytest", "        run: echo ready"]
        after = ["jobs:", "  unit:", "    env:", "      RUNNER_NAME: unit",
                 "    steps:", "      - name: Run tests", "        run: echo ready"]
        self.assertEqual(self.scan(before, after), [])

    def test_removed_tool_installation_and_echo_are_not_removed_test_commands(self):
        before = ["jobs:", "  unit:", "    steps:", "      - run: pip install pytest",
                  "      - run: echo pytest", "      - run: pytest"]
        after = ["jobs:", "  unit:", "    steps:", "      - run: pytest"]
        self.assertEqual(self.scan(before, after), [])

    def test_compound_shell_command_still_detected(self):
        before = ["jobs:", "  unit:", "    steps:", "      - run: echo ready && pytest"]
        after = ["jobs:", "  unit:", "    steps:", "      - run: echo ready"]
        self.assertEqual(len(self.scan(before, after)), 1)

    def test_literal_scalar_and_block_reformats_are_clean(self):
        for old, new in [
            (["      - run: pytest"], ["      - run: |", "          pytest"]),
            (["      - run: pytest -q"], ["      - run: 'pytest -q'"]),
        ]:
            with self.subTest(old=old):
                self.assertEqual(self.scan(old, new), [])

    def test_gitlab_script_scalar_to_list_reformat_is_clean(self):
        self.assertEqual(self.scan(
            ["unit:", "  script: pytest"], ["unit:", "  script:", "    - pytest"],
            path=".gitlab-ci.yml",
        ), [])

    def test_gitlab_different_job_is_not_same_command(self):
        before = ["unit:", "  script:", "    - pytest", "experimental:",
                  "  script:", "    - echo ready"]
        after = ["unit:", "  script:", "    - echo ready", "experimental:",
                 "  script:", "    - echo ready", "    - pytest"]
        self.assertEqual(len(self.scan(before, after, ".gitlab-ci.yml")), 1)
