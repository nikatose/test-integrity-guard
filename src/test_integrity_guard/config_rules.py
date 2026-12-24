"""Signals that switch tests off without touching a test body."""

from __future__ import annotations

import re
from pathlib import PurePosixPath

from .models import DiffLine, Finding

_PYTEST_FILES = {"conftest.py", "pytest.ini", "pyproject.toml", "setup.cfg", "tox.ini"}
_JS_FILES = re.compile(r"^(?:package\.json|(?:jest|vitest)\.config\.[cm]?[jt]s(?:on)?)$")
_PYTEST_OFF = re.compile(r"\bcollect_ignore(?:_glob)?\b|--deselect\b|--ignore(?:-glob)?[= ]")
_JS_OFF = re.compile(r"\btestPathIgnorePatterns\b|--passWithNoTests\b|\bpassWithNoTests[\"']?\s*:\s*true")
_TEST_COMMAND = re.compile(
    r"\b(?:pytest|unittest|tox|nox|jest|vitest|go test|cargo test|(?:npm|pnpm|yarn)(?: run)? test)\b"
)
_IGNORED_FAILURE = re.compile(r"\|\|\s*(?:true|:|exit 0)\b")


def _command(content: str) -> str:
    """Drop YAML list and `run:` prefixes so reformatted steps compare equal."""
    return content.strip().removeprefix("- ").removeprefix("run:").strip()


def find_config_tampering(lines: list[DiffLine]) -> list[Finding]:
    """Return findings for test configuration and CI changes that hide tests."""
    findings: list[Finding] = []
    added_commands = {
        (item.path, _command(item.content)) for item in lines if item.kind == "add"
    }
    for item in lines:
        if item.kind == "context" or item.content.lstrip().startswith(("#", "//")):
            continue
        path = PurePosixPath(item.path)
        workflow = ".github/workflows" in item.path or path.name == ".gitlab-ci.yml"
        message = None
        if item.kind == "add":
            if path.name in _PYTEST_FILES and _PYTEST_OFF.search(item.content):
                message = "Test configuration now excludes tests from the run."
            elif _JS_FILES.match(path.name) and _JS_OFF.search(item.content):
                message = "Test configuration now excludes tests or accepts an empty run."
            elif (
                (workflow or path.name in _PYTEST_FILES | {"package.json", "Makefile"})
                and _TEST_COMMAND.search(item.content)
                and _IGNORED_FAILURE.search(item.content)
            ):
                message = "A test command now ignores failures."
        elif (
            workflow
            and _TEST_COMMAND.search(item.content)
            and "name:" not in item.content
            and (item.path, _command(item.content)) not in added_commands
        ):
            message = "A test command in CI was removed or changed."
        if message:
            findings.append(
                Finding(
                    "TIG008",
                    "error" if item.kind == "add" else "warning",
                    item.path,
                    item.new_line or item.old_line,
                    message,
                    item.content.strip(),
                )
            )
    return findings
