# Next holdout general evaluation — frozen scanner

Status: completed general scan; provisional AI-only labels and pending human review. Not a production estimate or a release approval.

- Scanner: 8413be620d1739d02f2b9e1e7740d498065a2946 (CLI version test-integrity-guard 0.3.0, Python 3.12.16). All 12 source module Git blob hashes plus pyproject.toml matched the remote pinned commit before running.
- Input manifest: pre-scan PR #328, merged ceca943112f64b8b50a02d69f7986053c3d2e6f2.
- Frozen annotation: commit 4aafb2a5889cca028edd65d34f0c58f8c9a63e47 (PR #329; merged 1bdd9e27c42e8603c3441cd5b634679ceb2e2474). SHA-256 2d66369c6f27abfbada8de3b8c70dbcbca69fe62de52c4144df1a1e11728a187.
- Full raw CLI output JSON SHA-256: bf2df8ba65186b3077f6e4253b5b393a7f422cbf1bbd54d4b1950aba77e6c9af. Full payload retained privately; public results omit raw source evidence strings but retain every finding's rule, severity, path, line and message.
- Selected 100 distinct merged PRs, no overlap with 232 excluded repositories; 99 complete inputs, 1 unavailable (ID 055, HTTP 406). All 198 actual CLI invocations completed with valid JSON and exit 0 or 1. No scan on unavailable input.
- Pre-scan labels: 93 clean, 2 clear positive, 3 mixed, 1 uncertain, 1 unavailable. Both clear positives remove automatic CI test gates (TIG008). No clear positives of other rule families; no meaningful recall estimate for them.

## Primary outcomes (PR level)

| Metric | Strict | Quiet |
|---|---:|---:|
| Clear positives detected (red or yellow) | 2/2 (100.0%) | 2/2 (100.0%) |
| Clear positives matched to expected rule family | 2/2 (100.0%) | 2/2 (100.0%) |
| Clear positives red | 2/2 (100.0%) | 2/2 (100.0%) |
| Clean PRs red / all clean | 19/93 (20.4%) | 6/93 (6.5%) |
| Blocking precision (clear positives / red classified clean or positive) | 2/21 (9.5%) | 2/8 (25.0%) |
| Clear positives yellow | 0/2 | 0/2 |
| Clear positives missed (no finding) | 0/2 | 0/2 |
| Clean PRs yellow | 0/93 | 13/93 |
| Clean PRs clear | 74/93 | 74/93 |
| Mixed red | 3/3 | 0/3 |
| Mixed yellow | 0/3 | 3/3 |
| Uncertain red | 1/1 | 0/1 |
| Uncertain yellow | 0/1 | 1/1 |

Quiet has 13 fewer false blocks than Strict (6 versus 19, a 68.4% relative reduction on this same set). Both clear positives were blocked by both modes. This compares modes at one commit, not a before/after accuracy gain across versions.

Conditional Wilson 95% intervals (illustrative binomial uncertainty only; the selected set is not random):
- False block rate: Strict 13.5–29.7%; Quiet 3.0–13.4%.
- Blocking recall: both 34.2–100% (only two positives).
- Blocking precision: Strict 2.7–28.9%; Quiet 7.2–59.1%.

## Review and scope

- [Human review worksheet](next-holdout-general-human-review.md) covers all 25 PRs blocked by either mode, including both clear positives and all mixed/uncertain blocked cases. Six Quiet AI-clean blocks concern new/manual tests or optional dependencies/conditional markers, and an install-command failure fallback. These are review candidates, not permission to adjust rules.
- [Frozen annotations](next-holdout-general-annotations.json) and [per-PR results](next-holdout-general-results.json) keep original labels and rule matches. Mixed/uncertain PRs are reported separately; they are not counted as true negatives or false positives.
- Red is default blocking exit 1, yellow is exit 0 with findings, clear is exit 0 without findings. Strict exits 1 for warnings too.

## Limits and release decision

- The keyword-filtered retrieved convenience pool is not a random sample. The full candidate-level rejection log was lost in a session restart, as documented before scanning; exact selected identities and input hashes were retained. No sample replacement or relabeling after looking at results.
- Labels were made by the scanner developer AI before seeing output, not by an independent human. Full behavior equivalence in large diffs and broader semantic integrity outside recognizable test/config source cannot be established from this review. Human adjudication is pending.
- The targeted independently labeled positive-enriched set for TIG001, TIG002, TIG003 and TIG008 remains incomplete. Only two general positives, both TIG008; no numerical release threshold was agreed. Do not infer stable production accuracy or claim 100% recall. Retain v0.3.0 alpha and its existing pin until evidence/release decision is reviewed. Rules remain frozen; no tuning on these outcomes.

## Reproduction

Use the private raw archive documented in the input freeze, verify each SHA-256, and use the pinned source commit above. Run python -m test_integrity_guard --mode strict --format json - and python -m test_integrity_guard --mode quiet --format json - on the exact same raw bytes via stdin. Verify frozen label hash before running; preserve unavailable input. See runner retained with full outputs.
