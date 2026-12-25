# Changelog

All notable changes to this project are documented in this file.

The project is pre-1.0.0. Current development changes are tracked under **Unreleased**.

## [Unreleased]

## [0.2.0] - 2026-12-25

### Added

- **TIG008** — detect selected test-exclusion and failure-tolerant configuration changes, including GitHub Actions step-level `continue-on-error` and GitLab job-level `allow_failure`.
- **TIG009** — detect Python early returns using path-aware AST analysis, including value returns and branch-specific control flow.
- A reusable composite GitHub Action with GitHub-formatted annotations.
- Conservative cross-file matching for moved Python tests, preserving real assertion-removal findings.

### Changed

- TIG009 no longer relies on one global “assertion seen” flag; a check in a different branch cannot mask an early return.
- CI configuration checks associate failure flags with the relevant test step or job instead of matching unrelated lines in the same file.
- Documentation now describes actual rule coverage, severity behavior, and known limitations.

### Validation

- Full unit suite and package build/install checks on Python 3.10–3.13.
- Main benchmark and external evaluation v1 run without changing benchmark labels or adding cases.

### Added

- Local-first command-line scanning of unified Git diffs from standard input or a patch file.
- Text and JSON output, severity-based exit behavior, and a version command.
- Detection rules for:
  - **TIG001** — removed test definitions and nested test containers.
  - **TIG002** — removed assertions and expected-exception checks.
  - **TIG003** — introduced skip or ignore markers and calls.
  - **TIG004** — recognized weakened assertions and relaxed expectations.
  - **TIG005** — introduced expected-failure markers or declarations.
  - **TIG006** — introduced focused-test modifiers.
  - **TIG007** — removed parameterized test cases or data-source markers.
- Pattern recognition for common test conventions across Python, JavaScript/TypeScript, Go, Ruby, Rust, Java, Kotlin, C#, and partial PHP support.
- GitHub Actions workflow for scanning pull requests targeting the default project branch.
- Automated tests and package build/install validation across supported Python versions.

### Changed

- CI installs a pinned scanner; skips, expected failures and focused tests are errors.
- Malformed diffs exit with status 2 instead of passing.
- TIG008 (configuration and CI), TIG009 (early return), a reusable action and GitHub annotations.
- Tolerance loosening detection and fewer false positives for renames, signature changes and `.fit()`.

### Notes

- Findings are heuristic review signals, not proof that a test was intentionally weakened or is incorrect.
- Language and framework coverage is pattern-based and incomplete; see the README for current scope and limitations.
- The scanner does not execute changed project code, install project dependencies, or upload source code.
