# Fresh 250-PR precision assessment (2026-12-28)

**Result: no measured change between the two frozen scanners; release-quality accuracy is not established.** This is an AI-labeled convenience sample, not population-level production accuracy.

## Frozen inputs and method

- Main baseline: `14bdc24610c46e64780305c06e50c9f386886b85`; PR #394 candidate: `cb88d1ff7a7fd26be0d857a2df29f0a9d5655b89`. All 60 local source/package blob hashes matched GitHub.
- [Read-only collection run](https://github.com/nikatose/test-integrity-guard/actions/runs/52052348515) selected 100 general and 150 targeted PRs (250 distinct repositories), screening 547 candidate records. No TIG scan or label was used for selection.
- All raw SHA-256 and unified-diff hunk lengths verified; the first 12 are connector UTF-8 text with incomplete commit metadata, 238 REST bytes with base/head provenance. File/line counts were not independently reconciled against GitHub API for all PRs; full patch completeness not proven.
- Four AI primary reviewers independently labeled 250 cases, with 37 distinct PRs independently re-reviewed (45 secondary ratings, covering all initial positive/mixed/uncertain cases and control checks). Disagreements retained as mixed; scope-only notes reconciled before scan. No human labels. No production or human-review claim.
- General: 2 positive, 74 clean in scope, 19 out of scope, 4 mixed, 1 uncertain. Targeted: 4 positive, 113 clean in scope, 20 out of scope, 12 mixed, 1 uncertain. Targeted searches were not sufficiently positive-enriched; do not pool cohorts. No threshold chosen post hoc.
- Actual CLI ran each exact diff in both modes on both scanners (1000 invocations), 0 input errors. No PR code executed. All 500 baseline/candidate pairs had identical status and parsed output. Neither rules nor labels changed after scanning.
- Private frozen input archive SHA-256: `ec602e9b7114ce5a8b304d6b5f49916eb9df7c443613759b92903e4f2a677167`.
- Manifest SHA-256: `b3946286dad76495ba88b99c3d0073b78dc55d1adbf9ddba8d64df81ec67d849`. Annotation SHA-256: `9ec057839b2b9e8c8e197fa54aafb73482b452477e8ca2f00acf28ca8f36aa86`. Source verification SHA-256: `d76fc83d4f02eb231d9a408d6386bf57ea9f894fe69749885d1ac81601e71896`. All frozen before the run.

## Outcomes (identical for main and PR #394)

Each category is red/yellow/clear/input error. Strict treats every finding as red by exit code, even if finding severity is warning.

| Cohort | Mode | Positive | Clean | Out of scope | Mixed | Uncertain |
|---|---|---|---|---|---|---|
| general | strict | 2/0/0/0 | 17/0/57/0 | 0/0/19/0 | 3/0/1/0 | 0/0/1/0 |
| general | quiet | 1/1/0/0 | 2/15/57/0 | 0/0/19/0 | 0/3/1/0 | 0/0/1/0 |
| targeted | strict | 2/0/2/0 | 50/0/63/0 | 4/0/16/0 | 11/0/1/0 | 0/0/1/0 |
| targeted | quiet | 1/1/2/0 | 12/38/63/0 | 1/3/16/0 | 2/9/1/0 | 0/0/1/0 |

| Cohort / mode | Detected positives | Correct family | Red precision (positive vs clean) | Red recall | Clean false-block | All benign false-block | Clearly warranted red |
|---|---|---|---|---|---|---|---|
| general / strict | 2/2 (100.00%) | 2/2 (100.00%) | 2/19 (10.53%) | 2/2 (100.00%) | 17/74 (22.97%) | 17/93 (18.28%) | 2/2 (100.00%) |
| general / quiet | 2/2 (100.00%) | 2/2 (100.00%) | 1/3 (33.33%) | 1/2 (50.00%) | 2/74 (2.70%) | 2/93 (2.15%) | 1/2 (50.00%) |
| targeted / strict | 2/4 (50.00%) | 1/4 (25.00%) | 2/52 (3.85%) | 2/4 (50.00%) | 50/113 (44.25%) | 54/133 (40.60%) | 2/3 (66.67%) |
| targeted / quiet | 2/4 (50.00%) | 1/4 (25.00%) | 1/13 (7.69%) | 1/4 (25.00%) | 12/113 (10.62%) | 13/133 (9.77%) | 1/3 (33.33%) |

Intervals in machine-readable metrics are descriptive Wilson 95% intervals, not population inference (nonrandom sampling). For example, general Quiet clean false-block 2/74 has interval 0.74–9.33%; general detection 2/2 has interval 34.24–100%. Red precision ignores mixed/uncertain and out-of-scope, whose red counts are shown separately.

## Primary failure patterns

- General clean red: Strict 17/74, Quiet 2/74; both Quiet red cases involve TIG003. Strict clean red frequently TIG002 (14 PRs), TIG001 (4), TIG003 (2), TIG007 (1); overlapping families.
- Targeted clean red: Strict 50/113, Quiet 12/113. Quiet clean red families: TIG003 8, TIG001 3, TIG005 2, TIG002 1 (overlap). Targeted out-of-scope red: Strict 4/20, Quiet 1/20.
- Confirmed G-009: existing order/position synchronization and JSON cases lost, Quiet only warns. G-023: existing PAT tests can skip if field absent, both block.
- Confirmed T-013: locale navigation coverage shrinks, both block but TIG007 was not matched; T-051: default test execution skips slow cases, scanner reports other families rather than TIG003; Quiet only warns.
- Confirmed T-128: OS/Python matrix shrinks, both miss. Blocking judgment not unanimous (runner availability tradeoff). T-129: automatic PR build/test now manual-only, both miss; reviewers agree block warranted.
- No confirmed positives for TIG004, TIG005, TIG006 or TIG009; no inference for those rules. Not enough independent positives for any family. No evidence PR #394 improves this new sample.

## Human review and release gate

See [human review packet](precision-v060-holdout-250-human-review.md): every clear positive and every red PR (91 distinct cases), with direct PR links, AI evidence, modes and red finding origins. AI labels need owner validation; do not relabel this frozen evaluation after results. A future independently frozen sample needs actual positive-enrichment before improving rules.

The old frozen external CI remains unchanged and failed: Viviana-M/gestion-obras-SECAR#56, icefoxtail/AP------#1109 and iouchatti/reMath#23 returned 404 again on 2026-12-28. PR #394 remains open and unmerged. No releases, thresholds or rule changes in this assessment.
