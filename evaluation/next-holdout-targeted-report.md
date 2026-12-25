# Targeted next-holdout: results

Frozen scanner: `8413be620d1739d02f2b9e1e7740d498065a2946` (test-integrity-guard 0.3.0; Python 3.12.16).
Pre-scan freeze commit: `26b926f10504aa2659218155ce7a0dc241a475fe`.
Manifest SHA-256: `dbdf62fdecc38f19ee60438757e5ad6a560205f43c0ad4f620703e5e213d5bc6`.
Annotation SHA-256: `749e1875fe382df4737974a68e633aeaac3cace97bfd2edea2e6a0efe2c286a4`.

## Sample

This is a separate positive-enriched convenience sample; it is not a population precision or recall estimate. 31 fixed title searches, one PR per repository, prior repositories excluded, 45 candidates per priority family. Reviewers read exact validated GitHub diffs before any TIG output. Two unavailable inputs and one exact duplicate diff are retained in the audit; duplicates excluded from clear denominators. Three separate AI reviewers covered TIG002/003/008; developer AI covered TIG001 with independent secondary review of selected cases. No human adjudication or full repository context. Disagreement was assigned mixed before scanning.

Annotation counts: clean 76, positive 58, mixed 7, out_of_scope 32, unavailable 2, uncertain 4, duplicate 1.

## PR-level outcome

| Mode | Red positives | Yellow positives | Missed positives | CLI errors (positives) | False red clean | Any finding on positives | Correct rule on positives | Blocking precision on labeled subset |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| strict | 40/58 (69.0%) | 0/58 (0.0%) | 18/58 (31.0%) | 0/58 | 25/76 (32.9%) | 40/58 (69.0%) | 36/58 (62.1%) | 40/65 (61.5%) |
| quiet | 29/58 (50.0%) | 11/58 (19.0%) | 18/58 (31.0%) | 0/58 | 8/76 (10.5%) | 40/58 (69.0%) | 36/58 (62.1%) | 29/37 (78.4%) |

Blocking precision uses only clear-positive and clean labels; class prevalence is intentionally enriched. It must not be extrapolated to typical PRs. Red means CLI exit 1; yellow means exit 0 with findings; clear means exit 0 without findings. Per-rule rows may overlap where a PR contains multiple rule families.

## Per-rule outcome

| Rule | Mode | Clear positives | Red PR | Yellow PR | Clear PR | CLI error | Correct family reported |
|---|---|---:|---:|---:|---:|---:|---:|
| TIG001 | strict | 16 | 16/16 | 0/16 | 0/16 | 0/16 | 16/16 |
| TIG001 | quiet | 16 | 9/16 | 7/16 | 0/16 | 0/16 | 16/16 |
| TIG002 | strict | 8 | 7/8 | 0/8 | 1/8 | 0/8 | 7/8 |
| TIG002 | quiet | 8 | 4/8 | 3/8 | 1/8 | 0/8 | 7/8 |
| TIG003 | strict | 23 | 18/23 | 0/23 | 5/23 | 0/23 | 15/23 |
| TIG003 | quiet | 23 | 17/23 | 1/23 | 5/23 | 0/23 | 15/23 |
| TIG008 | strict | 19 | 7/19 | 0/19 | 12/19 | 0/19 | 4/19 |
| TIG008 | quiet | 19 | 6/19 | 1/19 | 12/19 | 0/19 | 4/19 |

## Other labels (not pooled into clear-positive/clean metrics)

| Label | Mode | Red | Yellow | Clear | Input/CLI error |
|---|---|---:|---:|---:|---:|
| mixed | strict | 4 | 0 | 3 | 0 |
| mixed | quiet | 0 | 4 | 3 | 0 |
| out_of_scope | strict | 3 | 0 | 29 | 0 |
| out_of_scope | quiet | 1 | 2 | 29 | 0 |
| unavailable | strict | 0 | 0 | 0 | 2 |
| unavailable | quiet | 0 | 0 | 0 | 2 |
| uncertain | strict | 2 | 0 | 2 | 0 |
| uncertain | quiet | 1 | 1 | 2 | 0 |
| duplicate | strict | 0 | 0 | 1 | 0 |
| duplicate | quiet | 0 | 0 | 1 | 0 |

## Interpretation and release gate

The general holdout remains separate: 99/100 usable, 2 clear positives; 19/93 clean PRs blocked in strict, 6/93 in quiet. This targeted evaluation cannot establish representative false-block rates.

The protocol target of 20 clear positives per family remains unmet for TIG001, TIG002, TIG008.

AI-only annotations require human review; no numerical release threshold was agreed before this run. Keep v0.3.0 alpha and its workflow pin until adequate independent evidence supports a release. No rules, tests, labels or membership changed in response to this holdout.

Human review queue: [targeted review sheet](next-holdout-targeted-review.md). For each clear positive or any red PR, the frozen label, link, evidence and modes are recorded.

Reproducibility: [pre-scan manifest](next-holdout-targeted-manifest.json), [frozen annotations](next-holdout-targeted-annotations.json), [candidate audit](next-holdout-targeted-sampling-audit.json), and [per-PR outcomes and rule counts](next-holdout-targeted-results.json). All 356 CLI invocations on 178 available inputs completed without CLI errors; duplicate excluded from clear metrics. Full CLI payloads retained privately, SHA-256 `4e334f206fefb8d604632a126a1f0d3b5dd2e72de7d54f4fd4982d9aab4331da`; results archive SHA-256 `d40efa5e90c2b0794a85140e50119b9b41c69724063ef94493ebff62b520349d`. The human queue contains 92 PRs.
