# Agent log

## Stage 1 — pytest collection bypasses

- Base: `8071e7084f4ce548d5b9bc4f0aa2d164d0eadf6b`.
- Added regression coverage for module-level `__test__ = False`, function-level `test_a.__test__ = False`, same-scope duplicate test definitions that discard the original assertion, later top-level duplicate definitions that shadow an earlier test, and module-level `skip(allow_module_level=True)` imported from pytest.
- Added clean controls for `__test__ = True`, function-local `__test__ = False`, same-named tests in separate classes, and a `skip` helper imported from a non-pytest module.
- Changed TIG003 detection to recognize pytest collection opt-outs and the explicit pytest module-level skip import.
- Changed same-scope redefinition handling so the duplicate definition does not hide deleted assertions from TIG002. Existing class methods are not treated as same-scope module-level redefinitions.
- Commits: initial implementation `4b96f7b48be6c3774eab75e5e542d873bf3ea790`; scope refinement and local-variable regression `9ae93f42fdbf92716c4f7f685c36aa26c0081463`; top-level-scope clarification `7e4067ee487d9dd4171a663064649746b01362c7`; duplicate-shadow detection `1ede7f128e313525b61dc06a3f9f1f1524699305`.
- Validation: the final code commit `1ede7f128e313525b61dc06a3f9f1f1524699305` passed all GitHub Actions jobs: Python 3.10–3.13 test matrix, labeled benchmark, external evaluation v1, pinned scanner workflow, and package build/install.
- Measured: 10 regression tests added to the 400-test baseline (410 tests per Python version); benchmark and external-evaluation jobs passed. The 100-PR external sample is reserved for Stage 2 and has not yet been re-run. No tests or benchmark expectations were removed or weakened.
- Follow-up commit: `9ae93f42fdbf92716c4f7f685c36aa26c0081463` limits `__test__ = False` detection to top-level statements and adds a clean local-variable regression test.
- Not done: no TIG009 edge cases or new language support added.

- Stage 2 evaluation implementation commits: `f10e0801550c9baada07c7cc85d22f9b155799e1`, `284e15a9fe7b7b437e5bb68ea4d68987d1d3e4aa`, `822b6828977b198470ca93a19ff1cb443ef07f3e`, and `ff11d6b4ae40d613ce43999b33a800cddc8499de`.

- Stage 2 measurement: 100/100 PRs scanned successfully against post-Stage-1 main `d3b76a2d8a9a616fb7bb93277030a4217c836756`; 24 flagged PRs / 325 findings versus v0.2.0's 25 / 345. All 6 clear positives retained findings; 17/18 clear-noise PRs still flagged; the one remaining noise PR (`Sibhimanyu/squeak#577`) became clean; zero of the 75 previously unflagged PRs gained findings. The mixed `jorgeluis594/yoyos#707` remains 241 findings (manual disposition: 172 non-actionable clusters / 69 mixed).
- Current false-positive candidates and frozen reasons are recorded individually in `evaluation/v0.2.0-current-results.md`. Full per-finding evidence is retained as Actions artifact in run [51721644694](https://github.com/nikatose/test-integrity-guard/actions/runs/51721644694).
- Validation: PR #292 final checks passed on commit `5afd5a8ddf29f859012b83da41bf331be70b7116`: Python 3.10–3.13 matrix, labeled benchmark, external sample evaluation, scanner workflow, and package build/install.

## Stage 3 — release and CI maintenance

- Stage 2 merge: PR #292, merge commit `b4c58b8da316a199760dc8f3978a155f691b2559`.
- The external sample and manual triage now live under `evaluation/`; the reproducible runner and results summary are committed.
- PR #293 merged as `6cd8fbb8946292808f659f089f6f0297f4f4293c`; `.github/workflows/test-integrity-guard.yml` now pins the scanner to full verified source SHA `b4c58b8da316a199760dc8f3978a155f691b2559`.
- Release tag `v0.2.1` was created successfully as a lightweight tag on the checked Stage 2 merge commit `b4c58b8da316a199760dc8f3978a155f691b2559`. Tag verification returned `refs/tags/v0.2.1` pointing to that exact commit. The one-time tag workflow completed successfully in run [51722481898](https://github.com/nikatose/test-integrity-guard/actions/runs/51722481898) and deleted its temporary branch.
- PR #294 merged as `ef3c479509a84d8f31bc4234274d401408867863`; cleanup workflow now runs only on manual `workflow_dispatch`, and the one-time `RETIRED_BRANCHES` deletion loop is removed.

- Cleanup workflow PR prepared separately: remove push-to-main and pull-request triggers, retain only `workflow_dispatch`, and remove the one-time `RETIRED_BRANCHES` deletion loop. The normal merged-PR cleanup logic remains manual-only.

- Stage 3 PR CI: pin-update PR #293 and manual-cleanup PR #294 each passed Python 3.10–3.13, benchmark, scanner, and package checks before merge. Post-merge `main` checks for `ef3c479509a84d8f31bc4234274d401408867863` are being verified.

- Final Stage 3 main CI: commit `ef3c479509a84d8f31bc4234274d401408867863` passed Python 3.10–3.13, benchmark, and package build/install checks. Documentation follow-up PR records the verified tag.

## Stage 4 — noise reduction

- Base: `cbf55024691718d9352f3762cc1e2dc2930e13a8`.
- PR #297 merged as `0e400a95ca6e00e681e22a51eab1754f5199b058`.
- JS/TS test-definition lines are preserved when a diff changes only the test description and the callback signature/body remain in context. A changed or removed body line prevents this narrow preservation path; regression tests cover both title-only changes and a weakened matcher.
- Python assertions and Rust `assert!` / `assert_eq!` / `assert_ne!` checks are paired across line wrapping and whitespace-only rewrites using language-aware token sequences. Expected-value changes remain visible to TIG002. Regression tests cover both equivalent formatting and changed expected values.
- Repeated same-rule findings with the same message in one file are grouped in text and GitHub annotation output with an occurrence count. JSON retains every individual finding and its evidence.
- Added detection for class-scope pytest `__test__ = False`; function-local assignments remain outside this rule.
- Added 10 regression tests (clean controls and true-weakening controls); suite size is now 420, up from 410. No tests or benchmark expectations were removed or weakened.
- PR #297 checks passed on head `f9f6d2ba3ccfaf62f2e84521b16968b23df2dc7e`: Python 3.10–3.13, labeled benchmark, package build/install, and pinned scanner workflow.
- Post-merge main CI for `0e400a95ca6e00e681e22a51eab1754f5199b058` is being verified separately.

## Stage 5 — strict and quiet reporting modes

- Base: Stage 4 main `0e400a95ca6e00e681e22a51eab1754f5199b058`.
- PR #300 merged as `59ff75e50bf42556decb31e8c369ec09ae5e783b`.
- Added `--mode strict` (default). Strict mode retains the previous finding severities and CLI default failure threshold.
- Added `--mode quiet`. TIG003, TIG005, TIG006, TIG008, TIG009 and whole-test-file deletion without a replacement are errors/blocking. All other findings are warnings/non-blocking. Quiet mode fails only on errors.
- Whole-file deletion is recognized from Git's `+++ /dev/null` file header and recognized test-file paths. A synthetic TIG001 error is emitted if the deleted file contains no individually recognized test definition.
- Added the `mode` input to `action.yml` and documented CLI/action usage in README. JSON output retains all findings and per-finding severity.
- Added 6 mode regressions. Suite size is now 426 tests; no existing tests or expectations were removed or weakened.
- PR #300 checks passed on head `499f26d7b62d3b1a4b03497918339d38d6d33527`: Python 3.10–3.13, benchmark, package build/install, and pinned scanner workflow.
- No TIG009 rules or edge cases were added or modified.
- Post-merge main CI for `59ff75e50bf42556decb31e8c369ec09ae5e783b` is being verified separately.

## Quiet-mode semantic-check fixes

- Base: `4b2d4f94b979cb7488f1c119a5ff227a52008f46`.
- A deleted test file is no longer considered replaced merely because one test file was added. The added file must contain a recognized test whose body includes a non-trivial assertion/check; a one-line dummy test with `assert True` is not a replacement.
- In quiet mode, a removed Python assertion becomes blocking when the surviving test function body visible in the same diff hunk contains no meaningful assertion. Literal always-true assertions (including constant comparisons that evaluate true) do not count as meaningful checks.
- Meaningful assertion replacements and moved tests retaining their original checks remain non-blocking.
- Added four CLI regressions: two tests changed to `pass`, meaningful assertion replacement, deleted file replaced by an always-true dummy, and unchanged test moved to a new file.
- No test, benchmark expectation, language support, or TIG009 behavior was removed or weakened. CI results will be appended after merge.

## Quiet-mode fix verification

- PR #304 merged as `484e064fc84c849a7457a852aaef7692671b15ce`.
- Post-merge `main` CI for that commit: `Tests` and `Package` completed successfully. The test workflow ran 431 tests across Python 3.10–3.13, including the benchmark.
- Added an additional regression for replacing the last real Python assertion with `assert True`; this is included with the Stage 6 evaluation tooling PR and does not change analyzer behavior.

## Stage 6 independent sample frozen

- Final manifest: `evaluation/stage6-new-pr-sample.json`.
- Freeze workflow run [51794832488](https://github.com/nikatose/test-integrity-guard/actions/runs/51794832488) completed successfully on 2026-12-25.
- Manifest frozen at `2026-12-25T13:59:11.126715+00:00` (UTC), before any strict/quiet scan of the new sample.
- Verified: exactly 100 merged PRs, 100 distinct repositories, and 0 repository overlap with the 100-PR v0.2.0 baseline.
- Eligibility requires at least one recognized test source or test/CI configuration path; Markdown documentation paths are excluded.
- Sampling is a 2026 calendar-year convenience sample with monthly quotas, chronological backfill, and one PR per repository; it is not random or statistically representative.
- New-sample manual triage and both-mode scans remain pending. Keep the manifest and scanner rules frozen during evaluation.

- Audit: a redundant freeze run replaced the manifest in commit `8173406` (timestamp 14:33:26 UTC, only 55 PRs in common). Restored the byte-identical original manifest from `a801399` in `1c4bc2b`; Git blob `b057ed96d2b1a47db2dd798a923564ad1a84a48a`, SHA-256 `f8259ef4031c6162156234d47849d2f257714d6a36d63b15ff159b257a7c6a47`. Confirmed 100 distinct repositories, zero overlap with baseline; no scan results were used to select or change PRs. The first frozen sample is the only new sample to evaluate.

## Stage 6 — quiet JavaScript/TypeScript fix and verified measurement

- PR #305 merged at `248d7c8615c4057527d6138d782fe108133f5e85`. Pre-merge head `3f3ba84`: Tests, Package, Frozen external PR evaluation, and Test Integrity Guard all succeeded. Post-merge main [Tests run 51802018139](https://github.com/nikatose/test-integrity-guard/actions/runs/51802018139) and [Package run 51802018004](https://github.com/nikatose/test-integrity-guard/actions/runs/51802018004) both completed successfully.
- PR #307 merged at `82041dee56ba6cfa4e98644bf22b60fc2ed4f739`. Quiet turns a JS/TS test whose sole assertion disappears into blocking TIG002. The supported JS/TS move and meaningful replacement controls pass. Added regression cases confirming Go, Rust, Java, Kotlin, C#, PHP and Ruby last-check removal stays yellow; real replacements and unchanged moves do not block. README documents those limitations. No rules, existing tests or expected benchmark results were removed or weakened.
- PR #307 final head `31d28f7`: [Tests 51801892025](https://github.com/nikatose/test-integrity-guard/actions/runs/51801892025), [Test Integrity Guard 51801891906](https://github.com/nikatose/test-integrity-guard/actions/runs/51801891906), [Package 51801891904](https://github.com/nikatose/test-integrity-guard/actions/runs/51801891904) all succeeded. Local tests 436/436. Post-merge main [Tests 51802116871](https://github.com/nikatose/test-integrity-guard/actions/runs/51802116871) and [Package 51802116822](https://github.com/nikatose/test-integrity-guard/actions/runs/51802116822) succeeded.
- Frozen new manifest confirmed as byte-identical original `f8259ef4…`; 100 distinct repositories, no baseline overlap. Separate blind OpenAI AI reviewer annotated 100/100 before new scan: 4 positives, 83 clean, 6 mixed, 7 uncertain; no claim of human validation. Annotation and evaluated raw diff hashes matched 100/100.
- Paired scan through actual CLI on the exact `82041de` source, 200/200 PRs, no input failures. Baseline strict: 6/6 positives red, 15/18 noise red. Quiet: 1/6 positive red, 5 yellow, 0 clean; 0/18 noise red, 15 yellow, 3 clean. New strict: 2/4 positives red, 2 clean; 26/83 clean-labeled PRs red. New quiet: 2/4 positives red, 2 clean; 12/83 clean-labeled PRs red, 15 yellow, 56 clean. Mixed and uncertain separated in results.
- The independent-sample result is weak and is recorded unchanged, not used to tune scanner rules. See [evaluation/stage6-mode-evaluation.md](../evaluation/stage6-mode-evaluation.md) for protocol, full tables, misses, and per-PR outputs. Scanner remains alpha; no new product language or rule was added.

## Stage 6 result merge and v0.3.0 release preparation

- Result PR #308 merged at `5e328041a0b8a30196cfb26720077266ac5060dc`. Pre-merge head `f3397f3`: Tests, Package, Frozen external PR evaluation and Test Integrity Guard all passed ([Tests 51802704174](https://github.com/nikatose/test-integrity-guard/actions/runs/51802704174)). Post-merge [Tests 51802796203](https://github.com/nikatose/test-integrity-guard/actions/runs/51802796203) and [Package 51802796376](https://github.com/nikatose/test-integrity-guard/actions/runs/51802796376) succeeded. Verified committed annotation SHA-256 matches all scan records.
- Reviewed remaining PRs: #302 is superseded by #305 (different older manifest, conflicting and no green current CI); #306 has a failed evaluator workflow and an obsolete severity-only red count, superseded by #308. Its useful Python `assert True` regression is preserved in this release PR and passes.
- #290 proposes correcting v0.2.1 changelog from 398 to 400, but actual tag `v0.2.1` points to `b4c58b8`. Local tag checkout ran 410 tests and [historical Tests run 51721903738](https://github.com/nikatose/test-integrity-guard/actions/runs/51721903738) logs confirm 410 on each Python 3.10–3.13 job. Corrected changelog to 410, not 400.
- #289 is obsolete/conflicting: it reintroduces an explicitly retired branch-deletion loop removed in #294. Existing cleanup remains manual and exact merged-head only. Do not merge or run stale deletion logic.
- Release preparation: package metadata, CLI version, README and CHANGELOG now agree at 0.3.0; local suite 437/437. No analyzer rule changes since frozen measurement; only version metadata, documentation and preserved regression test. Tag only after release PR and post-merge main CI pass. Pinned scanner update will be a separate subsequent PR.

## v0.3.0 tag and CI pin

- PR #309 merged at `80e6f966f416a0b0eb9b425a5960197b7a3ac4ea`. Final head `4597d6d`: [Tests 51802959185](https://github.com/nikatose/test-integrity-guard/actions/runs/51802959185), [Package 51802959218](https://github.com/nikatose/test-integrity-guard/actions/runs/51802959218) and [Test Integrity Guard 51802959197](https://github.com/nikatose/test-integrity-guard/actions/runs/51802959197) green. Post-merge main [Tests 51803061516](https://github.com/nikatose/test-integrity-guard/actions/runs/51803061516) logs confirm 437 passing tests on each Python 3.10–3.13 job and benchmark success; [Package 51803061358](https://github.com/nikatose/test-integrity-guard/actions/runs/51803061358) succeeded.
- Created lightweight [v0.3.0 tag](https://github.com/nikatose/test-integrity-guard/tree/v0.3.0) after post-merge CI via one-time workflow [51803174046](https://github.com/nikatose/test-integrity-guard/actions/runs/51803174046); independently verified `git ls-remote` points to exact `80e6f966f416a0b0eb9b425a5960197b7a3ac4ea`. Temporary PR #310 closed unmerged; the one-time workflow is not in main.
- Closed the superseded #302, #306, #290 and #289 without merge after useful changes were carried forward or identified as obsolete; all branch refs retained. No cleanup workflow was run and no parser-experiment branches were deleted.
- Separate pin update: `.github/workflows/test-integrity-guard.yml` changes only the pinned scanner reference from `b4c58b8da316a199760dc8f3978a155f691b2559` to the verified tag commit `80e6f966f416a0b0eb9b425a5960197b7a3ac4ea`. Merge only upon green CI; record post-merge results separately.

## v0.3.0 pinned scanner verified on main

- Separate pin PR #311 merged at `9b8c9bbb63d3c06bb4cdc36093575e4277ec4694`. Final pre-merge head `73613c4`: [Tests 51803284223](https://github.com/nikatose/test-integrity-guard/actions/runs/51803284223), [Package 51803284226](https://github.com/nikatose/test-integrity-guard/actions/runs/51803284226) and [Test Integrity Guard 51803284218](https://github.com/nikatose/test-integrity-guard/actions/runs/51803284218) all passed.
- Scanner job logs explicitly resolved `80e6f966f416a0b0eb9b425a5960197b7a3ac4ea` and installed test-integrity-guard 0.3.0. Main workflow pin was checked directly after merge and matches the verified tag.
- Post-merge main [Tests 51803355899](https://github.com/nikatose/test-integrity-guard/actions/runs/51803355899) and [Package 51803355911](https://github.com/nikatose/test-integrity-guard/actions/runs/51803355911) both succeeded. No scanner rule changed after evaluation, no test expectation was weakened, and the temporary tag workflow was not merged.
- Release complete: v0.3.0 tag, documented 437-test suite and measured limitations, separate pinned SHA; old superseded PRs closed without branch deletion. No PyPI publication was performed.

## Post-v0.3.0 reliability pass

- Baseline `1c188c9792a7440622758c10107c2d7458449eb5` had green Tests (51803539815) and Package (51803539838), no open PRs, and v0.3.0 released.
- PR #313 merged at `6a866c9577c60f1c919a90af0c21d440b5dadc87`. Reproduced quiet-mode false negatives for assertion-looking inert text and a crash on incomparable Python literals. New lexical and valid-replacement controls pass. Final head `791b43c`: [Tests 51807970713](https://github.com/nikatose/test-integrity-guard/actions/runs/51807970713), [Package 51807970664](https://github.com/nikatose/test-integrity-guard/actions/runs/51807970664), [TIG 51807970703](https://github.com/nikatose/test-integrity-guard/actions/runs/51807970703) succeeded. Post-merge [Tests 51808096364](https://github.com/nikatose/test-integrity-guard/actions/runs/51808096364) and [Package 51808096447](https://github.com/nikatose/test-integrity-guard/actions/runs/51808096447) succeeded.
- PR #314 merged at `72407339514da360a703548e1d9e0a0057b58b5d`. Five generic data/unsupported-source deletion controls no longer produce a synthetic TIG001; nine supported-language file deletion controls still block. Final head `5a135f4`: [Tests 51808244306](https://github.com/nikatose/test-integrity-guard/actions/runs/51808244306), [Package 51808244455](https://github.com/nikatose/test-integrity-guard/actions/runs/51808244455), [TIG 51808244290](https://github.com/nikatose/test-integrity-guard/actions/runs/51808244290) succeeded. CI logs confirm 444 tests on Python 3.10–3.13, benchmark 113/113 and external v1 13/13. Post-merge [Tests 51808355227](https://github.com/nikatose/test-integrity-guard/actions/runs/51808355227) and [Package 51808355218](https://github.com/nikatose/test-integrity-guard/actions/runs/51808355218) succeeded.
- PR #315 merged at `01586e6ef671cafa729fde2638c13dae3f982c18`. Reproduced fail-open shell pipeline with missing base (exit 0 before, exit 128 after, valid empty diff still 0). Pinned workflow now explicitly uses bash pipefail and --no-textconv; verified tag pin unchanged. Final head `4c4947a`: [Tests 51808579651](https://github.com/nikatose/test-integrity-guard/actions/runs/51808579651), [Package 51808579689](https://github.com/nikatose/test-integrity-guard/actions/runs/51808579689), [TIG 51808579774](https://github.com/nikatose/test-integrity-guard/actions/runs/51808579774) succeeded. Post-merge [Tests 51808710072](https://github.com/nikatose/test-integrity-guard/actions/runs/51808710072) and [Package 51808710053](https://github.com/nikatose/test-integrity-guard/actions/runs/51808710053) succeeded.
- Reviewed all 12 quiet red/AI-clean reports and corresponding currently accessible patches. Eight TIG003 skip signals, three TIG001 deletion signals, one TIG008 test command signal. Diagnostic notes and the ordered next steps are in [post-v0.3.0 audit](../evaluation/post-v0.3.0-audit.md). No relabeling, no post-hoc accuracy claim, no frozen corpus or test weakening, no blanket rule downgrade, no new language/rule, no tag move.

## Precision-first follow-up: TIG003 and TIG002

- Starting main: `48a5c0172f07ec150798f43d93b89f36ca156023`; verified 444 local tests, 113/113 main benchmark exact and 13/13 external v1 exact, no open PRs.
- PR #317 merged at `5c55b1855205a78604834bef51f7760d22013ebc`. Python skip replacements are matched within a visible test scope or a contiguous direct marker replacement, not globally across a hunk. Six new regressions (four reproduced misses, two clean controls); 450 local tests. Initial pinned scanner CI falsely flagged source-looking text within new multiline fixtures, so merge was held; equivalent adjacent string literals preserved the exact fixture data (AST equality verified). Final head `ae137a05`: [Tests 51810969879](https://github.com/nikatose/test-integrity-guard/actions/runs/51810969879), [Package 51810969868](https://github.com/nikatose/test-integrity-guard/actions/runs/51810969868) and [TIG 51810969852](https://github.com/nikatose/test-integrity-guard/actions/runs/51810969852) all passed. Post-merge [Tests 51811191450](https://github.com/nikatose/test-integrity-guard/actions/runs/51811191450), [Package 51811191530](https://github.com/nikatose/test-integrity-guard/actions/runs/51811191530) passed.
- PR #318 merged at `6f0a2419b42a8e2509242c8467db14e4b39d6ff5`. A narrow, explicit policy change: quiet warns for a recognized nonliteral conditional skip in a demonstrably new standalone pytest module with visible meaningful checks. Strict continues to error; existing test/config edits, other integrity findings, module/helper exits without the verified new-test evidence, dummy tests, collection hooks, uncertain or unsupported scopes and literal/unconditional skips are not downgraded. Sixteen new test methods (four reproduced quiet false blocks, twelve controls); 466 local tests. Final head `2a132a20`: [Tests 51811333886](https://github.com/nikatose/test-integrity-guard/actions/runs/51811333886), [Package 51811333762](https://github.com/nikatose/test-integrity-guard/actions/runs/51811333762), [TIG 51811333773](https://github.com/nikatose/test-integrity-guard/actions/runs/51811333773) succeeded. Post-merge [Tests 51811425556](https://github.com/nikatose/test-integrity-guard/actions/runs/51811425556), [Package 51811425534](https://github.com/nikatose/test-integrity-guard/actions/runs/51811425534) passed. Conditions are syntactic, not runtime-proven; no global TIG003 downgrade.
- PR #319 merged at `be7ca61a44ac7eb8fd3f7deeaea1aaa8c3d0ae75`. Collection opt-out and duplicate-test definitions ignore inert multiline content; imported skip aliases use ordered, file-local evidence and visible rebinding instead of leaking between files. Eleven new test methods (ten fail on previous source, one control); 477 local tests. Final head `a8f3f00e`: [Tests 51811666922](https://github.com/nikatose/test-integrity-guard/actions/runs/51811666922), [Package 51811667075](https://github.com/nikatose/test-integrity-guard/actions/runs/51811667075), [TIG 51811666930](https://github.com/nikatose/test-integrity-guard/actions/runs/51811666930) succeeded. Post-merge [Tests 51812050591](https://github.com/nikatose/test-integrity-guard/actions/runs/51812050591), [Package 51812050531](https://github.com/nikatose/test-integrity-guard/actions/runs/51812050531) passed.
- PR #320 merged at `34010a9ecbb464cb14df5b77da41689149cbffe7`. TIG002 now recognizes context-only assertion losses via matched added standalone triple quotes (Python) or block comments (JS/TS), with an unchanged visible header and executable-to-inert evidence. Quiet error requires an identified surviving test body with no remaining meaningful assertion; context-only Python loss without a visible end is a warning. Seven new test methods; the five loss cases failed under both modes on baseline source, and the two clean control methods passed. Final head `12998898`: [Tests 51812531716](https://github.com/nikatose/test-integrity-guard/actions/runs/51812531716), [Package 51812532083](https://github.com/nikatose/test-integrity-guard/actions/runs/51812532083), [TIG 51812531696](https://github.com/nikatose/test-integrity-guard/actions/runs/51812531696) succeeded. Post-merge [Tests 51812713778](https://github.com/nikatose/test-integrity-guard/actions/runs/51812713778) and [Package 51812713722](https://github.com/nikatose/test-integrity-guard/actions/runs/51812713722) passed. Source and test files checked byte-for-byte against the validated local copies.
- Validation after the four code PRs: 484 local tests pass (40 new methods, 444 baseline), unchanged labeled benchmark 113/113 exact and external v1 13/13 exact, no mismatches. The CI matrix, external benchmark steps, package and pinned scanner passed before every merge; post-merge Tests and Package passed after each. No old tests or expected results removed or weakened; no new languages/rule IDs, no frozen data or label changes, no release tag/pin change.
- These are targeted defect fixes and a policy calibration, not a measured increase in production precision or recall. The original 100+100 PR evaluation stays unchanged; no replay or retuning against its labels. Remaining priority: TIG001/TIG008 identity and equivalence with conservative evidence, then a new preregistered holdout of distinct repositories with independent annotations and adequate positive coverage. Report red false-block rate and recall with denominators, separately for strict and quiet; do not publish a stable release until the new evidence supports it.

## Precision-first follow-up: TIG001 and TIG008

- Starting main: `677aab7b938b1baab6946fe5ffa91fa41a1dcb47`; zero open PRs, 484 local tests, unchanged 113/113 main benchmark and 13/13 external v1 exact. Verified current source files and journal against main before changing code.
- PR #322 merged at `a0a3778b5d75b40e226e64ece2a7d28c907a244b`. Moves require deleted and added executable headers rather than treating an unchanged test or literal example as a destination; matching body lines share executable/inert state. Eight new test methods, five fail on prior source; 492 local tests. Final head `089c281d`: [Tests 51814370405](https://github.com/nikatose/test-integrity-guard/actions/runs/51814370405), [Package 51814370346](https://github.com/nikatose/test-integrity-guard/actions/runs/51814370346), [TIG 51814370355](https://github.com/nikatose/test-integrity-guard/actions/runs/51814370355) passed. Post-merge [Tests 51814564755](https://github.com/nikatose/test-integrity-guard/actions/runs/51814564755), [Package 51814564647](https://github.com/nikatose/test-integrity-guard/actions/runs/51814564647) passed.
- PR #323 merged at `dbb466129d52ec11210b56ebd44dde6450ce92b4`. Quiet requires one-to-one whole-file source or complete visible supported move-body evidence, preserving all recognized definitions/checks/parameterization evidence rather than a common name or basename. Same replacement cannot exempt multiple deletions; exact source moves, complete file splits, moves into existing files and simple JS title changes are controls. Pure rename outside the recognized test path remains red. Non-identical whole-file replacement for other languages is intentionally conservative. Thirteen new methods, ten fail on prior source (eleven subcase failures); 505 local tests. Final head `f0c9b893`: [Tests 51815200043](https://github.com/nikatose/test-integrity-guard/actions/runs/51815200043), [Package 51815200045](https://github.com/nikatose/test-integrity-guard/actions/runs/51815200045), [TIG 51815200059](https://github.com/nikatose/test-integrity-guard/actions/runs/51815200059) succeeded. Post-merge [Tests 51815410384](https://github.com/nikatose/test-integrity-guard/actions/runs/51815410384), [Package 51815410453](https://github.com/nikatose/test-integrity-guard/actions/runs/51815410453) passed.
- PR #324 merged at `cd17f9c2cf087aee0a5e4a25887de33cfbf28b77`. TIG008 matches directly changed run/script commands one-to-one in a contiguous hunk region, not a global path-wide set. Recognizes simple YAML scalar/list/block formatting, rejects explicit metadata and simple echo/install references, retains compound shell expressions. Nine new methods (seven fail on prior source, eight with subcases); 514 local tests. Final head `88f28361`: [Tests 51815648370](https://github.com/nikatose/test-integrity-guard/actions/runs/51815648370), [Package 51815648352](https://github.com/nikatose/test-integrity-guard/actions/runs/51815648352), [TIG 51815648478](https://github.com/nikatose/test-integrity-guard/actions/runs/51815648478) passed. Post-merge [Tests 51816166198](https://github.com/nikatose/test-integrity-guard/actions/runs/51816166198), [Package 51816166197](https://github.com/nikatose/test-integrity-guard/actions/runs/51816166197) passed.
- PR #325 merged at `5a8269550ae7c3c403c88cc7bebb91bcd0e0828d`. TIG008 binds literal failure flags to direct, visible step/job scope within a single diff hunk, recognizes GitHub job-level flags and first-key step flags, inline YAML comments, shell colon no-op and indentless GitLab script lists. Rejects nested env/rules and simple echo/install or quoted-example false signals; does not infer dynamic expressions or missing context. This also fixes an indentless-script command-removal regression introduced by #324. Fourteen new methods (twelve fail on #324, thirteen subcase failures); 528 tests locally. Final head `eb6205c0`: [Tests 51816248118](https://github.com/nikatose/test-integrity-guard/actions/runs/51816248118), [Package 51816248096](https://github.com/nikatose/test-integrity-guard/actions/runs/51816248096), [TIG 51816248114](https://github.com/nikatose/test-integrity-guard/actions/runs/51816248114) all succeeded. Post-merge [Tests 51816556375](https://github.com/nikatose/test-integrity-guard/actions/runs/51816556375) and [Package 51816556318](https://github.com/nikatose/test-integrity-guard/actions/runs/51816556318) passed. CI logs explicitly confirm 528 tests on each Python 3.10–3.13 matrix job and labeled exact match counts 113 and 13.
- Final development validation: 528 tests (44 new methods since the last precision pass, 84 total since the 444-test reliability baseline). Both unchanged labeled benchmarks match exactly; original independent 100+100 outcomes, manifests and annotations untouched. No existing tests/expectations weakened, no new languages/rules, no tag or pinned release SHA change. No claim that production precision/recall increased by a measured percentage.
- TIG001/TIG008 diagnostic work is complete for the reproduced scenarios, not an assertion of exhaustive coverage. Next step is a fresh holdout, with sampling/labeling frozen before scanning and a separate positive-enriched diagnostic sample if necessary. See [next holdout protocol](../evaluation/next-holdout-protocol.md); it is a protocol, not a completed evaluation. The 100 general PR target and 20 clear positives per priority rule for the separate targeted set are proposed sample-design goals; actual counts and limitations must be reported. No new PRs have been sampled or labeled for it yet.

## v0.3.1 stage 1: last JS/TS assertion replacement

- On `4509f30`, replacing the final `expect(f()).toBe(5)` with `expect(true).toBe(true)` yielded quiet exit 0; reproduced in JS and TS, inline and multiline.
- PR #327 merged at `8413be620d1739d02f2b9e1e7740d498065a2946`; exact literal check no longer counts as meaningful in quiet. Three added methods (four baseline failing subcases); meaningful replacement and remaining real check stay nonblocking. Strict unchanged. No old test or expected answer modified.
- Local 531 tests pass; frozen regressions 113/113 and 13/13 exact. PR head `fd1a555e`: Tests 51853834838, Package 51853834822 and TIG 51853834832 green. Post-merge Tests 51853934235 and Package 51853934276 green.
- Scanner rules frozen at `8413be620d1739d02f2b9e1e7740d498065a2946`. No additional edge-case fixes before report; no tag or pin changes.

## v0.3.1 stage 2: general holdout

- Scanner frozen at `8413be620d1739d02f2b9e1e7740d498065a2946`; 100 distinct PRs across 12 monthly quotas, zero overlap with 232 excluded repositories. 99 validated exact raw diffs, one HTTP 406 retained; candidate-level log lost during session restart and limitation recorded before scan.
- PR #328 input manifest merged `ceca9431`; PR #329 blind AI-developer annotations merged `1bdd9e27`. Both pre-merge Tests, Package, TIG and Frozen external PR evaluation green; post-merge Tests/Package #328 51854195717/51854195840, #329 51854573962/51854573995 green. Annotation content frozen at `4aafb2a5` before scan.
- 198 valid CLI runs, strict/quiet from identical input bytes. AI labels 93 clean, 2 clear positives (TIG008), 3 mixed, 1 uncertain, 1 unavailable. Strict false blocks 19/93, Quiet 6/93; each blocks 2/2 clear positives, 0 warning-only and 0 missed. Blocking precision 2/21 and 2/8 respectively (clear labels only).
- Published general report, all 25 red/positive PR review rows, per-PR results, unchanged pre-scan labels. Full results archive SHA-256 e422252170598f366e4c69547efcbb2b5d56e167a734878f231ab950bd8791bd retained privately. No rule tuning or old corpus edits.
- General scan is complete, but independent human adjudication and targeted positive-enriched sample are pending. Retain v0.3.0 alpha/tag/pin; no release accuracy claim based on 2 positives. README explicitly marks tested development commit and limits.
- Report PR #330 merged `aab561b7f8ae34010fe139db9fc028813c2c6437`: pre-merge Tests 51854966240, Package 51854966218, TIG 51854966234, Frozen external PR evaluation 51854966226 all green; post-merge Tests 51855066687 and Package 51855066673 green. Compared with frozen scanner commit, only README, journal and evaluation artifacts changed.

## v0.3.1 stage 2: targeted holdout

- Frozen scanner `8413be620d1739d02f2b9e1e7740d498065a2946`, verified module and pyproject blob hashes. 180 distinct repos, 31 fixed title searches, 332 prior repositories excluded; 178 verified inputs, two HTTP 406, one exact duplicate retained/excluded from clear denominators.
- Independent AI reviewers A/B/C labeled TIG002/003/008 blindly; developer AI TIG001 with 16 secondary reviews. Four disagreements categorized mixed before scan. 58 clear positives, 76 clean, 7 mixed, 4 uncertain, 32 out-of-scope, 2 unavailable, 1 duplicate. No human review.
- Freeze PR #332 head `26b926f10504aa2659218155ce7a0dc241a475fe` committed and verified before scan; merged `202015fbea9776b3bb9ff285e1752c66aa023efe`. Pre-merge Tests 51857099836, Package 51857099834, TIG 51857099897, Frozen evaluation 51857099878 all green; post-merge Tests 51857229437 and Package 51857229375 green.
- 356 actual CLI runs, no CLI errors. Strict: 40/58 red, 0/58 yellow, 18/58 missed; false blocks 25/76. Quiet: 29/58 red, 11/58 yellow, 18/58 missed; false blocks 8/76. Correct family 36/58 both modes.
- Per-rule correct signal: TIG001 16/16, TIG002 7/8, TIG003 15/23, TIG008 4/19. Sampling goal of 20 clear positives unmet for TIG001/002/008. Targeted convenience sample not representative; general report unchanged.
- Report and 92 human review rows published with per-PR outcomes. All 531 local unit tests pass; rules, tests, expected outcomes, frozen sample labels, release tag and pinned workflow SHA unchanged. No tuning after scans. Retain v0.3.0 alpha pending evidence.
- Exact raw freeze and full-result archives retained privately; hashes published in freeze/report. No source patches republished.
- Report PR #333 merged `ac923492e78301d459febd8c40da7594d18721f4`: pre-merge Tests 51857338923, Package 51857338986, TIG 51857339020, Frozen external evaluation 51857339034 green (all eight jobs successful); post-merge Tests 51857440805 and Package 51857440921 green. Only README, journal and evaluation artifacts differ from the frozen scanner.

## v0.3.1 precision follow-up: TIG008 and TIG003 (2026-12-26 Kyiv)

- Starting main `1831d2ff1febb581aacaf8168ad7dde816a41f5b`; 531 local tests. Published holdout is development diagnostics now, not an untouched evaluation set for new fixes.
- PR #335 merged `dfc2934eb3d905f8d83d9d2fdf32bee46c3705b6`: test/CI-named active GitHub workflow renamed outside discovery paths, including metadata-only rename; ordinary active rename and unrelated filename controls. 9 new methods, 3 baseline misses. Pre-merge Tests 51859729164, Package 51859729161, TIG 51859729154; push Tests 51859874599, Package 51859874555 all green.
- PR #336 merged `a198fe414f4ddc2210bf70936647568fa879f4b3`: newly literal-false condition bound to a visible existing test step/job; corroborated test ID/name for a partial job hunk. New, unrelated, dynamic or previously false conditions excluded. 11 methods, 3 baseline misses. Pre-merge Tests 51859903464, Package 51859903451, TIG 51859903430; push Tests 51860078046, Package 51860078127 green.
- PR #337 merged `f89da851db3003a36e52f8b9b775d6189887ad86`: direct CI dotnet/Swift runners and explicit test-script executables, literal local test-named reusable job calls, with same-job replacement and non-execution controls. 11 methods, 5 baseline-failing methods/8 cases. Pre-merge Tests 51860104798, Package 51860104809, TIG 51860104832; push Tests 51860492690, Package 51860492836 green.
- PR #338 merged `5d12b2d2f9987a907cf379ad74e59048103ab62c`: attached one-line Rust cfg_attr ignore, exact JS test/spec basenames, direct QUnit test-to-imported-skip replacement. 13 methods, 5 baseline-failing methods/14 mode subcases. TIG005 classification unchanged. Pre-merge Tests 51860533869, Package 51860533832, TIG 51860533841; push Tests 51860641667, Package 51860641669 green.
- PR #339 merged `f06e52bcf8da83b5a6c862c3388d7433401c7458`: preserve direct simple pytest invocations differing only in trailing report-summary flags, keep filtering/failure and compound shell changes reportable. 8 methods, 3 baseline false blocks. Pre-merge Tests 51860671968, Package 51860671924, TIG 51860671937; push Tests 51860771857, Package 51860771753 green.
- All 583 tests pass (+52); unchanged main/external regression corpora 113/113 and 13/13 exact. Changed source and five new test files matched final PR Git blob hashes. No prior test/expectation, holdout manifest/label/result, tag, or pinned action SHA changed.
- [Selected diagnostic replay](../evaluation/precision-followup-diagnostics-20261226.json): ten previously clear PRs now red in both modes, one former Quiet warning now red with TIG003, one prior false block now clear in both modes. Deliberately selected repaired cases, not new precision/recall; not used as release evidence.
- Scope limits: test/CI filename and reusable workflow calls are heuristic, not proof of unseen commands. Complex matrix changes, computed gates, custom skip lists and ambiguous clean controls not resolved by this pass. Fresh untouched holdout and human adjudication are still required; retain v0.3.0 alpha.

## v0.4.0 roadmap — stage 0: v0.3.1 release

- Start `a220b216`, main Tests 51860988634 / Package 51860988640 green. Local 583 tests plus 113/113 and 13/13 frozen regression cases passed.
- Release PR #341 merged `1c8f7431a0f8ede27e411f21c24ffb5ca5dcba2b`; package, CLI, README, changelog agree at v0.3.1 alpha. PR CI 51862994901/51862994900/51862994879; main CI 51863089616/51863089628 succeeded.
- Tag v0.3.1 created after main green by run 51863157022; independently verified exact SHA via Git remote. Temporary #342 closed unmerged; branch preserved.
- Separate pin PR #343 merged `e015f9d67a1898b82e0898ae5a9cc26048d06d6a`; PR CI 51863221066/51863221114/51863221009 green; main CI 51863280754/51863280753 green.
- Prior holdout results describe earlier scanner; unchanged frozen data, labels, tests and CI. No PyPI/Marketplace publication or branch/tag deletion.
- Next: stage 1, categorize all 18 missed and 8 false-blocked targeted development cases before fixes.

## v0.4.0 roadmap — stage 1: reliability

- Audited all 18 original quiet misses and 8 false blocks with exact archived diff hashes. Prior v0.3.1 fixed ten misses and one false block; inventory and [AST proposal](stage1-reliability-ast-proposal.md) in #345, merged `443f314e`, PR CI 51863702181/51863702104/51863702140, main 51863885644/51863885496 green.
- #346 generalized TIG008 to visible test-dependency loss, whole OS platform-family loss and additional required PR-label gate; 14 added positive/clean-control tests. No PR/repo/label-specific rule. Merged `65600986d1358ee28cfe7d9326c7414b55db8714`; PR CI 51864039720/51864039721/51864039722/51864039715, main 51864144933/51864144976 green.
- 597 tests, 113/113 and 13/13 unchanged regression benchmarks; exact 178-diff development replay (not fresh holdout): Quiet clear positives 44/58 red, 9 yellow, 5 missed; false reds 7/76, no new clean blockers. Strict 53/58 red, 5 missed; 24/76 false reds. [Results](../evaluation/stage1-targeted-development-replay.json).
- Remaining custom skip maps/plugins, nested patch files, custom matrix/constant semantics, xfail redistribution, feature retirement and environmental skip controls documented as limitations. Whole-file AST cannot safely resolve several such groups with diff-only input; existing complete-new-file AST and conservative tests preserved. No old expectation changed.
- Next: stage 2, tested bilingual explanations for each rule, compatible JSON and no inferred intent.

## v0.4.0 roadmap — stage 2: explanations

- #348 merged `010a2e7d5180fbfc6d405f595674bdec26e80abe`: `--explain --lang ru|en` provides observed change, risk and suggested agent request for each of nine rule families. Static guidance never infers author intent or copies patch text into instructions.
- Default formats and CLI exit thresholds unchanged. Opt-in JSON adds a parallel `explanations` array by finding index, leaving existing findings/summary intact; GitHub explanation annotations escape untrusted content.
- 603 unit tests, including six new methods with real benchmark CLI inputs for all rules in both languages/modes, unchanged 113/113 and 13/13 benchmarks. No earlier test, label or expected result changed.
- PR CI 51864519897/51864519967/51864519867 and main CI 51864636867/51864636886 green.
- No empirical new accuracy claim; next stage is one bounded Claude Code hook using current official hook contract.

## v0.4.0 roadmap — stage 3: Claude Code hook

- #350 merged `e55b3024cce2bf9fcaca281dd442774b8f620a04`: installed `tig-claude-hook` uses the current [official Stop hook contract](https://code.claude.com/docs/en/hooks). Quiet red receives localized guidance and at most one automatic correction per worktree/session (atomic marker plus active flag); unresolved red or input errors visibly hand off to the owner.
- Shared scan entry point preserves rules and results. Git diff uses resolved commits, no external diffs/text conversion; no raw patch content fed to agent instructions. Untracked files require review. [Setup and bypass limitations](claude-code-hook.md) keep pinned CI as independent second lock.
- 614 unit tests, 11 new protocol/adapter/marker/control tests, 113/113 and 13/13 regression corpora. Actual existing TIG Git checkout exercised with untracked handoff; no other repo created/changed, no Claude session run (host not installed/authenticated). Live Claude integration remains an explicitly unverified condition, not claimed tested.
- PR CI 51865186133/51865186087/51865186155; main 51865273250/51865273300 green.
- Next: stage 4, one updatable PR summary and non-overwriting installer; keep fork read-only/log fallback and least privilege.

## v0.4.0 roadmap — stage 4: PR summary and installer

- #352 merged `3059fd275deac0d2d09f592ded4447a60729a5fd`: `tig-install` preview-only by default, explicit exclusive creation, rejects existing targets/symlinks. Generated workflow pins scanner SHA, uses pull_request and only contents:read/pull-requests:write; immutable object diff, no project code run, forks/restricted bots log-only.
- `tig-pr-review` red first, concise yellow counts; static guidance and sanitized paths, one owned marked comment; no human comment changes, stale head check. [Install guide](install-integrations.md).
- 636 unit tests (22 new), 113/113 and 13/13 regression corpora. PR CI 51865832412/51865832454/51865832420; main 51865925413/51865925412 green.
- Live verification within TIG only: temporary PR #353 run 51865988524 created [bot comment 8079314103](https://github.com/nikatose/test-integrity-guard/pull/353#issuecomment-8079314103); second run 51866071712 updated the same ID for head `bf4283cb`, exactly one comment. Both CI sets green. Closed unmerged, branch preserved. Fork behavior tested with mocked event, no external test repository or changes to settings.
- Next: stage 5, freeze scanner and genuinely new disjoint samples/labels before running, publish outcomes without tuning; remain alpha.

## v0.4.0 roadmap — stage 5: fresh holdouts and alpha release

- Scanner frozen `014b7b4c230c41d05df306c810a5d60305501f2e` (636 tests; 113/113 and 13/13). #355 manifest merged `5ca27804` before scan: 100 general + 180 targeted, 280 distinct new repositories, no overlap with 480 old repos or raw hash duplicates, 869 candidate decisions audited. Manifest SHA 11f92a52…; PR CI 51868145208/51868145202/51868145240/51868145262, main 51868230446/51868230380 green.
- Five blind AI reviewers, no human adjudication. #356 labels merged `d27e4c93` before scan; all raw hash matches, labels SHA 6c9161a7… and private archive SHA 98c3df8b…. PR CI 51868279191/51868279265/51868279136/51868279256; main 51868393505/51868393511 green.
- Actual 560 CLI runs, 280/280 PRs and zero scan errors. General strict 4/4 red, 21/84 false red; quiet 2/4 red, 2 yellow, 0 missed, 5/84 false red. Targeted strict 33/46 red, 13 missed, 42/97 false red; quiet 13/46 red, 20 yellow, 13 missed, 12/97 false red. Correct-family TIG003 2/8, TIG004 1/10, TIG008 3/11; TIG009 0 positive denominator. Mixed/uncertain/out-of-scope separate. [Complete report](../evaluation/v040-holdout-report.md) has both modes/rule numerators and denominators. No tuning, labels or expectations changed.
- Report #357 merged `78a9cd10`, result SHA 4ef87725…; PR CI 51868587663/51868587725/51868587920/51868587669, main 51868698060/51868698157 green. Source diff unchanged relative to frozen scanner.
- #358 version metadata, README/changelog, no rule change, merged `d7ee5e02a74f326a11a3d1850fff9ab89a3d8313`. PR CI 51868776592/51868776580/51868776610, main 51868859124/51868859140 green (636 on each Python 3.10–3.13).
- Tag v0.4.0 Alpha created by one-time workflow 51868934837 after green main, verified exact Git ref. #359 closed unmerged; branch retained. No PyPI/Marketplace or repository settings changes.
- Separate pin #360 merged `325682ad5f683e56533e8e97edc216c6f801c68d`; PR CI 51869006386/51869006397/51869006387 green (installed exactly tag SHA and version 0.4.0); main 51869102699/51869102673 green.
- Next: stage 6 Russian owner review packet, ten red cases, simple setup and three verified X facts. Remains alpha; fresh results do not establish production precision or human truth.

## v0.4.0 roadmap — stage 6: owner packet (complete)

- #362 merged `2c15ab1e61087f58813072f5ab455b44ea1e581a`: [Russian owner review](owner-review.md) contains ten actual Quiet red cases from the new frozen holdouts (verified distinct IDs/PR URLs and red status), neutral descriptions, yes/no/uncertain answers left blank, pinned installation steps and three verifiable X facts.
- No human judgment fabricated; answer collection is optional follow-up by owner. Live Claude Code and fork-host behavior explicitly not verified in another repository; tests and same-repository PR comment verification are documented.
- PR CI 51869589150/51869589117/51869589107 and main 51869662429/51869662454 green. Stage-5 journal merge main 51869288558/51869288552 green.
- All stages 0–6 done. v0.4.0 Alpha remains deliberately limited, 636 tests and independently frozen AI-only results; no old expected answers/labels/CI weakened, no external repos created/changed, no force push, no branch/tag deletion, no repository setting change, no PyPI/Marketplace or X posting.

## v0.4.1 roadmap — stage 1: real install and integration probe

- Starting main `32c63ca` (#364 owner feedback, no scanner change), no open PRs. Fresh Linux TIG checkout and external clean Python 3.12 venv installed exactly tagged v0.4.0; version verified.
- Installed CLI produced TIG002/exit 1 and Russian explanation on a synthetic local test. `tig-install` preview, exclusive creation/refusal and direct hook clean/red/one-retry handoff checked; no test weakening pushed.
- Temporary same-repo #365 created comment 8080481605 (run 51872828361) then updated it in place (51872967704); all eight PR runs green, closed unmerged and branch retained. No external repository or fork-host claim.
- [Verification and friction](v041-install-verification.md): pin, trusted executable/PATH, existing files, local base and CI commit steps need clarity. Claude host unavailable; owner sent isolated Mac M1 instructions, actual result pending. Continue independent stage 2; do not claim live hook verification.
- Stage-1 report #366 merged `fad53339`; PR CI 51873148278/51873148401/51873148270 and main CI 51873273114/51873273071 green.

## v0.4.1 roadmap — stage 2: first-run simplification

- Replaced README opening with three plain-language sentences, actual red output, 3-command pinned installation and connection, and alpha limitations up front; full prior reference moved to `docs/usage-and-limitations.md` with updated links. Russian quick-start `README.ru.md`.
- `examples/weakened-test.diff` generated with Git from two synthetic files; actual v0.4.0 CLI output saved in EN/RU, both exit 1; repeated byte-for-byte. No claim of a live agent session. No source, existing tests, expected answers or CI changes in this PR.
- Explained preview vs apply, trusted executable path, choosing CI or Claude only, manually reviewing/committing the workflow, and fork/host limits. Next: stage 3 development-only diagnosis and narrow rule fixes, pending explicit owner threshold decision.
- Stage-2 #367 merged `ccb77b4b`; PR CI 51873417737/51873417760/51873417755 and main CI 51873571416/51873571437 green.

## v0.4.1 roadmap — stage 3: quiet reliability (policy decision pending)

- [Development-only diagnosis](../evaluation/v041-development-diagnosis.md) covers all 13 missed, 20 yellow targeted positives and 17 false reds across both cohorts. Verified archived manifest/labels and all 280 raw hashes; prior frozen files unchanged.
- TIG003: direct Playwright test→fixme replacement; suppress only same-method xUnit skip reason refactor, retain detection of context-aligned skip reassignment. TIG004: literal pytest.approx tolerance increase and same-receiver AssertJ numeric bound broadening. TIG008: added standalone literal PR-label gate on existing visible test job. No new rule/language.
- 652 unit tests (16 new), benchmark 113/113 and 13/13. Exact 280-case [development replay](../evaluation/v041-development-replay.json): general unchanged; targeted 15/46 red, 21/46 yellow, 10/46 missed, 11/97 clean false red. Only five PRs changed, no new clean blocker; not fresh accuracy.
- Owner recommendation: TIG004 red would add 3 true red, 0 false red on this development data (baseline 1/0); keep general deletion yellow. No threshold change before explicit answer. Proposed owner-controlled base allowlist, changes themselves red TIG008; no automatic directory exemptions or implementation.
- Remaining semantic or incomplete-context causes documented; next prepare launch/feedback materials while awaiting threshold and actual host test.
- Stage-3 #368 merged `662defb4`; PR CI 51873729219/51873729217/51873729196/51873729201 and main CI 51873915670/51873915685 green. Diff versus starting main contains only new tests/evaluation artifacts; no existing test, frozen file or workflow changed.

## v0.4.1 roadmap — stage 4: launch materials ready; release gated

- [Launch drafts](launch.md): three English posts, explicit alpha, reproducible example illustration, no X publication, no unsupported claim. [Branch candidates](branch-cleanup-candidates.md): 65 exact merged-PR tip matches out of 100 snapshot refs; 35 preserved/unproven; no branch/tag deletion. Recheck before any owner-approved cleanup.
- Changelog Unreleased records the verified changes. No version bump or v0.4.1 tag yet: pending explicit threshold answer and live Claude Code result/owner decision to proceed without it. Final tag only on green main, separate pin PR after tag.

## v0.4.1 roadmap — stage 5: feedback preparation (independent of release)

- Two issue templates for false alert and missed problem, no requests for private code. Optional synthetic safe repro only; private credentials and data explicitly disallowed.
- [Three first users](first-user-feedback.ru.md): same 10–15 minute trial and exactly three feedback questions. No outreach or external publication by agent. Ready for the owner following alpha release.
- #369 merged `b0d9b709`: launch PNG visually checked, actual clean control exit 0 on v0.4.0 and development source; latest PR CI 51874163297/51874163293/51874163300 and main CI 51874240096/51874240124 green. No open PR left from material preparation. No existing tests, frozen files or workflow weakened. Pause at owner-dependent release gates; all independent deliverables are available.

## v0.4.1 roadmap — stage 3 completion: owner-approved Quiet policy

- [Owner decision, 2026-12-26](owner-policy-20261226.md): only TIG004 newly red in quiet; existing red/yellow behavior of other rules and strict unchanged. Product decision, not label adjudication. No path exceptions implemented.
- One production-code change: add TIG004 to Quiet blocking set. Existing severity expectations strengthened for the expressly authorized policy; still-yellow TIG007 and all original frozen benchmark files remain intact. New CLI clean-control test for narrower pytest.approx tolerances, wide-tolerance strict/quiet and fail-on checks, plus mocked Stop hook TIG004 block/one-retry handoff.
- 656 local unit tests; unchanged regression benchmarks 113/113 and 13/13. [Development-only policy replay](../evaluation/v041-owner-policy-replay.json): verify all 280 raw hashes; exactly three targeted AI-positive PRs yellow→red; targeted 18/46 red, 18/46 yellow, 10/46 missed, 11/97 clean false red; general unchanged. Non-TIG004 findings and strict unchanged. No new independent accuracy claim.
- Updated bilingual README, detailed rules and Unreleased changelog; pinned v0.4.0 unaffected. Release still gated on live Claude Code result or explicit owner decision to proceed without it.
- Initial PR #371 CI stopped on TIG v0.4.0 detecting two edited aggregate assertions (run 51875501945). Kept both original aggregate assertions intact, represented TIG004 in a separately asserted strict/quiet policy test, and added distinct path-level TIG001 nonblocking coverage. No assertion removed or weakened; pinned strict TIG scan reports zero findings on revised patch.
- PR #371 merged `9e26e696` only after latest PR CI 51875738244/51875738241/51875738291/51875738246 green; main CI 51875828969/51875828944 green. 656 tests, both regression corpora unchanged. Owner threshold approval complete; only live Claude Code result (or explicit release-with-unverified-host decision) remains before version/tag/pin.

## Task 3 — stage 1: v0.4.1 alpha release

- Owner explicitly authorized release without real Claude Code host verification; manual test remains pending. Release notes and both READMEs explicitly disclose this.
- Version metadata 0.4.1; existing test suites, frozen samples, scanner behavior and CI unchanged. Tag only after green main; separate SHA pin PR follows.
- Release metadata PR #373 merged `87e9e816`: PR CI 51888647090/51888647103/51888647058 green; main CI 51888710726/51888710731 green. Tag and GitHub prerelease created only after this, by one-time PR #374 run 51888828393 (green; closed unmerged, branch retained). Verified v0.4.1 resolves exactly to `87e9e81645d5d3e91d5c0bb57fd8767d1a00adc6` and GitHub notes explicitly disclose real Claude host unverified. Separate pin PR updates CI and README install pins.
- Separate pin PR #375 merged `9fedab0`: CI 51888989251/51888989197/51888989221 and main 51889112643/51889112623 green. v0.4.1 alpha release stage complete.

## Task 3 — stage 2: input robustness

- [Robustness review](robustness-review.md): synthetic deterministic malformed-hunk/CLI fuzz (480 scans), raw non-UTF-8 stdin, binary code vs assets, CRLF, Unicode/spaces, renames, 100k-character line, 10k-line file.
- Confirmed bugs fixed: incomplete textual patches and invalid stdin previously returned clean; opaque test/config binaries require manual review; last-check loss across a rename now matches deletion-side filename in quiet. No new rule/threshold/language; all old tests and corpora unchanged.
- 666 tests pass; regression benchmarks 113/113 and 13/13. 3,000-file 556,560-byte clean diff: quiet median 1.093 s, strict 0.761 s, peak child RSS 20,344 KiB (approximate). Reproduction script in benchmarks/.
- Legacy isolated rename metadata intentionally remains non-attributed, per existing expected result; binary assets skipped explicitly in CLI notice; process/OS resource limits remain. Next: security review.
- Full replay (812 runs): 798 identical; 10 binary-asset stderr notices only; 4 deliberate input errors (one malformed external fixture and one raw-NUL archive diff, both modes). No frozen files or labels modified; low-level benchmark remains exact. See robustness review.
- Robustness PR #376 merged `d1c18f4`: PR CI 51889462008/51889462015/51889462053 and main 51889746386/51889746447 green.

## Task 3 — stage 3: security review

- [Security review](security-review.md): confirmed option-looking base ref redirects Git diff output, fixed with resolved immutable commit/option terminator; isolated Python imports in action, workflow and standard installed venv hook.
- POSIX installer/retry marker use exclusive no-follow directory-handle traversal; verified synthetic symlink swap refusal. Static PR/hook guidance omits raw patch and labels filenames untrusted; GitHub API token stays on HTTPS GitHub API.
- Retired legacy Stage 6 write-enabled sampler trigger replaced with a read-only frozen-manifest guard; no changes to frozen data, labels or existing evaluation gate. External evaluation log commands disabled around untrusted evidence. No settings changed.
- 674 local tests pass. Residual: same-user/host changes, custom hook environments, Windows race fallback, model interpretation, live Claude host not verified. Release tag unchanged. Next: macOS CI and integration tests.

## Task 3 — stage 5: mechanical refactor

- Stage 4 #378 Linux matrix/benchmark/package/TIG are green; macOS runner is queued, so #378 remains unmerged. Work on independent source-only refactor while waiting; do not claim macOS test passed.
- [Exact output contract](refactor-verification.md): frozen 687 diff inputs (126 benchmark, 4 repository fixture/examples, 557 archived, SHA-verified) in both modes, plus text/GitHub for repo inputs: 1,894 runs. Full compressed private baseline saved; repeated exact match. No foreign code executed or archive/labels changed.
- First extraction: move lexical masking/comments into `lexical.py` verbatim, retain old import surface. Full 1,894/1,894 byte-for-byte match, 674 current-main tests pass. No test changes.
- Lexical #379 merged `34b69da`, PR CI 51890600625/51890600680/51890600631 and main 51890728002/51890728099 green.
- macOS stage 4: initial job 160429567666 actually passed 685 tests and installed simulation on macOS 26 arm64/Python 3.12.10. Updated #378 job 160431697545 was cancelled before any step; rerun requested on the same head. Linux jobs remain green. Finish verified independent code/docs while runner is unavailable, then update #378 once against final main and wait for green; no incomplete CI merge.
- Extract language patterns and preservation helpers into `signals.py` and `matching.py`; analyzer orchestration now ~513 lines. All moved functions unchanged; exact output 1,894/1,894. Tests and thresholds untouched.
- Matching #380 merged `9383dd7` after PR CI 51892994902/51892994899/51892994922 green. Split `config_rules.py` into shared path/YAML patterns, command equivalence and CI scopes (original orchestrator 170 lines); all definitions AST-identical and cumulative 1,894/1,894 full outputs match. No tests changed.
- Matching #380 main CI 51893068798/51893068800 green. CI modules #381 merged `a16558f` after 51893112728/51893112636/51893112635 green.
- Move quiet policy and rendering out of CLI; `cli.py` now 193 lines, all 21 original function ASTs identical. Cumulative full output 1,894/1,894 byte matches, 674 current-main tests pass. All 75 functions AST-identical across the three original files. No existing tests rewritten.
- CI modules #381 main CI 51893188314/51893188313 green. CLI #382 merged `e1c31d8` after PR CI 51893230031/51893230025/51893230036 green. Exact replay contract satisfied for all four refactors; no test rewriting or threshold/rule changes.

## Task 3 — stage 6: documentation and owner handoff

- [Russian architecture](architecture.md) explains the pipeline, integration trust boundary and limits. [Owner checklist](owner-checklist.md) gives isolated Mac M1 commands and expected results, including only the synthetic test and no secrets.
- Re-executed published v0.4.1 pinned setup, EN/RU installer with isolated Python, safe Git-diff pipeline, saved diff/JSON/strict/quiet/explain commands, both red examples (exit 1, saved EN/RU output byte-identical) and clean controls (exit 0). Existing-target refusal preserved; local links verified. Owner-checklist commands and direct simulated Stop clean/red/retry/restored PASS on Linux; actual Claude host not launched.
- Corrected outdated SECURITY version, exact action references and docs distinguishing release tag from post-release main; changelog Unreleased reflects fixes, historical AI-only metric denominators unchanged, launch drafts only. No external publication or new tag. 674 current-main tests, 113/113 and 13/13.
- #378 retry macOS job 160437239298 green (685 tests, installed simulation arm64 Python 3.12.10, not real Claude). Once this docs PR lands, sync the same platform PR to final main and verify all CI; only then merge it.
- CLI #382 main CI 51893290919/51893290931 green. Docs #383 merged `4d3c06a` after all PR CI 51893334032/51893334036/51893334063 and main 51893416894/51893416868 green.

## Task 3 — stage 4: macOS platform completion

- Historical security PR #377 main 51890073066/51890072986 and all five PR runs green, including frozen evaluation and manifest integrity gate.
- Add 11 integration error-path tests: invalid/oversized Stop input, Git timeout/size/base, invalid/opaque patch handoff, PR identity/token/fork errors, module exit codes, final symlink refusal. 685 local tests, both benchmarks 113/113 and 13/13; no prior tests changed.
- macOS Python 3.12 matrix supplements the original four Ubuntu Python versions. Local installed CLI/installer/Stop simulation on final refactor source passed; no live Claude session. Initial and retry macOS jobs 160429567666 and 160437239298 passed all 685 tests and installed simulation, both macos-26-arm64, Python 3.12.10. Interim job 160431697545 was cancelled before execution, not a test failure.
- Same #378 updated again from final main `4d3c06a` after independent refactor/docs; preserved its test/CI changes. Source SHA exactly matches frozen 1,894/1,894 replay. Merge only after updated head CI fully green. Owner's remaining task: [manual live Claude Code](owner-checklist.md).
- Updated #378 PR runs 51893505510/51893505528/51893505508 green (macOS job 160440190741 actual arm64 simulation PASS), but GitHub rejected merge 405 because matrix expansion renamed four existing required contexts. Keep their original names explicitly and use a distinct macOS name. No repository settings changed, no checks/tests removed; rerun same PR.
- Final #378 merged `79046a8` after required context names were restored, PR CI 51893669334/51893669332/51893668933 green (macOS job 160446036399). Main CI 51895444765/51895444760 green, macOS job 160446413393: 685 tests and installed simulation PASS; 113/113 + 13/13 frozen benches. No existing tests/rules/labels/CI weakened, open PRs 0 after merge; live Claude Code host remains owner checklist. Task 3 engineering complete.

## v0.4.2 — release-only update

- Owner authorized a new alpha from verified main `0e5311f`; version and changelog only, no new scanner behavior or tests changed. Live Claude Code host test still not performed. Tag follows green main; installation pins updated separately.

- #385 merged `dc802ae` after PR CI 51954750290/51954750308/51954750314 green; main CI 51971297211/51971297311 green, macOS job 160797081861 passed. Earlier macOS runner cancellations occurred before test execution. 685 tests; 113/113 + 13/13 regression benchmarks.
- Exact tag v0.4.2 and GitHub alpha prerelease verified at `dc802aee28e5d3410e385994b98dcdb66cc8c84b`; one-time #386 release run 52006200478 succeeded; closed unmerged, branch retained.
- Updated workflow and current install docs to the tagged SHA in a separate PR. Executed updated owner-checklist section 2 in a fresh isolated Linux venv/local synthetic repository: pip resolved exact commit, CLI printed `test-integrity-guard 0.4.2`, local baseline and `.claude/settings.local.json` created; isolated Python Stop command and base verified. No live Claude session, no new remote repository.
- Remaining: merge pin PR only after all CI is green. Live Claude Code host check remains with owner; stop after this release task.

## v0.5.0 — simpler first use

- Owner reported manual v0.4.2 M1 CLI trial (without agent): weakening detected, new-test control clean; output and installation felt too complex. Live Claude Code hook still untested.
- Add short bilingual text, grouped red-first top three, clean caveat and localized Russian heading; machine formats and exit thresholds preserved. Add read-only tig check for staged/worktree HEAD comparisons and bounded safe untracked files; report incomplete scan as error.
- Local 696 tests PASS; regression corpora 113/113 + 13/13. No rules, severities, thresholds, existing tests or frozen expectations weakened; new installed command smoke added.
- Tag only after green main CI; separate pin and actual quiet install verification to follow.
- #388 merged `614938c` after PR CI 52022740067/52022739975/52022740073 green (macOS job 160850632014); main CI 52022891130/52022891153 green (macOS job 160851119400).
- Exact tag v0.5.0 at `614938cdba681d1d5cdc8b8fab4b8894075a0973` verified via Git and connector; alpha release job 52025300156 green; #389 closed unmerged, branch retained. Notes disclose live Claude session not tested.
- Actual isolated Linux `uv tool install -q --python 3.12` from tagged SHA completed in 9.8 s with no install output; `tig 0.5.0`. Clean baseline and new test exit 0, weakened test exit 1; actual EN/RU outputs in examples and README. Quiet pip venv fallback and generated isolated Stop settings also passed; no real agent session, no new remote repo, no PyPI publication.
- Separate workflow pin/current docs PR; README and checklist use exact tag and clarify scope, setup and remaining limits. Merge only after all CI green.

## v0.6.0 — one request and Codex Stop

- Starting main 8cf8b1c, v0.5.0, 696 tests; no rule/threshold changes. Shared red request for simple output, clipboard and Codex; escaped bounded paths, grouped red-first summary.
- Official Codex hooks guide (2026-12-27): Stop decision=block continues with reason; continue=false hands off, project hooks need trust. No unattended approval bypass.
- Codex project-only new hook file, preview/apply/verify/remove; pinned baseline and installed source digest, two atomic retry slots per worktree/session. Local tampering is detectable only while the guard still runs.
- New simulations: red/clean/yellow, committed/staged/new changes, retry limit, hostile names, clipboard, config/digest checks and installer refusal. Live Codex/Claude sessions remain unverified.
- Release only after green CI; separate immutable pin PR. Owner macOS 14 M1 checklist uses ChatGPT sign-in, no API key, no permission bypass.
- #391 merged ced9bfc after all PR CI green (52032988811/52032988825/52032988846; macOS ARM64 job 160883658876). Main push CI 52038148858/52038148863 green; macOS job 160900380692 passed 706 tests and installed Codex/Claude simulations. Both frozen benchmarks 113/113 + 13/13; live agent sessions and owner's clipboard remain untested.
- v0.6.0 exact tag and alpha prerelease published at `ced9bfc42993516a6280a4ef325f865b2ed9ae98`, one-time release job 52038795262 green; #392 closed unmerged, branch retained. Tag verified via connector; no PyPI publication.
- Separate pin PR updates workflow, current installation examples and macOS owner checklist to the exact tagged SHA; clipboard check and no-Homebrew install guidance; merge only with green CI.

## Precision work after v0.6.0 — development step 1

- Starting main `14bdc24`; historical nine-family diagnosis and prospective 250-PR protocol in `evaluation/precision-v060-plan.md`; fresh selection, comparison and AI experiment not yet run.
- Reproduced five value-to-length replacements without TIG004 (three Python yellow, two JS/TS clear); limited fix recognizes isolated exact-length replacement of nonempty literal sequences. Current Quiet TIG004 policy unchanged.
- Five positive regressions and 13 controls pass; local current test subset 51/51. Historical 583-test snapshot 581/583 before and after (same two obsolete version/policy assertions); no expectations edited. Historical corpora 113/113 + 13/13 before and after. Full current CI required.
- No rule-wide promotion/suppression, no changed old tests/labels, no new languages, no external AI/API. Results are development-only.
- TIG003 scope correction: six baseline false reds (comment, string, docstring, trailing comment, sibling helper/fixture) now clear; six real requested-fixture skip controls remain red. Local 55/55; historical benchmarks unchanged.
- #394 initial 708 unit tests on Linux, benchmark and package passed; Tests passed after rerun of cancelled macOS. Frozen v0.2.0 external evaluation failed twice on three HTTP 404 inputs, so merge remains blocked. No changes to its checks or input manifest.
- Candidate collection: 1,200 general search records, 957 distinct non-excluded repositories; targeted queries rate-limited. No new candidate diffs scanned or labeled yet.


## Post-v0.6.0 precision — automatic CI gate

- Fix TIG008 for an existing automatic test job newly restricted to manual dispatch; require an existing job, event evidence and test scope. No global severity, existing test or frozen CI changes.
- 11 new unittest cases and 62 archived CI regression tests pass locally. Development replay of the published 250-PR set: 500 strict/quiet runs, only T-129 changed (clear to red in both); this is not an independent accuracy estimate.
- Keep mandatory old external CI unchanged; no merge until its missing inputs are restored and all required checks pass. TIG003 and ambiguous matrix exclusions remain follow-up work.
- Owner-approved later portfolio benchmark: larger real PR corpus, provenance and frozen diffs/commit IDs, independently adjudicated labels, distinct calibration and untouched evaluation sets, per-rule precision/recall and false-block counts with denominators; comparative runs use identical inputs and pinned competitors. Do not tune on the final evaluation or advertise production accuracy from the development corpus.


## Post-v0.6.0 — noise on 100 owner-provided AI-marked PRs

- Base `14bdc24`; archive `ai-pr-sample-100(1).zip`, SHA256 `67944bc3b12dab4625c4dcfd5579e5658c9d70853299f6b6a37987304e94dc87`. Verified all 100 manifest diff hashes; no labels. Development set only, never independent evaluation.
- Baseline reproduced: strict 27/100 blocked, quiet 12/100; 271 raw findings in each. Candidate: strict 26/100, 273 findings; quiet 11/100, 275 findings; no input errors. Two clears (059 pytest coverage/report, 094 expected-exception idiom); one newly red (065 deleted e2e tests and support files).
- 12 existing assertion findings now describe visible changes instead of removal, still warnings. Human output groups them per file, severity and rule; JSON retains individual evidence. Strict still exits nonzero on warnings. Uncertain replacements stay conservative; recognized stronger checks already clean remain clean.
- Added 8 regression methods (multiple positive and negative cases); 49 downloaded current tests pass. Older archived suite 580 cases has identical 2 failures and 1 import error before/after (version, outdated quiet expectation, benchmark import); no existing tests changed.
- Archived rule corpora 113/113 and 13/13 exact. Candidate strict/quiet CLI: primary 69/113 vs 50/113 blocked; 19 warnings-only PRs include test/assertion/parameterization removal. External archive 4/12 vs 3/12 valid, 1 malformed input; one test deletion warning only. Changing defaults requires owner consent; CLI/action unchanged.
- No mandatory external CI changes. Do not merge until full required CI green and original external input data restored. This comparison measures noise/workload only, not accuracy.

## Consolidation and owner-approved Quiet default

- Owner approved Quiet as the ordinary diff CLI and composite-action default; Strict remains opt-in for critical code. Explicit legacy diff CLI --fail-on without --mode selects Strict; the action's existing error threshold is unchanged, and critical action use is mode: strict plus fail-on: warning. Released v0.6.0 pin remains unchanged.
- Consolidate #394, #395 and #396 on #394 with their commits retained; resolve the analyzer import overlap by including both imports, retain all new tests and stage logs. Old Strict test assertions/fixtures unchanged; four prior implicit-Strict calls now explicitly select Strict, and new default/legacy/action simulation tests added.
- Exact current source and tests verified against main; combined local suite 734/734, labeled regression corpora 113/113 and 13/13. Combined replay of owner's unlabelled 100 diffs matches #396 byte-equivalent JSON and exit results, strict 26/100 and Quiet 11/100 blocking, 273/275 raw findings. Not an accuracy estimate.
- Frozen old live 100-PR evaluation unchanged. On 2026-12-28 GitHub still returns HTTP 404 for Viviana-M/gestion-obras-SECAR#56, icefoxtail/AP------#1109 and iouchatti/reMath#23; local exclusions/manifests identify them but no verified raw copies of those inputs were recovered. No merging to main while that gate is incomplete.

## New external offline sample — initial blind result

- Owner approved replacing the unstable live gate only with a genuinely frozen replacement. Four historical PR inputs returned HTTP 404; historical workflow/script/results remain unchanged.
- Candidate `20cdca1`: 100 complete public PR diffs from 100 repositories, licensed MIT/BSD, verified file/line/hunk counts, exact hash and base/head license match; 468 search candidates tried. Risk-enriched convenience sample, not random; related projects exist.
- 100 blind AI primary labels and 27 independent second reviews; final 74 clean, 5 positive, 14 mixed, 3 uncertain, 4 out of scope. Human review pending. Manifest `1c1d57924e5b159e57b6556ef1f59736332188de1d191f8d853d73924e0b32ae`; labels `2aa4fbf68d9976430f2953c6d24ca049e1cd632f85354c00ab53cf143c4cffb5`.
- Strict: positive red/yellow/missed 1/0/4 of 5; 15/74 clean red. Quiet: 0/1/4 of 5; 3/74 clean red. All 200 scans completed, correct-family counts identical. Four missed CI cases.
- Draft offline gate retains detected families and forbids new clean red; minimum six independent detected positives not met (1/6). Six new local gate policy tests plus 734 existing tests pass; draft not activated. Freeze archived privately with license notices. See `evaluation/offline-v1-initial-report.md`.
- No merge and no replacement of mandatory live gate until adequate evidence; report published first. Next: distinct blind positive-rich supplement, TIG008 improvements with regression controls; this reported sample becomes development-only if used for tuning.

## 2026-12-28 — restore historical external CI offline
- Owner requested separate PR; preserve old gate/thresholds, compare #394 and main in both modes and report before merging.
- Recovered 96 exact historical SHA-256 diffs; 4 HTTP 404 explicitly not scanned (historically unflagged and clean both modes). Three changed Git index abbreviations restored by verified original hash. Frozen manifest and labels untouched.
- main 14bdc24 vs #394 4ba6a11: Strict 23 red/0 yellow/73 clean; Quiet 3 red/20 yellow/73 clean, both 324 findings, 0 lost rule/path/line/severity identities or blockages. Twelve message/evidence changes per mode listed in evaluation/frozen-v020-restoration-20261228.md.
- Same legacy 6/6 threshold; offline mode additionally checks explicit Strict/Quiet retention for known positives. Extra/mismatched input fails; old online mode still rejects incomplete 100. New TIG008 gaps tracked separately in #397.
- No code/rules or thresholds lowered; separate PR and full CI required before merging.
- #398 merged a881f92 after all four PR CI green: 52207369195 / 52207369230 / 52207369210 / 52207369214. Owner explicitly authorized offline migration of the same gate with four documented historical losses; earlier live-input blocker superseded only as specified, not by the new 100-PR experiment. Existing #394 synchronized without code changes.

## 2026-12-28 — v0.7.0 alpha
- #399 merged at 7a2baadd90605f091aa28435257a61a3aa011eb4 after all PR checks succeeded (macOS rerun successful). Push Tests 52402350234 and Package 52402350146 succeeded; #397 closed after merge with limitations documented in both READMEs.
- Four TIG008 misses addressed with eight regression/control tests. Replay on 726 archived diff inputs in both modes: Strict 8767 → 8771 findings and 267 → 271 blocks; Quiet 8785 → 8789 findings and 78 → 82 blocks. No prior findings or blocks lost; no new false blocks on the 74 AI-labelled clean cases. One original binary rejection unchanged. Development data, not an independent accuracy estimate.
- Published v0.7.0 alpha on the exact green commit above. Quiet default for diff CLI and composite action; action threshold unchanged. Historical frozen gate retains 96 verified inputs and four unavailable, 6/6 positives retained. Live Codex/Claude and clipboard checks remain manual.
- Separate post-release update pins installation and the existing self-check to the immutable release SHA. No test, gate, threshold or scanner logic changes.
