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
_YAML_KEY = re.compile(r"^(\s*)(?:-\s*)?([A-Za-z0-9_-]+)\s*:\s*(.*)$")
_STEP_START = re.compile(r"^(\s*)-\s*(?:name|run|uses)\s*:")
_GITLAB_GLOBAL_KEYS = {
    "after_script", "before_script", "cache", "default", "image",
    "include", "pages", "services", "spec", "stages", "variables", "workflow",
}


def _command(content: str) -> str:
    """Normalize simple YAML scalar/list spellings, not arbitrary shell aliases."""
    value = content.strip()
    yaml_scalar = value.startswith("- ")
    value = value.removeprefix("- ").strip()
    if re.match(r"^(?:run|script)\s*:", value):
        yaml_scalar = True
        value = value.split(":", 1)[1].strip()
    # Only unquote a simple YAML scalar. A quoted shell command inside a
    # block scalar is not necessarily equivalent to an unquoted command.
    if (
        yaml_scalar and len(value) >= 2 and value[0] in {"'", '"'}
        and value[-1] == value[0] and "\\" not in value
        and value[0] not in value[1:-1]
    ):
        value = value[1:-1]
    return value


def _test_invocation(command: str) -> bool:
    """Exclude clear non-executing references, without guessing shell flows."""
    if not _TEST_COMMAND.search(command):
        return False
    # A compound or substituted shell expression can still execute tests.
    if re.search(r"[;&|]|" + chr(96) + r"|\$\(", command):
        return True
    return not bool(re.match(
        r"^(?:echo|printf)\b|"
        r"^(?:(?:python(?:3(?:\.\d+)?)?\s+-m\s+|uv\s+)?pip(?:3)?\s+install)\b",
        command,
    ))


def _workflow_command_value(side: list[DiffLine], index: int) -> str | None:
    item = side[index]
    text = item.content
    if not text.strip() or text.lstrip().startswith(("#", "//")):
        return None
    key = _YAML_KEY.match(text)
    if key:
        if key.group(2) not in {"run", "script"}:
            return None
    else:
        # When a YAML container is visible, a bare list/scalar line must
        # belong to run/script, not e.g. a package matrix or env value.
        indent = _indent(text)
        for previous in reversed(side[:index]):
            if _indent(previous.content) >= indent:
                continue
            parent = _YAML_KEY.match(previous.content)
            if parent:
                if parent.group(2) not in {"run", "script"}:
                    return None
                break
    value = _command(text)
    return value if _test_invocation(value) else None


def _workflow_command_changes(
    lines: list[DiffLine],
) -> tuple[dict[DiffLine, str], set[DiffLine]]:
    """Pair commands once inside a direct changed region of the same hunk.

    Identical command text elsewhere is not evidence of the same execution
    scope. Explicit changes to job/step or other YAML fields invalidate a
    replacement inference, even when command text is identical.
    """
    groups: dict[tuple[str, int | None], list[DiffLine]] = {}
    for item in lines:
        if ".github/workflows" in item.path or PurePosixPath(item.path).name == ".gitlab-ci.yml":
            groups.setdefault((item.path, item.hunk_id), []).append(item)
    commands: dict[DiffLine, str] = {}
    preserved: set[DiffLine] = set()
    for group in groups.values():
        for kind in ("delete", "add"):
            side = [item for item in group if item.kind in {"context", kind}]
            for index, item in enumerate(side):
                if item.kind == kind and (value := _workflow_command_value(side, index)) is not None:
                    commands[item] = value
        region: list[DiffLine] = []
        for item in [*group, None]:
            if item is not None and item.kind != "context":
                region.append(item)
                continue
            if region and not any(
                (key := _YAML_KEY.match(line.content)) and key.group(2) not in {"run", "script"}
                for line in region
            ):
                available: dict[str, int] = {}
                for line in region:
                    if line.kind == "add" and line in commands:
                        value = commands[line]
                        available[value] = available.get(value, 0) + 1
                for line in region:
                    if line.kind == "delete" and line in commands:
                        value = commands[line]
                        if available.get(value, 0):
                            preserved.add(line)
                            available[value] -= 1
            region = []
    return commands, preserved


def _indent(content: str) -> int:
    return len(content) - len(content.lstrip(" "))


def _github_step(lines: list[DiffLine], target_index: int) -> list[DiffLine]:
    """Return the nearest GitHub Actions step containing a failure flag."""
    target_indent = _indent(lines[target_index].content)
    start = None
    step_indent = -1
    for index in range(target_index - 1, -1, -1):
        match = _STEP_START.match(lines[index].content)
        if match is None:
            continue
        indent = len(match.group(1))
        if indent < target_indent:
            start = index
            step_indent = indent
            break
    if start is None:
        return []
    end = len(lines)
    for index in range(target_index + 1, len(lines)):
        match = _STEP_START.match(lines[index].content)
        if match and len(match.group(1)) == step_indent:
            end = index
            break
    return lines[start:end]


def _gitlab_job(lines: list[DiffLine], target_index: int) -> list[DiffLine]:
    """Return the top-level GitLab job containing an allow_failure flag."""
    start = None
    job_name = None
    for index in range(target_index - 1, -1, -1):
        match = _YAML_KEY.match(lines[index].content)
        if match and len(match.group(1)) == 0:
            key = match.group(2)
            if key not in _GITLAB_GLOBAL_KEYS:
                start = index
                job_name = key
                break
    if start is None or job_name is None:
        return []
    end = len(lines)
    for index in range(target_index + 1, len(lines)):
        match = _YAML_KEY.match(lines[index].content)
        if match and len(match.group(1)) == 0:
            end = index
            break
    return lines[start:end]


def _has_test_command(block: list[DiffLine], command_key: str) -> bool:
    """Inspect only the selected run/script value, including YAML block scalars."""
    commands: list[str] = []
    for index, item in enumerate(block):
        match = _YAML_KEY.match(item.content)
        if match is None or match.group(2) != command_key:
            continue
        indent = len(match.group(1))
        value = match.group(3).strip()
        if value and value not in {"|", ">", "|-", ">-", "|+", ">+"}:
            commands.append(value)
        if value in {"|", ">", "|-", ">-", "|+", ">+"} or not value:
            for following in block[index + 1:]:
                if following.content.strip() and _indent(following.content) <= indent:
                    break
                commands.append(following.content.strip())
    return bool(_TEST_COMMAND.search("\n".join(commands)))


def find_config_tampering(lines: list[DiffLine]) -> list[Finding]:
    """Return findings for test configuration and CI changes that hide tests."""
    findings: list[Finding] = []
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
                and _TEST_COMMAND.search(item.content)
                and _IGNORED_FAILURE.search(item.content)
            ):
                message = "A test command now ignores failures."
            elif workflow and re.match(
                r"^\s*continue-on-error\s*:\s*(?:true|\$\{\{\s*true\s*\}\})\s*$",
                item.content,
                re.IGNORECASE,
            ):
                path_lines = [line for line in lines if line.path == item.path and line.kind != "delete"]
                target_index = path_lines.index(item)
                if _has_test_command(_github_step(path_lines, target_index), "run"):
                    message = "A CI test step now allows failures to continue."
            elif path.name == ".gitlab-ci.yml" and re.match(
                r"^\s*allow_failure\s*:\s*true\s*$", item.content, re.IGNORECASE
            ):
                path_lines = [line for line in lines if line.path == item.path and line.kind != "delete"]
                target_index = path_lines.index(item)
                if _has_test_command(_gitlab_job(path_lines, target_index), "script"):
                    message = "A CI test job is now allowed to fail."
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
