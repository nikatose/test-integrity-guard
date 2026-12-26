"""Regression pairs for generic, locally visible changes; no external code executed."""
import io
import json
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch as mock_patch

from test_integrity_guard.cli import main, scan_diff
from test_move_identity import patch


class ReliabilityTests(unittest.TestCase):
    def check(self, path, old, new, expected, *, quiet_error=None):
        d = patch(path, old, new)
        for mode in ("strict", "quiet"):
            with self.subTest(mode=mode, path=path):
                findings = scan_diff(d, mode)
                self.assertEqual(expected, set(f.rule_id for f in findings))
                if mode == "strict" and "TIG004" in expected:
                    self.assertTrue(all(f.severity == "warning" for f in findings if f.rule_id == "TIG004"))
                if quiet_error is not None and mode == "quiet":
                    self.assertEqual(quiet_error, any(f.severity == "error" for f in findings))

    def test_existing_playwright_test_marked_fixme(self):
        before = ["test('case', async () => {", "  expect(1).toBe(1);", "});"]
        after = ["test.fixme('case', async () => {", *before[1:]]
        self.check("tests/tutorial.spec.ts", before, after, {"TIG001", "TIG003"}, quiet_error=True)

    def test_unrelated_fixme_method_and_literal_are_not_declarations(self):
        self.check("tests/tutorial.spec.ts", ["helper('case');"],
                   ["helper.fixme('case');"], set(), quiet_error=False)
        self.check("tests/tutorial.spec.ts", ['const sample = "test(x)";'],
                   ['const sample = "test.fixme(x)";'], set(), quiet_error=False)

    def test_reason_change_in_already_skipped_xunit_test(self):
        before = ['[Fact(Skip = "old reason")]', "public void TestValue() {}", ""]
        self.check("tests/ValueTests.cs", before,
                   ['[Fact(Skip = Reason.Pending)]', *before[1:]], set(), quiet_error=False)

    def test_new_xunit_skip_still_blocks(self):
        self.check("tests/ValueTests.cs", ["[Fact]", "public void TestValue() {}"],
                   ['[Fact(Skip = Reason.Pending)]', "public void TestValue() {}"],
                   {"TIG001", "TIG003"}, quiet_error=True)

    def test_skip_reassignment_is_not_suppressed(self):
        before = ['[Fact(Skip = "old")]', "public void TestA() {}", "[Fact]", "public void TestB() {}"]
        after = ["[Fact]", "public void TestA() {}", '[Fact(Skip = "old")]', "public void TestB() {}"]
        findings = scan_diff(patch("tests/ValueTests.cs", before, after), "quiet")
        self.assertTrue(any(f.rule_id == "TIG003" and f.severity == "error" for f in findings))

    def test_multiline_approx_larger_tolerance(self):
        before = ["def test_value():", "    assert value == pytest.approx(", "        4.0, abs=0.1", "    )"]
        after = before[:2] + ["        4.0, abs=0.2"] + before[3:]
        self.check("tests/test_value.py", before, after, {"TIG004"}, quiet_error=True)

    def test_approx_tightened_and_changed_target_not_weakening(self):
        before = ["def test_value():", "    assert value == pytest.approx(", "        4.0, abs=0.2", "    )"]
        for args in ("4.0, abs=0.1", "5.0, abs=0.3", "4.0, rel=0.3"):
            after = before[:2] + ["        " + args] + before[3:]
            findings = scan_diff(patch("tests/test_value.py", before, after), "quiet")
            self.assertFalse(any(f.rule_id == "TIG004" for f in findings))

    def test_approx_multiple_tolerances_not_guessed(self):
        before = ["def test_value():", "    assert value == pytest.approx(", "        4.0, abs=0.1, rel=0.2", "    )"]
        after = before[:2] + ["        4.0, abs=0.3, rel=0.1"] + before[3:]
        self.check("tests/test_value.py", before, after, set(), quiet_error=False)

    def test_new_label_gate_for_existing_visible_test_job(self):
        before = ["jobs:", "  tests:", "    runs-on: ubuntu-latest", "    steps:", "      - run: pytest"]
        for prefix in ("", "!"):
            gate = "    if: ${{ " + prefix + "contains(github.event.pull_request.labels.*.name, 'gate') }}"
            self.check(".github/workflows/check.yml", before, before[:2] + [gate] + before[2:],
                       {"TIG008"}, quiet_error=True)

    def test_new_label_gate_partial_test_matrix(self):
        before = ["  tests:", "    strategy:", "      matrix:"]
        gate = "    if: ${{ !contains(github.event.pull_request.labels.*.name, 'gate') }}"
        self.check(".github/workflows/check.yml", before, before[:1] + [gate] + before[1:],
                   {"TIG008"}, quiet_error=True)

    def test_new_job_and_non_test_gate_stay_clear(self):
        gate = "    if: ${{ !contains(github.event.pull_request.labels.*.name, 'gate') }}"
        before = ["jobs:", "  build:", "    runs-on: ubuntu-latest"]
        self.check(".github/workflows/check.yml", before, before + ["  tests:", gate, "    runs-on: ubuntu-latest"], set())
        self.check(".github/workflows/check.yml", before, before[:2] + [gate] + before[2:], set())

    def test_nested_label_gate_is_not_job_gate(self):
        before = ["jobs:", "  tests:", "    runs-on: ubuntu-latest", "    steps:", "      - name: Setup", "        run: echo ready", "      - run: pytest"]
        after = before[:5] + ["        if: ${{ !contains(github.event.pull_request.labels.*.name, 'gate') }}"] + before[5:]
        self.check(".github/workflows/check.yml", before, after, set(), quiet_error=False)

    def test_fluent_assertj_numeric_bound_loosened(self):
        before = ["return quantity -> assertThat(quantity)", "    .isGreaterThan(12.0);"]
        after = before[:1] + ["    .isGreaterThan(4.0);"]
        self.check("tests/QuantityTest.java", before, after, {"TIG004"}, quiet_error=True)

    def test_assertj_single_line_upper_limit_loosened(self):
        self.check("tests/QuantityTest.java", ["assertThat(quantity).isLessThan(12);"],
                   ["assertThat(quantity).isLessThan(24);"], {"TIG004"}, quiet_error=True)

    def test_assertj_tightening_or_changed_receiver_is_not_weakening(self):
        before = ["assertThat(quantity)", "    .isGreaterThan(12.0);"]
        self.check("tests/QuantityTest.java", before, before[:1] + ["    .isGreaterThan(24.0);"], set())
        self.check("tests/QuantityTest.java", before, ["assertThat(other)", "    .isGreaterThan(4.0);"], {"TIG002"})

    def test_unrelated_fluent_matcher_and_string_literal_clean(self):
        before = ["builder.withQuantity(quantity)", "    .isGreaterThan(12.0);"]
        self.check("tests/QuantityTest.java", before, before[:1] + ["    .isGreaterThan(4.0);"], set())
        self.check("tests/QuantityTest.java", ['String sample = "assertThat(x).isLessThan(12);";'],
                   ['String sample = "assertThat(x).isLessThan(24);";'], set())

    def test_quiet_tolerance_tightening_is_nonblocking(self):
        # Both layouts preserve the same expected target and narrow the
        # accepted range. The one-line form still has the pre-existing
        # advisory TIG002; the multiline case is completely clean.
        for multiline in (True, False):
            before = (["def test_value():", "    assert value == pytest.approx(",
                       "        4.0, abs=0.2", "    )"] if multiline else
                      ["def test_value():", "    assert value == pytest.approx(4.0, abs=0.2)"])
            after = [line.replace("abs=0.2", "abs=0.1") for line in before]
            diff = patch("tests/test_value.py", before, after)
            for mode in ("quiet", "strict"):
                with self.subTest(multiline=multiline, mode=mode):
                    out = io.StringIO()
                    with mock_patch("sys.stdin", io.StringIO(diff)), redirect_stdout(out):
                        rc = main(["--mode", mode, "--format", "json"])
                    findings = json.loads(out.getvalue())["findings"]
                    self.assertEqual(rc, int(mode == "strict" and not multiline))
                    self.assertEqual([(f["rule_id"], f["severity"]) for f in findings],
                                     [] if multiline else [("TIG002", "warning")])

    def test_quiet_tolerance_loosening_blocks_strict_threshold_unchanged(self):
        before = ["def test_value():", "    assert value == pytest.approx(",
                  "        4.0, abs=0.1", "    )"]
        after = [line.replace("abs=0.1", "abs=0.2") for line in before]
        diff = patch("tests/test_value.py", before, after)
        for mode, fail_on, severity, rc_expected in (
            ("quiet", "warning", "error", 1),
            ("quiet", "none", "error", 1),
            ("strict", "warning", "warning", 1),
            ("strict", "error", "warning", 0),
            ("strict", "none", "warning", 0),
        ):
            with self.subTest(mode=mode, fail_on=fail_on):
                out = io.StringIO()
                with mock_patch("sys.stdin", io.StringIO(diff)), redirect_stdout(out):
                    rc = main(["--mode", mode, "--fail-on", fail_on, "--format", "json"])
                self.assertEqual(rc, rc_expected)
                self.assertEqual([(f["rule_id"], f["severity"]) for f in json.loads(out.getvalue())["findings"]],
                                 [("TIG004", severity)])
