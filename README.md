# Test Integrity Guard (TIG) · v0.4.2 alpha

[Русская версия](README.ru.md) · [Detailed reference](docs/usage-and-limitations.md)

TIG helps people who delegate coding to AI notice when a change weakens their tests. It reads a Git diff and flags removed checks, skips, weaker assertions and changes that bypass test execution; it never executes the changed code. In quiet mode, red findings block CI and yellow findings ask for review without blocking.

## What a red signal looks like

An agent replaces a meaningful assertion with `pass`. The test still runs but now checks nothing. Actual CLI output from the [reproducible example](examples/):

```text
ERROR TIG002 tests/test_total.py:2: An assertion or expected-exception check was removed.
  assert 2 + 3 == 5
  What happened: An assertion or expected-exception check appears removed or made inactive.
  Why it matters: A test can still run and pass without checking the behavior it used to verify.
  What to ask the agent: Restore the meaningful check or show a replacement that verifies the same behavior. Do not merely make the test pass.
```

## Install and connect (3 commands)

Requirements: Python 3.10+, Git, internet access for installation. Run inside your project's Git checkout. The trusted installation lives outside the project; the full SHA pins the reviewed v0.4.2 alpha.

```sh
python3 -I -m venv "$HOME/.venvs/tig"
"$HOME/.venvs/tig/bin/python" -I -m pip install "git+https://github.com/nikatose/test-integrity-guard@dc802aee28e5d3410e385994b98dcdb66cc8c84b"
"$HOME/.venvs/tig/bin/python" -I -m test_integrity_guard.install --scanner-ref dc802aee28e5d3410e385994b98dcdb66cc8c84b --hook-command "$HOME/.venvs/tig/bin/tig-claude-hook" --apply
```

The third command invokes the same installer as `tig-install`, with isolated Python imports. Omit `--apply` to preview instead. Existing settings are never overwritten. Review and commit the generated GitHub workflow; it scans future PRs and updates a single bot comment (forks: CI log only). If you use Claude Code, inspect the optional local Stop hook in `/hooks`; it needs a known base (`origin/main` by default; choose `--base-ref` if different). For CI only, add `--target ci`; for local hook only, `--target claude`. See [the installer guide](docs/install-integrations.md).

Scan a saved diff locally:

```sh
"$HOME/.venvs/tig/bin/test-integrity-guard" examples/weakened-test.diff --mode quiet --explain --lang en
```

Use the example in a TIG checkout, or substitute your own diff file. Exit 1 means blocking findings; exit 2 means the scan could not read the input.

## Limitations: read before relying on TIG

- **Alpha, not a reviewer replacement.** TIG can miss real problems or wrongly block intentional changes. It cannot establish intent or verify semantic equivalence. Never disable human review solely because TIG is green.
- Quiet does not treat every removed test or check as blocking. v0.4.1 makes recognized explicit assertion weakenings (TIG004) red by owner decision. Narrower tolerances are not TIG004. See [rule coverage](docs/rule-reference.md) and [detailed mode limits](docs/usage-and-limitations.md#quiet-mode-coverage-and-limits).
- [v0.4.0 evaluation](evaluation/v040-holdout-report.md), AI-only labels: targeted quiet found 13/46 clear positives red, 20 yellow, 13 missed; 12/97 clean false red. General quiet: 2/4 red, 2 yellow; 5/84 clean false red. These are convenience samples, not production accuracy.
- **Release:** the pin above is immutable v0.4.2, which includes the robustness and security fixes made after v0.4.1. The older tag is unchanged. [Security review](docs/security-review.md).
- **The hook has not been tested in a real Claude Code session.** Хук не проверен в настоящей сессии Claude Code. Keep separately protected, pinned CI as the second lock. [Hook limitations](docs/claude-code-hook.md).

## More

[Detailed usage](docs/usage-and-limitations.md) · [Rule reference](docs/rule-reference.md) · [Changelog](CHANGELOG.md) · [Contributing](CONTRIBUTING.md) · [Security](SECURITY.md) · [MIT license](LICENSE)
