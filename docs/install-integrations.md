# One-command preview and installation

TIG is an alpha review guard, not a replacement for code review. Install it from a trusted, reviewed revision into a Python 3.10+ environment **outside** the project checkout that an agent edits. The `tig-install` command is included with the package.

## Installation without uv

If your Python is 3.10 or newer, use a trusted virtual environment outside the checkout:

```sh
python3 -I -m venv "$HOME/.venvs/tig"
"$HOME/.venvs/tig/bin/python" -I -m pip install -q --disable-pip-version-check 'git+https://github.com/nikatose/test-integrity-guard@7a2baadd90605f091aa28435257a61a3aa011eb4'
"$HOME/.venvs/tig/bin/tig" --version
```

Expected version: 0.7.0. If Python is older, install uv using the [official instructions](https://docs.astral.sh/uv/getting-started/installation/) and use the pinned command in the README. Use only trusted local Git configuration and Python environment; never run an installed command with untrusted PYTHONPATH/PYTHONHOME. For the venv above, use its absolute executables (or activate it) in the commands below.

## Preview first

Open the target Git project. Use a full 40-character reviewed TIG commit SHA (not a mutable branch or tag). This is the scanner source that the generated workflow will install.

```sh
tig-install --scanner-ref 7a2baadd90605f091aa28435257a61a3aa011eb4 --lang ru
```

It prints the target project and the exact proposed new files; no changes by default. To create them:

```sh
tig-install --scanner-ref 7a2baadd90605f091aa28435257a61a3aa011eb4 --lang ru --apply
```

The example pins the published v0.7.0 alpha; use a different full SHA only after reviewing that exact commit. Choose `--target ci` for only GitHub or `--target claude` for only the Claude Code hook (the latter needs no scanner-ref). Optional `--base-ref` controls Claude's local comparison. The default is `origin/main`. If the installed trusted hook executable is not on PATH, specify `--hook-command /absolute/trusted/venv/bin/tig-claude-hook`. The v0.7.0 standard venv installation generates an isolated Python module invocation, so a project-provided PYTHONPATH cannot shadow TIG. Other explicitly selected executables and the v0.4.1 tagged installer use direct structured arguments; trust their environment and remove untrusted PYTHONPATH/PYTHONHOME before launching Claude.

The default installer creates only `.github/workflows/test-integrity-guard.yml` and/or `.claude/settings.local.json`. The separate `--target codex` creates only a dedicated `.codex/hooks.json`; see [Codex installation, verification and removal](codex-hook.md). It refuses existing files and symlink targets/parents; if any requested file exists, **none** are written. You can inspect the exact preview and merge existing settings manually. On unexpected concurrent creation or I/O failure, it stops without replacing any existing file and lists completed creations. It does not commit, push, change repository settings, install dependencies, or edit branches. Inspect the files yourself, enable the hook in Claude if appropriate, and commit the CI workflow.

## One PR comment, red first

The generated GitHub workflow uses `pull_request`, pinned checkout/setup actions, an immutable TIG source SHA, and the event's base/head Git objects. It does not run the checked-out project code or install its requirements. The scanner runs Quiet mode; red findings fail the check, yellow findings never fail Quiet. A short review-oriented comment includes the red count and locations/guidance, followed by yellow counts by rule (not raw patch text). The comment identifies the reviewed head commit. An update replaces only a marked `github-actions[bot]` comment, not a human's comment. Pagination, repeated identical summaries, multiple matching bot markers, and stale head are handled conservatively. The workflow serializes runs per PR; it verifies current head before an update. If the PR is from a fork or restricted bot, the summary is printed in CI logs and no API write is attempted. Other comment errors are visible; the scan itself is not reported as successful if comment posting was required but failed.

Permissions: job-level `contents: read` to obtain Git objects and `pull-requests: write` for PR issue comments only. Everything else is unspecified/none. No custom tokens or secrets are needed, checkout credentials are not persisted, and the REST client uses the fixed GitHub API host without following redirects. The comment path is limited to the workflow event's PR. Do not enable write access for forks or use a privileged PR-target event. Configure required CI checks and protect the installed workflow/pinned SHA yourself: a local hook or workflow editable by the same coding agent is not an independent trust boundary.

References: [GitHub workflow permissions](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax#permissions), [PR issue-comment API](https://docs.github.com/en/rest/issues/comments), and [fork workflow behavior](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#pull_request).

For Codex, see the [local Stop hook guide](codex-hook.md) and [macOS owner checklist](owner-checklist.md#проверка-codex). The owner live-tested Codex v0.7.0 on macOS M1 (30.12.2026) on tutorial examples; the v0.7.1 wording and Claude Code have not been live-tested.

For Claude Code, see the [local hook setup and limitations](claude-code-hook.md).
