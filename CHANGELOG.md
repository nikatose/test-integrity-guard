# Changelog

All notable changes to this project are documented in this file.

The project is pre-1.0.0. Current development changes are tracked under **Unreleased**.

## [Unreleased]

## [0.7.1] - 2026-12-30 (alpha)

- Shorter bilingual Codex Stop feedback: what changed, where, and what to do. Restore unrequested weakening without asking and report in one line; ask once and wait if the user explicitly requested the change. Existing scan, thresholds, retry limit, CLI/clipboard and Claude behavior unchanged.
- Owner reported manual scanner and live Codex Stop testing of v0.7.0 (macOS M1, 30.12.2026) on tutorial examples. Not an independent evaluation. The new wording and Claude Code have not been live-tested.

## [0.7.0] - 2026-12-28 (alpha)

- Owner-approved default: Quiet for the diff CLI and composite action; explicit Strict remains available for critical changes. Explicit legacy diff CLI `--fail-on` without `--mode` selects Strict for compatibility. Existing Strict thresholds and local/hook behavior remain unchanged.
- Post-v0.6.0 precision: detect manual-only CI gates, e2e test deletion and explicit numeric/sequence weakening; reduce fixture skip, expected exception and pytest reporting noise; distinguish changed assertions from deleted checks.

- TIG008 now detects explicit pull-request CTest exclusions, literal skip directives in CI-created commits, new false paths in mapped run-control outputs, and loss of OS families from literal PR-specific matrices. These are review signals, not proof of downstream execution or intent.
- The 100-PR sample used to develop these fixes is development-only. The historical 96/100 verified snapshots, four explicit unavailable entries and original retention gate are unchanged.

## [0.6.0] - 2026-12-27 (alpha)

- One bounded bilingual red-findings request with escaped file names, shared between simple output, macOS clipboard and Codex Stop feedback.
- Project-local Codex hook: preview/create/verify/remove exact TIG-only settings; immutable baseline, source fingerprint, at most two automatic continuations per local session/worktree. Existing settings are not replaced.
- Codex Stop behavior simulated using real disposable Git projects; actual Codex and Claude Code sessions remain unverified. Scanner rules, thresholds and machine output unchanged.

## [0.5.0] - 2026-12-27 (alpha)

- Optional simple English/Russian human output; localized Russian text heading, no raw evidence in simple output. Existing JSON/GitHub formats and exit thresholds remain unchanged.
- New `tig check` command checks staged and current tracked changes against HEAD and safely reads new non-ignored regular files, without staging or executing tests. Quiet/simple defaults; unsupported or incomplete input returns 2. No rule or threshold changes.
- Owner's first manual v0.4.2 macOS M1 CLI trial (without an AI agent) reported a successful detection and no false alarm on a new test. This is user feedback, not measured accuracy or a live Claude Code hook check. Хук не проверен в настоящей сессии Claude Code.
- 696 unit tests, frozen regression corpora 113/113 and 13/13.

## [0.4.2] - 2026-12-26 (alpha)

**Claude Code hook has not been tested in a real Claude Code session. Хук не проверен в настоящей сессии Claude Code.** Installed-hook simulations are not live host verification. This release packages the already verified main at `0e5311f`; no new scanner behavior, rules, thresholds, or languages are introduced by the release.

### Fixed

- Reject incomplete/malformed diff input, invalid UTF-8 stdin and opaque test/configuration source instead of silently reporting clean; preserve Quiet last-check blocking across supported test renames.
- Harden composite action ref handling and isolated imports, installer and retry-marker file creation, PR/hook guidance and evaluation token redirects. Retire the obsolete write-enabled sample-selection workflow in favor of read-only freeze verification.

### Validation

- Add integration error-path coverage and installed Stop simulation on Linux and macOS. Actual Claude Code host testing is still pending; no new scanner thresholds, languages or rules.
- 685 tests, Linux Python 3.10–3.13 and macOS ARM64 Python 3.12; both regression corpora unchanged (113/113 and 13/13). Mechanical extraction of analyzer, CI, quiet-mode and rendering modules preserved 1,894/1,894 complete outputs on 687 inputs; this is equivalence, not a new accuracy estimate.
- These fixes were developed after v0.4.1 and are included in v0.4.2; the immutable v0.4.1 tag is unchanged.

## [0.4.1] - 2026-12-26 (alpha)

**Claude Code hook has not been tested in a real Claude Code session. Хук не проверен в настоящей сессии Claude Code.** The owner authorized releasing alpha before the manual host test; simulated hook checks do not replace it.

### Changed

- English and Russian first-run guides, three-command pinned installation, reproducible synthetic red CLI example, and detailed limitations kept in a separate guide.
- Owner-approved policy: recognized TIG004 assertion weakenings are red in quiet mode; strict and all other rules/quiet thresholds remain unchanged.

### Fixed

- TIG003 recognizes an existing direct Playwright test-to-fixme replacement and avoids reporting same-method xUnit skip reason refactors as newly skipped tests. Context-aligned skip reassignment remains detectable.
- TIG004 recognizes larger explicit literal pytest.approx tolerance and loosened numeric AssertJ bounds with the same visible receiver.
- TIG008 recognizes a direct literal PR-label condition newly added to an existing visible CI test job, with scope checks.

### Validation

- 656 unit tests; unchanged regression corpora 113/113 and 13/13. Fresh Linux pinned install and live same-repository PR comment creation/update verified; actual Claude Code host session still unverified.
- The [v0.4.0 samples are now development-only](evaluation/v041-development-diagnosis.md). On 280 reused development PRs after the owner-approved quiet policy, targeted quiet: 18/46 red, 18 yellow, 10 missed; 11/97 false red (three more positive reds and zero additional clean false reds compared with the pre-policy replay). Not an independent accuracy estimate; the project remains alpha.

## [0.4.0] - 2026-12-26

### Added

- Optional English/Russian plain-language explanations for every rule, with risk and a suggested question for the coding agent. Existing JSON and scanner exit behavior remain compatible.
- Local optional Claude Code Stop hook: one correction attempt per session/worktree, explicit human handoff, and no changes to test expectations or scanner rules.
- Non-overwriting integration installer and pinned PR summary workflow; red findings first, yellow counts, update one bot comment, fork log-only fallback.

### Fixed

- Recognize locally visible loss of test-named CI dependencies, whole literal OS platform families, and a mandatory PR-label gate added to an existing test job.

### Validation

- 636 unit tests; unchanged regression corpora 113/113 and 13/13.
- [Fresh disjoint holdouts](evaluation/v040-holdout-report.md): 100 general and 180 targeted PRs, all 560 mode runs completed. AI-only labels, not human ground truth. Quiet general 2/4 positive reds, 2/4 warnings, 0/4 missed at PR level; 5/84 clean false reds. Quiet targeted 13/46 positive reds, 20/46 warnings, 13/46 missed; 12/97 clean false reds. Matching rule families remain weak, especially TIG003, TIG004 and TIG008. TIG009 has no clear positive denominator.
- Version metadata only after freezing source; no rules tuned to holdout results. **Alpha**, never automatic proof of test integrity.

## [0.3.1] - 2026-12-26

### Fixed

- Quiet-mode last-check detection no longer treats inert assertion-looking strings/comments as remaining executable checks, and incomparable literal comparisons no longer crash the CLI.
- Quiet whole-file fallback no longer generates synthetic TIG001 errors merely because a non-code fixture or unsupported source file was deleted under a test directory.
- The repository's pinned scanner pipeline fails if Git diff generation fails and disables text conversion.
- TIG003 no longer suppresses an unrelated newly added Python skip merely because a different skip was removed in the same diff hunk.
- TIG003 collection opt-out, duplicate test-definition and imported skip checks distinguish executable Python source from inert multiline text; imported skip names remain scoped to their file and visible binding.
- Quiet reports a warning rather than an error for a narrowly verified conditional skip in an explicitly new standalone pytest test module. Strict mode, existing tests, uncertain scopes and other integrity signals retain blocking behavior.
- TIG002 recognizes existing Python/JS/TS assertion lines made inert by a matched pair of standalone added string/comment delimiters inside a visible test body. Quiet blocks a proven last-check loss; incomplete Python body evidence remains a warning.
- TIG001 move matching requires actual removed and added test declarations, rather than treating an unchanged test or text inside a literal as a destination. Matching body lines must share executable/inert state.
- Quiet whole-file replacement requires one-to-one exact source or complete supported test-body evidence, rather than a single matching name or basename. Proven moves into existing files, complete splits and simple JS/TS title renames remain non-blocking; moves outside recognized test paths block.
- TIG008 compares directly replaced CI commands one-to-one within the same changed hunk, not across jobs. Simple YAML command formatting and non-executing metadata/echo/install references no longer create the same false signals.
- TIG008 binds literal CI failure flags to locally visible direct steps/jobs, recognizes GitHub job-level flags, literal shell colon no-op and indentless GitLab script lists, and avoids interpreting quoted examples as executable test commands.

- TIG008 detects test-named workflows moved outside active paths, literal-false conditions on existing test scopes, direct test runners and local test-named reusable jobs. Equivalent trailing pytest reporting-option edits remain nonblocking.
- TIG003 recognizes attached Rust conditional ignores and direct QUnit test-to-skip changes; exact JS/TS test/spec basenames are recognized.
- Quiet treats trivially true JS/TS expectations as inadequate replacements for the last real assertion.

### Validation

- 583 local unit tests; 113/113 main and 13/13 external regression cases match their frozen expectations.
- The [general](evaluation/next-holdout-general-report.md) and [targeted](evaluation/next-holdout-targeted-report.md) holdouts measured the earlier frozen development scanner, not this release. Selected post-holdout development replays are not independent measurements. No claim of production-ready accuracy; remains alpha.

## [0.3.0] - 2026-12-25

### Changed

- Added strict and quiet reporting modes; quiet blocks high-risk findings, whole-test-file deletion without a meaningful replacement, and loss of the last meaningful check in visible Python and supported JS/TS test bodies.
- Reduced known noise around test renames, equivalent assertion formatting, and repeated output without suppressing JSON evidence.
- Documented the quiet-mode language boundary: individual last-check removals in other supported languages remain warnings.

### Validation

- 437 unit tests locally, with CI matrix verification required before tagging.
- Completed paired mode scans of 100 frozen baseline PRs and 100 PRs from independent repositories. See [Stage 6 evaluation](evaluation/stage6-mode-evaluation.md) for all results, including both real misses on the new sample and remaining noisy blocks.
- Scanner rules were not tuned against the frozen new sample; 0.3.0 remains alpha.

## [0.2.1] - 2026-12-25

### Fixed

- TIG008 recognizes case-insensitive YAML `true` booleans and the literal GitHub Actions expression `${{ true }}`.
- TIG009 counts only checks guaranteed to execute on the current path, including deferred expressions, short-circuiting, and known non-empty literal comprehensions.
- The package and CLI version now agree with the published project version.

### Validation

- 410 unit tests across Python 3.10–3.13 at tag v0.2.1 (verified historical CI and local tag checkout).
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
