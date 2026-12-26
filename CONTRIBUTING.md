# Contributing

Thanks for considering a contribution to Test Integrity Guard.

## Before you start

- Check existing issues and pull requests to avoid duplicating work.
- For a substantial change, open an issue or discussion first to agree on scope.
- Keep changes focused. Prefer a small rule improvement with regression tests over a broad rewrite.

## Development setup

The project requires Python 3.10 or newer and has no runtime dependencies.

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -e .
python -m unittest discover -s tests -v
```

On Windows, activate the virtual environment with `.venv\\Scripts\\activate`.

## Tests and fixtures

- Add a positive regression test for every newly detected pattern.
- Add negative tests for similar code that should not trigger a finding.
- Include edge cases when changing diff parsing or line matching.
- Keep fixtures representative and minimal.
- Keep synthetic patch data distinct from executable tests. If TIG flags a contribution, inspect the actual change and document genuine limitations; never weaken tests or disable the guard just to make CI green.
- Run the complete test suite before opening a pull request.

## Pull requests

A useful pull request should:

1. Explain the problem and intended behavior.
2. Describe any rule-scope or compatibility changes.
3. Include tests for behavior changes.
4. Update the README or changelog when user-visible behavior changes.
5. Keep unrelated formatting or refactoring out of the diff.

## Design principles

- Analyze unified diffs; do not execute changed project code.
- Do not install dependencies from the scanned project.
- Do not transmit scanned source code to external services.
- Prefer conservative, explainable patterns over speculative semantic claims.
- Treat findings as review signals, not proof of malicious intent.
- Document known limitations instead of implying complete language or framework coverage.

By contributing, you agree that your contributions are provided under the project's MIT License.
