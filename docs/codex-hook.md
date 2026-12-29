# Codex Stop hook (alpha)

Based on the [official Codex hooks guide](https://learn.chatgpt.com/docs/hooks), reviewed 2026-12-27. Codex CLI must support project hooks and the `/hooks` trust interface. **The owner tested v0.7.0 on macOS M1 in a live Codex session on tutorial examples (30.12.2026); not an independent evaluation. The updated v0.7.1 wording has not been live-tested. Claude Code has not been tested.**

In a trusted local Git project with at least one commit, install TIG in an isolated Python environment outside the checkout. Save the baseline once (the commit you consider trusted):

```sh
BASE=$(git rev-parse HEAD)
tig-install --target codex --base-ref "$BASE" --lang ru
# Review the entire proposed .codex/hooks.json before applying:
tig-install --target codex --base-ref "$BASE" --lang ru --apply
```

No existing file is replaced. If .codex/hooks.json exists, stop and review it; this installer only supports a dedicated TIG-only file, not merging arbitrary user hooks. Inline config.toml hooks stay untouched. Restart Codex, open `/hooks`, inspect the absolute isolated Python command and trust only if it matches the preview.

Stop scans both the staged snapshot and current worktree against the pinned commit, including safe nonignored new files. The base is immutable even after an agent makes a commit. The retained base may produce repeat findings for accepted changes; update it deliberately only after human review, removing the old dedicated config first. In a different checkout install separately. Red returns a shorter Codex-specific request: what changed, where, and what to do. It asks the agent to restore unrequested weakening without questions and report in one line; if explicitly requested, ask once and wait. TIG cannot infer user intent or enforce the agent's response from the Stop payload. The CLI/clipboard request is unchanged. Yellow shows a warning without continuation. Scan errors and integrity mismatches hand off to the owner instead of claiming clean. Two automatic continuations at most per local Git worktree and Codex session (even if continuation turn IDs change); afterwards remaining red findings are shown to the human without continuing. A new session has its own allowance.

Verify or remove using the **original** baseline and language from installation:

```sh
tig-install --target codex --base-ref "$BASE" --lang ru --verify
tig-install --target codex --base-ref "$BASE" --lang ru --remove
# Review the exact file, then:
tig-install --target codex --base-ref "$BASE" --lang ru --remove --apply
```

Removal refuses anything other than the exact current TIG-only config. If you upgraded TIG or changed the file, inspect and remove manually rather than overwriting settings. Restart Codex and check /hooks after removal.

## Limits and tampering

TIG's isolated Python installation lives outside the agent project. A running hook compares the installed Python source fingerprint and exact local configuration against the expected values. The official Codex trust UI asks for review of changed definitions. Check /hooks and the verify command yourself; don't trust an agent's assertion that the hook ran. This cannot detect a hook that never starts (deleted/disabled/untrusted hook, client without support, interrupted session, agent with access to modify the trusted installation or verifier, changed Git configuration/base or retry files). Filename escaping reduces prompt injection; it is not a guarantee a model will interpret data correctly. Ignored files, nested repos and scanner blind spots remain. Keep separately protected pinned CI and review all changes before merging. No API keys or approval bypass are required for the local hook; use normal Codex sign-in and permissions.

See the [owner checklist](owner-checklist.md#проверка-codex) for the real-session test.
