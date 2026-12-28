"""Diff-local tests for newly reduced pre-merge coverage."""
import unittest

from test_integrity_guard.cli import scan_diff
from test_move_identity import patch


class CICoverageReductionTests(unittest.TestCase):
    def check(self, old, new, expected, path=".github/workflows/tests.yml"):
        for mode in ("strict", "quiet"):
            with self.subTest(mode=mode):
                findings = scan_diff(patch(path, old, new), mode)
                hits = [f for f in findings if f.rule_id == "TIG008"]
                self.assertEqual(len(hits), bool(expected))
                if expected:
                    self.assertIn(expected, hits[0].message)
                    self.assertEqual(hits[0].severity, "error")
                else:
                    self.assertEqual(findings, [])

    def test_ctest_exclusion(self):
        old = ["    - name: Unit suite", "      run: ctest --output-on-failure"]
        self.check(old, [old[0], old[1] + " ${{ github.event_name == 'pull_request' && '-E slow' || '' }}"],
                   "excludes tests on pull requests")

    def test_ctest_reporting_and_env_control(self):
        old = ["    - name: Unit suite", "      run: ctest --output-on-failure"]
        self.check(old, [old[0], old[1] + " ${{ github.event_name == 'pull_request' && '--verbose' || '' }}"], None)
        old = ["    - name: Unit suite", "      env:", "        run: ctest"]
        self.check(old, [*old[:-1], old[-1] + " ${{ github.event_name == 'pull_request' && '-E slow' || '' }}"], None)

    def test_generated_commit_skip(self):
        old = ["    - name: Update metadata", '      run: git commit -m "update metadata"']
        self.check(old, [old[0], '      run: git commit -m "update metadata [ci skip]"'],
                   "workflow skip directive")

    def test_partial_generated_commit_skip(self):
        old = ['          git add config.json', '          git commit -m "update config"', '          git push origin "$branch"']
        self.check(old, [old[0], '          git commit -m "update config [skip actions]"', old[2]], "workflow skip directive")

    def test_generated_commit_control(self):
        old = ["    - name: Update metadata", '      run: git commit -m "update metadata"']
        self.check(old, [old[0], '      run: git commit -m "update metadata [release]"'], None)
        old = ["    - name: Report", '      run: echo "update metadata"']
        self.check(old, [old[0], '      run: echo "update metadata [skip ci]"'], None)

    def test_mapped_run_output_gate(self):
        old = ["      run_tests: ${{ steps.select.outputs.run_tests }}", "    steps:",
               "      - id: select", "        run: |",
               '          echo "run_tests=true" >> "$GITHUB_OUTPUT"']
        branch = ['          if [[ "$REF" == "generated" ]]; then',
                  '            echo "run_tests=false" >> "$GITHUB_OUTPUT"',
                  '            exit 0', '          fi']
        self.check(old, old[:-1] + branch + old[-1:], "conditional false path")
        # Similar branch with no coverage reduction.
        self.check(old, old[:-1] + [branch[0], '            echo "run_tests=true" >> "$GITHUB_OUTPUT"',
                                   *branch[2:]] + old[-1:], None)
        # Unmapped log-only output is not a known test gate.
        old = ["    steps:", *old[2:]]
        self.check(old, old[:-1] + branch + old[-1:], None)

    def test_pr_matrix_reduction(self):
        old = ["jobs:", "  tests:", "    runs-on: ${{ matrix.os }}", "    strategy:",
               "      matrix:", "        os: [ubuntu-latest, windows-latest]", "    steps:"]
        after = [*old[:5], """        os: ${{ fromJSON(github.event_name == 'pull_request' && '["ubuntu-latest"]' || '["ubuntu-latest","windows-latest"]') }}""", old[-1]]
        self.check(old, after, "loses a platform family")
        # Same family coverage in both branches remains clean.
        after[5] = """        os: ${{ fromJSON(github.event_name == 'pull_request' && '["ubuntu-latest","windows-2025"]' || '["ubuntu-latest","windows-latest"]') }}"""
        self.check(old, after, None)

    def test_partial_pr_matrix_reduction(self):
        old = ["      fail-fast: false", "      matrix:", "        os: [ubuntu-latest, windows-latest]",
               "        version: [1, 2]", "    steps:", "      - uses: actions/checkout@v4"]
        after = [*old[:2], """        os: ${{ fromJSON(github.event_name == 'pull_request' && '["ubuntu-latest"]' || '["ubuntu-latest","windows-latest"]') }}""", *old[3:]]
        self.check(old, after, "loses a platform family")
        self.check(old, after, None, ".github/workflows/package.yml")
