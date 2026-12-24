# Changelog

All notable changes to this project are documented in this file.

The project has not published its first release yet. Until then, current development changes are tracked under **Unreleased**.

## [Unreleased]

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
