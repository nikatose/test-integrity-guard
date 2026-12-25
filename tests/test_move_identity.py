"""Regression cases for move matching against existing and inert tests."""

import difflib
import unittest

from test_integrity_guard.analyzers import analyze_diff
from test_integrity_guard.diff_parser import parse_unified_diff


def patch(path, before, after):
    old = "/dev/null" if before is None else "a/" + path
    new = "/dev/null" if after is None else "b/" + path
    return "diff --git a/" + path + " b/" + path + "\n" + "\n".join(
        difflib.unified_diff(before or [], after or [], fromfile=old, tofile=new,
                             lineterm="", n=20)
    ) + "\n"


class MoveIdentityTests(unittest.TestCase):
    def scan(self, *patches):
        return analyze_diff(parse_unified_diff("".join(patches)))

    def test_python_existing_test_is_not_a_move_destination(self):
        body = ["def " + "test_payment():", "    " + "assert payment.valid"]
        findings = self.scan(
            patch("tests/test_old.py", body, None),
            patch("tests/test_other.py", body, body + ["", "flag = True"]),
        )
        self.assertIn(("TIG001", "tests/test_old.py"), [(f.rule_id, f.path) for f in findings])

    def test_javascript_existing_test_is_not_a_move_destination(self):
        body = ["test" + "('payment', () => {", "  " + "expect(payment.valid).toBe(true);", "});"]
        findings = self.scan(
            patch("tests/old.test.js", body, None),
            patch("tests/other.test.js", body, body + ["", "const flag = true;"]),
        )
        self.assertIn(("TIG001", "tests/old.test.js"), [(f.rule_id, f.path) for f in findings])

    def test_python_literal_is_not_a_move_destination(self):
        body = ["def " + "test_payment():", "    " + "assert payment.valid"]
        quote = '"' * 3
        findings = self.scan(
            patch("tests/test_old.py", body, None),
            patch("tests/test_docs.py", None, ["example = " + quote, *body, quote]),
        )
        self.assertIn(("TIG001", "tests/test_old.py"), [(f.rule_id, f.path) for f in findings])

    def test_existing_python_test_does_not_consume_new_move_destination(self):
        body = ["def " + "test_payment():", "    " + "assert payment.valid"]
        findings = self.scan(
            patch("tests/test_existing.py", body, body + ["", "flag = True"]),
            patch("tests/test_old.py", body, None),
            patch("tests/test_new.py", None, body),
        )
        self.assertEqual(findings, [])

    def test_existing_js_test_does_not_consume_new_move_destination(self):
        body = ["test" + "('payment', () => {", "  " + "expect(payment.valid).toBe(true);", "});"]
        findings = self.scan(
            patch("tests/existing.test.js", body, body + ["", "const flag = true;"]),
            patch("tests/old.test.js", body, None),
            patch("tests/new.test.js", None, body),
        )
        self.assertEqual(findings, [])

    def test_actual_moves_into_existing_files_remain_clean(self):
        for old, new, body, existing in [
            ("tests/test_old.py", "tests/test_other.py",
             ["def " + "test_payment():", "    " + "assert payment.valid"],
             ["def " + "test_other():", "    " + "assert other.valid", ""]),
            ("tests/old.test.js", "tests/other.test.js",
             ["test" + "('payment', () => {", "  " + "expect(payment.valid).toBe(true);", "});"],
             ["test" + "('other', () => {", "  " + "expect(other.valid).toBe(true);", "});", ""]),
        ]:
            with self.subTest(path=new):
                self.assertEqual(self.scan(patch(old, body, None), patch(new, existing, existing + body)), [])

    def test_python_moved_assertion_made_inert_is_not_preserved(self):
        header = "def " + "test_payment():"
        setup = ["    item = load()", "    payment = item.payment", "    prepare(payment)"]
        check = "    " + "assert payment.valid"
        quote = "    " + '"' * 3
        findings = self.scan(
            patch("tests/test_old.py", [header, *setup, check], None),
            patch("tests/test_new.py", None, [header, *setup, quote, check, quote]),
        )
        self.assertIn("TIG002", [f.rule_id for f in findings])

    def test_javascript_moved_assertion_made_inert_is_not_preserved(self):
        header = "test" + "('payment', () => {"
        setup = ["  const item = load();", "  const payment = item.payment;",
                 "  prepare(payment);", "  setup(payment);"]
        check = "  " + "expect(payment.valid).toBe(true);"
        findings = self.scan(
            patch("tests/old.test.js", [header, *setup, check, "});"], None),
            patch("tests/new.test.js", None, [header, *setup, "  /*", check, "  */", "});"]),
        )
        self.assertIn("TIG002", [f.rule_id for f in findings])
