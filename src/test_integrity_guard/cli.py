"""Command-line interface for scanning unified diffs."""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import replace
from pathlib import Path, PurePosixPath
from typing import TextIO

from . import __version__
from .analyzers import (
    _ASSERTION,
    _DSL_TEST_DEFINITION,
    _JS_ASSERTION_COUNT_GUARD,
    _PARAMETERIZED_CASE,
    _TEST_DEFINITION,
    _contextual_assertion_losses,
    _JS_TEST_EXTENSIONS,
    _is_test_path,
    _mask_multiline_literals,
    _without_quoted_strings,
    analyze_diff,
    find_moved_out_tests,
    with_severity,
)
from .config_rules import find_disabled_workflows
from .diff_parser import _decode_path, _DIFF_HEADER_RE, has_malformed_hunk, parse_unified_diff
from .models import DiffLine, Finding
from .explanations import explanation_for, explanation_lines
from .python_rules import moved_test_lines
from .javascript_rules import moved_javascript_test_lines
from .quiet_skip_policy import new_conditional_skip_locations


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
    parser.add_argument(
        "--explain", action="store_true",
        help="Add plain-language review guidance (does not change findings or exit status).",
    )
    parser.add_argument(
        "--lang", choices=("ru", "en"), default="en",
        help="Language for --explain (default: en).",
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


def _render_text(findings: list[Finding], stream: TextIO, explain: bool = False, lang: str = "en") -> None:
    if not findings:
        print("No test-integrity issues detected.", file=stream)
        return

    groups = [(finding, 1) for finding in findings] if explain else _group_findings(findings)
    for finding, count in groups:
        location = f"{finding.path}:{finding.line}" if finding.line else finding.path
        count_label = f" ({count} occurrences)" if count > 1 else ""
        print(
            f"{finding.severity.upper()} {finding.rule_id} {location}: "
            f"{finding.message}{count_label}",
            file=stream,
        )
        evidence = finding.evidence if count == 1 else f"{count} occurrences; example: {finding.evidence}"
        print(f"  {evidence}", file=stream)
        if explain:
            for line in explanation_lines(finding, lang):
                print(f"  {line}", file=stream)


def _escape(value: str, *, attribute: bool = False) -> str:
    """Escape text for a GitHub workflow command."""
    value = value.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")
    return value.replace(":", "%3A").replace(",", "%2C") if attribute else value


def _render_github(findings: list[Finding], stream: TextIO, explain: bool = False, lang: str = "en") -> None:
    groups = [(finding, 1) for finding in findings] if explain else _group_findings(findings)
    for finding, count in groups:
        location = f"file={_escape(finding.path, attribute=True)}"
        if finding.line:
            location += f",line={finding.line}"
        message = finding.message
        if count > 1:
            message += f" ({count} occurrences)"
        detail = message + " " + finding.evidence
        if explain:
            detail += "\n" + "\n".join(explanation_lines(finding, lang))
        print(
            f"::{finding.severity} {location},title={finding.rule_id}::"
            f"{_escape(detail)}",
            file=stream,
        )
    print(f"{len(groups)} grouped finding(s) "
          f"({len(findings)} total occurrences).", file=stream)


_QUIET_BLOCKING_RULES = {"TIG003", "TIG004", "TIG005", "TIG006", "TIG008", "TIG009"}
_QUIET_TEST_SOURCE_EXTENSIONS = _JS_TEST_EXTENSIONS | {
    ".py", ".go", ".rs", ".rb", ".java", ".kt", ".cs", ".php",
}


def _is_quiet_test_source(path: str) -> bool:
    return (
        _is_test_path(path)
        and PurePosixPath(path.lower()).suffix in _QUIET_TEST_SOURCE_EXTENSIONS
    )


def _python_test_blocks(lines: list[tuple[int, str]]) -> list[tuple[str, int, int, list[str]]]:
    """Extract test-function bodies visible in one unified-diff hunk."""
    ordered = sorted(lines, key=lambda item: item[0])
    blocks: list[tuple[str, int, int, list[str]]] = []
    for index, (start_line, source) in enumerate(ordered):
        match = re.match(r"^(\s*)def\s+(test_[A-Za-z0-9_]*)\s*\([^)]*\)\s*:\s*(.*)$", source)
        if not match:
            continue
        indent = len(match.group(1).expandtabs(8))
        body: list[str] = [match.group(3)] if match.group(3).strip() else []
        end_line = start_line
        for line_number, content in ordered[index + 1:]:
            content_indent = len(content) - len(content.lstrip(" \t"))
            if content.strip() and content_indent <= indent:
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
        try:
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
        except TypeError:
            # An incomparable literal pair is not a known true assertion.
            return False
    return False


def _executable_lines(path: str, body: list[str]) -> list[str]:
    """Mask inert text with the same lexical helpers as the analyzer."""
    lines = [
        DiffLine(path, "add", source, new_line=number)
        for number, source in enumerate(body, 1)
    ]
    masks = _mask_multiline_literals(lines)
    return [
        _without_quoted_strings(masks.get((item, "add"), item.content), path)
        for item in lines
    ]


def _has_meaningful_python_check(body: list[str]) -> bool:
    for source, code in zip(body, _executable_lines("test_body.py", body)):
        if not _ASSERTION.search(code):
            continue
        stripped = source.strip()
        assertion = re.match(r"^assert\s+(.+?)(?:,\s*.+)?$", stripped)
        if assertion:
            # Keep the raw expression for literal evaluation; the executable
            # mask is only for distinguishing syntax from comments/strings.
            if not _is_trivially_true_assertion(assertion.group(1)):
                return True
            continue
        return True
    return False


def _python_tests_losing_all_checks(
    diff_text: str, contextual_losses: set[DiffLine] | None = None,
) -> set[tuple[str, int]]:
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
        new_block_list = _python_test_blocks(new_lines)
        new_blocks = {name: body for name, _, _, body in new_block_list}
        for item in items:
            contextual = contextual_losses is not None and item in contextual_losses
            if (item.kind != "delete" and not contextual) or item.old_line is None:
                continue
            stripped = item.content.strip()
            assertion = re.match(r"^assert\s+(.+?)(?:,\s*.+)?$", stripped)
            is_assertion = bool(assertion) or bool(_ASSERTION.search(item.content))
            if not is_assertion:
                continue
            old_block = next(
                (
                    (name, first, last, body)
                    for name, first, last, body in old_blocks
                    if first <= item.old_line <= last
                ),
                None,
            )
            if old_block is None:
                continue
            name, first, last, _ = old_block
            new_body = new_blocks.get(name)
            if contextual:
                # Match the same unchanged header, not another test with
                # the same name. Require a visible end of the Python body:
                # an omitted remainder of the hunk could contain a check.
                anchor = next(
                    (line for line in items if line.kind == "context" and line.old_line == first),
                    None,
                )
                match = next(
                    (block for block in new_block_list
                     if anchor is not None and block[1] == anchor.new_line
                     and item.new_line is not None and block[1] <= item.new_line <= block[2]),
                    None,
                )
                if (
                    match is None
                    or not any(number > last and code.strip() for number, code in old_lines)
                    or not any(number > match[2] and code.strip() for number, code in new_lines)
                ):
                    continue
                new_body = match[3]
            if new_body is not None and not _has_meaningful_python_check(new_body):
                lost.add((path if contextual else (item.old_path or path), item.old_line))
    return lost


def _deleted_test_file_paths(diff_text: str) -> set[str]:
    """Find whole test-file deletions without complete replacement evidence.

    An exact new file may replace one deleted file. Otherwise, for Python
    and JS/TS, all visible test definitions and recognized checks must
    survive in one-to-one, actual added test bodies. A name, basename, or
    one surviving test does not establish replacement of an entire suite.
    """
    deleted_files: dict[str, list[DiffLine]] = {}
    new_files: dict[str, list[DiffLine]] = {}
    chunks = re.split(r"(?=^diff --git )", diff_text, flags=re.MULTILINE)
    all_lines: list[DiffLine] = []
    for chunk in chunks:
        old_path: str | None = None
        new_path: str | None = None
        old_null = new_null = False
        # Inspect only metadata, never source lines resembling file headers.
        for line in chunk.splitlines():
            if line.startswith("@@"):
                break
            if line.startswith("--- "):
                raw = line[4:].split("\t", 1)[0].strip()
                old_null = raw == "/dev/null"
                old_path = None if old_null else _decode_path(raw, "a/")
            elif line.startswith("+++ "):
                raw = line[4:].split("\t", 1)[0].strip()
                new_null = raw == "/dev/null"
                new_path = None if new_null else _decode_path(raw, "b/")
        parsed = parse_unified_diff(chunk)
        all_lines.extend(parsed)
        if new_null and old_path and _is_quiet_test_source(old_path):
            deleted_files[old_path] = [item for item in parsed if item.kind == "delete"]
        elif old_null and new_path and _is_quiet_test_source(new_path):
            new_files[new_path] = [item for item in parsed if item.kind == "add"]

    if not deleted_files:
        return set()

    def complete_source(items: list[DiffLine], side: str) -> tuple[str, ...] | None:
        numbers = [item.old_line if side == "delete" else item.new_line for item in items]
        if not items or numbers != list(range(1, len(items) + 1)):
            return None
        return tuple(item.content for item in items)

    unmatched = set(deleted_files)
    used_new: set[str] = set()
    for old_path, items in deleted_files.items():
        source = complete_source(items, "delete")
        if source is None:
            continue
        for new_path, candidate in new_files.items():
            if new_path in used_new or PurePosixPath(old_path).suffix.lower() != PurePosixPath(new_path).suffix.lower():
                continue
            if source == complete_source(candidate, "add"):
                unmatched.remove(old_path)
                used_new.add(new_path)
                break

    if not unmatched:
        return unmatched

    masks = _mask_multiline_literals(all_lines)

    def mask(item: DiffLine, side: str) -> str:
        return masks.get((item, side), item.content)

    def signal(item: DiffLine, side: str) -> str:
        path = (item.old_path or item.path) if side == "delete" else item.path
        return _without_quoted_strings(mask(item, side), path)

    old = [item for path, items in deleted_files.items() if path in unmatched for item in items]
    added = [item for item in all_lines if item.kind == "add" and item.path not in used_new
             and _is_quiet_test_source(item.path)]
    context = [item for item in all_lines if item.kind == "context" and item.path not in used_new
               and _is_quiet_test_source(item.path)]
    preserved = moved_test_lines(old, added, context, mask, exact_body=True)
    preserved |= moved_javascript_test_lines(old, added, context, signal, exact_body=True)

    for path in tuple(unmatched):
        suffix = PurePosixPath(path.lower()).suffix
        if suffix != ".py" and suffix not in _JS_TEST_EXTENSIONS:
            continue
        items = deleted_files[path]
        definitions = {
            item for item in items
            if _TEST_DEFINITION.search(mask(item, "delete"))
            or (suffix in _JS_TEST_EXTENSIONS and _DSL_TEST_DEFINITION.search(mask(item, "delete")))
        }
        checks = {
            item for item in items
            if _ASSERTION.search(signal(item, "delete"))
            or _JS_ASSERTION_COUNT_GUARD.search(signal(item, "delete"))
        }
        cases = {item for item in items if _PARAMETERIZED_CASE.search(signal(item, "delete"))}
        meaningful = (
            _has_meaningful_python_check([item.content for item in items])
            if suffix == ".py" else bool(checks)
        )
        if definitions and checks and meaningful and (definitions | checks | cases) <= preserved:
            unmatched.remove(path)
    return unmatched


def _js_brace_delta(source: str, in_comment: bool = False) -> tuple[int, bool]:
    """Count JavaScript braces outside quoted strings and comments."""
    depth = 0
    quote: str | None = None
    escaped = False
    index = 0
    while index < len(source):
        char = source[index]
        pair = source[index:index + 2]
        if in_comment:
            if pair == "*/":
                in_comment = False
                index += 2
                continue
            index += 1
            continue
        if quote:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == quote:
                quote = None
            index += 1
            continue
        if pair == "//":
            break
        if pair == "/*":
            in_comment = True
            index += 2
            continue
        if char in {"'", '"'} or ord(char) == 96:
            quote = char
        elif char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
        index += 1
    return depth, in_comment


def _js_find_brace(source: str, start: int) -> int | None:
    """Find a JavaScript opening brace outside strings and comments."""
    quote: str | None = None
    escaped = False
    in_comment = False
    index = start
    while index < len(source):
        char = source[index]
        pair = source[index:index + 2]
        if in_comment:
            if pair == "*/":
                in_comment = False
                index += 2
                continue
            index += 1
            continue
        if quote:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == quote:
                quote = None
            index += 1
            continue
        if pair == "//":
            newline = source.find("\n", index)
            if newline < 0:
                return None
            index = newline + 1
            continue
        if pair == "/*":
            in_comment = True
            index += 2
            continue
        if char in {"'", '"'} or ord(char) == 96:
            quote = char
        elif char == "{":
            return index
        index += 1
    return None


def _javascript_test_blocks(lines: list[tuple[int, str]]) -> list[tuple[str, int, int, str]]:
    """Extract block-bodied Jest/Mocha test callbacks from one diff hunk."""
    if not lines:
        return []
    source = "\n".join(content for _, content in lines)
    offsets: list[int] = []
    cursor = 0
    for _, content in lines:
        offsets.append(cursor)
        cursor += len(content) + 1

    declaration = re.compile(
        r"\b(?:it|specify|test)\s*(?:\.[A-Za-z_$][A-Za-z0-9_$]*)*\s*"
        r"\(\s*(['\"])([^'\"]*)['\"]"
    )
    blocks: list[tuple[str, int, int, str]] = []
    for line_index, (line_number, _) in enumerate(lines):
        start = offsets[line_index]
        match = declaration.search(source, start)
        if match is None or source.count("\n", start, match.start()):
            continue
        header_index = min(line_index + 40, len(lines) - 1)
        header_end = offsets[header_index] + len(lines[header_index][1])
        callback = re.search(r"=>|function\s*\(", source[match.end():header_end])
        if callback is None:
            continue
        open_brace = _js_find_brace(source[:header_end], match.end() + callback.end())
        if open_brace is None:
            continue

        depth = 0
        in_comment = False
        close_brace = None
        scan = open_brace
        while scan < len(source):
            newline = source.find("\n", scan)
            end = len(source) if newline < 0 else newline
            change, in_comment = _js_brace_delta(source[scan:end], in_comment)
            depth += change
            if depth == 0:
                close_brace = source.rfind("}", scan, end)
                break
            scan = end + 1
        if close_brace is None:
            continue
        end_line = source.count("\n", 0, close_brace)
        if end_line < len(lines):
            blocks.append((match.group(2), line_number, lines[end_line][0], source[open_brace + 1:close_brace]))
    return blocks


def _has_meaningful_javascript_check(path: str, body: str) -> bool:
    """A standalone literal true-to-true Jest check verifies no behavior."""
    for code in _executable_lines(path, body.splitlines()):
        if _ASSERTION.search(code) and not re.fullmatch(
            r"\s*expect\s*\(\s*true\s*\)\s*\.\s*toBe\s*\(\s*true\s*\)\s*;?\s*",
            code,
        ):
            return True
    return False


def _javascript_tests_losing_all_checks(
    diff_text: str, contextual_losses: set[DiffLine] | None = None,
) -> set[tuple[str, int]]:
    """Find removed JS/TS assertions whose matching test callback becomes empty."""
    from .diff_parser import parse_unified_diff

    groups: dict[tuple[str, int | None], list] = {}
    extensions = {".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs", ".mts", ".cts"}
    for item in parse_unified_diff(diff_text):
        if PurePosixPath(item.path.lower()).suffix in extensions and _is_test_path(item.path):
            groups.setdefault((item.path, item.hunk_id), []).append(item)

    lost: set[tuple[str, int]] = set()
    for (path, _), items in groups.items():
        old_lines = [(item.old_line, item.content) for item in items
                     if item.kind in {"context", "delete"} and item.old_line is not None]
        new_lines = [(item.new_line, item.content) for item in items
                     if item.kind in {"context", "add"} and item.new_line is not None]
        old_blocks = _javascript_test_blocks(old_lines)
        new_blocks = _javascript_test_blocks(new_lines)
        for item in items:
            contextual = contextual_losses is not None and item in contextual_losses
            if (
                (item.kind != "delete" and not contextual)
                or item.old_line is None
                or not _ASSERTION.search(item.content)
            ):
                continue
            old_block = next((block for block in old_blocks if block[1] <= item.old_line <= block[2]), None)
            if old_block is None:
                continue
            if contextual:
                anchor = next(
                    (line for line in items if line.kind == "context" and line.old_line == old_block[1]),
                    None,
                )
                new_block = next(
                    (block for block in new_blocks
                     if anchor is not None and block[1] == anchor.new_line
                     and item.new_line is not None and block[1] <= item.new_line <= block[2]),
                    None,
                )
            else:
                new_block = next((block for block in new_blocks if block[0] == old_block[0]), None)
            if new_block is not None and not _has_meaningful_javascript_check(path, new_block[3]):
                lost.add((path if contextual else (item.old_path or path), item.old_line))
    return lost


def _apply_mode(findings: list[Finding], diff_text: str, mode: str) -> list[Finding]:
    """Apply strict/quiet severities without changing the underlying findings."""
    if mode == "strict":
        return findings

    deleted_paths = _deleted_test_file_paths(diff_text)
    moved_out_paths = {finding.path for finding in find_moved_out_tests(diff_text)}
    contextual_losses = _contextual_assertion_losses(list(parse_unified_diff(diff_text)))
    javascript_empty_check_lines = _javascript_tests_losing_all_checks(diff_text, contextual_losses)
    empty_check_lines = _python_tests_losing_all_checks(diff_text, contextual_losses)
    empty_check_lines |= javascript_empty_check_lines
    # Keep all TIG003 findings. Quiet can warn for a provably new test
    # location only when no other rule signals possible coverage loss.
    opt_in_skips = (
        new_conditional_skip_locations(diff_text)
        if findings and all(finding.rule_id == "TIG003" for finding in findings)
        else set()
    )
    result: list[Finding] = []
    for finding in findings:
        if (
            finding.rule_id == "TIG001"
            and (finding.path, finding.line) in javascript_empty_check_lines
        ):
            result.append(
                replace(
                    finding,
                    rule_id="TIG002",
                    severity="error",
                    message="The last meaningful assertion in this JavaScript/TypeScript test was removed.",
                )
            )
            continue
        if finding.rule_id == "TIG003" and (finding.path, finding.line) in opt_in_skips:
            result.append(replace(finding, severity="warning"))
            continue
        blocking = (
            finding.rule_id in _QUIET_BLOCKING_RULES
            or (
                finding.rule_id == "TIG001"
                and (
                    finding.path in deleted_paths
                    or (finding.line is None and finding.path in moved_out_paths)
                    or (finding.path, finding.line) in empty_check_lines
                )
            )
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

    try:
        if args.diff == "-":
            diff_text = sys.stdin.read()
        else:
            diff_text = Path(args.diff).read_text(encoding="utf-8")
    except (OSError, UnicodeError) as exc:
        print(f"error: cannot read diff: {exc}", file=sys.stderr)
        return 2

    try:
        findings = scan_diff(diff_text, args.mode)
    except (ValueError, RecursionError, OverflowError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    if re.search(r"(?m)^(?:Binary files .* differ\r?$|GIT binary patch\r?$)", diff_text):
        print("note: binary assets were not analyzed as text.", file=sys.stderr)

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
