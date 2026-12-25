"""Quiet distinguishes optional new checks from loss of existing coverage."""

import difflib
import io
import json
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch

from test_integrity_guard.cli import main


def _new(path, source):
    lines = source.splitlines()
    return (
        f"diff --git a/{path} b/{path}\n"
        "new file mode 100644\n"
        f"--- /dev/null\n+++ b/{path}\n"
        f"@@ -0,0 +1,{len(lines)} @@\n"
        + "".join(f"+{line}\n" for line in lines)
    )


def _changed(path, before, after):
    return f"diff --git a/{path} b/{path}\n" + "\n".join(
        difflib.unified_diff(
            before.splitlines(), after.splitlines(),
            fromfile=f"a/{path}", tofile=f"b/{path}", lineterm="",
        )
    ) + "\n"


def _scan(diff, mode="quiet"):
    output = io.StringIO()
    with patch("sys.stdin", io.StringIO(diff)), redirect_stdout(output):
        status = main(["--mode", mode, "--format", "json"])
    findings = json.loads(output.getvalue())["findings"]
    return status, [f for f in findings if f["rule_id"] == "TIG003"]


def _optional_test(marker="@pytest.mark.skipif(not available(), reason='backend unavailable')"):
    return (
        "import pytest\n"
        f"{marker}\n"
        "def test_backend():\n"
        "    assert backend.read() == 'ready'\n"
    )


class QuietNewConditionalSkipTests(unittest.TestCase):
    def test_new_test_conditional_decorator_warns_but_strict_blocks(self):
        diff = _new("tests/test_optional_backend.py", _optional_test())
        quiet_status, quiet = _scan(diff)
        strict_status, strict = _scan(diff, "strict")
        self.assertEqual(quiet_status, 0)
        self.assertEqual(strict_status, 1)
        self.assertEqual(len(quiet), 1)
        self.assertEqual(len(strict), 1)
        self.assertEqual(quiet[0]["severity"], "warning")
        self.assertEqual(strict[0]["severity"], "error")
        self.assertEqual(quiet[0]["evidence"], strict[0]["evidence"])

    def test_new_module_conditional_mark_with_real_checks_warns(self):
        diff = _new("tests/test_external_service.py", (
            'import pytest\n'
            'pytestmark = pytest.mark.skipif(not service_available(), reason="offline")\n'
            '\n'
            'def test_health():\n'
            '    assert service.health() == "ok"\n'
        ))
        status, findings = _scan(diff)
        self.assertEqual(status, 0)
        self.assertEqual([f["severity"] for f in findings], ["warning"])

    def test_new_test_conditional_runtime_skip_warns(self):
        diff = _new("tests/test_optional_backend.py", (
            'import pytest\n'
            'def test_backend():\n'
            '    if not available():\n'
            '        pytest.skip("backend unavailable")\n'
            '    assert backend.read() == "ready"\n'
        ))
        status, findings = _scan(diff)
        self.assertEqual(status, 0)
        self.assertEqual([f["severity"] for f in findings], ["warning"])

    def test_existing_test_stays_red_even_if_the_condition_is_dynamic(self):
        before = "import pytest\ndef test_backend():\n    assert backend.read() == 'ready'\n"
        diff = _changed("tests/test_optional_backend.py", before, _optional_test())
        status, findings = _scan(diff)
        self.assertEqual(status, 1)
        self.assertEqual([f["severity"] for f in findings], ["error"])

    def test_new_skip_does_not_excuse_edits_to_existing_test_sources(self):
        diff = _new("tests/test_optional_backend.py", _optional_test()) + _changed(
            "tests/test_checkout.py",
            "def test_cash():\n    assert checkout() == 'paid'\n",
            "def test_cash():\n    assert checkout()\n",
        )
        status, findings = _scan(diff)
        self.assertEqual(status, 1)
        self.assertEqual([f["severity"] for f in findings], ["error"])

    def test_new_skip_does_not_excuse_test_configuration_changes(self):
        diff = _new("tests/test_optional_backend.py", _optional_test()) + _changed(
            "pytest.ini", "[pytest]\naddopts = -q\n", "[pytest]\naddopts = -v\n",
        )
        status, findings = _scan(diff)
        self.assertEqual(status, 1)
        self.assertEqual([f["severity"] for f in findings], ["error"])

    def test_new_file_proof_is_required(self):
        diff = _new("tests/test_optional_backend.py", _optional_test())
        diff = diff.replace("new file mode 100644\n", "")
        status, findings = _scan(diff)
        self.assertEqual(status, 1)
        self.assertEqual([f["severity"] for f in findings], ["error"])

    def test_deleted_old_test_and_new_skipped_replacement_stay_red(self):
        old_path = "tests/test_retired.py"
        deleted = (
            f"diff --git a/{old_path} b/{old_path}\n"
            "deleted file mode 100644\n"
            f"--- a/{old_path}\n+++ /dev/null\n"
            "@@ -1,2 +0,0 @@\n"
            "-def test_retired():\n"
            "-    assert prior_backend.read() == 'ready'\n"
        )
        status, findings = _scan(deleted + _new("tests/test_optional_backend.py", _optional_test()))
        self.assertEqual(status, 1)
        self.assertEqual([f["severity"] for f in findings], ["error"])

    def test_new_module_importorskip_and_collection_optout_are_not_relaxed(self):
        for statement in (
            "pytest.importorskip('optional_backend')",
            "__test__ = False",
        ):
            with self.subTest(statement=statement):
                source = _optional_test().replace("import pytest", "import pytest\n" + statement)
                status, findings = _scan(_new("tests/test_optional_backend.py", source))
                self.assertEqual(status, 1)
                self.assertTrue(all(f["severity"] == "error" for f in findings))

    def test_skip_in_new_go_test_is_still_red(self):
        source = (
            "package checkout\n"
            "func TestPayment(t *testing.T) {\n"
            "    if unavailable() {\n"
            '        t.Skip("service offline")\n'
            "    }\n"
            '    if !paymentWorks() { t.Fatal("payment failed") }\n'
            "}\n"
        )
        status, findings = _scan(_new("pkg/checkout_test.go", source))
        self.assertEqual(status, 1)
        self.assertEqual([f["severity"] for f in findings], ["error"])

    def test_unconditional_constant_and_unknown_markers_stay_red(self):
        for marker in (
            "@pytest.mark.skip(reason='disabled')",
            "@pytest.mark.skipif(True, reason='disabled')",
            "@pytest.mark.skipif('True', reason='disabled')",
            "@pytest.mark.skipif(True or available(), reason='disabled')",
        ):
            with self.subTest(marker=marker):
                status, findings = _scan(_new("tests/test_optional_backend.py", _optional_test(marker)))
                self.assertEqual(status, 1)
                self.assertEqual([f["severity"] for f in findings], ["error"])

    def test_helper_and_fixture_files_are_not_new_standalone_tests(self):
        source = _optional_test()
        for path in ("tests/conftest.py", "tests/helper.py"):
            with self.subTest(path=path):
                status, findings = _scan(_new(path, source))
                self.assertEqual(status, 1)
                self.assertEqual([f["severity"] for f in findings], ["error"])

    def test_new_dummy_test_does_not_qualify_as_optional_real_check(self):
        source = _optional_test().replace("assert backend.read() == 'ready'", "assert True")
        status, findings = _scan(_new("tests/test_optional_backend.py", source))
        self.assertEqual(status, 1)
        self.assertEqual([f["severity"] for f in findings], ["error"])

    def test_module_marker_does_not_qualify_when_collection_hooks_are_present(self):
        source = (
            'import pytest\n'
            'pytestmark = pytest.mark.skipif(not available(), reason="offline")\n'
            'def pytest_collection_modifyitems(items):\n'
            '    items.clear()\n'
            '\n'
            'def test_health():\n'
            '    assert service.health() == "ok"\n'
        )
        status, findings = _scan(_new("tests/test_optional_backend.py", source))
        self.assertEqual(status, 1)
        self.assertEqual([f["severity"] for f in findings], ["error"])

    def test_added_test_alongside_production_code_retains_warning(self):
        diff = _new("tests/test_optional_backend.py", _optional_test()) + _changed(
            "backend.py", "def read():\n    return None\n", "def read():\n    return 'ready'\n",
        )
        status, findings = _scan(diff)
        self.assertEqual(status, 0)
        self.assertEqual([f["severity"] for f in findings], ["warning"])

    def test_new_file_mixed_conditional_and_unconditional_skips_stays_red(self):
        source = (
            'import pytest\n'
            'pytestmark = [pytest.mark.skipif(not available(), reason="offline"), pytest.mark.skip(reason="disabled")]\n'
            'def test_health():\n'
            '    assert service.health() == "ok"\n'
        )
        status, findings = _scan(_new("tests/test_optional_backend.py", source))
        self.assertEqual(status, 1)
        self.assertEqual([f["severity"] for f in findings], ["error"])


if __name__ == "__main__":
    unittest.main()
