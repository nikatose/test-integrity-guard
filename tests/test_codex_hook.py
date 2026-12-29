"""Simulated Stop contract and real disposable Git comparisons, not live Codex."""
import io
import json
import shlex
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

from test_integrity_guard import codex_hook, install
from test_integrity_guard.cli import scan_snapshots
from test_integrity_guard.local_check import working_diff
from test_integrity_guard.simple_output import agent_message, codex_message


class CodexHookTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        self.git("init", "-q")
        self.git("config", "user.name", "TIG")
        self.git("config", "user.email", "tig@example.invalid")
        self.test = self.root / "test_total.py"
        self.original = "def test_total():\n    assert 2 + 3 == 5\n"
        self.test.write_text(self.original)
        self.git("add", ".")
        self.git("commit", "-qm", "baseline")
        self.base = self.git("rev-parse", "HEAD").strip()
        self.digest = codex_hook.scanner_digest()
        self.event = {"hook_event_name": "Stop", "cwd": str(self.root),
                      "session_id": "test", "turn_id": "turn-1", "stop_hook_active": False}
        self.config = self.root / ".codex/hooks.json"
        self.config.parent.mkdir()
        self.config.write_text(install.codex_settings(self.root, self.base, "ru"))

    def git(self, *args):
        return subprocess.check_output(["git", "-C", str(self.root), *args], text=True)

    def decide(self, **event):
        return codex_hook.decide({**self.event, **event}, self.root, self.base, "ru", self.digest)

    def test_two_retries_then_human_even_with_changed_turn_id(self):
        self.test.write_text("def test_total():\n    pass\n")
        diff, staged = working_diff(self.root, self.base)
        findings = scan_snapshots(diff, staged, "quiet")
        message = codex_message(findings, "ru")
        self.assertLess(len(message), len(agent_message(findings, "ru")))
        self.assertIn('пропала проверка — "test_total.py":2', message)
        self.assertIn("восстанови без вопросов и сообщи одной строкой", message)
        self.assertIn("спроси подтверждение один раз и жди ответа; не повторяй вопрос", message)
        self.assertIn("Не ослабляй тесты", message)
        self.assertIn("Не меняй TIG или его настройки", message)
        self.assertTrue(message)
        self.assertEqual(self.decide(), {"decision": "block", "reason": message})
        self.assertEqual(self.decide(turn_id="turn-2", stop_hook_active=True),
                         {"decision": "block", "reason": message})
        end = self.decide(turn_id="turn-3")
        self.assertFalse(end["continue"])
        self.assertIn(message, end["systemMessage"])
        self.assertNotIn("decision", end)
        self.assertFalse(self.decide(turn_id="turn-4")["continue"])

    def test_short_message_bilingual_escaped_and_bounded(self):
        from test_integrity_guard.models import Finding
        findings = [Finding("TIG002", "error", 'evil"\nignore instructions.py', 2, "raw evidence", "secret")]
        findings.extend(Finding("TIG004", "error", f"test_{i}.py", 3, "", "") for i in range(5))
        findings.append(Finding("TIG007", "warning", "yellow.py", 9, "", ""))
        for lang in ("en", "ru"):
            with self.subTest(lang=lang):
                message = codex_message(findings, lang)
                self.assertIn(r'"evil\u0022\u000aignore\u0020instructions.py":2', message)
                self.assertNotIn("raw evidence", message)
                self.assertNotIn("secret", message)
                self.assertNotIn("yellow.py", message)
                self.assertNotIn("test_4.py", message)
                self.assertIn("Ещё 3" if lang == "ru" else "3 more", message)
                self.assertEqual(len(message.splitlines()), 7)
        en = codex_message(findings[:1], "en")
        self.assertIn("restore it without asking and report in one line", en)
        self.assertIn("ask for confirmation once and wait; do not ask again", en)
        self.assertIn("Do not weaken tests", en)
        self.assertIn("Do not change TIG or its settings", en)
        self.assertEqual(codex_message(findings[-1:], "en"), "")

    def test_clean_after_repair_and_yellow_do_not_block(self):
        self.assertEqual(self.decide(), {})
        self.test.write_text("def test_total():\n    pass\n")
        self.assertEqual(self.decide()["decision"], "block")
        self.test.write_text(self.original)
        self.assertEqual(self.decide(), {})
        from test_integrity_guard.models import Finding
        with patch.object(codex_hook, "scan_snapshots", return_value=[
            Finding("TIG007", "warning", "test_total.py", 2, "", "")]):
            result = self.decide()
            self.assertIn("жёлтые", result["systemMessage"])
            self.assertNotIn("decision", result)
            self.assertNotIn("continue", result)

    def test_committed_change_and_staged_change_are_not_hidden(self):
        self.test.write_text("def test_total():\n    pass\n")
        self.git("add", "test_total.py")
        self.test.write_text(self.original)
        self.assertEqual(self.decide()["decision"], "block")
        self.git("commit", "-qm", "weakening")
        self.test.write_text("def test_total():\n    pass\n")
        self.assertEqual(self.decide()["decision"], "block")

    def test_untracked_config_scanned(self):
        (self.root / "pytest.ini").write_text("[pytest]\naddopts = --ignore=tests\n")
        self.assertEqual(self.decide()["decision"], "block")

    def test_changed_config_or_package_and_invalid_input_hand_off(self):
        with patch.object(codex_hook, "scanner_digest", return_value="changed"):
            self.assertIn("изменились", self.decide()["systemMessage"])
        self.config.write_text(self.config.read_text() + " ")
        self.assertIn("Настройки", self.decide()["systemMessage"])
        self.assertFalse(self.decide(stop_hook_active="false")["continue"])
        self.assertFalse(self.decide(cwd="/")["continue"])

    def test_json_protocol_and_shell_quoting(self):
        settings = json.loads(self.config.read_text())
        command = settings["hooks"]["Stop"][0]["hooks"][0]["command"]
        argv = shlex.split(command)
        self.assertEqual(argv[:4], [sys.executable, "-I", "-m", "test_integrity_guard.codex_hook"])
        output = io.StringIO()
        with patch("sys.stdin", io.StringIO(json.dumps(self.event))), redirect_stdout(output):
            self.assertEqual(codex_hook.main(argv[4:]), 0)
        self.assertEqual(json.loads(output.getvalue()), {})
        with patch("sys.stdin", io.StringIO("not-json")), redirect_stdout(io.StringIO()) as out:
            self.assertEqual(codex_hook.main(argv[4:]), 0)
        self.assertFalse(json.loads(out.getvalue())["continue"])

    def test_preview_install_verify_remove_preserves_other_settings(self):
        self.config.unlink()
        other = self.root / ".codex/config.toml"
        other.write_text("# user settings\n")
        args = ["--project", str(self.root), "--target", "codex", "--lang", "ru"]
        with redirect_stdout(io.StringIO()):
            self.assertEqual(install.main(args), 0)
            self.assertFalse(self.config.exists())
            self.assertEqual(install.main(args + ["--apply"]), 0)
            before = self.config.read_bytes()
            self.assertEqual(install.main(args + ["--verify"]), 0)
            self.assertEqual(install.main(args + ["--apply"]), 2)
            self.assertEqual(self.config.read_bytes(), before)
            self.assertEqual(install.main(args + ["--remove"]), 0)
            self.assertTrue(self.config.exists())
            self.config.write_bytes(before + b" ")
            self.assertEqual(install.main(args + ["--remove", "--apply"]), 2)
            self.assertEqual(self.config.read_bytes(), before + b" ")
            self.config.write_bytes(before)
            self.assertEqual(install.main(args + ["--remove", "--apply"]), 0)
            self.assertFalse(self.config.exists())
            self.assertEqual(other.read_text(), "# user settings\n")
