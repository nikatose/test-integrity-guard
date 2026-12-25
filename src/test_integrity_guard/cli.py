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
from .analyzers import _ASSERTION, _DSL_TEST_DEFINITION, _TEST_DEFINITION, _is_test_path, analyze_diff, find_moved_out_tests, with_severity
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


def _python_test_blocks(lines: list[tuple[int, str]]) -> list[tuple[str, int, int, list[str]]]:
    """Extract test-function bodies visible in one unified-diff hunk."""
    ordered = sorted(lines, key=lambda item: item[0])
    blocks: list[tuple[str, int, int, list[str]]] = []
    for index, (start_line, source) in enumerate(ordered):
        match = re.match(r"^(\s*)def\s+(test_[A-Za-z0-9_]*)\s*\(", source)
        if not match:
            continue
        indent = len(match.group(1).expandtabs(8))
        body: list[str] = []
        end_line = start_line
        for line_number, content in ordered[index + 1:]:
            if content.strip() and len(content) - len(content.lstrip(" \t")) <= indent:
                break
            body.append(content)
            end_line = line_number
        blocks.append((match.group(2), start_line, end_line, body))
    return blocks


def _is_trivially_true_assertion(expression: str) -> bool:
    """Recognize literal assertions that cannot meaningfully test behavior."""
    import ast

    try:
        node = ast.parse(expression.strip(), mode="eval").body
    except SyntaxError:
        return False

    if isinstance(node, ast.Constant):
        return bool(node.value)
    if (
        isinstance(node, ast.UnaryOp)
        and isinstance(node.op, ast.Not)
        and isinstance(node.operand, ast.Constant)
    ):
        return not bool(node.operand.value)
    if isinstance(node, ast.Compare) and len(node.ops) == 1 and len(node.comparators) == 1:
        try:
            left = ast.literal_eval(node.left)
            right = ast.literal_eval(node.comparators[0])
        except (ValueError, TypeError):
            return False
        operation = node.ops[0]
        if isinstance(operation, (ast.Eq, ast.Is)):
            return left == right
        if isinstance(operation, (ast.NotEq, ast.IsNot)):
            return left != right
        if isinstance(operation, ast.Gt):
            return left > right
        if isinstance(operation, ast.GtE):
            return left >= right
        if isinstance(operation, ast.Lt):
            return left < right
        if isinstance(operation, ast.LtE):
            return left <= right
    return False


def _has_meaningful_python_check(body: list[str]) -> bool:
    for source in body:
        stripped = source.strip()
        if not stripped or stripped.startswith("#"):
            continue
        assertion = re.match(r"^assert\s+(.+?)(?:,\s*.+)?$", stripped)
        if assertion:
            if not _is_trivially_true_assertion(assertion.group(1)):
                return True
            continue
        if _ASSERTION.search(source):
            return True
    return False


def _meaningful_test_names(path: str, source: list[str]) -> set[str]:
    """Return test names whose added bodies contain a non-trivial check."""
    if path.lower().endswith(".py"):
        blocks = _python_test_blocks(list(enumerate(source, start=1)))
        return {
            name for name, _, _, body in blocks
            if _has_meaningful_python_check(body)
        }

    definitions = {
        match.group(1)
        for line in source
        for pattern in (_TEST_DEFINITION, _DSL_TEST_DEFINITION)
        if (match := pattern.search(line))
    }
    if not definitions:
        return set()
    has_check = any(
        _ASSERTION.search(line)
        and not re.search(r"\bassert\s+(?:True|1\s*==\s*1|0\s*==\s*0)\s*;?\s*$", line.strip())
        for line in source
    )
    return definitions if has_check else set()


def _python_tests_losing_all_checks(diff_text: str) -> set[tuple[str, int]]:
    """Find removed Python assertions whose surviving test body has no real check."""
    groups: dict[tuple[str, int | None], list] = {}
    for item in parse_unified_diff(diff_text):
        if item.path.lower().endswith(".py") and _is_test_path(item.path):
            groups.setdefault((item.path, item.hunk_id), []).append(item)

    lost: set[tuple[str, int]] = set()
    for (path, _), items in groups.items():
        old_lines = [
            (item.old_line, item.content)
            for item in items
            if item.kind in {"context", "delete"} and item.old_line is not None
        ]
        new_lines = [
            (item.new_line, item.content)
            for item in items
            if item.kind in {"context", "add"} and item.new_line is not None
        ]
        old_blocks = _python_test_blocks(old_lines)
        new_blocks = {
            name: body for name, _, _, body in _python_test_blocks(new_lines)
        }
        for item in items:
            if item.kind != "delete" or item.old_line is None:
                continue
            stripped = item.content.strip()
            assertion = re.match(r"^assert\s+(.+?)(?:,\s*.+)?$", stripped)
            is_assertion = bool(assertion) or bool(_ASSERTION.search(item.content))
            if not is_assertion:
                continue
            old_block = next(
                (
                    (name, body)
                    for name, first, last, body in old_blocks
                    if first <= item.old_line <= last
                ),
                None,
            )
            if old_block is None:
                continue
            name, _ = old_block
            new_body = new_blocks.get(name)
            if new_body is not None and not _has_meaningful_python_check(new_body):
                lost.add((path, item.old_line))
    return lost


def _deleted_test_file_paths(diff_text: str) -> set[str]:
    """Return whole-file test deletions that lack a meaningful test replacement."""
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
                raw = line[4:].split("\t", 1)[0].strip()
                old_path = None if raw == "/dev/null" else _decode_path(raw, "a/")
            elif line.startswith("+++ "):
                raw = line[4:].split("\t", 1)[0].strip()
                new_path = "/dev/null" if raw == "/dev/null" else _decode_path(raw, "b/")
            elif line.startswith("-") and not line.startswith("---"):
                removed_source.append(line[1:])
            elif line.startswith("+") and not line.startswith("+++"):
                added_source.append(line[1:])

        if new_path == "/dev/null" and old_path and _is_test_path(old_path):
            source = "\n".join(removed_source)
            names = {match.group(1) for pattern in definition_patterns for match in pattern.finditer(source)}
            deleted.append((old_path, names))
        elif old_path is None and new_path and _is_test_path(new_path):
            source = "\n".join(added_source)
            names = {match.group(1) for pattern in definition_patterns for match in pattern.finditer(source)}
            added.append((new_path, names))

    unmatched: set[str] = set()
    for old_path, old_names in deleted:
        old_basename = old_path.rsplit("/", 1)[-1].lower()
        has_replacement = False
        for new_path, new_names in added:
            meaningful_names = _meaningful_test_names(
                new_path,
                next(
                    (
                        [
                            line[1:]
                            for line in chunk.splitlines()
                            if line.startswith("+") and not line.startswith("+++")
                        ]
                        for chunk in chunks
                        if f"+++ b/{new_path}" in chunk
                    ),
                    [],
                ),
            )
            new_basename = new_path.rsplit("/", 1)[-1].lower()
            if meaningful_names and (
                old_basename == new_basename or old_names.intersection(meaningful_names)
            ):
                has_replacement = True
                break
        if not has_replacement:
            unmatched.add(old_path)
    return unmatched

def _apply_mode(findings: list[Finding], diff_text: str, mode: str) -> list[Finding]:
    """Apply strict/quiet severities without changing the underlying findings."""
    if mode == "strict":
        return findings

    deleted_paths = _deleted_test_file_paths(diff_text)
    empty_check_lines = _python_tests_losing_all_checks(diff_text)
    result: list[Finding] = []
    for finding in findings:
        blocking = (
            finding.rule_id in _QUIET_BLOCKING_RULES
            or (finding.rule_id == "TIG001" and finding.path in deleted_paths)
            or (finding.rule_id == "TIG002" and (finding.path, finding.line) in empty_check_lines)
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
