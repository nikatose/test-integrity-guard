"""Codex Stop adapter, using an immutable project baseline and shared TIG scan.

This is a local guard, not a sandbox. A removed hook cannot report its removal.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Any

from .claude_hook import _INPUT_MAX, _claim_retry, _git_text, _handoff, _localized
from .cli import scan_snapshots
from .local_check import working_diff
from .simple_output import codex_message


def scanner_digest() -> str:
    """Fingerprint installed Python sources, not repository files."""
    root = Path(__file__).resolve().parent
    digest = hashlib.sha256()
    for path in sorted(root.glob("*.py")):
        digest.update(path.name.encode("utf-8") + b"\0")
        digest.update(hashlib.sha256(path.read_bytes()).digest())
    return digest.hexdigest()


def decide(event: dict[str, Any], root: Path, base: str, lang: str,
           expected_digest: str) -> dict[str, Any]:
    def handoff(en: str, ru: str) -> dict[str, Any]:
        return _handoff(_localized(lang, en, ru), lang)

    session = event.get("session_id")
    cwd = event.get("cwd")
    if (event.get("hook_event_name") != "Stop"
            or not isinstance(event.get("stop_hook_active"), bool)
            or not isinstance(session, str) or not 0 < len(session) <= 200
            or not isinstance(cwd, str) or not Path(cwd).is_absolute()):
        return handoff("Invalid Stop input.", "Некорректные данные события Stop.")
    try:
        if scanner_digest() != expected_digest:
            return handoff("Installed TIG sources changed. Verify the installation yourself.",
                           "Файлы установленного TIG изменились. Проверь установку самостоятельно.")
        actual = Path(_git_text(Path(cwd), "rev-parse", "--show-toplevel")).resolve()
        if actual != root.resolve() or not re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", base):
            return handoff("Project or pinned baseline differs; inspect the hook.",
                           "Проект или закреплённая база отличаются; проверь хук.")
        # An installed hook also checks its TIG-only config if it still runs.
        # Codex's own trust review is the first check for changed definitions.
        from .install import _target, codex_settings
        config = _target(actual, ".codex/hooks.json")
        expected = codex_settings(actual, base, lang).encode("utf-8")
        with config.open("rb") as stream:
            if stream.read(len(expected) + 1) != expected:
                return handoff("TIG hook settings changed. Review them yourself.",
                               "Настройки хука TIG изменились. Проверь их самостоятельно.")
        diff, staged = working_diff(actual, baseline=base)
        findings = scan_snapshots(diff, staged, "quiet")
        message = codex_message(findings, lang)
        if not message:
            if findings:
                return {"systemMessage": _localized(lang, "TIG: yellow signals need review; run tig check.",
                                                     "TIG: есть жёлтые сигналы; проверь tig check.")}
            return {}
        # Session/worktree bound intentionally survives fresh continuation turn IDs.
        # If another Stop hook has already continued, our slots still bound TIG.
        if _claim_retry(actual, session, limit=2, namespace="tig-codex-stop"):
            return {"decision": "block", "reason": message}
        return _handoff(message, lang)
    except Exception:
        return handoff("The scan could not be completed; review changes manually. CI remains required.",
                       "Проверка не завершилась; проверь изменения вручную. CI остаётся обязательным.")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="tig-codex-hook")
    parser.add_argument("--project-root", required=True, type=Path)
    parser.add_argument("--base", required=True)
    parser.add_argument("--digest", required=True)
    parser.add_argument("--lang", choices=("en", "ru"), default="en")
    args = parser.parse_args(argv)
    try:
        raw = sys.stdin.read(_INPUT_MAX + 1)
        if len(raw) > _INPUT_MAX:
            raise ValueError("oversized event")
        event = json.loads(raw)
        if not isinstance(event, dict):
            raise ValueError("invalid event")
        output = decide(event, args.project_root, args.base, args.lang, args.digest)
    except (ValueError, UnicodeError, RecursionError):
        output = _handoff(_localized(args.lang, "Invalid Stop input.", "Некорректные данные Stop."), args.lang)
    print(json.dumps(output, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
