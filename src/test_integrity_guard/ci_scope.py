"""Determine locally visible CI job/step scopes and gate narrowing."""

from __future__ import annotations

import re
from pathlib import PurePosixPath

from .ci_common import (
    _GITLAB_GLOBAL_KEYS, _STEP_START, _YAML_KEY, _github_workflow_path, _indent, _test_named,
)
from .ci_commands import _command, _test_invocation
from .models import DiffLine, Finding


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


def _manual_dispatch_only(value: str | None) -> bool:
    """Only a literal event equality, not arbitrary Boolean expressions."""
    return bool(value and re.fullmatch(
        r"""github\.event_name\s*==\s*(['"])workflow_dispatch\1(?:\s+#.*)?""",
        value,
    ))


def _has_automatic_trigger(groups: list[list[DiffLine]]) -> bool:
    """Look for old automatic-event evidence in the same workflow file.

    A new dispatch entry also provides evidence when the hunk retains an
    existing on mapping with an automatic event, or an unambiguous partial
    event-filter tail followed by a top-level workflow field. Never use a
    comment or a job name as proof of the trigger.
    """
    for group in groups:
        old = [line for line in group if line.kind != "add"]
        new = [line for line in group if line.kind != "delete"]
        for index, item in enumerate(old):
            key = _YAML_KEY.match(item.content)
            if key is None:
                continue
            if key.start(2) == 0 and key.group(2) == "on":
                events = _literal_items(key.group(3), scalar=True)
                if events and events & {"push", "pull_request", "pull_request_target", "schedule"}:
                    return True
                for child in old[index + 1:_block_end(old, index)]:
                    event = _YAML_KEY.match(child.content)
                    if (event and event.start(2) == 2
                            and event.group(2) in {"push", "pull_request", "pull_request_target", "schedule"}):
                        return True
        # Git's ordinary three-line context may omit the on: parent and
        # retain only a preceding event's path-filter sequence. In a valid
        # workflow, an indented event entry followed by a top-level workflow
        # field cannot be part of that sequence. Require a new dispatch
        # entry and no removed dispatch elsewhere (possible relocation).
        if any(line.kind == "delete" and re.search(r"\bworkflow_dispatch\b", line.content)
               for g in groups for line in g):
            continue
        for index, item in enumerate(new):
            if item.kind != "add" or not re.fullmatch(r"  workflow_dispatch:\s*(?:\{\})?\s*", item.content):
                continue
            if _previous_parent(new, index) is not None:
                continue
            before = [line for line in new[:index] if line.content.strip()
                      and not line.content.lstrip().startswith("#")]
            after = [line for line in new[index + 1:] if line.content.strip()
                     and not line.content.lstrip().startswith("#")]
            if (before and all(line.kind == "context" and re.fullmatch(
                    r" {6,}-\s+\S.*", line.content) for line in before)
                    and after and after[0].kind == "context"
                    and re.fullmatch(r"(?:permissions|jobs|concurrency):.*", after[0].content)):
                return True
    return False


def _new_manual_dispatch_gate(
    old: list[DiffLine], new: list[DiffLine], item: DiffLine,
    groups: list[list[DiffLine]],
) -> Finding | None:
    """An existing automatic test job is newly restricted to manual runs."""
    key = _YAML_KEY.match(item.content)
    if (key is None or key.group(2) != "if" or key.start(2) != 4
            or item.content.lstrip().startswith("- ")):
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
    if parent is not None and not re.fullmatch(r"jobs:\s*", new[parent].content):
        return None
    before = _job_after(old, owner)
    after = _job_after(new, owner)
    if _direct_attribute(after, "if", 4) != item:
        return None
    if any((k := _YAML_KEY.match(x.content)) and k.start(2) == 4 and k.group(2) == "if"
           for x in before[1:]):
        return None
    if any(x.content.strip() and not x.content.lstrip().startswith("#") for x in new[start + 1:index]):
        return None
    fields = _direct_fields(before[1:], 4)
    if not (_github_job_has_tests(before, 4)
            or _local_test_workflow_reference(fields.get("uses", ""))
            or _named_partial_test_job(before, 4)):
        return None
    if not _manual_dispatch_only(_condition_value(after, item)):
        return None
    # A condition moved from another hunk is not evidence of new loss.
    if any(line.kind == "delete" and re.match(r"^    if\s*:", line.content)
           and "workflow_dispatch" in line.content for group in groups for line in group):
        return None
    if not _has_automatic_trigger(groups):
        return None
    return Finding("TIG008", "error", item.path, item.new_line,
                   "An existing automatic CI test job is now restricted to manual dispatch.",
                   item.content.strip())


def _github_gate_narrowing(lines: list[DiffLine]) -> list[Finding]:
    """Report only locally provable changes to narrow CI gate structures."""
    groups: dict[tuple[str, int | None], list[DiffLine]] = {}
    for line in lines:
        if _github_workflow_path(line.path):
            groups.setdefault((line.path, line.hunk_id), []).append(line)
    findings: list[Finding] = []
    by_path: dict[str, list[list[DiffLine]]] = {}
    for (path, _), group in groups.items():
        by_path.setdefault(path, []).append(group)
    for group in groups.values():
        old = [line for line in group if line.kind != "add"]
        new = [line for line in group if line.kind != "delete"]
        for candidate in new:
            if candidate.kind == "add":
                finding = _new_pr_label_gate(old, new, candidate)
                if finding is None:
                    finding = _new_manual_dispatch_gate(old, new, candidate, by_path[candidate.path])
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
