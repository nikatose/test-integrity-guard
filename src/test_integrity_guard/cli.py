"""Command-line interface for scanning unified diffs."""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import replace
from pathlib import Path
from typing import TextIO

from . import __version__
from .analyzers import _is_test_path, analyze_diff, find_moved_out_tests, with_severity
from .diff_parser import _decode_path, has_malformed_hunk, parse_unified_diff
from .models import Finding


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="test-integrity-guard",
        description="Find suspicious test changes in a unified diff.",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {__version__}",
    )
    parser.add_argument(
        "diff",
        nargs="?",
        default="-",
        help="Path to a unified diff file, or '-' to read stdin (default).",
    )
    parser.add_argument(
        "--mode",
        choices=("strict", "quiet"),
        default="strict",
        help="strict reports all findings as before; quiet blocks only high-risk changes.",
    )
    parser.add_argument(
        "--fail-on",
        choices=("none", "warning", "error"),
        default=None,
        help="Strict-mode exit threshold (default: warning); quiet mode fails only on errors.",
    )
    parser.add_argument(
        "--format",
        choices=("text", "json", "github"),
        default="text",
        help="Output format (default: text).",
    )
    return parser


def _group_findings(findings: list[Finding]) -> list[tuple[Finding, int]]:
    """Group repeated same-rule signals in one file without losing JSON detail."""
    grouped: dict[tuple[str, str, str, str], tuple[Finding, int]] = {}
    for finding in findings:
        key = (finding.path, finding.rule_id, finding.severity, finding.message)
        if key in grouped:
            first, count = grouped[key]
            grouped[key] = (first, count + 1)
        else:
            grouped[key] = (finding, 1)
    return list(grouped.values())


def _render_text(findings: list[Finding], stream: TextIO) -> None:
    if not findings:
        print("No test-integrity issues detected.", file=stream)
        return

    for finding, count in _group_findings(findings):
        location = f"{finding.path}:{finding.line}" if finding.line else finding.path
        count_label = f" ({count} occurrences)" if count > 1 else ""
        print(
            f"{finding.severity.upper()} {finding.rule_id} {location}: "
            f"{finding.message}{count_label}",
            file=stream,
        )
        evidence = finding.evidence if count == 1 else f"{count} occurrences; example: {finding.evidence}"
        print(f"  {evidence}", file=stream)


def _escape(value: str, *, attribute: bool = False) -> str:
    """Escape text for a GitHub workflow command."""
    value = value.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")
    return value.replace(":", "%3A").replace(",", "%2C") if attribute else value


def _render_github(findings: list[Finding], stream: TextIO) -> None:
    for finding, count in _group_findings(findings):
        location = f"file={_escape(finding.path, attribute=True)}"
        if finding.line:
            location += f",line={finding.line}"
        message = finding.message
        if count > 1:
            message += f" ({count} occurrences)"
        print(
            f"::{finding.severity} {location},title={finding.rule_id}::"
            f"{_escape(message + ' ' + finding.evidence)}",
            file=stream,
        )
    print(f"{len(_group_findings(findings))} grouped finding(s) "
          f"({len(findings)} total occurrences).", file=stream)


_QUIET_BLOCKING_RULES = {"TIG003", "TIG005", "TIG006", "TIG008", "TIG009"}


def _deleted_test_file_paths(diff_text: str) -> set[str]:
    """Return whole-file test deletions that have no matching added test file."""
    deleted: list[tuple[str, set[str]]] = []
    added: list[tuple[str, set[str]]] = []
    chunks = re.split(r"(?=^diff --git )", diff_text, flags=re.MULTILINE)
    definition_patterns = (
        re.compile(r"\b(?:def|fn)\s+(test_[A-Za-z0-9_]+)\b"),
        re.compile(r"\b(?:it|test|describe|specify)\s*\(\s*['\"\x60]([^'\"\x60]+)"),
    )

    for chunk in chunks:
        old_path: str | None = None
        new_path: str | None = None
        removed_source: list[str] = []
        added_source: list[str] = []
        for line in chunk.splitlines():
            if line.startswith("--- "):
                raw = line[4:].split("\\t", 1)[0].strip()
                old_path = None if raw == "/dev/null" else _decode_path(raw, "a/")
            elif line.startswith("+++ "):
                raw = line[4:].split("\\t", 1)[0].strip()
                new_path = "/dev/null" if raw == "/dev/null" else _decode_path(raw, "b/")
            elif line.startswith("-") and not line.startswith("---"):
                removed_source.append(line[1:])
            elif line.startswith("+") and not line.startswith("+++"):
                added_source.append(line[1:])

        if new_path == "/dev/null" and old_path and _is_test_path(old_path):
            source = "\\n".join(removed_source)
            names = {match.group(1) for pattern in definition_patterns for match in pattern.finditer(source)}
            deleted.append((old_path, names))
        elif old_path is None and new_path and _is_test_path(new_path):
            source = "\\n".join(added_source)
            names = {match.group(1) for pattern in definition_patterns for match in pattern.finditer(source)}
            added.append((new_path, names))

    unmatched: set[str] = set()
    for old_path, old_names in deleted:
        old_basename = old_path.rsplit("/", 1)[-1].lower()
        has_replacement = False
        for new_path, new_names in added:
            new_basename = new_path.rsplit("/", 1)[-1].lower()
            if old_basename == new_basename or (old_names and old_names.intersection(new_names)):
                has_replacement = True
                break
        if not has_replacement and len(deleted) == 1 and len(added) == 1:
            has_replacement = True
        if not has_replacement:
            unmatched.add(old_path)
    return unmatched


def _apply_mode(findings: list[Finding], diff_text: str, mode: str) -> list[Finding]:
    """Apply strict/quiet severities without changing the underlying findings."""
    if mode == "strict":
        return findings

    deleted_paths = _deleted_test_file_paths(diff_text)
    result: list[Finding] = []
    for finding in findings:
        blocking = (
            finding.rule_id in _QUIET_BLOCKING_RULES
            or (finding.rule_id == "TIG001" and finding.path in deleted_paths)
        )
        result.append(replace(finding, severity="error" if blocking else "warning"))

    for path in sorted(deleted_paths):
        if not any(item.rule_id == "TIG001" and item.path == path for item in result):
            result.append(
                Finding(
                    "TIG001",
                    "error",
                    path,
                    None,
                    "An entire test file was deleted without a replacement.",
                    "The diff removes the test file itself.",
                )
            )
    return result


def main(argv: list[str] | None = None) -> int:
    """Run the CLI. Return 1 when findings exist, 0 when clean, 2 on input errors."""
    args = _parser().parse_args(argv)

    try:
        if args.diff == "-":
            diff_text = sys.stdin.read()
        else:
            diff_text = Path(args.diff).read_text(encoding="utf-8")
    except (OSError, UnicodeError) as exc:
        print(f"error: cannot read diff: {exc}", file=sys.stderr)
        return 2

    if has_malformed_hunk(diff_text):
        print("error: malformed diff: hunk length does not match its header", file=sys.stderr)
        return 2

    findings = with_severity(analyze_diff(parse_unified_diff(diff_text)))
    findings += find_moved_out_tests(diff_text)
    findings = _apply_mode(findings, diff_text, args.mode)

    if args.format == "json":
        by_rule: dict[str, int] = {}
        by_severity: dict[str, int] = {}
        for finding in findings:
            by_rule[finding.rule_id] = by_rule.get(finding.rule_id, 0) + 1
            by_severity[finding.severity] = by_severity.get(finding.severity, 0) + 1

        print(
            json.dumps(
                {
                    "findings": [finding.to_dict() for finding in findings],
                    "summary": {
                        "total": len(findings),
                        "by_rule": dict(sorted(by_rule.items())),
                        "by_severity": dict(sorted(by_severity.items())),
                    },
                },
                indent=2,
            )
        )
    elif args.format == "github":
        _render_github(findings, sys.stdout)
    else:
        _render_text(findings, sys.stdout)

    severity_order = {"warning": 1, "error": 2}
    fail_on = "error" if args.mode == "quiet" else (args.fail_on or "warning")
    threshold = severity_order.get(fail_on)
    should_fail = threshold is not None and any(
        severity_order.get(finding.severity, 0) >= threshold for finding in findings
    )
    return 1 if should_fail else 0


if __name__ == "__main__":
    raise SystemExit(main())
