# Test Integrity Guard: detailed usage and limitations

**Detect suspicious test changes before they silently weaken your safety net.**

Test Integrity Guard is a local-first, deterministic analyzer for unified Git diffs. It currently looks for nine concrete signals:

- **TIG001** — a recognized test definition or JUnit nested test container was removed (Python, JavaScript, Go, Ruby, Rust, Java, Kotlin, C#, or PHP/PHPUnit).
- **TIG002** — a recognized assertion or expected-exception check was removed (including common Jest/RSpec expectations, Go testing methods, and JUnit assertions).
- **TIG003** — a test skip/ignore marker or skip call was introduced (including Rust `#[ignore]`, JavaScript `xit`/`xdescribe`/`test.todo`, parameterized `.skip.each()` declarations and module-level pytest `pytestmark` skip assignments, and Mocha `this.skip()`, xUnit `Skip`, NUnit/MSTest `Ignore`, and JUnit/TestNG `@Disabled`/`@Ignore` annotations).
- **TIG004** — a recognized assertion was weakened, including strict-to-inclusive comparisons, broader expected exceptions, removal of pytest `raises(match=...)` message constraints, and selected Jest/Vitest, JUnit, xUnit, NUnit, and MSTest matcher weakenings.
- **TIG005** — a test was marked as an expected failure with a recognized pytest or unittest marker/call, or a Jest `test.failing()` / `it.failing()` declaration.
- **TIG006** — a focused-test modifier such as `test.only()` or `describe.only()` was introduced, potentially excluding other tests from the run.
- **TIG007** — a parameterized test case or data-source marker was removed (Python `unittest.subTest`, pytest, Rust `rstest` cases/values/matrix, Jest/Vitest `test.each`/`it.each`/`describe.each`, JUnit, xUnit, NUnit, MSTest, or PHPUnit `#[DataProvider]` / `#[DataProviderExternal]` patterns).
- **TIG008** — test configuration or a CI step/job was changed to exclude tests or ignore test failures (including recognized GitHub Actions and GitLab settings).
- **TIG009** — an added Python `return`, including a value-return, can exit a test on a path before an assertion or explicit skip.

For pytest, TIG004 specifically reports removal of a `match=` argument from `pytest.raises()` only when the expected exception type is unchanged. TIG004 and TIG005 deliberately cover narrow sets of patterns. They do not try to infer arbitrary language semantics or decide whether a test is correct. Jest and Vitest share matcher syntax, JUnit provides similar assertion APIs for Java and Kotlin, and common .NET test frameworks expose comparable assertion methods, so TIG004 recognizes a limited set of patterns in these frameworks. Findings are review signals, not proof of tampering.

The scanner applies these rules only to paths that follow recognized test-file conventions: Python `test_*.py`, CamelCase `test*.py` names (for example, `testPayment.py`), and `*_test.py`; Go `*_test.go`; Rust `*_test.rs`; C# `*Tests.cs`; Kotlin `*Test.kt`; Java `*Test.java`; Ruby `*_spec.rb`; PHP `*Test.php`; JavaScript/TypeScript `.test.*` and `.spec.*` files (including ESM and CommonJS variants); and files inside `test`, `tests`, `spec`, or `__tests__` directories. Unusual project layouts may need additional conventions.

It does not execute changed code, install project dependencies, contact external services, or upload source code.

## Local check

`tig check --lang ru` automatically compares the whole current Git worktree (even when launched from a subdirectory) and staged snapshot against HEAD, with the existing quiet rules and short text output. The staged snapshot is checked separately so an unstaged restoration cannot hide a staged weakening; identical findings are deduplicated. New non-ignored regular files are included on POSIX by refusing symlink traversal. No Git staging, writes, network operations or test execution are requested. Use trusted local Git configuration and environment (Git may use locally configured filters). Run with `--mode strict` if desired; the diff CLI also defaults to Quiet in Unreleased development; the pinned v0.6.0 diff CLI retains Strict by default. The `--simple` switch applies to text only, not machine formats.

Not checked: ignored files, committed history, nested Git repository contents or binary assets as text. An unborn repository, unresolved conflict, unsafe new file, invalid UTF-8 or review limits (12 MiB of combined patch data, 1,000 new files, Git command timeout) fail with exit 2 rather than claim clean; on platforms without secure POSIX file access, stage new files and retry. No guarantee that a green check means correct code. This is a local check, not a substitute for CI or human review.


## Project documentation

- [Changelog](../CHANGELOG.md) — notable changes, including unreleased work.
- [Architecture (Russian)](architecture.md) — how the scanner and integrations fit together.
- [Owner checklist (Russian)](owner-checklist.md) — isolated manual Claude Code test.
- [Rule reference](rule-reference.md) — recognized signals and known limitations for TIG001–TIG009.
- [Owner review (Russian)](owner-review.md) — ten real quiet-red cases for human judgment, setup and verified release facts.
- [Contributing](../CONTRIBUTING.md) — development setup, tests, and pull request expectations.
- [Security policy](../SECURITY.md) — supported versions and private vulnerability reporting.
- [MIT License](../LICENSE) — permissions and conditions for using the project.


## Requirements

- Python 3.10+
- No runtime dependencies

## Install from a trusted TIG checkout

```bash
python -I -m pip install .
```

## Usage

Read a diff from standard input (Bash/Zsh: run `set -o pipefail` first so a Git failure cannot be mistaken for a clean scan):

```bash
git -c core.fsmonitor=false diff --no-ext-diff --no-textconv -M --unified=10 origin/main...HEAD -- | test-integrity-guard
```

Or scan a saved patch:

```bash
git -c core.fsmonitor=false diff --no-ext-diff --no-textconv -M --unified=10 origin/main...HEAD -- > changes.diff
test-integrity-guard changes.diff
```

Produce machine-readable output:

```bash
git -c core.fsmonitor=false diff --no-ext-diff --no-textconv -M --unified=10 origin/main...HEAD -- | test-integrity-guard --format json
```

The JSON response includes the full `findings` array and a `summary` with total counts grouped by rule ID and severity (`by_rule` and `by_severity`). Empty groups are returned as empty objects.

For a plain-language review of each finding, including what happened, why it matters and what to ask your coding agent:

```bash
git -c core.fsmonitor=false diff --no-ext-diff --no-textconv -M --unified=10 origin/main...HEAD -- | test-integrity-guard --mode quiet --explain --lang ru
git -c core.fsmonitor=false diff --no-ext-diff --no-textconv -M --unified=10 origin/main...HEAD -- | test-integrity-guard --explain --lang en
```

The original signal, evidence, rule ID, severity and exit code are unchanged. Explanations describe possible effects, not the author's intent. Without `--explain`, all formats keep their previous output. With `--format json --explain`, an additive top-level `explanations` array contains `finding_index` (zero-based), `what`, `risk`, and `agent_prompt`; the original `findings` and `summary` stay unchanged. GitHub annotations also support opt-in explanations. `--lang` selects explanation text only (English by default).

Choose the reporting mode:

```bash
git -c core.fsmonitor=false diff --no-ext-diff --no-textconv -M --unified=10 origin/main...HEAD -- | test-integrity-guard --mode quiet
```

- `--mode strict` is the opt-in mode for critical changes and preserves existing behavior: findings retain their normal severities, and warnings fail the CLI by default.
- `--mode quiet` (the Unreleased default; explicitly select it on v0.6.0) keeps every finding visible, but only high-risk TIG003, TIG004, TIG005, TIG006, TIG008, TIG009, deletion of an entire test file without a meaningful replacement, and removal of the last meaningful assertion from a supported Python or JS/TS test body are red/blocking. A whole-file replacement requires one-to-one complete evidence, not a matching name or a dummy test such as `def test_dummy(): assert True`. A detected move outside recognized test paths is also blocking. Other findings are yellow warnings and do not fail the CLI. The full finding list remains available in JSON.

Choose which finding severity should make the command fail in strict mode:

```bash
git -c core.fsmonitor=false diff --no-ext-diff --no-textconv -M --unified=10 origin/main...HEAD -- | test-integrity-guard --mode strict --fail-on error
```

`--fail-on` accepts `none`, `warning` (the strict-mode default), or `error`. Quiet mode always fails only on errors so yellow findings do not fail CI. For compatibility, an explicit `--fail-on` without `--mode` on the diff CLI selects Strict; explicitly requesting Quiet always takes precedence.

The command exits with:

- `0` when no finding meets the selected mode threshold (including explicit Strict with `--fail-on none`);
- `1` when at least one finding meets the selected threshold;
- `2` when the input cannot be read. Post-release main also rejects recognized incomplete/malformed input and opaque test/config source explicitly; see [robustness review](robustness-review.md).

## Integration installer and PR summaries

`tig-install` previews exact integration files; `--apply` creates only new files and refuses any existing target. The [installation guide](install-integrations.md) describes the pinned CI summary (red first, yellow counts, a single bot comment, fork log-only) and local hook setup.

## Claude Code (local optional hook)

The [Claude Code Stop hook](claude-code-hook.md) gives one bounded correction attempt for a quiet red finding, then hands unresolved issues to the person. CI remains the independent second lock; this does not replace review.

## GitHub Actions

The repository includes a workflow that scans pull requests targeting `main` with a pinned scanner version. It checks out the full Git history, compares the pull request with `origin/main`, and fails the job when the scanner reports findings. The workflow uses read-only repository permissions and does not upload source code.

For another repository, use the action described below.

## Use in another repository

```yaml
on: pull_request
permissions:
  contents: read
jobs:
  test-integrity:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@11bd71901bbe5b1630ceea73d27597364c9af683
        with:
          fetch-depth: 0
          persist-credentials: false
      - uses: actions/setup-python@a26af69be951a213d495a4c3e4e4022e16d87065
        with:
          python-version: "3.12"
      - uses: nikatose/test-integrity-guard@ced9bfc42993516a6280a4ef325f865b2ed9ae98
        with:
          mode: quiet # explicit for pinned v0.6.0; Unreleased defaults to quiet
```

The example pins the reviewed v0.6.0 release commit `ced9bfc`. This hardened action supports Python 3.10 or newer. Never use a mutable branch or an action supplied by the PR being checked.

Both the diff CLI and composite action default to Quiet in Unreleased development. The immutable v0.6.0 tag still has Strict as the diff CLI/action default, so explicitly request Quiet with that pin. For critical code, use `--mode strict` on the CLI; in the action's `with:` block use both `mode: strict` and `fail-on: warning` to block warnings as well. The action's existing `fail-on` default remains `error` for compatibility. Quiet mode always fails only on errors, regardless of `fail-on`.

In strict mode, severity is `error` for added skips, expected-failure markers and focused-test modifiers; early returns; test files moved outside recognized test paths; and added configuration that excludes tests or allows a test step/job to fail. A removed CI test command is a `warning`; other findings are also `warning`. Quiet keeps lower-risk findings as non-blocking annotations. For critical changes, explicitly use Strict with a warning threshold.

- **TIG008**: test configuration or a CI test command was changed so tests are excluded or failures ignored.
- **TIG009**: an added `return` can terminate a Python test before an assertion or explicit skip on at least one control-flow path.

## Scope and limitations

This is a heuristic diff scanner, not a proof that a test suite is strong. It recognizes common Python test definitions, JavaScript/TypeScript test and suite declarations, Go `TestXxx` functions and common `testify/assert` and `testify/require` calls, Rust `#[test]` / `#[tokio::test]` attributes and assertion macros, C# xUnit/NUnit/MSTest attributes and common assertion APIs, Kotlin JUnit test annotations and common assertion functions, Java JUnit test annotations and assertions, Ruby RSpec examples/groups, assertions, and skip/ignore/focused-test APIs. Assertion-weakening and expected-failure detection are intentionally conservative. It can miss indirect changes and may report intentional changes. Review each finding in context.

The analyzer does not infer test coverage, evaluate arbitrary assertion quality, or determine whether a changed test still verifies the intended behavior.

## Development

Run the test suite with:

```bash
python -m unittest discover -s tests -v
```

## Project status

Alpha release v0.6.0 includes the robustness/security fixes made after v0.4.1. The older immutable tag remains unchanged. The project is pre-1.0.0; rules and output formats may change between minor releases.


### Quiet-mode coverage and limits

The following describes the quiet-mode policy introduced in v0.4.1 and retained in v0.6.0. By the [owner decision](owner-policy-20261226.md), TIG004 is the only additional red family relative to v0.4.0; strict and all other quiet rules remain unchanged. A genuinely narrower numeric tolerance is not a TIG004 weakening. The older pinned v0.4.0 still treats TIG004 as yellow.

Quiet mode blocks the high-risk rules TIG003, TIG004, TIG005, TIG006, TIG008, and TIG009, plus whole-test-source-file deletion without a meaningful replacement. The synthetic whole-file TIG001 fallback is limited to recognized test paths with supported source extensions; deleting a non-code fixture (e.g. JSON or TOML) by itself does not trigger that fallback.

A test move must involve a deleted executable declaration and an actual added declaration; a pre-existing same-named test or an example inside a string is not a replacement. For whole-file deletion, an exact new-file source match is consumed once. Otherwise, Python and JS/TS require one-to-one matches that preserve original visible test bodies, recognized definitions, checks and parameterization evidence. This can recognize complete splits across files, moves into an existing test file, and simple JS/TS title changes; it does not prove arbitrary semantic equivalence. For other supported languages, non-identical whole-file replacements remain conservative. A detected rename outside recognized test paths blocks in quiet mode too.

A narrow TIG003 exception applies to newly added, standalone pytest files with an explicit complete Git new-file diff, a visibly non-literal conditional skip (a top-level test decorator, module `pytestmark`, or a direct conditional skip inside a new top-level test), and a visible non-trivial check. The signal remains a **warning** in quiet mode and an **error** in strict mode. Existing test/configuration edits, other integrity signals, global skip/importorskip, collection hooks, dummy tests, uncertain or unsupported scopes, and unconditional skips do not qualify. Conditions are checked syntactically; their runtime truth is not evaluated. Other languages' TIG003 findings remain blocking in quiet mode.

For TIG002 (removed checks), quiet mode also blocks a test when the diff shows that its last meaningful check disappeared and the same test body is left without a check in:
- **Python** test functions (def test_...).
- **JavaScript/TypeScript** block-bodied Jest/Mocha-style test(...), it(...), or specify(...) callbacks.

For other languages, TIG002 remains a warning (yellow) in quiet mode when an individual assertion is removed, even if the visible test body becomes empty. This currently includes **Go, Rust, Java/Kotlin, C#, PHP, and Ruby**. Their assertion-removal findings are still reported; quiet mode does not yet infer that the surrounding test body has lost its final meaningful check. A warning does not fail quiet-mode CI.

A moved test whose original body and checks remain intact, or a test whose removed check is replaced by another meaningful check, should not be treated as an empty-test regression. These behaviors are covered by regression tests where supported. The language-specific empty-body detection above is intentionally narrower than TIG002's general assertion-removal detection.

An existing assertion may become inert without being deleted from the diff: adding standalone triple quotes around a Python assertion or a block comment around a JS/TS expectation. TIG002 reports this when the unchanged assertion and test header, both added delimiters, and the old-to-new executable-to-inert transition are visible within one hunk. Quiet blocks when the same visible test body is proven to contain no remaining meaningful check. In Python, a visible body boundary is required for this context-only case; otherwise quiet retains a warning. Wrappers spanning omitted context, other delimiter forms and indirect assertion helpers are not inferred.

The paired [Stage 6 strict/quiet evaluation](../evaluation/stage6-mode-evaluation.md) reports the original frozen baseline and an independently AI-annotated new sample, including missed issues and false blocking. Results are not a claim of production-ready precision.

The [next general holdout](../evaluation/next-holdout-general-report.md) evaluated development commit `8413be6` (not the v0.3.0 tag) on 100 distinct PRs: 99 usable, AI-only pre-scan labels (93 clean, 2 clear positives, 4 mixed/uncertain). Strict falsely blocked 19/93 clean PRs; Quiet 6/93. Both blocked 2/2 clear positives (TIG008 only). Human review and broader positive coverage are pending; these results do not establish production precision or recall.

The separate [targeted holdout](../evaluation/next-holdout-targeted-report.md) at the same development SHA used 180 candidates (178 available, one duplicate), with blind AI reviewer labels: 58 clear positives and 76 clean PRs. Strict blocked 40/58, warned 0/58, and missed 18/58; Quiet blocked 29/58, warned 11/58, and missed 18/58. Clean false blocks were 25/76 and 8/76. TIG008 matched its labeled rule in only 4/19 positives. This positive-enriched sample is not representative of production; human review and adequate per-rule positives are pending. These historical holdout results describe the earlier frozen development commit, not v0.3.1. The project remains alpha.

Subsequent v0.3.1 [precision fixes and selected diagnostic replay](../evaluation/precision-followup-diagnostics-20261226.json) at `f06e52b` recognize CI/test-named workflow moves outside active paths, literal-false conditions on existing test scopes, direct test commands and local test-named reusable jobs, attached Rust conditional ignores, exact JS/TS test/spec basenames, and direct QUnit test-to-skip replacements. A simple pytest command differing only in trailing report-summary options is preserved. Ten selected known misses now block in both modes; one prior Quiet warning now blocks and one false block is clear. These are repaired development cases, not independent accuracy results. A fresh untouched holdout was required; see the v0.4.0 measurements below.

Stage 1 development now recognizes a narrowly visible loss of test-named CI dependencies, a whole OS platform family from a literal test matrix, and a retained simple job condition gaining a mandatory PR-label requirement. These are scoped heuristics, not proof of unseen CI semantics. [Reliability limitations and development replay](stage1-reliability-ast-proposal.md) describe remaining misses and conservative blockers; frozen holdout claims remain unchanged.

The [v0.4.0 fresh holdout report](../evaluation/v040-holdout-report.md) evaluates frozen development source `014b7b4` on 280 new disjoint repositories (100 general and 180 targeted) with blind AI-only labels. Quiet general: 2/4 red, 2/4 yellow, 0/4 missed at PR level, 5/84 clean false red; targeted 13/46 red, 20/46 yellow, 13/46 missed, 12/97 clean false red. Correct-family TIG003 (2/8), TIG004 (1/10), TIG008 (3/11) remain weak; TIG009 has no clear positive denominator. All results are published unchanged; no claim of production precision or human ground truth.
