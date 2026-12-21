"""Recognize a small set of unambiguous assertion weakenings."""

from __future__ import annotations

import re

from .models import DiffLine

_COMPARISON = re.compile(r"^\s*assert\s+(.+?)\s*(>=|<=|>|<)\s*(.+?)\s*$")
_RAISES = re.compile(
    r"^(\s*(?:with\s+)?(?:pytest\.)?raises|"
    r"\s*(?:with\s+)?(?:self\.)?assertRaises(?:Regex)?)"
    r"\(\s*([A-Za-z_][A-Za-z0-9_.]*)(.*)$"
)
_UNORDERED_METHOD = re.compile(
    r"^(\s*(?:self\.)?assert)(Greater|Less)(Equal)?\((.*)\)\s*$"
)


def _weakening(old: str, new: str) -> str | None:
    """Return an explanation only for recognized, semantics-preserving weakenings."""
    old_match = _COMPARISON.match(old)
    new_match = _COMPARISON.match(new)
    if old_match and new_match:
        old_left, old_op, old_right = old_match.groups()
        new_left, new_op, new_right = new_match.groups()
        if (old_left, old_right) == (new_left, new_right):
            if (old_op, new_op) in {(">", ">="), ("<", "<=")}:
                return f"Strict comparison {old_op} was weakened to {new_op}."

    old_raises = _RAISES.match(old)
    new_raises = _RAISES.match(new)
    if old_raises and new_raises:
        old_call, old_exception, old_rest = old_raises.groups()
        new_call, new_exception, new_rest = new_raises.groups()
        if (
            old_call.strip() == new_call.strip()
            and old_rest == new_rest
            and old_exception not in {"Exception", "BaseException"}
            and new_exception in {"Exception", "BaseException"}
        ):
            return (
                f"Expected exception {old_exception} was broadened "
                f"to {new_exception}."
            )

    old_method = _UNORDERED_METHOD.match(old)
    new_method = _UNORDERED_METHOD.match(new)
    if old_method and new_method:
        old_prefix, old_kind, old_equal, old_args = old_method.groups()
        new_prefix, new_kind, new_equal, new_args = new_method.groups()
        if (
            old_prefix == new_prefix
            and old_kind == new_kind
            and old_equal is None
            and new_equal == "Equal"
            and old_args == new_args
        ):
            return f"assert{old_kind} was weakened to assert{new_kind}Equal."

    return None


def find_weakened_assertions(
    deleted: list[DiffLine], added: list[DiffLine]
) -> list[tuple[DiffLine, DiffLine, str]]:
    """Pair nearby changed assertion lines and report known weakening patterns."""
    findings: list[tuple[DiffLine, DiffLine, str]] = []
    used_deleted: set[int] = set()

    for new_line in added:
        for index, old_line in enumerate(deleted):
            if index in used_deleted or old_line.path != new_line.path:
                continue
            if old_line.old_line is None or new_line.new_line is None:
                continue
            if abs(old_line.old_line - new_line.new_line) > 5:
                continue
            explanation = _weakening(old_line.content, new_line.content)
            if explanation:
                findings.append((old_line, new_line, explanation))
                used_deleted.add(index)
                break

    return findings
