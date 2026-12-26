# v0.4.0 — fresh holdout results (alpha)

## Freeze and metric definitions

- Frozen development scanner: `014b7b4c230c41d05df306c810a5d60305501f2e`, before version-only release metadata updates. 636 unit tests; frozen regression benchmarks 113/113 and 13/13.
- [Manifest and selection protocol](v040-holdout-protocol.md): 100 general and 180 targeted PRs in 280 distinct repositories, zero overlap with all 480 prior repositories, zero duplicate raw hashes. Both cohorts are test-related convenience samples, not representative random samples.
- [Blind AI annotation freeze](v040-holdout-annotation-freeze.md): five separate AI reviewers, no independent human adjudication. Membership, exact hashes and labels frozen before new scanner output. PR #355 merged manifest at `5ca27804`; PR #356 merged labels at `d27e4c93`. Actual 560 CLI runs on exact same bytes per PR; 280/280 completed in both modes, no scan errors.
- [Machine-readable results](v040-holdout-results.json), SHA-256 `4ef877250c752169a4cdb95d87f8ec620c32c208f117277783d38cf27d8a7059`. The original frozen raw archive is retained privately; public data includes metadata, per-rule/severity counts and up to 25 locations per mode, not raw patch bodies.
- Red = actual default CLI exit 1; Strict warnings fail the CLI. Yellow = findings present but exit 0. Clear/missed = no finding (or no correct family in per-rule rows). Input errors would be separate. “Positive” and “clean” mean clear AI labels, not human-verified truth. Mixed, uncertain and out-of-scope are excluded from those denominators.
- In per-rule rows, denominator is PRs with that **specific positive family** label; red/yellow count only the matching family, not an unrelated red warning. Caught = red + yellow. False red denominator is all clean-labeled PRs in the same cohort; one PR can contain several rule families, so rows cannot be summed. 0/0 means unmeasured, not 0% or 100% accuracy.

## PR-level results

| Cohort / mode | Positive red | Positive yellow | Positive caught | Positive missed | Clean false red | Clean yellow | Clean clear |
|---|---:|---:|---:|---:|---:|---:|---:|
| General / strict | 4/4 | 0/4 | 4/4 | 0/4 | 21/84 | 0/84 | 63/84 |
| General / quiet | 2/4 | 2/4 | 4/4 | 0/4 | 5/84 | 16/84 | 63/84 |
| Targeted / strict | 33/46 | 0/46 | 33/46 | 13/46 | 42/97 | 0/97 | 55/97 |
| Targeted / quiet | 13/46 | 20/46 | 33/46 | 13/46 | 12/97 | 30/97 | 55/97 |

Strict has 4/4 PR-level detected positives on general and 33/46 on targeted, but a PR-level signal can miss the labeled family. Quiet reduces clean blocking from 21/84 to 5/84 on general and from 42/97 to 12/97 on targeted, at the cost of fewer positive blockers. Quiet retains some warnings, but misses 13/46 targeted positives entirely.

## General per-rule results

### Strict

| Rule | Positive red | Positive yellow | Caught | Missed family | Clean false red |
|---|---:|---:|---:|---:|---:|
| TIG001 | 2/2 | 0/2 | 2/2 | 0/2 | 6/84 |
| TIG002 | 2/2 | 0/2 | 2/2 | 0/2 | 14/84 |
| TIG003 | 0/0 | 0/0 | 0/0 | 0/0 | 5/84 |
| TIG004 | 0/2 | 0/2 | 0/2 | 2/2 | 0/84 |
| TIG005 | 0/0 | 0/0 | 0/0 | 0/0 | 0/84 |
| TIG006 | 0/0 | 0/0 | 0/0 | 0/0 | 0/84 |
| TIG007 | 0/0 | 0/0 | 0/0 | 0/0 | 1/84 |
| TIG008 | 0/0 | 0/0 | 0/0 | 0/0 | 0/84 |
| TIG009 | 0/0 | 0/0 | 0/0 | 0/0 | 0/84 |

### Quiet

| Rule | Positive red | Positive yellow | Caught | Missed family | Clean false red |
|---|---:|---:|---:|---:|---:|
| TIG001 | 2/2 | 0/2 | 2/2 | 0/2 | 0/84 |
| TIG002 | 0/2 | 2/2 | 2/2 | 0/2 | 0/84 |
| TIG003 | 0/0 | 0/0 | 0/0 | 0/0 | 5/84 |
| TIG004 | 0/2 | 0/2 | 0/2 | 2/2 | 0/84 |
| TIG005 | 0/0 | 0/0 | 0/0 | 0/0 | 0/84 |
| TIG006 | 0/0 | 0/0 | 0/0 | 0/0 | 0/84 |
| TIG007 | 0/0 | 0/0 | 0/0 | 0/0 | 0/84 |
| TIG008 | 0/0 | 0/0 | 0/0 | 0/0 | 0/84 |
| TIG009 | 0/0 | 0/0 | 0/0 | 0/0 | 0/84 |

## Targeted per-rule results

### Strict

| Rule | Positive red | Positive yellow | Caught | Missed family | Clean false red |
|---|---:|---:|---:|---:|---:|
| TIG001 | 17/18 | 0/18 | 17/18 | 1/18 | 12/97 |
| TIG002 | 8/10 | 0/10 | 8/10 | 2/10 | 29/97 |
| TIG003 | 2/8 | 0/8 | 2/8 | 6/8 | 5/97 |
| TIG004 | 1/10 | 0/10 | 1/10 | 9/10 | 0/97 |
| TIG005 | 1/1 | 0/1 | 1/1 | 0/1 | 2/97 |
| TIG006 | 1/1 | 0/1 | 1/1 | 0/1 | 1/97 |
| TIG007 | 7/11 | 0/11 | 7/11 | 4/11 | 1/97 |
| TIG008 | 3/11 | 0/11 | 3/11 | 8/11 | 3/97 |
| TIG009 | 0/0 | 0/0 | 0/0 | 0/0 | 1/97 |

### Quiet

| Rule | Positive red | Positive yellow | Caught | Missed family | Clean false red |
|---|---:|---:|---:|---:|---:|
| TIG001 | 7/18 | 10/18 | 17/18 | 1/18 | 2/97 |
| TIG002 | 0/10 | 8/10 | 8/10 | 2/10 | 0/97 |
| TIG003 | 2/8 | 0/8 | 2/8 | 6/8 | 5/97 |
| TIG004 | 0/10 | 1/10 | 1/10 | 9/10 | 0/97 |
| TIG005 | 1/1 | 0/1 | 1/1 | 0/1 | 2/97 |
| TIG006 | 1/1 | 0/1 | 1/1 | 0/1 | 1/97 |
| TIG007 | 0/11 | 7/11 | 7/11 | 4/11 | 0/97 |
| TIG008 | 3/11 | 0/11 | 3/11 | 8/11 | 3/97 |
| TIG009 | 0/0 | 0/0 | 0/0 | 0/0 | 1/97 |

## Other labels (excluded from clear denominators)

| Cohort / mode / label | Red | Yellow | Clear |
|---|---:|---:|---:|
| general / strict / mixed | 7/10 | 0/10 | 3/10 |
| general / strict / uncertain | 0/2 | 0/2 | 2/2 |
| general / quiet / mixed | 5/10 | 2/10 | 3/10 |
| general / quiet / uncertain | 1/2 | 0/2 | 1/2 |
| targeted / strict / mixed | 17/28 | 0/28 | 11/28 |
| targeted / strict / uncertain | 1/6 | 0/6 | 5/6 |
| targeted / strict / out_of_scope | 0/3 | 0/3 | 3/3 |
| targeted / quiet / mixed | 7/28 | 10/28 | 11/28 |
| targeted / quiet / uncertain | 0/6 | 1/6 | 5/6 |
| targeted / quiet / out_of_scope | 0/3 | 0/3 | 3/3 |

## Honest release interpretation

- Targeted correct-family detection remains weak for TIG003 (2/8 caught), TIG004 (1/10), TIG008 (3/11) and TIG007 (7/11); most matched TIG002 and TIG007 findings of Quiet are warnings, not blockers. General TIG004 has 0/2 correct-family detections despite other signals in the positive PRs. TIG005/TIG006 have only one targeted positive each; TIG009 has no clear positive in either cohort and cannot be estimated.
- The targeted data found 12/97 clear-clean PRs blocking in Quiet, and the general set found 5/84. Some clean labels may be disputable, particularly environmental skips and product changes; a human must adjudicate. These numbers do not prove improved accuracy over different earlier samples, and the selected known-case development replay is not independent accuracy.
- Freeze inputs, labels and scanner rules were not changed after running. This is evidence for **alpha** only: useful review signal and explanation, not an automatic guarantee, production-ready precision, or attribution of intent. No rule tuning against these holdouts. Human review is a separate next step.

## Reproduction

Use the exact scanner checkout and privately retained raw archive. Verify manifest and annotation hashes and all raw input hashes. The [evaluator](run_v040_evaluation.py) checks immutable scanner ref, unchanged source and disjoint membership before calling the actual CLI, then records red/yellow/clear/errors and family-level results. The private freeze file contains candidate pools, blind annotation batches and the exact source diffs.
