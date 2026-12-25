"""Conservative quiet-mode policy for conditional skips on brand-new pytest tests."""

from __future__ import annotations

import ast
import re
from pathlib import PurePosixPath

from .analyzers import _SKIP, _is_test_path, _without_quoted_strings
from .config_rules import _JS_FILES, _PYTEST_FILES
from .diff_parser import _DIFF_HEADER_RE, _HUNK_RE, _decode_path, parse_unified_diff


def _test_configuration(path: str) -> bool:
    name = PurePosixPath(path).name
    return (
        name in _PYTEST_FILES | {"Makefile", "noxfile.py", ".gitlab-ci.yml"}
        or bool(_JS_FILES.match(name))
        or ".github/workflows/" in path
    )


def _complete_new_source(chunk: str, path: str) -> list[str] | None:
    """Require explicit Git new-file metadata and one complete added hunk."""
    raw = chunk.splitlines()
    header_end = next((i for i, line in enumerate(raw) if line.startswith("@@")), len(raw))
    metadata = raw[1:header_end]
    if not any(re.fullmatch(r"new file mode 100(?:644|755)", line) for line in metadata):
        return None
    if "--- /dev/null" not in metadata or header_end == len(raw):
        return None
    target_headers = [line[4:].split("\t", 1)[0] for line in metadata if line.startswith("+++ ")]
    if len(target_headers) != 1 or _decode_path(target_headers[0], "b/") != path:
        return None
    if any(line.startswith(("rename ", "copy ", "deleted file mode")) for line in metadata):
        return None
    hunks = [match for line in raw if (match := _HUNK_RE.match(line))]
    if len(hunks) != 1:
        return None
    hunk = hunks[0]
    if hunk.group(1, 2, 3) != ("0", "0", "1"):
        return None
    count = int(hunk.group(4) or 1)
    parsed = parse_unified_diff(chunk)
    if (
        count < 1
        or len(parsed) != count
        or any(item.kind != "add" or item.old_path is not None or item.path != path
               or item.new_line != number for number, item in enumerate(parsed, 1))
    ):
        return None
    return [item.content for item in parsed]


def _new_test_sources(diff_text: str) -> dict[str, list[str]]:
    """Do not relax a skip if any recognized existing test or test config changes."""
    if not diff_text.startswith("diff --git "):
        return {}
    sources: dict[str, list[str]] = {}
    seen_paths: set[str] = set()
    for chunk in re.split(r"(?=^diff --git )", diff_text, flags=re.MULTILINE):
        if not chunk:
            continue
        header = _DIFF_HEADER_RE.match(chunk.splitlines()[0])
        if not header:
            return {}
        old_path = _decode_path(header.group(1), "a/")
        new_path = _decode_path(header.group(2), "b/")
        if not old_path or not new_path or new_path in seen_paths:
            return {}
        seen_paths.add(new_path)
        if _test_configuration(old_path) or _test_configuration(new_path):
            return {}
        if not (_is_test_path(old_path) or _is_test_path(new_path)):
            continue
        if old_path != new_path:
            return {}
        content = _complete_new_source(chunk, new_path)
        if content is None:
            return {}
        name = PurePosixPath(new_path).name
        if name.endswith(".py") and (name.startswith("test_") or name.endswith("_test.py")):
            sources[new_path] = content
    return sources


def _is_call(expr: ast.AST, dotted: str) -> bool:
    if not isinstance(expr, ast.Call):
        return False
    node = expr.func
    parts: list[str] = []
    while isinstance(node, ast.Attribute):
        parts.append(node.attr)
        node = node.value
    return isinstance(node, ast.Name) and ".".join([node.id, *reversed(parts)]) == dotted


def _dynamic_expression(expr: ast.AST) -> bool:
    """Require visible non-literal syntax; do not evaluate project code."""
    if isinstance(expr, (ast.Name, ast.Attribute, ast.Call, ast.Subscript)):
        return True
    if isinstance(expr, ast.UnaryOp) and isinstance(expr.op, ast.Not):
        return _dynamic_expression(expr.operand)
    if isinstance(expr, ast.Compare):
        return any(_dynamic_expression(item) for item in (expr.left, *expr.comparators))
    return False


def _conditional_marker(expr: ast.AST) -> bool:
    return (
        isinstance(expr, ast.Call)
        and _is_call(expr, "pytest.mark.skipif")
        and len(expr.args) == 1
        and _dynamic_expression(expr.args[0])
        and not any(keyword.arg is None or keyword.arg == "condition" for keyword in expr.keywords)
    )


def _has_real_check(function: ast.FunctionDef | ast.AsyncFunctionDef) -> bool:
    # Require a directly visible non-literal check rather than a potentially
    # uncalled nested helper. Ambiguous new tests stay blocking.
    return any(
        isinstance(stmt, ast.Assert) and _dynamic_expression(stmt.test)
        or isinstance(stmt, (ast.With, ast.AsyncWith))
        and any(_is_call(item.context_expr, "pytest.raises") for item in stmt.items)
        for stmt in function.body
    )


def _conditional_skip_lines(path: str, source: list[str]) -> set[int]:
    try:
        module = ast.parse("\n".join(source))
    except (SyntaxError, ValueError, RecursionError):
        return set()
    if not any(
        isinstance(stmt, ast.Import)
        and any(alias.name == "pytest" and alias.asname in (None, "pytest") for alias in stmt.names)
        for stmt in module.body
    ):
        return set()
    # A helper/plugin, collection hook, or assignment shadowing pytest is
    # not a standalone test scope that the classifier should relax.
    if any(
        isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name.startswith("pytest_")
        or isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store)
        and node.id in {"pytest", "pytest_plugins", "__test__"}
        or isinstance(node, ast.arg) and node.arg == "pytest"
        for node in ast.walk(module)
    ):
        return set()

    tests = [
        stmt for stmt in module.body
        if isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef))
        and stmt.name.startswith("test_") and _has_real_check(stmt)
    ]
    if not tests:
        return set()
    # Module-level skip/importorskip or a non-test helper that skips has
    # unclear reach. Do not relax any signal from that file.
    if any(
        _is_call(node, "pytest.skip") or _is_call(node, "pytest.importorskip")
        for stmt in module.body if stmt not in tests
        for node in ast.walk(stmt)
    ):
        return set()
    candidates: set[int] = set()
    for stmt in module.body:
        if (
            isinstance(stmt, ast.Assign) and len(stmt.targets) == 1
            and isinstance(stmt.targets[0], ast.Name) and stmt.targets[0].id == "pytestmark"
        ):
            markers = stmt.value.elts if isinstance(stmt.value, (ast.List, ast.Tuple)) else [stmt.value]
            candidates.update(marker.lineno for marker in markers if _conditional_marker(marker))
    for test in tests:
        candidates.update(marker.lineno for marker in test.decorator_list if _conditional_marker(marker))
        for statement in test.body:
            if isinstance(statement, ast.If) and _dynamic_expression(statement.test):
                candidates.update(
                    node.lineno for node in statement.body
                    if isinstance(node, ast.Expr) and _is_call(node.value, "pytest.skip")
                )

    # The analyzer reports one signal per line. Never lower the severity of
    # a line containing another skip marker, including an unconditional one.
    return {
        number for number in candidates
        if len(list(_SKIP.finditer(_without_quoted_strings(source[number - 1], path)))) == 1
    }


def new_conditional_skip_locations(diff_text: str) -> set[tuple[str, int]]:
    """Return opt-in skip locations with narrow new-file evidence; strict is unchanged."""
    return {
        (path, number)
        for path, source in _new_test_sources(diff_text).items()
        for number in _conditional_skip_lines(path, source)
    }
