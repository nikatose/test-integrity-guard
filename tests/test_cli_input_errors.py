import io
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from test_integrity_guard.cli import main


class CliInputErrorTests(unittest.TestCase):
    def test_invalid_utf8_diff_file_returns_two_without_stdout(self):
        with tempfile.TemporaryDirectory() as directory:
            diff_path = Path(directory) / "invalid.patch"
            diff_path.write_bytes(b"\\xff\\xfe")
            output = io.StringIO()
            errors = io.StringIO()
            with redirect_stdout(output), redirect_stderr(errors):
                exit_code = main([str(diff_path)])

        self.assertEqual(exit_code, 2)
        self.assertEqual(output.getvalue(), "")
        self.assertIn("cannot read diff", errors.getvalue())

    def test_directory_path_returns_two_without_stdout(self):
        with tempfile.TemporaryDirectory() as directory:
            output = io.StringIO()
            errors = io.StringIO()
            with redirect_stdout(output), redirect_stderr(errors):
                exit_code = main([directory])

        self.assertEqual(exit_code, 2)
        self.assertEqual(output.getvalue(), "")
        self.assertIn("cannot read diff", errors.getvalue())


if __name__ == "__main__":
    unittest.main()
