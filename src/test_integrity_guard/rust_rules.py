"""Conservative matching for moved Rust parameterization attributes."""

from __future__ import annotations

import re
from collections import Counter
from pathlib import PurePosixPath

from .models import DiffLine

_RUST_PARAMETERIZATION = re.compile(r"#\[\s*(?:case|values|matrix)\b[^\]]*\]")
_RUST_PARAMETER_NAME = re.compile(r"\s*([A-Za-z_]\w*)\s*:")


def _rust_parameterization_signatures(item: DiffLine, *, old: bool) -> tuple[tuple[str, str | None], ...]:
    path = item.old_path or item.path if old else item.path
    if PurePosixPath(path.lower()).suffix != ".rs":
        return ()

    signatures = []
    for match in _RUST_PARAMETERIZATION.finditer(item.content):
        attribute = match.group(0)
        # Do not normalize string-valued attributes without a Rust-aware lexer.
        if not attribute.endswith("]") or '"' in attribute or "'" in attribute or "(" not in attribute:
            continue
        parameter = _RUST_PARAMETER_NAME.match(item.content[match.end() :])
        name = parameter.group(1) if parameter else None
        normalized = re.sub(r"\s+", "", attribute)
        signatures.append((normalized, name))
    return tuple(signatures)


def preserved_rust_parameterization_lines(
    deleted: list[DiffLine], added: list[DiffLine]
) -> set[DiffLine]:
    """Preserve exact Rust case/value sets relocated to another test declaration.

    Matching is one-to-one and includes the parameter name. Changed values,
    changed parameter names, and duplicate removals without matching additions
    remain visible to TIG007.
    """
    available = Counter(
        signature
        for item in added
        for signature in _rust_parameterization_signatures(item, old=False)
    )
    preserved: set[DiffLine] = set()

    for item in deleted:
        signatures = _rust_parameterization_signatures(item, old=True)
        needed = Counter(signatures)
        if not signatures or any(available[signature] < count for signature, count in needed.items()):
            continue
        for signature, count in needed.items():
            available[signature] -= count
        preserved.add(item)

    return preserved
