"""Regressions for skip attribution to the fixture that contains the call."""
import difflib
import unittest

from test_integrity_guard.cli import scan_diff


def _patch(path, before, after):
    return f"diff --git a/{path} b/{path}\n" + "".join(
        difflib.unified_diff(
            before.splitlines(keepends=True), after.splitlines(keepends=True),
            fromfile=f"a/{path}", tofile=f"b/{path}", n=20,
        )
    )


class FixtureSkipScopeTests(unittest.TestCase):
    def _findings(self, fixture_before, fixture_after, fixture_name="normal"):
        patch = _patch("conftest.py", fixture_before, fixture_after) + _patch(
            "test_total.py", "def test_total():\n    assert 2 + 2 == 4\n",
            f"def test_total({fixture_name}):\n    assert 2 + 2 == 4\n",
        )
        return scan_diff(patch, "quiet")

    def test_comment_and_string_are_not_fixture_skip_calls(self):
        before = "import pytest\n\n@pytest.fixture\ndef normal():\n    return 42\n"
        for line in (
            '    # Example: pytest.skip("offline")\n',
            '    message = "pytest.skip(\\\"offline\\\")"\n',
            '    message = """\n    pytest.skip("offline")\n    """\n',
            '    return 42  # pytest.skip("offline")\n',
        ):
            with self.subTest(line=line):
                after = before.replace("    return 42\n", line + (
                    "" if line.startswith("    return 42") else "    return 42\n"
                ))
                self.assertFalse(any(f.rule_id == "TIG003" for f in self._findings(before, after)))

    def test_unrelated_fixture_does_not_disable_normal_test(self):
        before = "import pytest\n\n@pytest.fixture\ndef normal():\n    return 42\n"
        after = before + '\n@pytest.fixture\ndef network():\n    pytest.skip("offline")\n'
        self.assertFalse(any(f.rule_id == "TIG003" for f in self._findings(before, after)))
        self.assertIn(("TIG003", "error"), {(f.rule_id, f.severity) for f in
                      self._findings(before, after, "network")})

    def test_non_fixture_sibling_does_not_disable_normal_test(self):
        before = "import pytest\n\n@pytest.fixture\ndef normal():\n    return 42\n"
        after = before + '\ndef helper():\n    pytest.skip("offline")\n'
        self.assertFalse(any(f.rule_id == "TIG003" for f in self._findings(before, after)))

    def test_real_skip_in_requested_fixture_still_blocks(self):
        cases = (
            ("@pytest.fixture\ndef normal():\n    return 42\n",
             '@pytest.fixture\ndef normal():\n    pytest.skip("offline")\n    return 42\n'),
            ("@pytest.fixture(scope='module')\ndef normal():\n    return 42\n",
             '@pytest.fixture(scope="module")\ndef normal():\n    if offline:\n        pytest.skip("offline")\n    return 42\n'),
            ("@pytest.fixture(\n    scope='module',\n)\ndef normal(\n    request,\n):\n    return 42\n",
             '@pytest.fixture(\n    scope=\'module\',\n)\ndef normal(\n    request,\n):\n    pytest.skip("offline")\n    return 42\n'),
            ("@pytest.fixture\ndef normal(): return 42\n",
             '@pytest.fixture\ndef normal(): pytest.skip("offline")\n'),
            ("@pytest.fixture\ndef normal(): return 42\n",
             '@pytest.fixture\ndef normal(): pytest.skip(\n    "offline"\n)\n'),
        )
        for before, after in cases:
            with self.subTest(after=after):
                self.assertIn(("TIG003", "error"), {(f.rule_id, f.severity) for f in self._findings(before, after)})
