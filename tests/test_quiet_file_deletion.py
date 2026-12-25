"""Only recognized test-source files trigger the quiet whole-file fallback."""

import io
import json
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch

from test_integrity_guard.cli import main


def _delete(path, content):
    diff = (
        f"diff --git a/{path} b/{path}\n"
        "deleted file mode 100644\n"
        f"--- a/{path}\n"
        "+++ /dev/null\n"
        "@@ -1 +0,0 @@\n"
        f"-{content}\n"
    )
    output = io.StringIO()
    with patch("sys.stdin", io.StringIO(diff)), redirect_stdout(output):
        status = main(["--mode", "quiet", "--format", "json"])
    return status, json.loads(output.getvalue())


class QuietFileDeletionTests(unittest.TestCase):
    def test_data_and_unsupported_sources_do_not_trigger_synthetic_tig001(self):
        for path, content in (
            ("tests/fixtures/response.json", '{"status": "ready"}'),
            ("tests/fixtures/project.toml", 'name = "sample"'),
            ("tests/fixtures/response.txt", "sample response"),
            ("tests/fixtures/project.bal", "public function main() {}"),
            ("spec/fixtures/payload.xml", "<result>ready</result>"),
        ):
            with self.subTest(path=path):
                status, payload = _delete(path, content)
                self.assertEqual(status, 0)
                self.assertNotIn("TIG001", payload["summary"]["by_rule"])

    def test_recognized_test_sources_still_trigger_whole_file_fallback(self):
        for path, content in (
            ("tests/test_payment.py", "# test setup"),
            ("src/payment.test.ts", "// test setup"),
            ("pkg/payment_test.go", "// test setup"),
            ("tests/payment_test.rs", "// test setup"),
            ("spec/payment_spec.rb", "# test setup"),
            ("tests/PaymentTest.java", "// test setup"),
            ("tests/PaymentTest.kt", "// test setup"),
            ("tests/PaymentTests.cs", "// test setup"),
            ("tests/PaymentTest.php", "// test setup"),
        ):
            with self.subTest(path=path):
                status, payload = _delete(path, content)
                self.assertEqual(status, 1)
                self.assertEqual(payload["summary"]["by_rule"], {"TIG001": 1})
                self.assertEqual(payload["summary"]["by_severity"], {"error": 1})


if __name__ == "__main__":
    unittest.main()
