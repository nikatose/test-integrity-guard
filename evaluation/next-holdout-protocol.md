# Next precision/recall holdout protocol

Status: protocol only. No new PR manifest, labels, or scan results have been collected. The existing Stage 6 baseline and holdout, their original annotations and results, and both labeled regression corpora remain frozen.

## Objective

Measure the development implementation after the TIG003, TIG002, TIG001 and TIG008 precision-first fixes. The existing 113-case and 13-case labeled regressions are useful guardrails, but exact matches on these corpora are not an estimate of production precision or recall.

## Data collection (before inspecting TIG output)

1. General evaluation: collect 100 newly selected merged PRs affecting recognized test source or test/CI configuration paths, from 100 distinct repositories. Exclude repositories in both prior Stage 6 manifests and any real-world cases in the labeled regression corpora. Use 2026-01-01 through 2026-12-24 UTC with a fixed time-stratified sampling scheme (9 PRs from each of January through April, 8 from each of May through December). Within each month, order the retrieved eligible candidates by merge timestamp ascending, then lowercased repository full name, then PR number ascending. If a monthly quota cannot be filled, backfill from unused eligible candidates in calendar-month order using the same ordering; record shortfalls if the candidate pool is exhausted. Do not select by TIG results or known findings. Record the exact query, candidate order, eligibility checks, exclusions and failures. A convenience sample is not a random estimate of all GitHub PRs.
2. Targeted evaluation: if the general sample contains too few clear positive examples, build a separate independently labeled positive-enriched set for TIG001, TIG002, TIG003 and TIG008, aiming for at least 20 clear positives per priority rule where feasible. Selection may use human/independent reviewer evidence of the issue, but not TIG output. Keep this set separate; do not pool it into representative precision or false-block rates.
3. Save the exact PR identity, repository, base/head/merge SHAs when available, retrieval timestamp and raw diff SHA-256. Freeze the manifest and raw diff bytes before running the scanner. Label exactly those bytes; record unavailable, truncated and malformed inputs rather than silently replacing them after scans.

## Annotation (blind to scanner output)

- Annotate independently from the scanner's results: clear in-scope integrity issue, clean, mixed, or uncertain. For clear issues, record rule family, path, evidence and whether blocking is warranted. Document missing diff context and legitimate test/CI refactoring separately. Do not treat a skipped newly added optional test as lost pre-existing coverage without evidence.
- Seek independent reviewer adjudication of ambiguous and high-risk cases; identify the actual labeler and whether it is human or AI. Never describe AI-only labels as human-reviewed. Freeze annotations and hashes before scans. No tuning based on this holdout; any later fixes need a different untouched evaluation set.
- Record recognized-rule scope separately from broader integrity concerns (e.g. performance threshold or scheduling changes not necessarily covered by current rules). Do not retroactively relabel the previous holdout.

## Evaluation and reporting

- Pin the exact tested development commit and invoke the actual CLI for both Strict and Quiet, using the same raw bytes; record exit codes, findings, severities, input failures and versions.
- Report per mode the number of clear positives detected (any finding and correctly matched rule), clear positives blocked, clear positives missed, clean PRs falsely blocked, PR-level blocking precision and recall, and clean false-block rate. Include raw denominators, uncertainty intervals when appropriate, and outcomes of mixed/uncertain cases separately. Report per-rule counts only where supported by labels. A yellow finding and a red block are not the same result.
- Keep general and targeted sets/results separate. Report limitations of the sampling scheme and annotation quality, including insufficient positive coverage for any rule. Report all results even if worse than expected; do not change labels, scanner rules or sample membership after opening outcomes.
- Review the release gate only after the frozen evaluation is complete. Retain v0.3.0 as alpha until adequate independent evidence supports the next release. The numerical release threshold, if desired, should be agreed before looking at the results; do not choose it after seeing the metrics.
