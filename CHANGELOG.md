# Changelog

All notable changes to this project are documented in this file.

The project is pre-1.0.0. Current development changes are tracked under **Unreleased**.

## [Unreleased]

## [0.2.1] - 2026-12-25

### Fixed

- TIG008 recognizes case-insensitive YAML `true` booleans and the literal GitHub Actions expression `${{ true }}`.
- TIG009 counts only checks guaranteed to execute on the current path, including deferred expressions, short-circuiting, and known non-empty literal comprehensions.
- The package and CLI version now agree with the published project version.

### Validation

- 400 unit tests across Python 3.10–3.13.
- Main benchmark: 113/113 exact matches, with no false positives or false negatives.
- External evaluation v1: 13/13 exact matches.
- No benchmark labels or cases were changed for this release.

## [0.2.0] - 2026-12-25

### Added

- Local-first command-line scanning of unified Git diffs from standard input or a patch file.
- Text and JSON output, severity-based exit behavior, and a version command.
- **TIG008** — detect selected test-exclusion and failure-tolerant configuration changes, including GitHub Actions step-level `continue-on-error` and GitLab job-level `allow_failure`.
- **TIG009** — detect Python early returns using path-aware AST analysis, including value returns and branch-specific control flow.
- A reusable composite GitHub Action with GitHub-formatted annotations.
- Conservative cross-file matching for moved Python tests, preserving real assertion-removal findings.
- Pattern recognition for common test conventions across Python, JavaScript/TypeScript, Go, Ruby, Rust, Java, Kotlin, C#, and partial PHP support.

### Changed

- TIG009 no longer relies on one global “assertion seen” flag; a check in a different branch cannot mask an early return.
- CI configuration checks associate failure flags with the relevant test step or job instead of matching unrelated lines in the same file.
- Malformed diffs exit with status 2 instead of passing.
- Tolerance-loosening detection and matching around renames, signature changes, and `.fit()` were refined.
- Documentation now describes actual rule coverage, severity behavior, and known limitations.

### Validation

- Full unit suite and package build/install checks on Python 3.10–3.13.
- Main benchmark and external evaluation v1 run without changing benchmark labels or adding cases.

### Notes

- Findings are heuristic review signals, not proof that a test was intentionally weakened or is incorrect.
- Language and framework coverage is pattern-based and incomplete; see the README for current scope and limitations.
- The scanner does not execute changed project code, install project dependencies, or upload source code.
