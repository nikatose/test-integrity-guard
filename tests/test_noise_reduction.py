"""Regression pairs: a safe edit and a real weakening for each narrow change."""
import io
import unittest
from contextlib import redirect_stdout
from difflib import unified_diff
from unittest.mock import patch

from test_integrity_guard.assertion_changes import ASSERTION_CHANGED
from test_integrity_guard.cli import main, scan_diff
from test_integrity_guard.signals import _is_test_path


def diff(path, before, after):
    old = before.splitlines(keepends=True)
    new = after.splitlines(keepends=True)
    return f"diff --git a/{path} b/{path}\n" + "".join(
        unified_diff(old, new, fromfile=f"a/{path}", tofile=f"b/{path}", n=20)
    )


def new_file(path, source):
    lines = source.splitlines()
    return f"diff --git a/{path} b/{path}\nnew file mode 100644\n--- /dev/null\n+++ b/{path}\n@@ -0,0 +1,{len(lines)} @@\n" + "".join("+" + l + "\n" for l in lines)


def deleted_file(path, source):
    lines = source.splitlines()
    return f"diff --git a/{path} b/{path}\ndeleted file mode 100644\n--- a/{path}\n+++ /dev/null\n@@ -1,{len(lines)} +0,0 @@\n" + "".join("-" + l + "\n" for l in lines)


def scan(text, mode="quiet"):
    return scan_diff(text, mode)


class NoiseReductionTests(unittest.TestCase):
    def test_changed_expected_is_warning_not_removed(self):
        patch_text = diff("tests/test_total.py", "def test_total():\n    assert total() == 5\n",
                          "def test_total():\n    assert total() == 6\n")
        for mode in ("strict", "quiet"):
            f = scan(patch_text, mode)
            self.assertEqual([(x.rule_id, x.severity, x.message) for x in f],
                             [("TIG002", "warning", ASSERTION_CHANGED)])
            self.assertIn(" -> ", f[0].evidence)

    def test_renamed_field_and_unittest_expectation(self):
        cases = [
            ("tests/test_total.py", "    assert result.old == 5\n", "    assert result.new == 5\n"),
            ("tests/test_total.py", "    self.assertEqual(result, 5)\n", "    self.assertEqual(result, 6)\n"),
            ("tests/test_total.ts", "  assert.equal(result.old, 5);\n", "  assert.equal(result.new, 5);\n"),
            ("tests/FooTest.java", '  assertEquals("old", result.getName());\n', '  assertEquals("new", result.getName());\n'),
            ("tests/test_total.rs", "    assert_eq!(result.total, 5);\n", "    assert_eq!(result.total, 6);\n"),
            ("tests/TestTotal.php", "    expect($result->total)->toBe(5);\n", "    expect($result->total)->toBe(6);\n"),
        ]
        for path, before, after in cases:
            with self.subTest(path=path):
                f = scan(diff(path,before,after))
                self.assertEqual([(x.rule_id,x.message) for x in f], [("TIG002", ASSERTION_CHANGED)])

    def test_real_weakening_and_last_check_removal_are_red(self):
        for after, rule in [("    assert total() > 0\n","TIG004"),
                            ("    assert True\n","TIG002"), ("    pass\n","TIG002")]:
            before = "    assert total() > 5\n" if rule == "TIG004" else "    assert total() == 5\n"
            f = scan(diff("tests/test_total.py","def test_total():\n"+before,"def test_total():\n"+after))
            self.assertTrue(any(x.rule_id == rule and x.severity == "error" and x.message != ASSERTION_CHANGED for x in f),f)

    def test_moved_into_loop_retains_warning(self):
        p = diff("tests/test_total.py", "def test_total():\n    assert result.total == 5\n",
                 "def test_total():\n    for result in results:\n        assert result.total == 5\n")
        self.assertTrue(all(x.severity == "warning" for x in scan(p)))
        self.assertTrue(any(x.message == ASSERTION_CHANGED for x in scan(p)))

    def test_new_expected_exception_check_is_clean(self):
        body = "def test_missing():\n    try:\n        load(999)\n    except LookupError:\n        return\n    raise AssertionError('missing exception')\n"
        self.assertEqual(scan(new_file("tests/test_missing.py",body)),[])
        # An actual early return in an existing test, broad catch, or
        # absent failure fallback is still a violation.
        old = body.replace("        return\n","        pass\n")
        self.assertTrue(any(x.rule_id=="TIG009" and x.severity=="error" for x in scan(diff("tests/test_missing.py",old,body))))
        for broken in [body.replace("LookupError","Exception"),
                       body.replace("    raise AssertionError('missing exception')\n",""),
                       body.replace("    raise AssertionError","        raise AssertionError")]:
            self.assertTrue(any(x.rule_id=="TIG009" and x.severity=="error" for x in scan(new_file("tests/test_missing.py",broken))))

    def test_pytest_coverage_and_report_additions(self):
        old = "python -m pytest -q --junitxml=test-results/junit.xml"
        options = " --cov=app --cov-branch --cov-report=term --cov-report=json:coverage.json"
        def workflow(command):
            return "jobs:\n  checks:\n    steps:\n      - run: " + command + "\n"
        for mode in ("strict","quiet"):
            self.assertEqual(scan(diff(".github/workflows/ci.yml",workflow(old),workflow(old+options)),mode),[])
        for new in (old+" -k smoke"+options,old+options+" || true",old+" --cov-fail-under=0",old+" --collect-only"):
            self.assertTrue(any(x.rule_id=="TIG008" and x.severity=="error" for x in scan(diff(".github/workflows/ci.yml",workflow(old),workflow(new)))))
        self.assertTrue(any(x.rule_id=="TIG008" for x in scan(diff(".github/workflows/ci.yml",workflow(old+options),workflow(old)))))

    def test_e2e_removed_and_clean_added(self):
        code = "test('works', () => {\n  expect(value).toBe(1);\n});\n"
        for path in ("src/app.e2e-spec.ts","e2e/browser.ts"):
            self.assertTrue(_is_test_path(path))
            self.assertTrue(any(x.rule_id=="TIG001" and x.severity=="error" for x in scan(deleted_file(path,code))))
            self.assertEqual(scan(new_file(path,code)),[])
        self.assertFalse(_is_test_path("src/e2e-helper.ts"))

    def test_one_summary_line_and_full_json(self):
        p = diff("tests/test_total.py","def test_total():\n    assert first() == 1\n    assert second() == 2\n",
                 "def test_total():\n    assert first() == 3\n    assert second() == 4\n")
        for opts in ([],["--simple","--lang","ru"],["--format","github"]):
            out=io.StringIO()
            with patch("sys.stdin",io.StringIO(p)),redirect_stdout(out):
                self.assertEqual(main(["--mode","quiet",*opts,"-"]),0)
            self.assertEqual(sum("test_total.py" in l for l in out.getvalue().splitlines()),1,out.getvalue())
        self.assertEqual(len(scan(p)),2)
