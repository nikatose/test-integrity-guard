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
