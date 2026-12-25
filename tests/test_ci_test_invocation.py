"""CI command and reusable-workflow gate removal regressions."""
import unittest

from test_integrity_guard.analyzers import analyze_diff
from test_integrity_guard.diff_parser import parse_unified_diff
from test_move_identity import patch


class CITestInvocationTests(unittest.TestCase):
    def scan(self, before, after):
        return [f for f in analyze_diff(parse_unified_diff(
            patch(".github/workflows/checks.yml", before, after))) if f.rule_id == "TIG008"]

    def test_direct_dotnet_and_swift_test_commands_removed(self):
        for command in ("dotnet test --no-build", "swift test -v"):
            with self.subTest(command=command):
                before = ["jobs:", "  compile:", "    steps:", "      - run: " + command]
                self.assertEqual(len(self.scan(before, before[:-1])), 1)

    def test_direct_test_script_removed(self):
        for command in ("scripts/test-core.sh --quick", "bash ./scripts/test-ui.sh",
                        'python3 "$GITHUB_WORKSPACE/scripts/test-cli.py"'):
            with self.subTest(command=command):
                before = ["jobs:", "  compile:", "    steps:", "      - run: " + command]
                self.assertEqual(len(self.scan(before, before[:-1])), 1)

    def test_new_test_command_failure_suppression_is_detected(self):
        before = ["jobs:", "  check:", "    steps:", "      - run: dotnet test"]
        after = before[:-1] + ["      - run: dotnet test || true"]
        self.assertIn("error", [f.severity for f in self.scan(before, after)])

    def test_nonexecuted_examples_not_treated_as_commands(self):
        for command in ("echo 'dotnet test'", 'printf "%s" "swift test"',
                        "cat scripts/test-ui.sh", "echo ready && echo dotnet test",
                        'echo "&&" dotnet test', "dotnet test-helper", "bash scripts/setup-test.sh"):
            with self.subTest(command=command):
                before = ["jobs:", "  compile:", "    steps:", "      - run: " + command]
                self.assertEqual(self.scan(before, before[:-1]), [])

    def test_new_command_scalar_reformat_is_clean(self):
        before = ["jobs:", "  checks:", "    steps:", "      - run: dotnet test"]
        after = before[:-1] + ["      - run: 'dotnet test'"]
        self.assertEqual(self.scan(before, after), [])

    def test_reusable_test_job_removed(self):
        before = ["jobs:", "  functional:", "    uses: ./.github/workflows/functional-tests.yml",
                  "  package:", "    runs-on: ubuntu-latest", "    steps:", "      - run: echo ready"]
        self.assertEqual(len(self.scan(before, before[:1] + before[3:])), 1)

    def test_reusable_test_gate_replaced_by_non_test_gate(self):
        before = ["jobs:", "  gate:", "    uses: ./.github/workflows/unit-tests.yml"]
        self.assertEqual(len(self.scan(before, before[:-1] + ["    uses: ./.github/workflows/build.yml"])), 1)

    def test_reusable_test_workflow_updated_in_same_job_is_clean(self):
        before = ["jobs:", "  gate:", "    uses: ./.github/workflows/unit-tests.yml"]
        self.assertEqual(self.scan(before, before[:-1] + ["    uses: ./.github/workflows/new-unit-tests.yaml"]), [])

    def test_reusable_workflow_job_rename_only_is_clean(self):
        before = ["jobs:", "  gate:", "    uses: ./.github/workflows/unit-tests.yml"]
        self.assertEqual(self.scan(before, ["jobs:", "  gate-v2:", before[-1]]), [])

    def test_non_test_reusable_workflow_removed_is_clean(self):
        before = ["jobs:", "  release:", "    uses: ./.github/workflows/publish.yml",
                  "  checks:", "    uses: ./.github/workflows/tests.yml"]
        self.assertEqual(self.scan(before, before[:1] + before[3:]), [])

    def test_step_uses_is_not_reusable_job(self):
        before = ["jobs:", "  build:", "    steps:", "      - uses: ./.github/workflows/unit-tests.yml"]
        self.assertEqual(self.scan(before, before[:-1] + ["      - uses: actions/checkout@v4"]), [])
