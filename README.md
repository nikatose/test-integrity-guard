# Test Integrity Guard

**Detect suspicious test changes before they silently weaken your safety net.**

Test Integrity Guard is a local-first, deterministic analyzer for unified Git diffs. Its first release looks for three concrete signals:

- **TIG001** — a test function or test class was removed.
- **TIG002** — an assertion or expected-exception check was removed.
- **TIG003** — a test skip marker or skip call was introduced.

It does not execute changed code, install project dependencies, contact external services, or upload source code.

## Requirements

- Python 3.10+
- No runtime dependencies

## Install from a checkout

```bash
python -m pip install .
```

## Usage

Read a diff from standard input:

```bash
git diff origin/main...HEAD | test-integrity-guard
```

Or scan a saved patch:

```bash
git diff origin/main...HEAD > changes.diff
test-integrity-guard changes.diff
```

Produce machine-readable output:

```bash
git diff origin/main...HEAD | test-integrity-guard --format json
```

The command exits with:

- `0` when no findings are detected;
- `1` when one or more findings are detected;
- `2` when the input cannot be read.

## Scope and limitations

This is a heuristic diff scanner, not a proof that a test suite is strong. It currently recognizes common Python test definitions, assertions, and skip APIs, plus common JavaScript-style `.skip()` calls. It can miss indirect changes and may report intentional removals. Review each finding in context.

The initial release analyzes only the diff supplied to it. It does not infer test coverage, evaluate assertion quality, or determine whether a changed test still verifies the intended behavior.

## Development

Run the test suite with:

```bash
python -m unittest discover -s tests -v
```

## Project status

Early development. Rules and output formats may change before the first stable release.
