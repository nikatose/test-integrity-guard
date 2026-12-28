"""Command-line interface for scanning unified diffs."""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path, PurePosixPath

from . import __version__
from .analyzers import analyze_diff, find_moved_out_tests, with_severity
from .config_rules import find_disabled_workflows
from .diff_parser import _decode_path, _DIFF_HEADER_RE, has_malformed_hunk, parse_unified_diff
from .models import Finding
from .explanations import explanation_for
from .simple_output import agent_message, render_simple


from .rendering import (
    _group_findings,
    _render_text,
    _escape,
    _render_github,
)
from .quiet_mode import (
    _QUIET_BLOCKING_RULES,
    _QUIET_TEST_SOURCE_EXTENSIONS,
    _is_quiet_test_source,
    _python_test_blocks,
    _is_trivially_true_assertion,
    _executable_lines,
    _has_meaningful_python_check,
    _python_tests_losing_all_checks,
    _deleted_test_file_paths,
    _js_brace_delta,
    _js_find_brace,
    _javascript_test_blocks,
    _has_meaningful_javascript_check,
    _javascript_tests_losing_all_checks,
    _apply_mode,
)


def _parser(*, local: bool = False) -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="tig check" if local else "test-integrity-guard",
        description="Check current Git changes against HEAD." if local else "Find suspicious test changes in a unified diff.",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {__version__}",
    )
    if not local:
        parser.add_argument(
            "diff", nargs="?", default="-",
            help="Path to a unified diff file, or '-' to read stdin (default).",
        )
    parser.add_argument(
        "--mode",
        choices=("strict", "quiet"),
        default="quiet" if local else None,
        help="quiet (default) blocks high-risk changes; strict blocks warnings too by default.",
    )
    parser.add_argument(
        "--fail-on",
        choices=("none", "warning", "error"),
        default=None,
        help="Strict-mode exit threshold (default: warning); on the diff CLI, an explicit --fail-on without --mode selects strict for compatibility. Quiet fails only on errors.",
    )
    parser.add_argument(
        "--format",
        choices=("text", "json", "github"),
        default="text",
        help="Output format (default: text).",
    )
    parser.add_argument(
        "--explain", action="store_true",
        help="Add plain-language review guidance (does not change findings or exit status).",
    )
    parser.add_argument("--simple", action="store_true", default=local,
                        help="Short human-readable output (text format only).")
    parser.add_argument(
        "--lang", choices=("ru", "en"), default="en",
        help="Language for text output and --explain (default: en).",
    )
    if local:
        parser.add_argument("--copy", action="store_true", help="Copy the red-findings request on macOS (text output only).")
    return parser


def _reject_opaque_source(diff_text: str) -> None:
    """Binary assets are out of scope, but opaque test/config source is not clean."""
    paths: tuple[str | None, str | None] = (None, None)
    for raw in diff_text.split("\n"):
        line = raw.rstrip("\r")
        if line.startswith("diff --git "):
            match = _DIFF_HEADER_RE.match(line)
            paths = ((_decode_path(match.group(1), "a/"), _decode_path(match.group(2), "b/"))
                     if match else (None, None))
        elif (line.startswith("Binary files ") and line.endswith(" differ")) or line == "GIT binary patch":
            # A binary marker has no textual file-header fallback. Unknown
            # identity is not evidence that the file is out of scope.
            if not all(paths):
                raise ValueError("cannot scan binary patch with unresolved paths")
            for path in paths:
                if path is None:
                    continue
                name = PurePosixPath(path).name
                if (_is_quiet_test_source(path) or ".github/workflows/" in path
                        or name in {"conftest.py", "pytest.ini", "pyproject.toml", "setup.cfg", "tox.ini",
                                    "package.json", "Makefile", ".gitlab-ci.yml"}
                        or re.fullmatch(r"(?:jest|vitest)\.config\.[cm]?[jt]s(?:on)?", name)):
                    raise ValueError("cannot scan binary test or test-configuration source")


def scan_diff(diff_text: str, mode: str) -> list[Finding]:
    """Shared scanner entry point for CLI and local integrations."""
    # stdin can use surrogateescape: an undecodable byte must not silently
    # become unrecognized source text.
    try:
        diff_text.encode("utf-8")
    except UnicodeError as exc:
        raise ValueError("cannot read diff: input is not UTF-8") from exc
    if "\x00" in diff_text:
        raise ValueError("cannot read diff: unexpected binary data")
    if has_malformed_hunk(diff_text):
        raise ValueError("malformed diff: invalid or incomplete patch")
    _reject_opaque_source(diff_text)
    findings = with_severity(analyze_diff(parse_unified_diff(diff_text)))
    findings += find_moved_out_tests(diff_text)
    findings += find_disabled_workflows(diff_text)
    return _apply_mode(findings, diff_text, mode)


def main(argv: list[str] | None = None) -> int:
    """Run the CLI. Return 1 when findings exist, 0 when clean, 2 on input errors."""
    args = _parser().parse_args(argv)
    # Keep scripts explicitly selecting the legacy threshold working.
    # Ordinary invocations without either option use Quiet.
    if args.mode is None:
        args.mode = "strict" if args.fail_on is not None else "quiet"

    try:
        if args.diff == "-":
            diff_text = sys.stdin.read()
        else:
            diff_text = Path(args.diff).read_text(encoding="utf-8")
    except (OSError, UnicodeError) as exc:
        print("ОШИБКА: не удалось прочитать изменения." if args.lang == "ru" and args.format == "text" else f"error: cannot read diff: {exc}", file=sys.stderr)
        return 2

    return _run_scan(args, diff_text)


def scan_snapshots(diff_text: str, staged_diff: str, mode: str) -> list[Finding]:
    findings = scan_diff(diff_text, mode)
    if staged_diff and staged_diff != diff_text:
        findings = list(dict.fromkeys(findings + scan_diff(staged_diff, mode)))
    return findings


def _run_scan(args: argparse.Namespace, diff_text: str, staged_diff: str = "") -> int:
    try:
        findings = scan_snapshots(diff_text, staged_diff, args.mode)
    except (ValueError, RecursionError, OverflowError) as exc:
        print("ОШИБКА: изменения не удалось проверить; нужна ручная проверка." if args.lang == "ru" and args.format == "text" else f"error: {exc}", file=sys.stderr)
        return 2

    if re.search(r"(?m)^(?:Binary files .* differ\r?$|GIT binary patch\r?$)", diff_text + "\n" + staged_diff):
        print("Примечание: двоичные файлы не проверялись как текст." if args.lang == "ru" and args.format == "text" else "note: binary assets were not analyzed as text.", file=sys.stderr)

    if args.format == "json":
        by_rule: dict[str, int] = {}
        by_severity: dict[str, int] = {}
        for finding in findings:
            by_rule[finding.rule_id] = by_rule.get(finding.rule_id, 0) + 1
            by_severity[finding.severity] = by_severity.get(finding.severity, 0) + 1

        report = {
            "findings": [finding.to_dict() for finding in findings],
            "summary": {
                "total": len(findings),
                "by_rule": dict(sorted(by_rule.items())),
                "by_severity": dict(sorted(by_severity.items())),
            },
        }
        if args.explain:
            # Parallel array indexed by finding order; original fields remain
            # byte-compatible when the opt-in flag isn't passed.
            report["explanations"] = [
                {"finding_index": index, **explanation_for(finding, args.lang)}
                for index, finding in enumerate(findings)
            ]
        print(json.dumps(report, indent=2, ensure_ascii=not args.explain))
    elif args.format == "github":
        _render_github(findings, sys.stdout, args.explain, args.lang)
    elif args.simple:
        render_simple(findings, sys.stdout, args.lang)
        if getattr(args, "copy", False):
            from .local_check import copy_message
            copy_message(agent_message(findings, args.lang), args.lang)
    else:
        _render_text(findings, sys.stdout, args.explain, args.lang)

    severity_order = {"warning": 1, "error": 2}
    fail_on = "error" if args.mode == "quiet" else (args.fail_on or "warning")
    threshold = severity_order.get(fail_on)
    should_fail = threshold is not None and any(
        severity_order.get(finding.severity, 0) >= threshold for finding in findings
    )
    return 1 if should_fail else 0


if __name__ == "__main__":
    raise SystemExit(main())
