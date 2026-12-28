"""Signals that switch tests off without touching a test body."""

from __future__ import annotations

import re
from pathlib import PurePosixPath

from .diff_parser import _DIFF_HEADER_RE, _decode_path
from .models import DiffLine, Finding
from .ci_common import (
    _TEST_COMMAND,
    _YAML_KEY,
    _STEP_START,
    _GITLAB_GLOBAL_KEYS,
    _github_workflow_path,
    _test_named,
    _indent,
)
from .ci_commands import (
    _command,
    _explicit_ci_test_invocation,
    _test_invocation,
    _workflow_command_value,
    _workflow_command_identity,
    _workflow_command_changes,
)
from .ci_coverage import find_ci_coverage_reductions
from .ci_scope import (
    _previous_parent,
    _block_end,
    _github_step,
    _github_job,
    _gitlab_job,
    _has_test_command,
    _github_step_has_tests,
    _github_job_has_tests,
    _LITERAL_FALSE_IF,
    _direct_fields,
    _named_partial_test_job,
    _existing_disabled_test_scope,
    _local_test_workflow_reference,
    _removed_reusable_test_job,
    _visible_existing_job,
    _visible_test_job,
    _literal_items,
    _direct_attribute,
    _job_after,
    _platforms,
    _condition_value,
    _adds_required_pr_label,
    _new_pr_label_gate,
    _github_gate_narrowing,
)

_PYTEST_FILES = {"conftest.py", "pytest.ini", "pyproject.toml", "setup.cfg", "tox.ini"}
_JS_FILES = re.compile(r"^(?:package\.json|(?:jest|vitest)\.config\.[cm]?[jt]s(?:on)?)$")
_PYTEST_OFF = re.compile(r"\bcollect_ignore(?:_glob)?\b|--deselect\b|--ignore(?:-glob)?[= ]")
_JS_OFF = re.compile(r"\btestPathIgnorePatterns\b|--passWithNoTests\b|\bpassWithNoTests[\"']?\s*:\s*true")
_IGNORED_FAILURE = re.compile(r"\|\|\s*(?:true\b|:(?=\s|$|[;)&|])|exit\s+0\b)")


def find_disabled_workflows(diff_text: str) -> list[Finding]:
    """Inspect real rename metadata, even when the patch has no body.

    A test/CI-named workflow moved outside GitHub's discovery path is a
    potential gate removal; a filename is not proof of the unseen commands.
    """
    findings: list[Finding] = []
    header: tuple[str | None, str | None] = (None, None)
    old: str | None = None
    in_metadata = False
    for line in diff_text.splitlines():
        if line.startswith("diff --git "):
            match = _DIFF_HEADER_RE.match(line)
            header = (
                (_decode_path(match.group(1), "a/"), _decode_path(match.group(2), "b/"))
                if match else (None, None)
            )
            old = None
            in_metadata = bool(match)
        elif line.startswith(("--- ", "+++ ", "@@")):
            in_metadata = False
        elif in_metadata and line.startswith("rename from "):
            old = _decode_path(line[len("rename from "):], "")
        elif in_metadata and line.startswith("rename to "):
            new = _decode_path(line[len("rename to "):], "")
            if (
                old and new and header == (old, new)
                and _github_workflow_path(old) and not _github_workflow_path(new)
                and _test_named(PurePosixPath(old).stem, include_ci=True)
            ):
                findings.append(Finding(
                    "TIG008", "error", old, None,
                    "A test/CI-named workflow was moved outside GitHub's active workflow paths.",
                    f"{old} -> {new}",
                ))
            old = None
    return findings


def find_config_tampering(lines: list[DiffLine]) -> list[Finding]:
    """Return findings for test configuration and CI changes that hide tests."""
    findings: list[Finding] = _github_gate_narrowing(lines) + find_ci_coverage_reductions(lines)
    commands, preserved_commands = _workflow_command_changes(lines)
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
                and (item in commands if workflow else bool(_TEST_COMMAND.search(item.content)))
                and _IGNORED_FAILURE.search(item.content)
            ):
                message = "A test command now ignores failures."
            elif _github_workflow_path(item.path) and _LITERAL_FALSE_IF.match(item.content):
                group = [line for line in lines if line.path == item.path and line.hunk_id == item.hunk_id]
                if kind := _existing_disabled_test_scope(group, item):
                    message = f"An existing CI test {kind} now has an unconditional false condition."
            elif workflow and re.match(
                r"^\s*(?:-\s+)?continue-on-error\s*:\s*(?:true|\$\{\{\s*true\s*\}\})\s*(?:#.*)?$",
                item.content,
                re.IGNORECASE,
            ):
                path_lines = [line for line in lines if line.path == item.path
                              and line.hunk_id == item.hunk_id and line.kind != "delete"]
                target_index = path_lines.index(item)
                if _github_step_has_tests(_github_step(path_lines, target_index)):
                    message = "A CI test step now allows failures to continue."
                elif _github_job_has_tests(_github_job(path_lines, target_index), _indent(item.content)):
                    message = "A CI test job now allows failures to continue."
            elif path.name == ".gitlab-ci.yml" and re.match(
                r"^\s*allow_failure\s*:\s*true\s*(?:#.*)?$", item.content, re.IGNORECASE
            ):
                path_lines = [line for line in lines if line.path == item.path
                              and line.hunk_id == item.hunk_id and line.kind != "delete"]
                target_index = path_lines.index(item)
                if _has_test_command(_gitlab_job(path_lines, target_index), "script", _indent(item.content)):
                    message = "A CI test job is now allowed to fail."
        elif (
            _github_workflow_path(item.path)
            and re.match(r"^\s*uses\s*:", item.content)
            and _removed_reusable_test_job(
                [line for line in lines if line.path == item.path and line.hunk_id == item.hunk_id], item
            )
        ):
            message = "A direct call to a test-named reusable workflow was removed."
        elif (
            workflow
            and item in commands
            and item not in preserved_commands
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
