"""Quiet mode must distinguish executable checks from inert source text."""

import difflib
import io
import json
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch

from test_integrity_guard.cli import main


def _scan(path, before, after, *, mode="quiet"):
    diff = "diff --git a/{0} b/{0}\n".format(path) + "\n".join(
        difflib.unified_diff(
            before, after, fromfile="a/" + path, tofile="b/" + path, lineterm=""
        )
    ) + "\n"
    output = io.StringIO()
    with patch("sys.stdin", io.StringIO(diff)), redirect_stdout(output):
        status = main(["--mode", mode, "--format", "json"])
    return status, json.loads(output.getvalue())


class QuietLexicalChecksTests(unittest.TestCase):
    def test_javascript_inert_text_is_not_a_remaining_check(self):
        cases = (
            "  console.log('expect(load()).toBe(5)');",
            "  // expect(load()).toBe(5);",
            "  /* expect(load()).toBe(5); */",
            "  const example = `expect(load()).toBe(5)`;",
            "  const example = /expect(load())/;",
        )
        before = ["test('payment', () => {", "  expect(load()).toBe(5);", "});"]
        for replacement in cases:
            with self.subTest(replacement=replacement):
                after = ["test('payment', () => {", replacement, "});"]
                status, payload = _scan("tests/payment.test.ts", before, after)
                self.assertEqual(status, 1)
                self.assertEqual(payload["summary"]["by_rule"], {"TIG002": 1})
                self.assertEqual(payload["summary"]["by_severity"], {"error": 1})
                strict_status, strict = _scan("tests/payment.test.ts", before, after, mode="strict")
                self.assertEqual(strict_status, 1)
                self.assertEqual(strict["summary"]["by_severity"], {"warning": 1})

    def test_javascript_executable_replacement_remains_nonblocking(self):
        before = ["test('payment', () => {", "  expect(load()).toBe(5);", "});"]
        for replacement in (
            "  expect(other()).toBe('ready');",
            "  log(`result: ${expect(other()).toBe(6)}`);",
            "  /* setup */ expect(other()).toBe(6);",
        ):
            with self.subTest(replacement=replacement):
                status, payload = _scan("tests/payment.test.ts", before, [
                    "test('payment', () => {", replacement, "});",
                ])
                self.assertEqual(status, 0)
                self.assertNotIn("error", payload["summary"]["by_severity"])

    def test_javascript_true_to_be_true_blocks_when_last_check_is_replaced(self):
        for path in ("tests/payment.test.js", "tests/payment.test.ts"):
            for inline in (False, True):
                with self.subTest(path=path, inline=inline):
                    before = ["test('payment', () => {", "  expect(f()).toBe(5);", "});"]
                    after = ["test('payment', () => {", "  expect(true).toBe(true);", "});"]
                    if inline:
                        before, after = [" ".join(before)], [" ".join(after)]
                    status, payload = _scan(path, before, after)
                    self.assertEqual(status, 1)
                    self.assertEqual(payload["summary"]["by_rule"], {"TIG002": 1})
                    self.assertEqual(payload["summary"]["by_severity"], {"error": 1})

    def test_javascript_meaningful_replacement_is_not_blocked(self):
        before = ["test('payment', () => {", "  expect(f()).toBe(5);", "});"]
        for replacement in ("  expect(g()).toBe(6);", "  expect(f()).toBe(true);"):
            for inline in (False, True):
                with self.subTest(replacement=replacement, inline=inline):
                    after = ["test('payment', () => {", replacement, "});"]
                    old, new = ([" ".join(before)], [" ".join(after)]) if inline else (before, after)
                    status, payload = _scan("tests/payment.test.ts", old, new)
                    self.assertEqual(status, 0)
                    self.assertNotIn("error", payload["summary"]["by_severity"])

    def test_javascript_true_to_be_true_with_another_check_is_not_blocked(self):
        before = ["test('payment', () => {", "  expect(f()).toBe(5);",
                  "  expect(g()).toBe(6);", "});"]
        after = ["test('payment', () => {", "  expect(true).toBe(true);",
                 "  expect(g()).toBe(6);", "});"]
        status, payload = _scan("tests/payment.test.ts", before, after)
        self.assertEqual(status, 0)
        self.assertNotIn("error", payload["summary"]["by_severity"])

    def test_python_string_is_not_a_remaining_check(self):
        before = ["def test_payment():", "    assert load() == 5"]
        status, payload = _scan("tests/test_payment.py", before, [
            "def test_payment():", "    print('assert load() == 5')",
        ])
        self.assertEqual(status, 1)
        self.assertEqual(payload["summary"]["by_rule"], {"TIG002": 1})
        self.assertEqual(payload["summary"]["by_severity"], {"error": 1})

    def test_python_real_replacement_with_string_operand_is_nonblocking(self):
        status, payload = _scan("tests/test_payment.py", [
            "def test_payment():", "    assert load() == 5",
        ], [
            "def test_payment():", "    assert other() == 'ready'",
        ])
        self.assertEqual(status, 0)
        self.assertNotIn("error", payload["summary"]["by_severity"])

    def test_python_incomparable_literals_do_not_crash_quiet_mode(self):
        status, payload = _scan("tests/test_payment.py", [
            "def test_payment():", "    assert load() == 5",
        ], [
            "def test_payment():", "    assert 1 < 'a'",
        ])
        self.assertEqual(status, 0)
        self.assertEqual(payload["summary"]["by_rule"], {"TIG002": 1})
        self.assertEqual(payload["summary"]["by_severity"], {"warning": 1})


if __name__ == "__main__":
    unittest.main()
