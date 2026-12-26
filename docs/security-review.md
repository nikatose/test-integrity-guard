# Security review — task 3 (2026-12-26)

Scope: untrusted Git patch data, composite action, generated and TIG-own
workflows, Claude Stop adapter, PR comment, installer, historical evaluation
workflow/HTTP. Not a penetration test or certification; no foreign PR code
was executed. All execution probes use synthetic data or TIG's own checkout.

| Checked | Finding and fix | Remaining boundary |
|---|---|---|
| Composite action, shell/ref | Confirmed `--output=...` passed as a base value was parsed as a Git option even though quoted: diff stdout was empty and Git created an output file. Resolve the base with `rev-parse --verify --end-of-options`, validate the commit ID, then terminate revision options before paths. Disable fsmonitor, external diff and textconv. | Trusted runner and Git, action pinned to reviewed SHA, workflow protected by owner. |
| Python import shadowing | Composite `-P` excluded cwd but did not support Python 3.10. Use isolated Python and only the trusted action source path. Synthetic malicious modules in cwd/PYTHONPATH are not imported. TIG self CI and generated installer workflow use isolated Python for install/scan, checkout credentials not persisted. Standard installed venv hook is now generated as isolated Python + module rather than an ambient console-script import. | Custom hook executables or older already-installed settings must be trusted/reviewed; a hostile host environment/agent can change the hook or interpreter. |
| Installer and retry marker | Existing precheck rejected static symlinks but the parent could be swapped before creation. POSIX exclusive creation traverses and pins directory handles with no-follow flags; synthetic swap probe refused creation outside the root. Hook marker uses the same protection. No overwrite or new repo setting. | Windows fallback has repeated checks, not equivalent concurrent-writer protection. A same-user adversary who can rename trusted ancestors or change Git metadata is outside this guard. |
| Claude hook shell/prompt | Official docs confirm structured command plus argv is direct exec, no shell. Repo/base identities checked, Git reads via argv, error details not relayed, one retry marker per session/worktree. Raw diff and arbitrary finding messages excluded; filenames bounded/sanitized and explicitly marked untrusted. | Live Claude Code session unverified. Model may still misinterpret a malicious filename; no prompt can enforce a security boundary. Untracked/ignored paths, trusted Git filters, altered base/PATH/config, interruption/timeouts remain risks. |
| PR summary and token | Fixed HTTPS GitHub API host, validated repo/PR/immutable IDs, no redirects, no raw diff in comment, bounded static explanations with untrusted filename notice, no user mention/Markdown injection. Existing bot-owned marker, pagination, duplicate and stale-head checks remain. Forks/restricted bots log only. | Same-repo PR workflow has required PR-comment write permission; protect workflow and scanner pin. SHA check is not an atomic compare-and-swap with API update. |
| Historical evaluation | Default urllib redirect could forward Authorization to a different host; refuse redirects and initial URLs outside HTTPS api.github.com. The evaluator's untrusted evidence logs run with runner commands disabled and read-only token. | Historical fetches are data only; old scripts assume trusted local code and frozen manifest. GitHub API errors/rate limits can still fail evaluation. |
| Old Stage 6 sampler workflow | Previously ran selected PR branch code with contents:write and could re-select/rewrite the frozen manifest. That one-time task is over. Replaced it with a read-only manifest-immutability check for the same paths plus manifest edits. The selector and frozen manifest/labels are preserved; no branch push or token persistence. | Repository writers can edit workflows; a protected required check and review remain the owner's responsibility. |
| Other repo CI | Tests/package jobs execute TIG's own proposed source, as needed to test the project; tokens are read-only and no custom secrets are supplied. The external-PR evaluator fetches public patch text as data, never executes it. Historical cleanup is manually triggered, not run in this task. | Do not give untrusted fork builds write tokens or secrets. Repository settings were not changed. |

## Verification

- Existing tests unchanged; new automated probes for option injection,
  import shadowing, a swapped directory symlink, hook marker symlinks,
  literal hook argv, isolated venv config, static explanations, and
  same-host token redirects. No live credentials used.
- Source references: [Claude Code command hook exec form](https://code.claude.com/docs/en/hooks#command-hook-fields);
  [GitHub secure use](https://docs.github.com/en/actions/reference/security/secure-use);
  [GitHub workflow permissions](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax#permissions).
- The immutable v0.4.1 tag predates these fixes; v0.4.2 packages them without
  replacing the older tag. No new rule, language or threshold in the release-only update.

**Хук не проверен в настоящей сессии Claude Code.** macOS simulation and a
later real host check are separate validations.
