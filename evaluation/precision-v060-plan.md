# Precision work after v0.6.0

This is a design and development record, **not a new measurement**. Starting main: `14bdc24610c46e64780305c06e50c9f386886b85`; released scanner v0.6.0: `ced9bfc42993516a6280a4ef325f865b2ed9ae98`. No global severity, thresholds, existing test expectations, or old evaluation artifacts may change in this phase without owner approval.

## Nine-family diagnosis

The denominators below are historical targeted v0.4.0 AI-labeled PRs, from [the frozen report](v040-holdout-report.md); they do not measure v0.6.0. "Caught" means correct-family red or yellow, not necessarily blocked. The [v0.4.1 replay](v041-development-diagnosis.md) reused the old data for development; it is not independent.

| Rule | Caught | Quiet red on clean | Main audit priority |
| --- | ---: | ---: | --- |
| TIG001 | 17/18 | 2/97 | Move identity, whole-file replacement and intentional feature retirement. |
| TIG002 | 8/10 | 0/97 | Indirect assertions and last meaningful check; avoid blanket promotions. |
| TIG003 | 2/8 | 5/97 | Existing coverage disabled vs new optional tests; scope, aliases and context. |
| TIG004 | 1/10 | 0/97 | Semantic narrowing of expected values; explicit, matched replacements only. |
| TIG005 | 1/1 | 2/97 | Newly added expected failures vs existing tests; sample is too small. |
| TIG006 | 1/1 | 1/97 | Focused runner examples vs real exclusivity; sample is too small. |
| TIG007 | 7/11 | 0/97 | Scalar data and indirect parameter sources; no blanket promotion. |
| TIG008 | 3/11 | 3/97 | CI job and step identity, cross-file configuration, execution vs coverage. |
| TIG009 | 0/0 | 1/97 | No positive evidence; exercise branch reachability and nested helpers. |

This is the initial audit of evidence, not a complete source-level review of all nine implementations. TIG004/003/008 are priorities; TIG009 needs actual positive evidence. No folder-based exemptions or arbitrary scoring changes.

## Development correction: equality to length

A nonempty expected sequence with explicit scalar values is replaced by a check of its exact length on the same bare receiver. Before correction, three Python examples were yellow TIG002; two JS/TS examples had no finding. The new isolated one-line replacement recognizer reports TIG004; under the existing Quiet policy that is red. Empty lists, changed counts or receivers, spread/dynamic elements, preserved checks and multiple edits in the same hunk are excluded. JS/TS accepts JSON-compatible literal arrays only. Without repository context the scanner cannot prove custom equality/length semantics or infer intent. No change to the default severity of any family.

The fixture suite contains five positives and 13 controls, written before the fix. All five failed recognition on the baseline; current local results are 5/5 TIG004 in Strict and red in Quiet, 13/13 controls with no TIG004/no Quiet red. Local available v0.6.0 test subset 51/51; older 583-test snapshot has the same two known version/policy expectation differences before and after (581/583; not current CI). Local replay of historical benchmark manifests: 113/113 and 13/13 exact before and after. These are synthetic regression and development results, not a fresh accuracy claim.

## Prospective 250-PR comparative evaluation

Extend [next-holdout-protocol.md](next-holdout-protocol.md). Freeze the exact scanner commits, competitor versions/settings, candidate pools, eligibility/order, PR identity and raw SHA-256 hashes, annotation rubric and final labels before running any tool. Record skips and reasons. Target 100 general distinct repositories using the existing time-stratified selection, plus 150 targeted in disjoint repositories (16 candidates for each of nine family search strata, +2 each for TIG003/004/008). Search strata are **not** true labels; accept clean, positive, mixed, uncertain and out-of-scope outcomes. Exclude all previously benchmarked PRs/repos and duplicate raw hashes. If target is infeasible, publish actual counts and reasons rather than replacing cases based on results. No foreign code execution in this phase.

A separate development set may be used for diagnosis; the 250-PR holdout is never used to choose, tune or suppress rules before its report. Labelers must not see tool output; prefer independent human review of all positives and red cases; record AI-only labels honestly and report any disagreements. Compare TIG baseline and frozen candidate on the same unmodified inputs, with fixed Strict and Quiet settings. Per cohort and family report red, yellow, missed, clean false red, clean yellow and clear with numerators/denominators; separate execution errors, mixed and uncertain labels. Report PR-level metrics separately from correct-family metrics. No claims from 0/0 or tiny counts.

Compare Gatekeep, Trustbut and Agent Guard only on documented comparable **static** capabilities. Pin versions/configuration and record supported languages, input/context available, exit/status semantics, eligibility and exclusions. Use a common safe input contract where feasible; other tools' dynamic reruns, mutation or project-aware checks are separate experiments, not zero scores or direct equivalents. Do not install/run unreviewed foreign scripts or execute PR source. If comparability/sandbox access is unavailable, mark not measured. Do not substitute published marketing metrics for head-to-head measurements.

AI experiment, initially design only: same fixed input and blind labels, compare deterministic TIG, AI-only and hybrid, record prompt/model/version, abstentions, disagreement, run-to-run variance, latency and cost if applicable. Separate experiment prompt from labeler instructions. Treat PR content as untrusted data. No paid API or sending user/private code to external services without express approval. An advisory AI layer cannot downgrade or override a deterministic red finding, and no AI integration enters the normal scanner until independently evaluated and approved. A hybrid that only adds advisory warnings cannot be credited with extra blocks. Report coverage, accuracy and operational failure separately.

Before release, repeat on a further untouched disjoint sample if the 250-PR results inform any later implementation. Aspirations (not achieved metrics): at least 95% correct-family detection and at most 2% Quiet clean false blocks on adequate independently reviewed data; report uncertainty and sample sizes. Owner review remains necessary. The 250 cases have **not yet been collected, frozen or scanned**; comparator and AI runs are not yet measured.

## Development correction: fixture skip attribution

The legacy fixture inference used any `@pytest.fixture` and any added `pytest.skip` text in a hunk to mark every function name in that hunk as skipping. This inferred false skips from comments, strings, and adjacent unrelated functions. The correction uses the existing lexical masks and restricts added skip-call attribution to the visible decorated fixture body. It still does not resolve arbitrary fixture imports, aliases, or dynamic dependencies. Six clean controls failed on baseline and pass after the fix; six actual requested-fixture skip controls remain blocking (including multiline headers and one-line bodies). Existing tests and thresholds unchanged. Local current subset: 55/55 tests; historical regression corpora still 113/113 and 13/13 exact; historical 583-test snapshot has the same two obsolete version/policy differences before and after.

## Collection checkpoint and CI limitation

Initial 12 monthly queries returned 1,200 candidate records (1,115 distinct repositories, 957 not on the 791-repository exclusion list). No raw candidates selected or scanned. The targeted search was interrupted by GitHub API secondary rate limits; do not treat candidate records as a sample. PR #394 initial Linux CI passed 708 tests; benchmarking and package jobs passed. macOS was initially cancelled, then Tests passed on rerun. Frozen v0.2.0 external live retrieval failed twice (runs 52045671006, jobs 160924559380 and 160934437426) because Viviana-M/gestion-obras-SECAR#56, icefoxtail/AP------#1109 and iouchatti/reMath#23 returned HTTP 404. The runner rejected incomplete data. No replacement, skipped case, relaxed gate, or merge is authorized. The old sample has no verified raw archive for these cases in the available workspace/Library. Resume evaluation when accessible or seek an explicitly approved, non-equivalent replacement protocol; do not silently treat missing cases as passed.
