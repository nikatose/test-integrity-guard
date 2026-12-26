"""Preview or install new, non-overwriting local TIG integration files."""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import sys
from pathlib import Path

from .claude_hook import _git_text, ReviewRequired
from .safe_paths import exclusive_create


def github_workflow(scanner_ref: str, lang: str) -> str:
    if not re.fullmatch(r"[0-9a-f]{40}", scanner_ref):
        raise ValueError("CI requires an exact 40-character reviewed TIG commit SHA.")
    if lang not in {"ru", "en"}:
        raise ValueError("Unsupported language.")
    template = """name: Test Integrity Guard PR summary
on:
  pull_request:
    types: [opened, synchronize, reopened, ready_for_review]
permissions: {}
concurrency:
  group: tig-pr-summary-${{ github.event.pull_request.number }}
  cancel-in-progress: false
jobs:
  review:
    permissions:
      contents: read
      pull-requests: write
    runs-on: ubuntu-latest
    timeout-minutes: 5
    steps:
      - name: Fetch immutable PR objects (do not run project code)
        uses: actions/checkout@11bd71901bbe5b1630ceea73d27597364c9af683
        with:
          fetch-depth: 0
          persist-credentials: false
      - name: Set up Python
        uses: actions/setup-python@a26af69be951a213d495a4c3e4e4022e16d87065
        with:
          python-version: '3.12'
      - name: Install pinned TIG outside project checkout
        working-directory: ${{ runner.temp }}
        run: python -I -m pip install --disable-pip-version-check "git+https://github.com/nikatose/test-integrity-guard@SCANNER_SHA"
      - name: Scan and update one bot comment (forks use log only)
        working-directory: ${{ runner.temp }}
        env:
          GITHUB_TOKEN: ${{ github.token }}
        run: python -I -m test_integrity_guard.pr_review --lang REVIEW_LANGUAGE
"""
    return template.replace("SCANNER_SHA", scanner_ref).replace("REVIEW_LANGUAGE", lang)


def claude_settings(command: str, base_ref: str, lang: str, *, isolated_python: str | None = None) -> str:
    if not Path(command).is_absolute() or not base_ref or base_ref.startswith("-") or "\x00" in base_ref:
        raise ValueError("Use an absolute trusted hook executable and a valid base ref.")
    if lang not in {"ru", "en"}:
        raise ValueError("Unsupported language.")
    args = ["--base-ref", base_ref, "--lang", lang]
    if isolated_python is not None:
        if not Path(isolated_python).is_absolute():
            raise ValueError("Use an absolute trusted Python interpreter.")
        command = isolated_python
        args = ["-I", "-m", "test_integrity_guard.claude_hook", *args]
    return json.dumps({"hooks": {"Stop": [{"hooks": [{
        "type": "command", "command": command,
        "args": args, "timeout": 90,
    }]}]}}, indent=2, ensure_ascii=False) + "\n"


def _project_root(path: Path) -> Path:
    return Path(_git_text(path.resolve(), "rev-parse", "--show-toplevel")).resolve()


def _target(root: Path, relative: str) -> Path:
    target = root / relative
    # Reject parent and final symlinks rather than risk writing another location.
    if not target.resolve().is_relative_to(root):
        raise ValueError(f"Unsafe generated path: {relative}")
    for parent in [target, *target.parents]:
        if parent == root:
            break
        if parent.is_symlink():
            raise ValueError(f"Symlink at generated path: {relative}")
    return target


def _make_plan(root: Path, target: str, scanner_ref: str | None,
               base_ref: str, lang: str, hook_command: str | None) -> dict[str, str]:
    plan: dict[str, str] = {}
    if target in {"both", "claude"}:
        command = hook_command or shutil.which("tig-claude-hook")
        if not command or not Path(command).is_absolute():
            raise ValueError("Install TIG in a trusted Python environment first, or specify --hook-command.")
        executable = Path(command).resolve()
        if not executable.is_file() or not os.access(executable, os.X_OK):
            raise ValueError("Hook command is not an installed executable.")
        if executable.is_relative_to(root):
            raise ValueError("Use a trusted executable outside the coding agent's project checkout.")
        # The normal venv installation can invoke its own trusted module
        # with isolated imports, even if a coding agent sets PYTHONPATH.
        # Keep explicitly supplied other executables as direct argv commands.
        python = Path(sys.executable).absolute()
        sibling = python.parent / ("tig-claude-hook.exe" if os.name == "nt" else "tig-claude-hook")
        isolated = (
            str(python) if sibling.resolve() == executable and python.is_file()
            and not python.is_relative_to(root) and not python.resolve().is_relative_to(root)
            else None
        )
        plan[".claude/settings.local.json"] = claude_settings(
            str(executable), base_ref, lang, isolated_python=isolated
        )
    if target in {"both", "ci"}:
        plan[".github/workflows/test-integrity-guard.yml"] = github_workflow(scanner_ref or "", lang)
    return plan


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="tig-install", description="Preview TIG integration files; use --apply to create new files only.")
    parser.add_argument("--project", type=Path, default=Path.cwd())
    parser.add_argument("--target", choices=("both", "claude", "ci"), default="both")
    parser.add_argument("--scanner-ref", help="Exact reviewed TIG commit SHA required for CI.")
    parser.add_argument("--hook-command", help="Absolute trusted installed hook executable.")
    parser.add_argument("--base-ref", default="origin/main")
    parser.add_argument("--lang", choices=("en", "ru"), default="en")
    parser.add_argument("--apply", action="store_true", help="Create the displayed files exclusively; never replace existing files.")
    args = parser.parse_args(argv)
    try:
        root = _project_root(args.project)
        plan = _make_plan(root, args.target, args.scanner_ref, args.base_ref, args.lang, args.hook_command)
        targets = {relative: _target(root, relative) for relative in plan}
    except (ValueError, OSError, ReviewRequired) as exc:
        print(f"TIG installation not performed: {exc}")
        return 2
    print(f"Project: {root}")
    for relative, content in plan.items():
        print(f"--- Planned new file: {relative} ---")
        print(content, end="")
    conflicts = [relative for relative, path in targets.items() if path.exists() or path.is_symlink()]
    if conflicts:
        print("Existing files will not be overwritten:", ", ".join(conflicts))
        print("No files written. Review the preview and merge manually if appropriate.")
        return 2
    if not args.apply:
        print("Preview only. No files written. Repeat with --apply to create the displayed new files.")
        return 0
    created = []
    try:
        for relative, content in plan.items():
            _target(root, relative)
            exclusive_create(root, relative, content)
            created.append(relative)
    except (OSError, ValueError):
        print("Installation stopped: a target could not be created exclusively.")
        print("Created before stop:", ", ".join(created) or "(none)")
        print("No existing file was replaced. Inspect the listed paths before retrying.")
        return 2
    print("Created:", ", ".join(created))
    print("Review and commit the CI workflow; inspect the Claude hook in /hooks. No repository settings were changed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
