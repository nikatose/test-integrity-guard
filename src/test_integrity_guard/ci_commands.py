"""Recognize direct test invocations and equivalent CI command edits."""

from __future__ import annotations

import re
import shlex
from pathlib import PurePosixPath

from .ci_common import _TEST_COMMAND, _YAML_KEY, _indent
from .models import DiffLine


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


def _explicit_ci_test_invocation(command: str) -> bool:
    """Recognize direct runners or explicitly named executable test scripts.

    Do not infer commands from echoed strings, filenames passed to unrelated
    tools, or arbitrary shell aliases. The initial command is sufficient.
    """
    try:
        tokens = shlex.split(command, comments=True)
    except ValueError:
        return False
    while tokens and re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*=.*", tokens[0]):
        tokens.pop(0)
    if len(tokens) >= 2 and tokens[0] in {"dotnet", "swift"} and tokens[1] == "test":
        return True
    if not tokens:
        return False
    interpreter = tokens[0]
    script = tokens[0]
    if interpreter in {"sh", "bash"} or re.fullmatch(r"python(?:3(?:\.\d+)?)?", interpreter):
        script = tokens[1] if len(tokens) > 1 else ""
        if interpreter in {"sh", "bash"} and not script.endswith(".sh"):
            return False
        if interpreter.startswith("python") and not script.endswith(".py"):
            return False
    return "/" in script and bool(re.fullmatch(
        r"test[-_][A-Za-z0-9_.-]+\.(?:sh|py)", PurePosixPath(script).name
    ))


def _test_invocation(command: str) -> bool:
    """Exclude clear non-executing references, without guessing shell flows."""
    if not _TEST_COMMAND.search(command):
        return _explicit_ci_test_invocation(command)
    nonexecuting = re.match(
        r"^(?:echo|printf)\b|"
        r"^(?:(?:python(?:3(?:\.\d+)?)?\s+-m\s+|uv\s+)?pip(?:3)?\s+install)\b",
        command,
    )
    if nonexecuting is None:
        return True
    # A compound or substituted shell expression can still execute tests.
    if chr(96) in command or "$(" in command:
        return True
    lexer = shlex.shlex(command, posix=True, punctuation_chars=";&|")
    lexer.whitespace_split = True
    try:
        return any(token and set(token) <= {";", "&", "|"} for token in lexer)
    except ValueError:
        return True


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
            previous_indent = _indent(previous.content)
            parent = _YAML_KEY.match(previous.content)
            # YAML permits a list at the same indent as its empty
            # mapping key (e.g. GitLab's indentless script list).
            if (
                text.lstrip().startswith("- ") and previous_indent == indent
                and parent and not previous.content.lstrip().startswith("- ")
                and not parent.group(3).strip()
            ):
                if parent.group(2) not in {"run", "script"}:
                    return None
                break
            if previous_indent >= indent:
                continue
            if parent:
                if parent.group(2) not in {"run", "script"}:
                    return None
                break
    value = _command(text)
    return value if _test_invocation(value) else None


def _workflow_command_identity(command: str) -> str:
    """Only ignore trailing pytest summary-report flags in simple invocations.

    All selection, execution and failure-related arguments must stay exactly
    equal. No inference for compound shells, expansions, or positional args
    after --. Keep the original command for evidence and failure detection.
    """
    if not re.match(r"^(?:python(?:3(?:\.\d+)?)?\s+-m\s+)?pytest(?:\s|$)", command):
        return command
    if any(char in command for char in (";", "&", "|", "<", ">", "$", chr(96), "#", chr(92))):
        return command
    try:
        if "--" in shlex.split(command):
            return command
    except ValueError:
        return command
    return re.sub(r"(?:\s+-r(?:\s+)?[fEsxXpPaANw]+)+\s*$", "", command)



def _added_pytest_reporting(old: str, new: str) -> bool:
    """Only recognize appended output/coverage options; never remove old flags."""
    if not re.match(r"^(?:python(?:3(?:\.\d+)?)?\s+-m\s+)?pytest(?:\s|$)", old):
        return False
    if any(char in old + new for char in (";", "&", "|", "<", ">", "$", chr(96), "#", chr(92))):
        return False
    try:
        before, after = shlex.split(old), shlex.split(new)
    except ValueError:
        return False
    if "--" in before or "--" in after or after[:len(before)] != before:
        return False
    # Require the existing command to end on a complete argument, not an
    # option awaiting a value. Bare short option flags are limited to known
    # standalone pytest switches.
    last = before[-1]
    if last.startswith("-") and "=" not in last and not re.fullmatch(
        r"(?:-[qv]+|-r[fEsxXpPaANw]+|--strict-markers|--strict-config)", last
    ):
        return False
    suffix = after[len(before):]
    if not suffix:
        return False
    # Coverage threshold/configuration, collection, selection, and shell
    # changes are deliberately excluded. Explicit report destinations must
    # be simple literal values; no wildcard or option-like values.
    value = r"[A-Za-z0-9_./][A-Za-z0-9_./:-]*"
    options = {
        "--cov": value,
        "--cov-report": r"(?:term(?:-missing)?(?::skip-covered)?|html|xml|json|lcov|annotate)(?::" + value + r")?",
        "--junitxml": value,
        "--junit-xml": value,
        "--durations": r"[0-9]+",
        "--durations-min": r"[0-9]+(?:\.[0-9]+)?",
    }
    i = 0
    while i < len(suffix):
        flag, sep, arg = suffix[i].partition("=")
        if flag == "--cov-branch" and not sep:
            i += 1
            continue
        if flag not in options:
            return False
        if not sep:
            if flag == "--cov" and (i + 1 == len(suffix) or suffix[i + 1].startswith("-")):
                i += 1
                continue
            if i + 1 == len(suffix):
                return False
            i += 1
            arg = suffix[i]
        if not re.fullmatch(options[flag], arg):
            return False
        i += 1
    return True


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
                available = [line for line in region if line.kind == "add" and line in commands]
                for line in region:
                    if line.kind == "delete" and line in commands:
                        value = _workflow_command_identity(commands[line])
                        match = next((candidate for candidate in available
                                      if _workflow_command_identity(commands[candidate]) == value), None)
                        if match is None:
                            match = next((candidate for candidate in available
                                          if _added_pytest_reporting(commands[line], commands[candidate])), None)
                        if match is not None:
                            preserved.add(line)
                            available.remove(match)
            region = []
    return commands, preserved
