"""Deterministic heuristics for suspicious test changes."""

from __future__ import annotations

import re
from collections.abc import Iterable

from .assertion_rules import find_weakened_assertions
from .models import DiffLine, Finding

_TEST_DEFINITION = re.compile(
    r"^\s*(?:(?:async\s+)?def\s+test_[A-Za-z0-9_]*|class\s+Test[A-Za-z0-9_]*)\b"
)
_ASSERTION = re.compile(
    r"\bassert\b|\.assert[A-Z][A-Za-z0-9_]*\s*\(|\bpytest\.raises\s*\("
)
_SKIP = re.compile(
    r"@pytest\.mark\.skip(?:if)?\b|\bpytest\.skip\s*\(|"
    r"@unittest\.skip(?:If|Unless)?\b|\bself\.skipTest\s*\(|"
    r"\b(?:test|it|describe|context)\.skip\s*\("
)


def analyze_diff(lines: Iterable[DiffLine]) -> list[Finding]:
    """Return findings for test-related lines removed or introduced by a diff."""
    changed = list(lines)
    deleted = [item for item in changed if item.kind == "delete"]
    added = [item for item in changed if item.kind == "add"]
    weakened = find_weakened_assertions(deleted, added)
    weakened_old = {old for old, _, _ in weakened}
    findings: list[Finding] = []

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
        if item.kind == "delete" and _TEST_DEFINITION.search(item.content):
            findings.append(
                Finding(
                    rule_id="TIG001",
                    severity="warning",
                    path=item.path,
                    line=item.old_line,
                    message="A test function or test class was removed.",
                    evidence=item.content.strip(),
                )
            )
        elif (
            item.kind == "delete"
            and item not in weakened_old
            and _ASSERTION.search(item.content)
        ):
            findings.append(
                Finding(
                    rule_id="TIG002",
                    severity="warning",
                    path=item.path,
                    line=item.old_line,
                    message="An assertion or expected-exception check was removed.",
                    evidence=item.content.strip(),
                )
            )
        elif item.kind == "add" and _SKIP.search(item.content):
            findings.append(
                Finding(
                    rule_id="TIG003",
                    severity="warning",
                    path=item.path,
                    line=item.new_line,
                    message="A test-skip marker or skip call was introduced.",
                    evidence=item.content.strip(),
                )
            )

    return findings
