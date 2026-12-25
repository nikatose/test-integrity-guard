"""Command-line interface for scanning unified diffs."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import TextIO

from . import __version__
from .analyzers import analyze_diff, find_moved_out_tests, with_severity
from .diff_parser import has_malformed_hunk, parse_unified_diff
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
        "--fail-on",
        choices=("none", "warning", "error"),
        default="warning",
        help="Exit with status 1 only when a finding meets this severity (default: warning).",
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
    threshold = severity_order.get(args.fail_on)
    should_fail = threshold is not None and any(
        severity_order.get(finding.severity, 0) >= threshold for finding in findings
    )
    return 1 if should_fail else 0


if __name__ == "__main__":
    raise SystemExit(main())
