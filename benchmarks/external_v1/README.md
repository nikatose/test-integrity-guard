# External evaluation v1

This dataset is an external validation set built from public pull requests in repositories not represented in the main regression corpus.

It is **not a blind holdout**: the rule author can inspect the fixtures and labels. Do not describe its score as unbiased or as production accuracy. The purpose is to check transfer to unrelated projects and languages without tuning directly to the main corpus.

## Run

```bash
python benchmarks/run.py --benchmark-dir benchmarks/external_v1 --json
```

The fixtures are reduced diffs. Each manifest entry records its source pull request and why the expected result was assigned.

The original Perplexity Rust test-removal case exposed a missed tests.rs path and was promoted to the main regression corpus. It is replaced here by an unrelated Rust synchronization-test refactor. The first external baseline was 12/13 exact matches (one Rust test-path miss).

If a mismatch is found, record it as an evaluation finding first. Do not silently change the expected label or analyzer rule to make this set pass. If a case is promoted into the regression corpus for a fix, retire it from this evaluation set and replace it with a fresh external case.
