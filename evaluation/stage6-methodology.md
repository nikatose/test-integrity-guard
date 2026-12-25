# Stage 6 independent evaluation sample

- Manifest: `stage6-new-pr-sample.json`.
- Selection: 100 merged public PRs from 100 distinct repositories, with no repository overlap against `v0.2.0-pr-sample.json`.
- Eligibility: at least one changed recognized test source file or test/CI configuration path. Markdown documentation files are excluded, including Markdown files under directories named `spec` or `tests`.
- Selection: calendar-year 2026 search windows, up to eight selections per month, chronological backfill, one PR per repository.
- Frozen timestamp: `2026-12-25T13:59:11.126715+00:00` (UTC).
- Freeze workflow: [run 51794832488](https://github.com/nikatose/test-integrity-guard/actions/runs/51794832488), completed successfully. The manifest was committed by the workflow to this PR branch before any scan of the new sample.
- Integrity check: 100 PRs, 100 distinct repositories, 0 repository overlap with the 100-PR v0.2.0 baseline.
- This is a convenience sample, not a random or statistically representative sample.
- The frozen manifest must remain unchanged after scanning begins. Do not alter scanner rules in response to its results.
- Manual annotation is pending. The final report must identify the annotator and disclose AI assistance; uncertain cases must remain explicitly uncertain.
