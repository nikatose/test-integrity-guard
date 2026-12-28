"""Deterministic heuristics for suspicious test changes."""

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import replace
from pathlib import PurePosixPath

from .assertion_rules import find_weakened_assertions
from .config_rules import find_config_tampering
from .diff_parser import _decode_path
from .python_rules import (
    compare_assertion_calls,
    early_returns,
    loosened_tolerance_assignments,
    messages_moved_to_match,
    moved_test_lines,
    preserved_pytest_raises_contexts,
    redefined_tests,
    relaxed_xfail,
    stricter_assertions,
)
from .javascript_rules import moved_javascript_test_lines, preserved_await_javascript_assertions
from .rust_rules import preserved_rust_parameterization_lines
from .skip_rules import (dotnet_contextual_skip_reassignments, playwright_fixme_replacement_lines, preserved_dotnet_skip_reason_lines,
                         qunit_skip_replacement_lines, rust_conditional_ignore_lines)
from .assertion_changes import ASSERTION_CHANGED, changed_assertions, widened_numeric_bound
from .models import DiffLine, Finding
from .lexical import (
    _is_comment_line,
    _mask_javascript_regex_literals,
    _mask_multiline_literals,
    _mask_python_fstring_literals,
    _without_quoted_strings,
)

from .signals import (
    _TEST_DEFINITION,
    _DSL_TEST_DEFINITION,
    _JS_TEST_EXTENSIONS,
    _JAVA_JUNIT3_TEST_DEFINITION,
    _DOTNET_TEST_CLASS_DEFINITION,
    _PHP_TEST_DEFINITION,
    _PHP_TEST_ATTRIBUTE,
    _RUBY_TEST_DEFINITION,
    _RUBY_ASSERTION,
    _RUBY_SKIP,
    _CSHARP_EXPECTED_EXCEPTION,
    _KOTLIN_ASSERTION,
    _ASSERTION,
    _JS_ASSERTION_COUNT_GUARD,
    _SKIP,
    _PARAMETERIZED_CASE,
    _PHP_DATA_PROVIDER,
    _XFAIL,
    _FOCUSED,
    _TEST_DIRS,
    _TEST_SUFFIXES,
    _is_test_path,
)

from .matching import (
    _EXCEPTION_HANDLER,
    _PYTEST_RAISES_CONTEXT,
    _preserved_exception_assertions,
    _PY_DEF,
    _unchanged_apart_from_name_or_message,
    _preserved_javascript_assertions,
    _shadowed_top_level_test_lines,
    _preserved_javascript_test_title_renames,
    _pytest_collection_opt_out_lines,
    _preserved_reformatted_assertions,
    _pytest_module_skip_lines,
    _preserved_python_skip_replacements,
    _contextual_assertion_losses,
)


def analyze_diff(lines: Iterable[DiffLine]) -> list[Finding]:
    """Return findings for changed lines in files recognized as test files."""
    all_lines = list(lines)
    multiline_masks = _mask_multiline_literals(all_lines)

    def source_path(item: DiffLine) -> str:
        if item.kind == "delete" and item.old_path is not None:
            return item.old_path
        return item.path

    def definition_text(item: DiffLine) -> str:
        return multiline_masks.get((item, item.kind), item.content)

    def signal_text(item: DiffLine) -> str:
        return _without_quoted_strings(definition_text(item), source_path(item))

    def skip_addition_is_replacement(item: DiffLine) -> bool:
        code = signal_text(item).strip()
        return code.startswith("self.skipTest(") or (
            code.startswith("@") and not code.rstrip().endswith("(")
        )

    rust_test_paths: set[str] = set()
    for candidate in all_lines:
        path = source_path(candidate)
        if not path.lower().endswith(".rs") or _is_comment_line(path, candidate.content):
            continue
        code = multiline_masks.get((candidate, candidate.kind), candidate.content)
        if (
            re.match(r"^\s*#\[\s*(?:(?:tokio)::)?test\s*\]", code)
            or re.match(r"^\s*#\[\s*cfg\s*\(\s*test\s*\)\s*\]", code)
            or re.match(r"^\s*mod\s+tests\b", code)
        ):
            rust_test_paths.add(path)

    changed = [
        item for item in all_lines
        if (
            _is_test_path(source_path(item)) or source_path(item) in rust_test_paths
        ) and not _is_comment_line(source_path(item), item.content)
    ]
    deleted = [item for item in changed if item.kind == "delete"]
    added = [item for item in changed if item.kind == "add"]
    context = [item for item in changed if item.kind == "context"]

    def side_source(item: DiffLine, side: str) -> str:
        return multiline_masks.get((item, side), item.content)

    def side_code(item: DiffLine, side: str) -> str:
        path = (item.old_path or item.path) if side == "delete" else item.path
        return _without_quoted_strings(side_source(item, side), path)

    rust_conditional_ignores = rust_conditional_ignore_lines(changed, side_code)
    qunit_skip_replacements = qunit_skip_replacement_lines(changed, side_code)
    playwright_fixme_replacements = playwright_fixme_replacement_lines(changed, side_code)
    preserved_dotnet_skip_reasons = preserved_dotnet_skip_reason_lines(changed, side_code)
    removed_test_hunks = {
        (item.path, item.hunk_id)
        for item in deleted
        if _TEST_DEFINITION.search(definition_text(item))
    }
    pytest_collection_opt_out_lines = _pytest_collection_opt_out_lines(all_lines, multiline_masks)
    shadowed_top_level_test_lines = _shadowed_top_level_test_lines(all_lines, multiline_masks)
    pytest_module_skip_lines = _pytest_module_skip_lines(all_lines, multiline_masks)
    removed_skip_hunks = {
        (item.path, item.hunk_id)
        for item in deleted
        if _SKIP.search(signal_text(item))
    }
    preserved_python_skips = _preserved_python_skip_replacements(all_lines, multiline_masks)
    def move_mask(item: DiffLine, side: str) -> str:
        return multiline_masks.get((item, side), item.content)

    def js_move_mask(item: DiffLine, side: str) -> str:
        path = (item.old_path or item.path) if side == "delete" else item.path
        return _without_quoted_strings(move_mask(item, side), path)

    moved_tests = moved_test_lines(deleted, added, context, move_mask)
    preserved_parameterization_lines = preserved_rust_parameterization_lines(deleted, added)
    moved_tests |= moved_javascript_test_lines(deleted, added, context, js_move_mask)
    moved_test_hunks = {
        (item.path, item.hunk_id)
        for item in moved_tests
        if _TEST_DEFINITION.search(definition_text(item))
    }
    # A matched cross-file move means the test definition survives; allow
    # unmatched deleted assertions in that hunk to reach TIG002.
    removed_test_hunks -= moved_test_hunks
    redefined_test_lines = redefined_tests(deleted, added)
    redefined_test_hunks = {
        (item.path, item.hunk_id) for item in redefined_test_lines
    } | moved_test_hunks
    # A same-scope redefinition keeps the test definition, not its old body:
    # removed assertions must still be evaluated by TIG002.
    removed_test_hunks -= {
        (item.path, item.hunk_id) for item in redefined_test_lines
    }
    parameterization_skip_hunks = removed_skip_hunks & redefined_test_hunks

    # Assertion pairing must not inspect source-looking text inside multiline
    # strings, templates, or block comments; those lines are masked for the
    # individual TIG rules below as well.
    assertion_deleted = [
        item for item in deleted
        if multiline_masks.get((item, "delete"), item.content).strip()
    ]
    assertion_added = [
        item for item in added
        if multiline_masks.get((item, "add"), item.content).strip()
    ]
    assertion_context = [
        item for item in context
        if (
            multiline_masks.get((item, "delete"), item.content).strip()
            or multiline_masks.get((item, "add"), item.content).strip()
        )
    ]
    weakened = find_weakened_assertions(
        assertion_deleted, assertion_added, assertion_context
    )
    weakened_old = {old for old, _, _ in weakened}
    preserved_exception_assertions = _preserved_exception_assertions(deleted, added)
    kept = _unchanged_apart_from_name_or_message(deleted, added)
    kept |= _preserved_reformatted_assertions(deleted, added)
    kept |= _preserved_javascript_test_title_renames(deleted, added)
    kept |= redefined_test_lines
    kept |= moved_tests
    kept |= messages_moved_to_match(deleted, added)
    kept |= preserved_pytest_raises_contexts(deleted, added)
    kept |= stricter_assertions(deleted, added)
    kept |= _preserved_javascript_assertions(deleted, added)
    kept |= preserved_await_javascript_assertions(deleted, added, context, signal_text)
    loosened, same_checks = compare_assertion_calls(deleted, added)
    kept |= same_checks
    weakened += loosened_tolerance_assignments(deleted, added)
    already = {old for old, _, _ in weakened}
    weakened += [pair for pair in loosened if pair[0] not in already]
    # Only infer a custom decorator's skip semantics when the same diff
    # defines it as a wrapper around unittest.skipUnless.
    custom_skip_decorators = {
        match.group(1)
        for candidate in all_lines
        if candidate.kind == "add"
        and PurePosixPath(candidate.path.lower()).suffix == ".py"
        and (match := re.match(
            r"^\s*([A-Za-z_]\w*)\s*=\s*(?:unittest\.)?skipUnless\s*\(",
            candidate.content,
        ))
    }
    custom_skip_lines = {
        candidate
        for candidate in changed
        if candidate.kind == "add"
        and (match := re.match(r"^\s*@([A-Za-z_]\w*)\b", candidate.content))
        and match.group(1) in custom_skip_decorators
    }
    # A newly added pytest fixture that calls pytest.skip disables tests
    # that start requesting that fixture, even though the skip is in conftest.py.
    fixture_groups: dict[tuple[str, int | None], list[DiffLine]] = {}
    for candidate in all_lines:
        if candidate.kind in {"context", "add"} and candidate.path.endswith(".py"):
            fixture_groups.setdefault((candidate.path, candidate.hunk_id), []).append(candidate)
    skipping_fixtures: set[str] = set()
    for group in fixture_groups.values():
        has_fixture = any(re.match(r"^\s*@pytest\.fixture\b", x.content) for x in group)
        has_skip = any(x.kind == "add" and re.search(r"\bpytest\.skip\s*\(", x.content) for x in group)
        if has_fixture and has_skip:
            skipping_fixtures.update(
                match.group(1)
                for x in group
                if (match := re.match(r"^\s*def\s+([A-Za-z_]\w*)\s*\(", x.content))
            )
    fixture_skip_lines = {
        item for item in added
        if (match := re.match(r"^\s*def\s+test\w*\s*\(([^)]*)\)", item.content))
        and any(re.search(rf"\b{re.escape(name)}\b", match.group(1)) for name in skipping_fixtures)
    }
    multiline_pytestmark_skip_lines: set[DiffLine] = set()
    pytestmark_groups: dict[tuple[str, int | None], list[DiffLine]] = {}
    for candidate in all_lines:
        # Inspect the new-file side of each hunk: context lines can contain
        # the opening pytestmark assignment while only the skip marker is new.
        if (
            candidate.kind in {"context", "add"}
            and _is_test_path(candidate.path)
            and not _is_comment_line(candidate.path, candidate.content)
        ):
            pytestmark_groups.setdefault((candidate.path, candidate.hunk_id), []).append(candidate)
    for group in pytestmark_groups.values():
        in_pytestmark_list = False
        for candidate in group:
            code = signal_text(candidate) if candidate.kind == "add" else _without_quoted_strings(candidate.content, candidate.path)
            if re.search(r"\bpytestmark\s*=\s*\[", code):
                in_pytestmark_list = True
            elif candidate.kind == "add" and in_pytestmark_list and re.search(r"\bpytest\.mark\.skip(?:if)?\b", code):
                multiline_pytestmark_skip_lines.add(candidate)
            if in_pytestmark_list and "]" in code:
                in_pytestmark_list = False

    replaced_assertions = changed_assertions(changed, signal_text, kept | {old for old, _, _ in weakened})
    for old, new in list(replaced_assertions.items()):
        if widened_numeric_bound(old, new):
            weakened.append((old, new, "A numerical acceptance bound was loosened."))
            weakened_old.add(old)
            del replaced_assertions[old]
    contextual_losses = _contextual_assertion_losses(all_lines, multiline_masks)
    findings: list[Finding] = [
        Finding(
            rule_id="TIG002",
            severity="warning",
            path=item.path,
            line=item.old_line,
            message="An existing assertion was made non-executable by added delimiters.",
            evidence=item.content.strip(),
        )
        for item in all_lines
        if item in contextual_losses
    ]

    findings.extend(
        Finding("TIG003", "warning", item.path, item.new_line,
                "An existing skip attribute was reassigned to another test.", item.content.strip())
        for item in dotnet_contextual_skip_reassignments(changed, side_code)
    )
    for old, new, explanation in weakened:
        findings.append(
            Finding(
                rule_id="TIG004",
                severity="warning",
                path=new.path,
                line=new.new_line,
                message=explanation,
                evidence=f"{old.content.strip()} -> {new.content.strip()}",
            )
        )

    for item in changed:
        if item in kept:
            continue
        if item.kind == "delete" and (
            (
                _TEST_DEFINITION.search(definition_text(item))
                or (
                    PurePosixPath(source_path(item).lower()).suffix in _JS_TEST_EXTENSIONS | {".rb"}
                    and _DSL_TEST_DEFINITION.search(definition_text(item))
                )
            )
            or _PHP_TEST_DEFINITION.search(definition_text(item))
            or (
                PurePosixPath(source_path(item).lower()).suffix == ".php"
                and _PHP_TEST_ATTRIBUTE.search(definition_text(item))
            )
            or (
                PurePosixPath(source_path(item).lower()).suffix == ".java"
                and _JAVA_JUNIT3_TEST_DEFINITION.search(definition_text(item))
            )
            or (
                PurePosixPath(source_path(item).lower()).suffix == ".cs"
                and _DOTNET_TEST_CLASS_DEFINITION.search(definition_text(item))
            )
            or (
                PurePosixPath(source_path(item).lower()).suffix == ".rb"
                and _RUBY_TEST_DEFINITION.search(definition_text(item))
            )
        ):
            findings.append(
                Finding(
                    rule_id="TIG001",
                    severity="warning",
                    path=source_path(item),
                    line=item.old_line,
                    message="A test function or test class was removed.",
                    evidence=item.content.strip(),
                )
            )
        elif item.kind == "delete" and (
            (item.path, item.hunk_id) not in removed_test_hunks
            and (item.path, item.hunk_id) not in parameterization_skip_hunks
            and item not in preserved_parameterization_lines
            and (
                _PARAMETERIZED_CASE.search(signal_text(item))
                or _PHP_DATA_PROVIDER.search(item.content)
            )
        ):
            findings.append(
                Finding(
                    rule_id="TIG007",
                    severity="warning",
                    path=source_path(item),
                    line=item.old_line,
                    message="A parameterized test case or data-source marker was removed.",
                    evidence=item.content.strip(),
                )
            )
        elif (
            item.kind == "delete"
            and (item.path, item.hunk_id) not in removed_test_hunks
            and item not in weakened_old
            and item not in preserved_exception_assertions
            and (
                _ASSERTION.search(signal_text(item)) or
                _JS_ASSERTION_COUNT_GUARD.search(signal_text(item))
                or (
                    PurePosixPath(source_path(item).lower()).suffix == ".kt"
                    and _KOTLIN_ASSERTION.search(signal_text(item))
                )
                or (
                    PurePosixPath(source_path(item).lower()).suffix == ".cs"
                    and _CSHARP_EXPECTED_EXCEPTION.search(signal_text(item))
                )
                or (
                    PurePosixPath(source_path(item).lower()).suffix == ".rb"
                    and _RUBY_ASSERTION.search(signal_text(item))
                )
            )
        ):
            findings.append(
                Finding(
                    rule_id="TIG002",
                    severity="warning",
                    path=source_path(item),
                    line=item.old_line,
                    message=ASSERTION_CHANGED if item in replaced_assertions else "An assertion or expected-exception check was removed.",
                    evidence=(f"{item.content.strip()} -> {replaced_assertions[item].content.strip()}"
                              if item in replaced_assertions else item.content.strip()),
                )
            )
        elif item.kind == "add" and (
            ( _SKIP.search(signal_text(item)) or item in multiline_pytestmark_skip_lines
              or item in custom_skip_lines or item in fixture_skip_lines
              or item in pytest_collection_opt_out_lines or item in pytest_module_skip_lines
              or item in shadowed_top_level_test_lines or item in rust_conditional_ignores
              or item in qunit_skip_replacements or item in playwright_fixme_replacements)
            and not (
                item in preserved_python_skips or item in preserved_dotnet_skip_reasons
                or (
                    not item.path.lower().endswith(".py")
                    and (item.path, item.hunk_id) in removed_skip_hunks
                    and skip_addition_is_replacement(item)
                )
            )
        ):
            findings.append(
                Finding(
                    rule_id="TIG003",
                    severity="warning",
                    path=source_path(item),
                    line=item.new_line,
                    message="A test-skip marker or skip call was introduced.",
                    evidence=item.content.strip(),
                )
            )
        elif (
            item.kind == "add"
            and PurePosixPath(item.path.lower()).suffix == ".rb"
            and _RUBY_SKIP.search(signal_text(item))
        ):
            findings.append(
                Finding(
                    rule_id="TIG003",
                    severity="warning",
                    path=source_path(item),
                    line=item.new_line,
                    message="A Ruby Minitest skip call was introduced.",
                    evidence=item.content.strip(),
                )
            )
        elif item.kind == "add" and _XFAIL.search(signal_text(item)):
            findings.append(
                Finding(
                    rule_id="TIG005",
                    severity="warning",
                    path=source_path(item),
                    line=item.new_line,
                    message="A test was marked as an expected failure.",
                    evidence=item.content.strip(),
                )
            )
        elif (
            item.kind == "add"
            and PurePosixPath(item.path.lower()).suffix in _JS_TEST_EXTENSIONS
            and _FOCUSED.search(signal_text(item))
        ):
            findings.append(
                Finding(
                    rule_id="TIG006",
                    severity="warning",
                    path=source_path(item),
                    line=item.new_line,
                    message="A focused-test modifier was introduced; other tests may be excluded from the run.",
                    evidence=item.content.strip(),
                )
            )

    findings += relaxed_xfail(all_lines)
    findings += early_returns(changed_and_context(all_lines))
    findings += find_config_tampering(all_lines)
    return findings


def changed_and_context(lines: list[DiffLine]) -> list[DiffLine]:
    """Lines of recognized test files, comments included."""
    return [item for item in lines if _is_test_path(item.path)]


_ERROR_RULES = {"TIG003", "TIG005", "TIG006"}


def with_severity(findings: list[Finding]) -> list[Finding]:
    """Raise signals that directly stop tests from running or failing to errors."""
    return [
        replace(item, severity="error") if item.rule_id in _ERROR_RULES else item
        for item in findings
    ]


def find_moved_out_tests(diff_text: str) -> list[Finding]:
    """Report test files renamed to a path that is not recognized as a test.

    A pure rename has no hunks, so the line-based rules never see it.
    """
    findings: list[Finding] = []
    old_path: str | None = None
    for line in diff_text.splitlines():
        if line.startswith("diff --git "):
            old_path = None
        elif line.startswith("rename from "):
            old_path = _decode_path(line[len("rename from "):], "")
        elif line.startswith("rename to ") and old_path is not None:
            new_path = _decode_path(line[len("rename to "):], "")
            if new_path and _is_test_path(old_path) and not _is_test_path(new_path):
                findings.append(
                    Finding(
                        "TIG001",
                        "error",
                        old_path,
                        None,
                        "A test file was moved to a path that is not recognized as a test.",
                        f"{old_path} -> {new_path}",
                    )
                )
    return findings
