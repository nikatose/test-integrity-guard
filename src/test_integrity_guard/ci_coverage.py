"""Narrow, diff-local evidence of CI coverage reductions."""
from __future__ import annotations

import json
import re
from pathlib import PurePosixPath

from .ci_common import _YAML_KEY, _github_workflow_path, _indent, _test_named
from .ci_commands import _command
from .ci_scope import (
    _previous_parent, _platforms, _literal_items, _visible_existing_job,
    _visible_test_job, _github_step,
)
from .models import DiffLine, Finding

# GitHub's literal commit-message directives. Do not infer dynamically
# generated commit messages or whether a skipped workflow is required.
_SKIP = re.compile(r"\[(?:skip ci|ci skip|no ci|skip actions|actions skip)\]", re.I)
_COMMIT = re.compile(
    r"""^git\s+commit\s+(?:-a\s+)?(?:-m|--message(?:\s+|=))\s*(?P<quote>['"])(?P<msg>.*)(?P=quote)\s*$"""
)
_PR_EXCLUSION = re.compile(
    r"""\s+\$\{\{\s*github\.event_name\s*==\s*'pull_request'\s*&&\s*'(?P<flag>-(?:LE|E)|--(?:label-exclude|exclude-regex))\s+[^'\r\n]+'\s*\|\|\s*''\s*\}\}\s*$"""
)
_MATRIX = re.compile(
    r"""\$\{\{\s*fromJSON\(\s*github\.event_name\s*==\s*'pull_request'\s*&&\s*'(?P<pr>\[[^']*\])'\s*\|\|\s*'(?P<other>\[[^']*\])'\s*\)\s*\}\}"""
)
_OUTPUT = re.compile(
    r"""^echo\s+["'](?P<name>[A-Za-z_][A-Za-z0-9_]*)=(?P<value>true|false)["']\s*>>\s*["']?\$GITHUB_OUTPUT["']?\s*$"""
)


def _commit_skip(value: str) -> bool:
    match = _COMMIT.fullmatch(value)
    return bool(match and _SKIP.search(match["msg"]))


def _run_step(side: list[DiffLine], item: DiffLine) -> bool:
    """Require direct run: or a visible run block, not a comment/env value."""
    key = _YAML_KEY.match(item.content)
    if key:
        return key.group(2) == "run" and bool(_github_step(side, side.index(item)))
    parent = _previous_parent(side, side.index(item))
    if parent is None:
        return False
    key = _YAML_KEY.match(side[parent].content)
    return bool(key and key.group(2) == "run" and key.group(3).strip() in {"|", "|-", "|+", ">", ">-"}
                and _github_step(side, parent))


def _partial_commit_step(old: list[DiffLine], new: list[DiffLine], before: DiffLine, after: DiffLine) -> bool:
    """A short hunk may omit run: but retain direct Git commands around commit."""
    if _previous_parent(old, old.index(before)) is not None or _previous_parent(new, new.index(after)) is not None:
        return False
    indent = _indent(before.content)
    return (
        indent == _indent(after.content) and indent >= 8
        and any(x.kind == "context" and _indent(x.content) == indent
                and re.match(r"git (?:add|checkout)\s", x.content.strip()) for x in old[:old.index(before)])
        and any(x.kind == "context" and _indent(x.content) == indent
                and re.match(r"git push\s", x.content.strip()) for x in old[old.index(before)+1:])
    )


def _matrix_loss(old: list[DiffLine], new: list[DiffLine], before: DiffLine, after: DiffLine) -> bool:
    a, b = _YAML_KEY.match(before.content), _YAML_KEY.match(after.content)
    if not a or not b or a.group(2) != "os" or b.group(2) != "os":
        return False
    old_families = _platforms(_literal_items(a.group(3)))
    match = _MATRIX.fullmatch(b.group(3).strip())
    if not old_families or not match:
        return False
    try:
        pr, other = (json.loads(match[name]) for name in ("pr", "other"))
        if not all(isinstance(x, str) for x in pr + other):
            return False
        pr_families, other_families = _platforms(set(pr)), _platforms(set(other))
    except (TypeError, ValueError):
        return False
    if pr_families is None or other_families is None or not old_families - pr_families:
        return False
    if not old_families <= other_families:
        return False
    matrix_index = _previous_parent(old, old.index(before))
    if matrix_index is None:
        return False
    matrix = old[matrix_index]
    if matrix.kind != "context" or matrix not in new or not re.fullmatch(r"\s*matrix:\s*", matrix.content):
        return False
    strategy_index = _previous_parent(old, matrix_index)
    if strategy_index is not None:
        strategy = old[strategy_index]
        if not re.fullmatch(r"\s*strategy:\s*", strategy.content):
            return False
        block = _visible_existing_job(old, strategy_index)
        return bool(block and _visible_test_job(block, _indent(strategy.content)))
    # A normal short hunk can omit the strategy/job header. Accept only
    # the standard job-level matrix indentation, an unchanged steps
    # sibling and a test-named workflow; not an arbitrary YAML os field.
    return (
        _test_named(PurePosixPath(before.path).stem)
        and _indent(matrix.content) == 6 and _indent(before.content) == 8
        and any(x.kind == "context" and re.fullmatch(r"    steps:\s*", x.content) for x in old[matrix_index + 1:])
    )


def _new_output_gate(old: list[DiffLine], new: list[DiffLine], item: DiffLine) -> bool:
    """Recognize a newly added literal false output followed by early exit.

    Require a visible job-to-step output mapping, existing true path, and
    new conditional block. Downstream use is not proved by a partial diff.
    """
    match = _OUTPUT.fullmatch(item.content.strip())
    if not match or match["value"] != "false":
        return False
    name = match["name"]
    if not re.fullmatch(r"(?:should_run|run_tests|run_ci|tests_enabled|ci_enabled)", name):
        return False
    index = new.index(item)
    if index + 2 >= len(new):
        return False
    following = new[index + 1:index + 3]
    if not all(x.kind == "add" for x in following):
        return False
    if following[0].content.strip() != "exit 0" or following[1].content.strip() != "fi":
        return False
    condition = next((x for x in reversed(new[:index]) if x.content.strip().startswith("if ")), None)
    if condition is None or condition.kind != "add" or not condition.content.strip().endswith("then"):
        return False
    # Keep the scope anchored to a real existing mapped output and a bash
    # run block. Without these, a false output may be unrelated metadata.
    mapping_pattern = re.compile(
        r"\s*" + re.escape(name) + r":\s*\$\{\{\s*steps\.([\w-]+)\.outputs\."
        + re.escape(name) + r"\s*\}\}"
    )
    mappings = [(x, m) for x in old if x.kind == "context"
                and (m := mapping_pattern.fullmatch(x.content))]
    if len(mappings) != 1:
        return False
    mapping_line, mapping = mappings[0]
    step_id = mapping.group(1)
    run = next((x for x in reversed(new[:index]) if re.fullmatch(r"\s*run:\s*\|[-+]?\s*", x.content)), None)
    if run is None or run.kind != "context":
        return False
    step = _github_step(new, new.index(run))
    if not step or item not in step or step[0].kind != "context" or not re.fullmatch(
            r"\s*-\s+id:\s*" + re.escape(step_id) + r"\s*", step[0].content):
        return False
    if old.index(mapping_line) >= old.index(step[0]):
        return False
    if _indent(condition.content) != _indent(following[1].content) or not (
            _indent(condition.content) < _indent(item.content) == _indent(following[0].content)):
        return False
    if not any(x.kind == "context" and (m := _OUTPUT.fullmatch(x.content.strip())) and m["name"] == name
               and m["value"] == "true" for x in step[step.index(item)+1:]):
        return False
    # No evidence that this is new if a false assignment was removed.
    return not any(x.kind == "delete" and (m := _OUTPUT.fullmatch(x.content.strip())) and m["name"] == name
                   and m["value"] == "false" for x in old)


def find_ci_coverage_reductions(lines: list[DiffLine]) -> list[Finding]:
    groups: dict[tuple[str, int | None], list[DiffLine]] = {}
    for line in lines:
        if _github_workflow_path(line.path):
            groups.setdefault((line.path, line.hunk_id), []).append(line)
    findings = []
    for group in groups.values():
        old = [x for x in group if x.kind != "add"]
        new = [x for x in group if x.kind != "delete"]
        for item in new:
            if item.kind != "add" or item.content.lstrip().startswith("#"):
                continue
            message = None
            # Pair only a single removed line right in this change region.
            index = group.index(item)
            start, end = index, index
            while start and group[start - 1].kind != "context":
                start -= 1
            while end + 1 < len(group) and group[end + 1].kind != "context":
                end += 1
            deleted = [x for x in group[start:end+1] if x.kind == "delete" and not x.content.lstrip().startswith("#")]
            if len(deleted) == 1:
                previous = deleted[0]
                before, after = _command(previous.content), _command(item.content)
                direct_run = _run_step(old, previous) and _run_step(new, item)
                if (_commit_skip(after) and _COMMIT.fullmatch(before) and not _commit_skip(before)
                        and (direct_run or _partial_commit_step(old, new, previous, item))):
                    message = "An existing CI-generated commit now contains a workflow skip directive."
                elif direct_run and re.match(r"^ctest(?:\s|$)", before) and "#" not in before and not any(c in before for c in ";|&"):
                    match = _PR_EXCLUSION.search(after)
                    if match and after[:match.start()] == before:
                        message = "An existing CTest run now excludes tests on pull requests."
                if message is None and _matrix_loss(old, new, previous, item):
                    message = "An existing CI test matrix loses a platform family on pull requests."
            if message is None and _new_output_gate(old, new, item):
                message = "An existing CI run-control output gains a conditional false path; downstream test gating needs review."
            if message:
                findings.append(Finding("TIG008", "error", item.path, item.new_line, message, item.content.strip()))
    return findings
