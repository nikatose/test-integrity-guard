# Stage 6 independent evaluation sample

- Manifest: `stage6-new-pr-sample.json`.
- Selection: 100 merged public PRs from 100 distinct repositories, with no repository overlap against `v0.2.0-pr-sample.json`.
- Eligibility: at least one changed recognized test source file or test/CI configuration path. Markdown documentation files are excluded, including Markdown files under directories named `spec` or `tests`.
- Selection: calendar-year 2026 search windows, up to eight selections per month, chronological backfill, one PR per repository.
- The selector writes a frozen manifest and the workflow commits it before any strict/quiet scan. The final frozen timestamp and workflow run are recorded here after selection completes.
- This is a convenience sample, not a random or statistically representative sample.
- The final manifest is not scanned until it is committed and its 100 distinct repositories and zero baseline overlap are verified.
- Manual annotation is pending. The final report must identify the annotator and disclose AI assistance; uncertain cases must remain explicitly uncertain.
