"""Regression tests for recognized skip forms and test-file boundaries."""
import io
import json
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch as mock_patch

from test_integrity_guard.cli import main
from test_move_identity import patch


class SkipScopeRecoveryTests(unittest.TestCase):
    def check(self, path, before, after, expected):
        diff = patch(path, before, after)
        for mode in ("strict", "quiet"):
            with self.subTest(mode=mode, path=path):
                out = io.StringIO()
                with mock_patch("sys.stdin", io.StringIO(diff)), redirect_stdout(out):
                    rc = main(["--mode", mode, "--format", "json"])
                skips = [f for f in json.loads(out.getvalue())["findings"] if f["rule_id"] == "TIG003"]
                self.assertEqual(len(skips), expected)
                if expected:
                    self.assertEqual(rc, 1)
                    self.assertTrue(all(f["severity"] == "error" for f in skips))

    def test_rust_conditional_ignore_on_test(self):
        before = ["#[test]", "fn checks_balance() {", "    assert_eq!(balance(), 7);", "}"]
        after = before[:1] + ["#[cfg_attr(miri, ignore)]"] + before[1:]
        self.check("crate/tests/balance.rs", before, after, 1)

    def test_rust_nested_condition_and_reason(self):
        before = ["#[tokio::test]", "async fn checks_order() {", "    assert!(ordered());", "}"]
        after = ['#[cfg_attr(any(miri, feature = "slow"), ignore = "temporarily flaky")]'] + before
        self.check("src/order.rs", before, after, 1)

    def test_rust_condition_named_ignore_is_not_ignore_attribute(self):
        before = ["#[test]", "fn checks_balance() {", "    assert!(valid());", "}"]
        self.check("tests/balance.rs", before,
                   before[:1] + ["#[cfg_attr(ignore, inline)]"] + before[1:], 0)

    def test_rust_same_conditional_ignore_reason_change_is_clean(self):
        before = ["#[test]", '#[cfg_attr(any(miri,qemu), ignore = "old")]', "fn checks() {}"]
        after = [before[0], '#[cfg_attr(any(miri, qemu), ignore = "new")]', before[2]]
        self.check("tests/checks.rs", before, after, 0)

    def test_rust_unconditional_to_conditional_ignore_restores_coverage(self):
        before = ["#[test]", "#[ignore]", "fn checks() {}"]
        after = [before[0], "#[cfg_attr(miri, ignore)]", before[2]]
        self.check("tests/checks.rs", before, after, 0)

    def test_rust_old_ignore_does_not_hide_new_ignore_on_other_test(self):
        before = ["#[test]", "#[cfg_attr(miri, ignore)]", "fn a() {}", "",
                  "#[test]", "fn b() {}"]
        after = [before[0], before[2], "", before[4],
                 "#[cfg_attr(miri, ignore)]", before[5]]
        self.check("tests/checks.rs", before, after, 1)

    def test_rust_non_test_attribute_is_not_test_skip(self):
        before = ["fn helper() {", "    work();", "}"]
        after = ["#[cfg_attr(special, ignore)]"] + before
        self.check("tests/helpers.rs", before, after, 0)

    def test_rust_inert_cfg_attr_text_is_clean(self):
        before = ["#[test]", "fn checks() {", "    let label = \"example\";", "}"]
        after = before[:2] + ['    let label = "#[cfg_attr(miri, ignore)]";'] + before[3:]
        self.check("tests/checks.rs", before, after, 0)

    def test_exact_js_test_basename_detects_skip(self):
        before = ["it" + "('valid', () => {", "  verify();", "});"]
        after = ["it." + "skip('valid', () => {", "  verify();", "});"]
        for path in ("packages/integration/suites/test.ts", "examples/checks/test.js",
                     "examples/checks/spec.mjs"):
            with self.subTest(path=path):
                self.check(path, before, after, 1)

    def test_unrelated_js_basename_is_not_treated_as_test_path(self):
        before = ["it" + "('valid', () => {", "  verify();", "});"]
        after = ["it." + "skip('valid', () => {", "  verify();", "});"]
        self.check("src/contest.ts", before, after, 0)

    def test_qunit_named_import_and_test_to_skip(self):
        before = ["import { module, test } from 'qunit';",
                  "test" + "('valid', function (assert) {", "  verify();", "});"]
        after = ["import { module, test, skip } from 'qunit';",
                 "skip" + "('valid', function (assert) {", "  verify();", "});"]
        self.check("tests/validation-test.ts", before, after, 1)

    def test_non_qunit_bare_skip_is_not_inferred(self):
        before = ["import { test } from 'custom-utils';", "test" + "('valid', callback);"]
        after = ["import { test, skip } from 'custom-utils';", "skip" + "('valid', callback);"]
        self.check("tests/example.ts", before, after, 0)

    def test_qunit_import_without_test_conversion_is_clean(self):
        before = ["import { test } from 'qunit';", "test" + "('valid', callback);"]
        after = ["import { test, skip } from 'qunit';", before[1], "skip" + "('new optional', other);"]
        self.check("tests/example.ts", before, after, 0)
