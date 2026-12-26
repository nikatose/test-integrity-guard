import io
import unittest
from contextlib import redirect_stdout, redirect_stderr
from pathlib import Path
from unittest.mock import patch

from test_integrity_guard.cli import main
from test_integrity_guard.models import Finding
from test_integrity_guard.simple_output import render_simple
from test_explanations import CASES, RULE_CASES


def run(diff, *options):
    output = io.StringIO()
    with patch("sys.stdin", io.StringIO(diff)), redirect_stdout(output), redirect_stderr(io.StringIO()):
        code = main(list(options))
    return code, output.getvalue()


class SimpleOutputTests(unittest.TestCase):
    def test_each_rule_both_languages_preserves_exit_status_and_machine_formats(self):
        for rule, filename in RULE_CASES.items():
            diff = (CASES / filename).read_text()
            for mode in ("quiet", "strict"):
                for lang in ("ru", "en"):
                    with self.subTest(rule=rule, mode=mode, lang=lang):
                        options = ("--mode", mode, "--lang", lang)
                        rc, result = run(diff, *options, "--simple")
                        self.assertEqual(rc, run(diff, *options)[0])
                        self.assertNotIn(rule, result)
                        self.assertRegex(result, r"^(?:🔴 СТОП|🟡 ВНИМАНИЕ)" if lang == "ru" else r"^(?:🔴 STOP|🟡 WARNING)")
                        for fmt in ("json", "github"):
                            self.assertEqual(run(diff, *options, "--format", fmt, "--explain"),
                                             run(diff, *options, "--format", fmt, "--explain", "--simple"))
                        if lang == "ru":
                            self.assertNotRegex(result, r"\b(?:assertion|diff|ERROR|WARNING)\b")
                            self.assertRegex(run(diff, *options)[1], r"^(?:ОШИБКА|ПРЕДУПРЕЖДЕНИЕ)")

    def test_clean_is_not_guarantee(self):
        code, text = run("", "--simple", "--lang", "ru")
        self.assertEqual(code, 0)
        self.assertIn("🟢 Подозрительных изменений не найдено", text)
        self.assertIn("не гарантия", text)

    def test_grouping_red_first_limit_and_no_evidence(self):
        findings = [Finding("TIG003", "warning", "a.py", 1, "english raw", "secret patch"),
                    Finding("TIG002", "error", "b\x1b.py", 2, "english raw", "secret patch"),
                    Finding("TIG002", "error", "b\x1b.py", 3, "english raw", "secret patch"),
                    Finding("TIG004", "error", "c.py", 1, "english raw", "secret patch"),
                    Finding("TIG008", "error", "d.py", 1, "english raw", "secret patch")]
        out = io.StringIO()
        render_simple(findings, out, "ru")
        text = out.getvalue()
        self.assertEqual(text.count("🔴 СТОП"), 3)
        self.assertIn("Ещё 1 находок", text)
        self.assertIn("красных 4, жёлтых 1", text)
        self.assertNotIn("secret patch", text)
        self.assertNotIn("english raw", text)
        self.assertNotIn("\x1b", text)

    def test_yellow_short(self):
        out = io.StringIO()
        render_simple([Finding("TIG007", "warning", "a.py", 1, "", "")], out, "ru")
        self.assertIn("ВНИМАНИЕ", out.getvalue())
        self.assertNotIn("Отправь агенту", out.getvalue())
