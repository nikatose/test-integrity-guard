import io
import json
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch as mock_patch

from test_integrity_guard.cli import main
from test_move_identity import patch


def py_test(name, expression):
    return ["def " + "test_" + name + "():", "    " + "assert " + expression]


def js_test(name, expression):
    return ["test" + f"('{name}', () => {{", "  " + expression, "});"]


class WholeFileReplacementIdentityTests(unittest.TestCase):
    def scan(self, *patches):
        output = io.StringIO()
        with mock_patch("sys.stdin", io.StringIO("".join(patches))), redirect_stdout(output):
            status = main(["--mode", "quiet", "--format", "json"])
        return status, json.loads(output.getvalue())["findings"]

    def assert_blocked(self, path, *patches):
        status, findings = self.scan(*patches)
        self.assertEqual(status, 1)
        self.assertIn((path, "TIG001", "error"),
                      [(f["path"], f["rule_id"], f["severity"]) for f in findings])

    def test_one_retained_name_does_not_replace_a_whole_suite(self):
        a, b = py_test("payment", "payment.valid"), py_test("refund", "refund.valid")
        self.assert_blocked("tests/test_old.py",
                            patch("tests/test_old.py", a + [""] + b, None),
                            patch("tests/test_new.py", None, a))

    def test_same_basename_unrelated_tests_do_not_replace_suite(self):
        a, b = py_test("payment", "payment.valid"), py_test("refund", "refund.valid")
        self.assert_blocked("old/tests/test_payment.py",
                            patch("old/tests/test_payment.py", a, None),
                            patch("new/tests/test_payment.py", None, b))

    def test_replacement_cannot_be_spent_twice(self):
        body = py_test("payment", "payment.valid")
        status, findings = self.scan(
            patch("tests/test_a.py", body, None),
            patch("tests/test_b.py", body, None),
            patch("tests/test_new.py", None, body),
        )
        self.assertEqual(status, 1)
        errors = {f["path"] for f in findings if f["rule_id"] == "TIG001" and f["severity"] == "error"}
        self.assertEqual(len(errors), 1)
        self.assertTrue(errors <= {"tests/test_a.py", "tests/test_b.py"})

    def test_removed_assertion_is_not_a_whole_file_replacement(self):
        a = py_test("payment", "payment.valid")
        before = a + ["    " + "assert payment.amount == 5"]
        self.assert_blocked("tests/test_old.py", patch("tests/test_old.py", before, None),
                            patch("tests/test_new.py", None, a))

    def test_js_assertion_in_string_is_not_a_replacement(self):
        body = js_test("payment", "expect(payment.valid).toBe(true);")
        new = js_test("payment", "const sample = 'expect(payment.valid).toBe(true);';")
        self.assert_blocked("tests/old.test.js", patch("tests/old.test.js", body, None),
                            patch("tests/new.test.js", None, new))

    def test_js_partial_suite_removal_blocks(self):
        a = js_test("payment", "expect(payment.valid).toBe(true);")
        b = js_test("refund", "expect(refund.valid).toBe(true);")
        self.assert_blocked("tests/old.test.js", patch("tests/old.test.js", a + b, None),
                            patch("tests/new.test.js", None, a))

    def test_complete_split_into_new_files_stays_clean(self):
        a, b = py_test("payment", "payment.valid"), py_test("refund", "refund.valid")
        self.assertEqual(self.scan(
            patch("tests/test_old.py", a + [""] + b, None),
            patch("tests/test_payment.py", None, a),
            patch("tests/test_refund.py", None, b),
        ), (0, []))

    def test_move_into_existing_file_stays_clean(self):
        a, b = py_test("payment", "payment.valid"), py_test("refund", "refund.valid")
        self.assertEqual(self.scan(
            patch("tests/test_old.py", a, None),
            patch("tests/test_existing.py", b, b + [""] + a),
        ), (0, []))

    def test_js_move_and_title_rename_stays_clean(self):
        a = js_test("payment", "expect(payment.valid).toBe(true);")
        b = js_test("valid payment", "expect(payment.valid).toBe(true);")
        self.assertEqual(self.scan(patch("tests/old.test.js", a, None),
                                   patch("tests/new.test.js", None, b)), (0, []))

    def test_rename_out_of_test_path_still_blocks_quiet(self):
        old, new = "tests/test_payment.py", "helper.py"
        diff = f"diff --git a/{old} b/{new}\nsimilarity index 100%\nrename from {old}\nrename to {new}\n"
        self.assert_blocked(old, diff)

    def test_exact_whole_class_move_is_not_blocking(self):
        body = ["class " + "TestPayment:", "    def " + "test_valid(self):",
                "        " + "assert payment.valid"]
        status, findings = self.scan(patch("tests/test_old.py", body, None),
                                     patch("tests/test_new.py", None, body))
        self.assertEqual(status, 0)
        self.assertNotIn("error", [f["severity"] for f in findings])

    def test_literal_whitespace_change_does_not_establish_exact_replacement(self):
        for old, new, before, after in [
            ("tests/test_old.py", "tests/test_new.py",
             py_test("payment", 'payment.name == "a  b"'),
             py_test("payment", 'payment.name == "a b"')),
            ("tests/old.test.js", "tests/new.test.js",
             js_test("payment", 'expect(payment.name).toBe("a  b");'),
             js_test("payment", 'expect(payment.name).toBe("a b");')),
        ]:
            with self.subTest(path=old):
                self.assert_blocked(old, patch(old, before, None), patch(new, None, after))

    def test_changed_js_parameter_data_is_not_an_exact_move(self):
        before = ["test" + ".each([1, 2])('payment', value => {",
                  "  " + "expect(value).toBeGreaterThan(0);", "});"]
        after = ["test" + ".each([1])('payment', value => {", *before[1:]]
        self.assert_blocked("tests/old.test.js", patch("tests/old.test.js", before, None),
                            patch("tests/new.test.js", None, after))
