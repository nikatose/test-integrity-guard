"""Synthetic, deterministic malformed/valid diff probes; no project code runs."""
import io
import random
import subprocess
import sys
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest.mock import patch

from test_integrity_guard.cli import main
from test_integrity_guard.diff_parser import parse_unified_diff


def change(path="tests/test_value.py", before="    assert value() == 1", after="    pass"):
    return (
        f'diff --git "a/{path}" "b/{path}"\n'
        f'--- "a/{path}"\n+++ "b/{path}"\n'
        "@@ -1,2 +1,2 @@\n def test_value():\n"
        f"-{before}\n+{after}\n"
    )


def run_cli(diff, mode="quiet"):
    stdout, stderr = io.StringIO(), io.StringIO()
    with patch("sys.stdin", io.StringIO(diff)), redirect_stdout(stdout), redirect_stderr(stderr):
        status = main(["--mode", mode])
    return status, stdout.getvalue(), stderr.getvalue()


class DiffRobustnessTests(unittest.TestCase):
    def test_mutated_hunks_are_not_silently_clean(self):
        rng = random.Random(1841)
        for _ in range(40):
            path = f"tests/test_{rng.randrange(10000)}.py"
            good = change(path)
            mutations = [
                good.rsplit("\n", rng.choice([2, 3]))[0] + "\n",
                good.replace("@@ -1,2 +1,2 @@", "@@ broken @@"),
                good.replace("@@ -1,2 +1,2 @@", "@@ -1,2 +1,3 @@"),
                good + "+outside the declared hunk\n",
                good[good.index("@@"):],
                good.replace(f'--- "a/{path}"', "--- invalid"),
            ]
            for malformed in mutations:
                with self.subTest(path=path, mutation=mutations.index(malformed)):
                    for mode in ("strict", "quiet"):
                        status, stdout, stderr = run_cli(malformed, mode)
                        self.assertEqual(status, 2)
                        self.assertEqual(stdout, "")
                        self.assertIn("error:", stderr)
                        self.assertNotIn("Traceback", stderr)

    def test_non_diff_and_binary_raw_input_fail_explicitly(self):
        for data in ("not a patch", "\x00", "\udcff", "@@ -1 +1 @@\n-assert value\n+pass\n"):
            with self.subTest(data=data):
                status, stdout, stderr = run_cli(data)
                self.assertEqual(status, 2)
                self.assertEqual(stdout, "")
                self.assertIn("error:", stderr)

    def test_module_stdin_invalid_utf8_returns_two_without_traceback(self):
        result = subprocess.run(
            [sys.executable, "-m", "test_integrity_guard", "--mode", "quiet"],
            input=b"\xff\xfe", capture_output=True, timeout=10,
        )
        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stdout, b"")
        self.assertIn(b"cannot read diff", result.stderr)
        self.assertNotIn(b"Traceback", result.stderr)

    def test_crlf_unicode_spaced_and_renamed_paths_preserve_blocking_signal(self):
        for path in ("tests/test café.py", r"tests/test_caf\303\251.py", "tests/test payment.py"):
            for newline in ("\n", "\r\n"):
                with self.subTest(path=path, newline=newline):
                    diff = change(path).replace("\n", newline)
                    status, stdout, stderr = run_cli(diff)
                    self.assertEqual(status, 1)
                    self.assertIn("ERROR TIG002", stdout)
                    self.assertEqual(stderr, "")
        diff = change("tests/test_new.py").replace('a/tests/test_new.py', 'a/tests/test_old.py')
        diff = diff.replace('--- ', 'similarity index 75%\nrename from tests/test_old.py\nrename to tests/test_new.py\n--- ', 1)
        self.assertEqual(run_cli(diff)[0], 1)
        self.assertEqual(parse_unified_diff(diff)[0].old_path, "tests/test_old.py")
        self.assertEqual(parse_unified_diff(diff)[0].path, "tests/test_new.py")

    def test_renamed_javascript_test_last_check_and_clean_control(self):
        old = "tests/payment.test.js"
        new = "tests/checkout.test.js"
        base = (
            f"diff --git a/{old} b/{new}\n"
            f"similarity index 75%\nrename from {old}\nrename to {new}\n"
            f"--- a/{old}\n+++ b/{new}\n"
            "@@ -1,3 +1,3 @@\n test('payment', () => {\n"
            "-  expect(total()).toBe(1);\n"
            "+  REPLACEMENT\n });\n"
        )
        status, stdout, _ = run_cli(base.replace("REPLACEMENT", "// removed"))
        self.assertEqual(status, 1)
        self.assertIn("ERROR TIG002", stdout)
        self.assertEqual(run_cli(base.replace("REPLACEMENT", "expect(other()).toBe(1);"))[0], 0)
        clean = change("tests/test_new.py", after="    assert other() == 1").replace(
            "a/tests/test_new.py", "a/tests/test_old.py"
        )
        self.assertEqual(run_cli(clean)[0], 0)

    def test_empty_file_metadata_valid_but_truncated_nonempty_source_fails(self):
        prefix = "diff --git a/tests/test_a.py b/tests/test_a.py\nnew file mode 100644\nindex 0000000.."
        self.assertEqual(run_cli(prefix + "e69de29\n")[0], 0)
        self.assertEqual(run_cli(prefix + "aabbccd\n")[0], 2)

    def test_opaque_test_source_requires_review_but_image_is_not_test_code(self):
        for path in ("tests/test_value.py", ".github/workflows/tests.yml", "pytest.ini", "tests/image.png"):
            for marker in (f"Binary files a/{path} and b/{path} differ", "GIT binary patch\nliteral 1\nA00000\n"):
                diff = f"diff --git a/{path} b/{path}\n{marker}\n"
                status, stdout, stderr = run_cli(diff)
                if path.endswith(".png"):
                    self.assertEqual(status, 0)
                    self.assertIn("binary assets were not analyzed", stderr)
                else:
                    self.assertEqual(status, 2)
                    self.assertEqual(stdout, "")
                    self.assertIn("cannot scan binary", stderr)

    def test_large_valid_hunk_and_long_unicode_line(self):
        comment = "    # " + "x" * 100000 + " café"
        # Keep the original assertion as context while adding a long comment.
        diff = change(after="    assert value() == 1").replace(
            "@@ -1,2 +1,2 @@", "@@ -1,2 +1,3 @@"
        ) + "+" + comment + "\n"
        status, stdout, stderr = run_cli(diff)
        self.assertEqual(status, 0)
        self.assertNotIn("ERROR", stdout)
        self.assertEqual(stderr, "")
        large = "".join(change(f"tests/test_value_{i}.py", after="    assert other() == 1")
                        for i in range(100))
        self.assertEqual(run_cli(large)[0], 0)

    def test_large_single_file_hunk(self):
        count = 10000
        diff = ("diff --git a/src/large.py b/src/large.py\n"
                "--- a/src/large.py\n+++ b/src/large.py\n"
                f"@@ -0,0 +1,{count} @@\n"
                + "+# synthetic new comment\n" * count)
        self.assertEqual(len(parse_unified_diff(diff)), count)
        status, stdout, stderr = run_cli(diff)
        self.assertEqual(status, 0)
        self.assertIn("No test-integrity issues", stdout)
        self.assertEqual(stderr, "")

    def test_extreme_hunk_number_returns_input_error(self):
        diff = change().replace("@@ -1,2", "@@ -" + "9" * 5000 + ",2")
        status, stdout, stderr = run_cli(diff)
        self.assertEqual(status, 2)
        self.assertEqual(stdout, "")
        self.assertIn("error:", stderr)


if __name__ == "__main__":
    unittest.main()
