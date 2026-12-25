# Claude Code: local Stop hook

TIG can be a local review checkpoint for **Claude Code**. It is not a sandbox or a new security boundary. The following integration follows the [official Claude Code hook reference](https://code.claude.com/docs/en/hooks), specifically the Stop event, common JSON input, top-level block decision and stop reason (checked 2026-12-26). No other agent integration is claimed.

## Set up manually

1. Install TIG into a trusted Python 3.10+ environment from a reviewed source revision. Use an absolute path to that environment's installed `tig-claude-hook` executable; do not run a script or import a package supplied by the unreviewed project.
2. Choose a known comparison base (e.g. the locally fetched `origin/main` or an exact trusted commit). The hook never fetches, changes refs or executes changed project code.
3. In the project-local Claude configuration, add the following Stop hook. If the settings file already exists, merge this entry deliberately; do not overwrite existing settings or hooks. Replace the executable path with your actual trusted one.

```json
{
  "hooks": {
    "Stop": [
      {
        "hooks": [
          {
            "type": "command",
            "command": "/absolute/trusted/venv/bin/tig-claude-hook",
            "args": ["--base-ref", "origin/main", "--lang", "ru"],
            "timeout": 90
          }
        ]
      }
    ]
  }
}
```

Use Claude Code's project-local settings (e.g. `.claude/settings.local.json`) and inspect the configuration in `/hooks`. Choose `en` for English. The [installer](install-integrations.md) previews the new file and refuses to replace existing settings.

## Decisions

- The hook reads the Stop event's session/cwd data and checks that the working directory belongs to the configured Git project (including a linked worktree of the same repository).
- It resolves the chosen base and HEAD to commits and scans the Git merge-base-to-working-tree tracked diff, including staged and unstaged tracked edits. Git external diffs and text conversion are disabled. It does not run tests or changed code.
- Quiet yellow findings do not block stopping. On the first red finding in a session, the hook returns a block with localized, static guidance: review the named location, restore coverage or explain the exception. Raw diff content is not fed back as instructions.
- It permits **at most one automatic continuation per worktree/session**. A local atomic marker in Git metadata (hashed session ID only) bounds retries even if the event's active flag resets. An already-active hook or second unresolved red returns a visible stop reason for human review; no infinite repair loop. A clean tracked diff can stop normally.
- Untracked files, invalid input, missing base, Git errors, or unreadable/oversized diff cause a visible human-review handoff, not a fake clean result. The hook does not stage files on its own.

## Limitations and bypasses

A local hook can be removed, disabled, bypassed by a changed base, changed config/PATH, a different agent/session/worktree, an interrupt, an API failure, a timeout, a Git or Claude configuration issue, or changes omitted from the tracked diff. Stop is called when Claude finishes normally, not every edit. External Git filters in trusted local Git configuration are outside TIG's control. Untracked or ignored files and omitted/submodule contents are not scanned; a user must review them. Heuristic findings can also miss problems or falsely block. Never grant a coding agent authority to change the trusted installed scanner or its CI protection.

Keep a separately pinned, required CI check as the second lock. The hook cannot enforce branch protection, and does not automatically accept an agent's explanation or bypass.

## Verification

Repository tests use actual TIG synthetic diff fixtures and mocked official Stop payloads/Git reads, including retry state, both clean and red paths, untracked/error handoff, output and escaping. The local Git adapter can be exercised in the existing TIG checkout without creating another repository. Claude Code is not installed/authenticated in the development environment; no actual Claude session or external test repository was used, so host-level behavior is not claimed as live-verified. Review the hook in a real authorized Claude Code session before relying on it.
