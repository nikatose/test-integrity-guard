"""Shared CI path and YAML heuristics."""

from __future__ import annotations

import re
from pathlib import PurePosixPath


_TEST_COMMAND = re.compile(
    r"\b(?:pytest|unittest|tox|nox|jest|vitest|go test|cargo test|(?:npm|pnpm|yarn)(?: run)? test)\b"
)
_YAML_KEY = re.compile(r"^(\s*)(?:-\s*)?([A-Za-z0-9_-]+)\s*:\s*(.*)$")
_STEP_START = re.compile(r"^(\s*)-\s+([A-Za-z0-9_-]+)\s*:")
_GITLAB_GLOBAL_KEYS = {
    "after_script", "before_script", "cache", "default", "image",
    "include", "pages", "services", "spec", "stages", "variables", "workflow",
}


def _github_workflow_path(path: str) -> bool:
    """GitHub discovers only YAML files immediately inside this directory."""
    parts = PurePosixPath(path).parts
    return len(parts) == 3 and parts[:2] == (".github", "workflows") and (
        PurePosixPath(path).suffix.lower() in {".yml", ".yaml"}
    )


def _test_named(value: str, *, include_ci: bool = False) -> bool:
    tokens = set(re.findall(r"[a-z0-9]+", value.lower()))
    names = {"test", "tests", "e2e", "unit", "integration", "regression", "pytest"}
    return bool(tokens & (names | {"ci"} if include_ci else names))


def _indent(content: str) -> int:
    return len(content) - len(content.lstrip(" "))
