# v0.4.1 stage 1 — installation and integration verification

2026-12-26, starting main `32c63ca9dbffba68643e39712baa9ff316536bfe` (already contains owner product feedback #364, no scanner changes after v0.4.0). No open PRs at start.

## Tested on clean Linux checkout

- Cloned only TIG; created an external, new Python 3.12 virtual environment and installed `git+https://github.com/nikatose/test-integrity-guard@d7ee5e02a74f326a11a3d1850fff9ab89a3d8313`. `test-integrity-guard --version` returned `0.4.0`. Build dependency resolution completed without project dependencies.
- `tig-install --target claude --lang ru --base-ref origin/main` previewed the expected JSON and wrote nothing; `--apply` created only the local settings file with the external executable; repeated `--apply` refused it without overwriting.
- Actual installed CLI scanned a synthetic two-line local probe in the same TIG checkout: deleting the only assertion gave TIG002, exit 1, Russian explanation. Restored the probe locally; no weakened test was pushed. Direct invocation of installed hook with fabricated Stop event and actual tracked Git diff returned `{}` for clean, `decision:block` on red, then `continue:false` with human handoff on second event in the same session.
- CI target preview correctly refused TIG's existing workflow. Generated workflow from the installed package tested under a temporary alternate workflow filename in TIG's own PR [#365](https://github.com/nikatose/test-integrity-guard/pull/365), not another repository. Run 51872828361 created [one bot comment](https://github.com/nikatose/test-integrity-guard/pull/365#issuecomment-8080481605); 51872967704 updated that exact ID for `6f629eec`, no duplicate. Both sets of PR checks completed green (51872828256/51872828284/51872828329 and 51872967894/51872967621/51872967613); PR closed unmerged, branch retained. No live fork test.

## Friction found

- The old README starts with rules, not the user's first action. An installation from checkout assumes one already cloned it; a direct immutable installation command is clearer.
- The external trusted venv must be on PATH or installer needs `--hook-command` absolute path; default `both` also requires the exact 40-character scanner SHA. Clarify how to install both in three commands without activation, and how to preview or select only CI/Claude.
- Existing project files are correctly refused; user must merge deliberately rather than interpret this as a failed installation. CI workflow must be reviewed, committed and pushed before a PR comment appears; the installer does not do that or configure required checks.
- `origin/main` is not available in a new local-only probe. Choose a fixed initial commit explicitly. Local settings should not be accidentally reported as untracked input; the probe uses local `.git/info/exclude` only for that generated settings file (not arbitrary test files).
- Claude Code is not installed/authenticated here. Direct hook adapter tests do NOT prove the real Claude host interprets the Stop event. Owner received exact macOS isolated-folder steps; waiting for actual session result. No live host claim until reported.

### Release decision (2026-12-26)

The owner explicitly authorized v0.4.1 alpha without a real Claude Code host session. Manual host verification on macOS M1 is deferred to the owner; the simulation is not live verification.
