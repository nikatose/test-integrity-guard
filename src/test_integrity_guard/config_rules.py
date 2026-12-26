"""Signals that switch tests off without touching a test body."""

from __future__ import annotations

import re
import shlex
from pathlib import PurePosixPath

from .diff_parser import _DIFF_HEADER_RE, _decode_path
from .models import DiffLine, Finding

_PYTEST_FILES = {"conftest.py", "pytest.ini", "pyproject.toml", "setup.cfg", "tox.ini"}
_JS_FILES = re.compile(r"^(?:package\.json|(?:jest|vitest)\.config\.[cm]?[jt]s(?:on)?)$")
_PYTEST_OFF = re.compile(r"\bcollect_ignore(?:_glob)?\b|--deselect\b|--ignore(?:-glob)?[= ]")
_JS_OFF = re.compile(r"\btestPathIgnorePatterns\b|--passWithNoTests\b|\bpassWithNoTests[\"']?\s*:\s*true")
_TEST_COMMAND = re.compile(
    r"\b(?:pytest|unittest|tox|nox|jest|vitest|go test|cargo test|(?:npm|pnpm|yarn)(?: run)? test)\b"
)
_IGNORED_FAILURE = re.compile(r"\|\|\s*(?:true\b|:(?=\s|$|[;)&|])|exit\s+0\b)")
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
                        value = _workflow_command_identity(commands[line])
                        available[value] = available.get(value, 0) + 1
                for line in region:
                    if line.kind == "delete" and line in commands:
                        value = _workflow_command_identity(commands[line])
                        if available.get(value, 0):
                            preserved.add(line)
                            available[value] -= 1
            region = []
    return commands, preserved


def _indent(content: str) -> int:
    return len(content) - len(content.lstrip(" "))


def _previous_parent(lines: list[DiffLine], target_index: int) -> int | None:
    indent = _indent(lines[target_index].content)
    for index in range(target_index - 1, -1, -1):
        content = lines[index].content
        if not content.strip() or content.lstrip().startswith("#"):
            continue
        if _indent(content) < indent:
            return index
    return None


def _block_end(lines: list[DiffLine], start: int) -> int:
    indent = _indent(lines[start].content)
    for index in range(start + 1, len(lines)):
        content = lines[index].content
        if content.strip() and not content.lstrip().startswith("#") and _indent(content) <= indent:
            return index
    return len(lines)


def _github_step(lines: list[DiffLine], target_index: int) -> list[DiffLine]:
    """Return a locally visible step for a direct step attribute."""
    item = lines[target_index]
    step = _STEP_START.match(item.content)
    start = target_index
    if step is None:
        parent = _previous_parent(lines, target_index)
        if parent is None:
            return []
        step = _STEP_START.match(lines[parent].content)
        if step is None or _indent(item.content) != step.start(2):
            return []
        start = parent
    return lines[start:_block_end(lines, start)]


def _github_job(lines: list[DiffLine], target_index: int) -> list[DiffLine]:
    """Return a job for a direct attribute with a visible jobs mapping."""
    start = _previous_parent(lines, target_index)
    if start is None or not _YAML_KEY.match(lines[start].content):
        return []
    parent = _previous_parent(lines, start)
    if parent is None:
        return []
    key = _YAML_KEY.match(lines[parent].content)
    if key is None or key.group(2) != "jobs":
        return []
    return lines[start:_block_end(lines, start)]


def _gitlab_job(lines: list[DiffLine], target_index: int) -> list[DiffLine]:
    """Return a top-level job only for a locally visible direct attribute."""
    start = _previous_parent(lines, target_index)
    if start is None:
        return []
    key = _YAML_KEY.match(lines[start].content)
    if key is None or _indent(lines[start].content) != 0 or key.group(2) in _GITLAB_GLOBAL_KEYS:
        return []
    return lines[start:_block_end(lines, start)]


def _has_test_command(block: list[DiffLine], command_key: str, direct_indent: int) -> bool:
    """Inspect direct run/script values, including block scalars and lists."""
    commands: list[str] = []
    scalars = {"|", ">", "|-", ">-", "|+", ">+"}
    for index, item in enumerate(block):
        match = _YAML_KEY.match(item.content)
        if match is None or match.group(2) != command_key or match.start(2) != direct_indent:
            continue
        value = match.group(3).strip()
        if value and value not in scalars:
            commands.append(_command(item.content))
        if value in scalars or not value:
            for following in block[index + 1:]:
                content = following.content
                if not content.strip() or content.lstrip().startswith("#"):
                    continue
                indent = _indent(content)
                indentless_list = not value and indent == direct_indent and content.lstrip().startswith("- ")
                if indent <= direct_indent and not indentless_list:
                    break
                commands.append(_command(content))
    return any(_test_invocation(command) for command in commands)


def _github_step_has_tests(block: list[DiffLine]) -> bool:
    step = _STEP_START.match(block[0].content) if block else None
    return bool(step and _has_test_command(block, "run", step.start(2)))


def _github_job_has_tests(block: list[DiffLine], direct_indent: int) -> bool:
    # Only steps inside the visible direct job-level steps collection
    # count; an env/with value named run is not an execution step.
    for index, item in enumerate(block):
        key = _YAML_KEY.match(item.content)
        if key is None or key.group(2) != "steps" or key.start(2) != direct_indent:
            continue
        step_indent: int | None = None
        start: int | None = None
        end = len(block)
        for following in range(index + 1, len(block)):
            text = block[following].content
            if not text.strip() or text.lstrip().startswith("#"):
                continue
            step = _STEP_START.match(text)
            indent = _indent(text)
            if indent < direct_indent or (indent == direct_indent and step is None):
                end = following
                break
            if step is not None and (step_indent is None or indent == step_indent):
                if start is not None and _github_step_has_tests(block[start:following]):
                    return True
                step_indent = indent
                start = following
        if start is not None and _github_step_has_tests(block[start:end]):
            return True
    return False


_LITERAL_FALSE_IF = re.compile(
    r"^\s*(?:-\s+)?if\s*:\s*(?:false|\$\{\{\s*false\s*\}\})\s*(?:#.*)?$",
    re.IGNORECASE,
)


def _direct_fields(block: list[DiffLine], indent: int) -> dict[str, str]:
    return {
        key.group(2): key.group(3).strip()
        for item in block
        if (key := _YAML_KEY.match(item.content)) and key.start(2) == indent
    }


def _named_partial_test_job(block: list[DiffLine], indent: int) -> bool:
    """A partial hunk can expose a test job's ID/name but omit its steps."""
    if not block or not (job := _YAML_KEY.match(block[0].content)):
        return False
    fields = _direct_fields(block[1:], indent)
    # Require corroborating direct job fields and two test-like names. If
    # steps are visible but none is a test invocation, do not guess.
    return (
        _test_named(job.group(2))
        and _test_named(fields.get("name", ""))
        and bool({"runs-on", "steps", "uses"} & fields.keys())
        and not any(_STEP_START.match(item.content) for item in block[1:])
    )


def _existing_disabled_test_scope(
    group: list[DiffLine], item: DiffLine,
) -> str | None:
    """Bind a new literal-false condition to a previously visible test scope.

    Never infer ownership across hunk gaps, from a sibling step, or from a
    newly added job/step. Existing literal-false conditions are not new loss.
    """
    old_side = [line for line in group if line.kind != "add"]
    new_side = [line for line in group if line.kind != "delete"]
    target = new_side.index(item)
    step = _github_step(new_side, target)
    if step:
        block, kind = step, "step"
    else:
        block, kind = _github_job(new_side, target), "job"
        if not block:
            # The jobs: mapping may be outside this hunk, but a locally
            # visible job header with no visible parent can still establish
            # scope when its direct job attributes corroborate its identity.
            start = _previous_parent(new_side, target)
            if start is None or _previous_parent(new_side, start) is not None:
                return None
            key = _YAML_KEY.match(new_side[start].content)
            if key is None or key.group(3).strip() or not _test_named(key.group(2)):
                return None
            block = new_side[start:_block_end(new_side, start)]

    owner = block[0]
    if owner.kind != "context":
        return None
    old_start = old_side.index(owner)
    old_block = old_side[old_start:_block_end(old_side, old_start)]
    attribute = _YAML_KEY.match(item.content)
    if attribute is None:
        return None
    indent = attribute.start(2)
    if any(
        (key := _YAML_KEY.match(line.content)) and key.start(2) == indent
        and _LITERAL_FALSE_IF.match(line.content)
        for line in old_block
    ):
        return None
    if kind == "step":
        return kind if _github_step_has_tests(old_block) else None
    if _github_job_has_tests(old_block, indent) or _named_partial_test_job(old_block, indent):
        return kind
    return None


def _local_test_workflow_reference(value: str) -> bool:
    """A literal local reference to a test-named reusable workflow."""
    value = value.split(" #", 1)[0].strip()
    if len(value) > 1 and value[0] in {"'", '"'} and value[0] == value[-1]:
        value = value[1:-1]
    if not value.startswith("./"):
        return False
    path = value[2:]
    return _github_workflow_path(path) and _test_named(PurePosixPath(path).stem)


def _removed_reusable_test_job(group: list[DiffLine], item: DiffLine) -> bool:
    key = _YAML_KEY.match(item.content)
    if (
        key is None or key.group(2) != "uses"
        or item.content.lstrip().startswith("- ")
        or not _local_test_workflow_reference(key.group(3))
    ):
        return False
    old_side = [line for line in group if line.kind != "add"]
    new_side = [line for line in group if line.kind != "delete"]
    old_index = old_side.index(item)
    block = _github_job(old_side, old_index)
    if not block:
        start = _previous_parent(old_side, old_index)
        if start is None or _previous_parent(old_side, start) is not None:
            return False
        job = _YAML_KEY.match(old_side[start].content)
        if job is None or job.group(3).strip() or not _test_named(job.group(2)):
            return False
        block = old_side[start:_block_end(old_side, start)]
    owner = block[0]
    if owner.kind == "context":
        new_start = new_side.index(owner)
        new_block = new_side[new_start:_block_end(new_side, new_start)]
        fields = _direct_fields(new_block[1:], key.start(2))
        # A visible direct test-workflow replacement in the same surviving
        # job is not proof of a gate deletion. Do not infer remote semantics.
        if _local_test_workflow_reference(fields.get("uses", "")):
            return False
    return True


def _visible_existing_job(side: list[DiffLine], index: int) -> list[DiffLine]:
    """Find a direct job attribute within one hunk, never across a gap."""
    block = _github_job(side, index)
    if not block:
        start = _previous_parent(side, index)
        if start is None or _previous_parent(side, start) is not None:
            return []
        header = _YAML_KEY.match(side[start].content)
        if header is None or header.group(3).strip():
            return []
        block = side[start:_block_end(side, start)]
    if not block or block[0].kind != "context":
        return []
    indent = _indent(side[index].content)
    fields = _direct_fields(block[1:], indent)
    if not ({"runs-on", "steps", "uses"} & fields.keys()):
        return []
    return block


def _visible_test_job(block: list[DiffLine], indent: int) -> bool:
    """A test-like ID is partial evidence only when direct job fields agree."""
    if not block:
        return False
    fields = _direct_fields(block[1:], indent)
    if _github_job_has_tests(block, indent):
        return True
    if _local_test_workflow_reference(fields.get("uses", "")):
        return True
    header = _YAML_KEY.match(block[0].content)
    return bool(header and _test_named(header.group(2))
                and "runs-on" in fields
                and not any(_STEP_START.match(line.content) for line in block[1:]))


def _literal_items(value: str, *, scalar: bool = False) -> set[str] | None:
    """Parse only simple flat literal YAML values, not expressions or aliases."""
    value = value.split(" #", 1)[0].strip()
    if value.startswith("[") and value.endswith("]"):
        interior = value[1:-1].strip()
        if not interior:
            return set()
        parts = interior.split(",")
    elif scalar:
        parts = [value]
    else:
        return None
    items = set()
    for item in parts:
        item = item.strip()
        if len(item) >= 2 and item[0] in {"'", '"'} and item[-1] == item[0]:
            item = item[1:-1]
        if not re.fullmatch(r"[A-Za-z0-9_.-]+", item):
            return None
        items.add(item)
    return items


def _direct_attribute(block: list[DiffLine], name: str, indent: int) -> DiffLine | None:
    matches = [line for line in block[1:]
               if (key := _YAML_KEY.match(line.content))
               and key.start(2) == indent and key.group(2) == name]
    return matches[0] if len(matches) == 1 else None


def _job_after(side: list[DiffLine], owner: DiffLine) -> list[DiffLine]:
    start = side.index(owner)
    return side[start:_block_end(side, start)]


def _platforms(items: set[str] | None) -> set[str] | None:
    if items is None:
        return None
    result = set()
    for value in items:
        match = re.fullmatch(r"(ubuntu|windows|macos)(?:-[A-Za-z0-9_.-]+)?", value, re.I)
        if match is None:
            return None
        result.add(match.group(1).lower())
    return result


def _condition_value(block: list[DiffLine], item: DiffLine) -> str | None:
    key = _YAML_KEY.match(item.content)
    if key is None:
        return None
    value = key.group(3).strip()
    if value in {">", ">-", "|", "|-"}:
        body = []
        for following in block[block.index(item) + 1:]:
            if not following.content.strip() or following.content.lstrip().startswith("#"):
                continue
            if _indent(following.content) <= key.start(2):
                break
            body.append(following.content.strip())
        value = " ".join(body)
    value = value.strip()
    if value.startswith("${{") and value.endswith("}}"):
        value = value[3:-2].strip()
    return value or None


def _adds_required_pr_label(old: str | None, new: str | None) -> bool:
    # Restrict to a retained simple predicate and one newly mandatory literal
    # label. Do not infer precedence, truth, or arbitrary changed expressions.
    if not old or not new or "||" in old or "&&" in old:
        return False
    return bool(re.fullmatch(
        re.escape(old) + r"\s*&&\s*contains\s*\(\s*github\.event\.pull_request\.labels\.\*\.name\s*,\s*'[^'\n]+'\s*\)",
        new,
    ))


def _new_pr_label_gate(old: list[DiffLine], new: list[DiffLine], item: DiffLine) -> Finding | None:
    """An existing test job gains a standalone label-based gate.

    Require a visible unchanged job header and direct job-level corroboration;
    the first direct attribute must be the added condition. A new job does not
    remove coverage, and step-level or arbitrary expression gates are excluded.
    """
    key = _YAML_KEY.match(item.content)
    if key is None or key.group(2) != "if" or item.content.lstrip().startswith("- "):
        return None
    index = new.index(item)
    start = _previous_parent(new, index)
    if start is None:
        return None
    owner = new[start]
    header = _YAML_KEY.match(owner.content)
    if owner.kind != "context" or header is None or header.group(3).strip() or header.start(2) != 2:
        return None
    parent = _previous_parent(new, start)
    if parent is not None and not re.fullmatch(r"\s*jobs:\s*", new[parent].content):
        return None
    before = _job_after(old, owner)
    after = _job_after(new, owner)
    indent = key.start(2)
    if indent != 4 or _direct_attribute(after, "if", indent) != item:
        return None
    if any((k := _YAML_KEY.match(x.content)) and k.start(2) == indent and k.group(2) == "if" for x in before[1:]):
        return None
    if any(x.content.strip() and not x.content.lstrip().startswith("#") for x in new[start + 1:index]):
        return None
    fields = _direct_fields(before[1:], indent)
    if not _visible_test_job(before, indent):
        strategy = _direct_attribute(before, "strategy", indent)
        if (not _test_named(header.group(2)) or strategy is None or strategy.kind != "context"
                or not any(x.kind == "context" and re.fullmatch(r"\s{6}matrix:\s*", x.content)
                           for x in before[before.index(strategy) + 1:])
                or "steps" in fields):
            return None
    value = _condition_value(after, item)
    if not value or not re.fullmatch(r"!?\s*contains\s*\(\s*github\.event\.pull_request\.labels\.\*\.name\s*,\s*'[^'\n]+'\s*\)", value):
        return None
    return Finding("TIG008", "error", item.path, item.new_line,
                   "An existing CI test job gained a pull request label gate.", item.content.strip())


def _github_gate_narrowing(lines: list[DiffLine]) -> list[Finding]:
    """Report only locally provable changes to narrow CI gate structures."""
    groups: dict[tuple[str, int | None], list[DiffLine]] = {}
    for line in lines:
        if _github_workflow_path(line.path):
            groups.setdefault((line.path, line.hunk_id), []).append(line)
    findings: list[Finding] = []
    for group in groups.values():
        old = [line for line in group if line.kind != "add"]
        new = [line for line in group if line.kind != "delete"]
        for candidate in new:
            if candidate.kind == "add":
                finding = _new_pr_label_gate(old, new, candidate)
                if finding is not None:
                    findings.append(finding)
        for index, item in enumerate(old):
            if item.kind != "delete" or not (key := _YAML_KEY.match(item.content)):
                continue
            name, indent = key.group(2), key.start(2)
            if name not in {"needs", "if", "os"} or item.content.lstrip().startswith("- "):
                continue
            if name == "os":
                matrix_index = _previous_parent(old, index)
                if matrix_index is None:
                    continue
                matrix = old[matrix_index]
                matrix_key = _YAML_KEY.match(matrix.content)
                strategy_index = _previous_parent(old, matrix_index)
                if matrix_key is None or matrix_key.group(2) != "matrix" or strategy_index is None:
                    continue
                strategy = old[strategy_index]
                strategy_key = _YAML_KEY.match(strategy.content)
                if strategy_key is None or strategy_key.group(2) != "strategy":
                    continue
                block = _visible_existing_job(old, strategy_index)
                if not block or not _visible_test_job(block, strategy_key.start(2)):
                    continue
                if matrix.kind != "context" or strategy.kind != "context":
                    continue
                after = _job_after(new, block[0])
                if matrix not in after or strategy not in after:
                    continue
                mstart = new.index(matrix)
                mblock = new[mstart:_block_end(new, mstart)]
                replacement = _direct_attribute(mblock, "os", indent)
                if replacement is None or replacement.kind != "add":
                    continue
                before_families = _platforms(_literal_items(key.group(3)))
                new_key = _YAML_KEY.match(replacement.content)
                after_families = _platforms(_literal_items(new_key.group(3))) if new_key else None
                if before_families is None or after_families is None or not before_families - after_families:
                    continue
                message = "An existing CI test matrix lost a visible operating-system platform family."
            else:
                block = _visible_existing_job(old, index)
                if not block or _direct_attribute(block, name, indent) != item:
                    continue
                after = _job_after(new, block[0])
                replacement = _direct_attribute(after, name, indent)
                if replacement is not None and replacement.kind != "add":
                    continue
                if name == "needs":
                    before = _literal_items(key.group(3), scalar=True)
                    if replacement is None:
                        # Require visible corroborating attributes on both sides,
                        # and reject ambiguous duplicate direct keys.
                        if any((k := _YAML_KEY.match(line.content)) and k.group(2) == "needs"
                               and k.start(2) == indent for line in after[1:]):
                            continue
                        if not ({"runs-on", "steps", "uses"} & _direct_fields(after[1:], indent).keys()):
                            continue
                        after_items: set[str] | None = set()
                    else:
                        new_key = _YAML_KEY.match(replacement.content)
                        after_items = _literal_items(new_key.group(3), scalar=True) if new_key else None
                    if before is None or after_items is None:
                        continue
                    if not any(_test_named(x) for x in before - after_items):
                        continue
                    if any(_test_named(x) for x in after_items - before):
                        continue
                    message = "A surviving CI job no longer depends on a test-named job."
                else:
                    if (replacement is None or not _visible_test_job(block, indent)
                            or not _adds_required_pr_label(_condition_value(block, item),
                                                          _condition_value(after, replacement))):
                        continue
                    message = "An existing CI test job now requires an additional pull request label."
            evidence = item.content.strip() + " -> " + (replacement.content.strip() if replacement else "(removed)")
            if name == "if" and replacement is not None:
                evidence = "if: " + str(_condition_value(block, item)) + " -> " + str(_condition_value(after, replacement))
            findings.append(Finding("TIG008", "error", item.path,
                                    (replacement.new_line if replacement else item.old_line),
                                    message, evidence))
    return findings


def find_config_tampering(lines: list[DiffLine]) -> list[Finding]:
    """Return findings for test configuration and CI changes that hide tests."""
    findings: list[Finding] = _github_gate_narrowing(lines)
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
