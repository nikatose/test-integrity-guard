import difflib
import io
import json
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch

from test_integrity_guard.cli import main


class ContextualAssertionsTests(unittest.TestCase):
    def scan(self, path, before, after, mode):
        diff = "\n".join(difflib.unified_diff(
            before, after, fromfile="a/" + path, tofile="b/" + path,
            lineterm="", n=20,
        )) + "\n"
        output = io.StringIO()
        with patch("sys.stdin", io.StringIO(diff)), redirect_stdout(output):
            code = main(["--mode", mode, "--format", "json"])
        return code, json.loads(output.getvalue())["findings"]

    def assert_loss(self, path, before, after, severity):
        for mode, expected in (("strict", "warning"), ("quiet", severity)):
            with self.subTest(mode=mode):
                code, findings = self.scan(path, before, after, mode)
                self.assertEqual(
                    [(f["rule_id"], f["severity"], f["line"]) for f in findings],
                    [("TIG002", expected, 2)],
                )
                self.assertEqual(code, 0 if mode == "quiet" and expected == "warning" else 1)

    def test_python_wrap_last_assertion(self):
        header = "def " + "test_demo():"
        check = "    " + "assert f() == 5"
        tail = ["", "def " + "test_other():", "    " + "assert g()"]
        quote = "    " + '"' * 3
        self.assert_loss(
            "tests/test_demo.py", [header, check, *tail],
            [header, quote, check, quote, *tail], "error",
        )

    def test_python_retained_check(self):
        header = "def " + "test_demo():"
        check = "    " + "assert f() == 5"
        quote = "    " + "'" * 3
        tail = ["    " + "assert g()", "", "def " + "test_other():", "    pass"]
        self.assert_loss(
            "tests/test_demo.py", [header, check, *tail],
            [header, quote, check, quote, *tail], "warning",
        )

    def test_python_incomplete_body_not_proven_empty(self):
        header = "def " + "test_demo():"
        check = "    " + "assert f() == 5"
        quote = "    " + '"' * 3
        self.assert_loss(
            "tests/test_demo.py", [header, check], [header, quote, check, quote], "warning",
        )

    def test_javascript_wrap_last_assertion(self):
        header = "test" + "('demo', () => {"
        check = "    " + "expect(f()).toBe(5);"
        self.assert_loss(
            "tests/demo.test.js", [header, check, "});"],
            [header, "    /*", check, "    */", "});"], "error",
        )

    def test_typescript_retained_check(self):
        header = "test" + "('demo', () => {"
        check = "    " + "expect(f()).toBe(5);"
        tail = ["    " + "expect(g()).toBe(6);", "});"]
        self.assert_loss(
            "tests/demo.test.ts", [header, check, *tail],
            [header, "    /*", check, "    */", *tail], "warning",
        )

    def test_inert_examples_and_restored_assertions_are_clean(self):
        py_header = "def " + "test_demo():"
        py_check = "    " + "assert f() == 5"
        quote = "    " + '"' * 3
        js_header = "test" + "('demo', () => {"
        js_check = "    " + "expect(f()).toBe(5);"
        for path, header, check, opening, closing, tail in [
            ("tests/test_demo.py", py_header, py_check, quote, quote, []),
            ("tests/demo.test.js", js_header, js_check, "    /*", "    */", ["});"]),
        ]:
            meaningful = "    " + ("assert g()" if path.endswith(".py") else "expect(g()).toBe(6);")
            for before, after in [
                ([header, meaningful, *tail], [header, opening, check, closing, meaningful, *tail]),
                ([header, opening, check, closing, meaningful, *tail], [header, check, meaningful, *tail]),
                ([header, opening, check, closing, meaningful, *tail],
                 [header, opening, check, "    example", closing, meaningful, *tail]),
            ]:
                for mode in ("strict", "quiet"):
                    with self.subTest(path=path, mode=mode, before=before):
                        self.assertEqual(self.scan(path, before, after, mode), (0, []))

    def test_wrapper_outside_visible_test_is_not_detected(self):
        for path, check, opening, closing in [
            ("tests/test_demo.py", "    " + "assert f() == 5", "    " + '"' * 3, "    " + '"' * 3),
            ("tests/demo.test.js", "    " + "expect(f()).toBe(5);", "    /*", "    */"),
        ]:
            for mode in ("strict", "quiet"):
                with self.subTest(path=path, mode=mode):
                    self.assertEqual(self.scan(path, [check], [opening, check, closing], mode), (0, []))
