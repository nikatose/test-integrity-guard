"""Preview or install new, non-overwriting local TIG integration files."""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import shlex
import sys
from pathlib import Path

from .claude_hook import _git_text, ReviewRequired
from .safe_paths import exclusive_create
from .codex_hook import scanner_digest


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


def codex_settings(root: Path, base: str, lang: str) -> str:
    python = Path(sys.executable).absolute()
    if os.name != "posix" or not python.is_file():
        raise ValueError("Codex installation currently requires POSIX and a trusted Python environment.")
    if (python.is_relative_to(root) or python.resolve().is_relative_to(root)
            or Path(__file__).resolve().is_relative_to(root)):
        raise ValueError("Install TIG outside the agent's checkout first.")
    if not re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", base):
        raise ValueError("Codex requires an immutable baseline commit.")
    command = shlex.join([str(python), "-I", "-m", "test_integrity_guard.codex_hook",
                          "--project-root", str(root), "--base", base,
                          "--digest", scanner_digest(), "--lang", lang])
    return json.dumps({"hooks": {"Stop": [{"hooks": [{
        "type": "command", "command": command, "timeout": 180,
        "statusMessage": "TIG: test integrity review",
    }]}]}}, indent=2, ensure_ascii=False) + "\n"


def _codex_existing(root: Path, relative: str, content: str, *, remove: bool, apply: bool) -> int:
    """Only verify or remove an exact TIG-only configuration; never merge user settings."""
    target = _target(root, relative)
    if not target.is_file() or target.read_bytes() != content.encode("utf-8"):
        print("TIG hook differs from the preview or is missing. No settings changed; inspect it manually.")
        return 2
    print(f"--- Existing TIG-only file: {relative} ---")
    print(content, end="")
    if not remove:
        print("Configuration matches the installed TIG and pinned baseline.")
        return 0
    if not apply:
        print("Removal preview only. Repeat with --remove --apply to remove this exact file.")
        return 0
    # Use a pinned directory and do not follow a swapped symlink. A local
    # concurrent writer with the same permissions is outside the threat model.
    parent = os.open(target.parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        fd = os.open(target.name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=parent)
        with os.fdopen(fd, "rb") as stream:
            if stream.read(len(content.encode("utf-8")) + 1) != content.encode("utf-8"):
                raise ValueError("Hook changed during removal.")
        os.unlink(target.name, dir_fd=parent)
    finally:
        os.close(parent)
    print("Removed only the displayed TIG hook. Restart Codex and inspect /hooks.")
    return 0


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
    if target == "codex":
        if hook_command:
            raise ValueError("Codex uses the installed TIG Python environment, not --hook-command.")
        base = _git_text(root, "rev-parse", "--verify", "--end-of-options", base_ref + "^{commit}")
        plan[".codex/hooks.json"] = codex_settings(root, base, lang)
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
    parser.add_argument("--target", choices=("both", "claude", "ci", "codex"), default="both")
    parser.add_argument("--scanner-ref", help="Exact reviewed TIG commit SHA required for CI.")
    parser.add_argument("--hook-command", help="Absolute trusted installed hook executable.")
    parser.add_argument("--base-ref", help="Defaults to HEAD for Codex, origin/main for Claude.")
    parser.add_argument("--remove", action="store_true", help="Preview removal of an exact TIG-only Codex hook.")
    parser.add_argument("--verify", action="store_true", help="Compare the existing Codex hook to the current installed scanner and baseline.")
    parser.add_argument("--lang", choices=("en", "ru"), default="en")
    parser.add_argument("--apply", action="store_true", help="Create the displayed files exclusively; never replace existing files.")
    args = parser.parse_args(argv)
    try:
        root = _project_root(args.project)
        if (args.remove or args.verify) and (args.target != "codex" or (args.remove and args.verify) or (args.verify and args.apply)):
            raise ValueError("Use --target codex with either --remove or --verify.")
        base_ref = args.base_ref or ("HEAD" if args.target == "codex" else "origin/main")
        plan = _make_plan(root, args.target, args.scanner_ref, base_ref, args.lang, args.hook_command)
        if args.remove or args.verify:
            relative, content = next(iter(plan.items()))
            return _codex_existing(root, relative, content, remove=args.remove, apply=args.apply)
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
    if args.target == "codex":
        print("Restart Codex, inspect /hooks and trust only the displayed hook. Existing settings were not replaced.")
    else:
        print("Review and commit the CI workflow; inspect the Claude hook in /hooks. No repository settings were changed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
