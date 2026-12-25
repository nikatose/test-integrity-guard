# Stage 6: paired strict / quiet evaluation

## Frozen inputs and protocol

- Scanner source: `82041dee56ba6cfa4e98644bf22b60fc2ed4f739` (post-PR #307, 436 unit tests; main Tests and Package workflows passed).
- Baseline: [v0.2.0-pr-sample.json](v0.2.0-pr-sample.json) — 100 PRs from 100 repositories. SHA-256 `aff3186a33f525b75b7a65afc4ef3499ab99c753be12974e281e099029b7650a`. The existing six clear positives, 18 clear-noise cases, one mixed case and 75 previously unflagged cases were not relabeled.
- New: [stage6-new-pr-sample.json](stage6-new-pr-sample.json) — 100 PRs from 100 distinct repositories, zero repository overlap with the baseline. Original freeze at 2026-12-25 13:59:11 UTC, [workflow 51794832488](https://github.com/nikatose/test-integrity-guard/actions/runs/51794832488), original commit `a801399`. Restored byte-for-byte after an unintended second freeze; SHA-256 `f8259ef4031c6162156234d47849d2f257714d6a36d63b15ff159b257a7c6a47`. No scanner output was used in selecting either sample.
- [New annotations](stage6-new-annotations.json): separate OpenAI AI reviewer, blind to TIG output, reviewed all 100 test/config diffs **before running TIG on the new sample**. Labels are AI-assisted judgments, not an independently human-validated ground truth. The file includes rationale, evidence paths and raw diff hashes. Hash: `b26cc060dba3e762a5144a8d1716dfd75956e178ee5cd012ae320dbd36ad7a90`. Every annotation hash matches its corresponding evaluated diff (100/100).
- Both samples are convenience samples, not representative random samples. Mixed and uncertain PRs are reported separately. Broad test-integrity annotations may include cases beyond current rule scope.
- The raw unified diffs were retrieved from the public GitHub PR diff endpoints (web or API using `Accept: application/vnd.github.diff`). Each PR's one saved diff was used for both modes; hashes are in the per-PR reports. No scan errors occurred. Scanner rules were not changed in response to any result.
- [Evaluator](run_stage6_cli.py) invokes the actual CLI with its default thresholds. **Red** = exit 1 (CI failure); **yellow** = findings but exit 0; **clean** = no findings and exit 0. Strict warnings fail the default CLI and therefore count as red, not yellow. An invalid/unreadable diff would be `scan_error`, never clean.

## Results

### Frozen baseline (100/100)

| Disposition | Total | Strict red | Strict yellow | Strict clean | Quiet red | Quiet yellow | Quiet clean |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Known clear positives | 6 | 6 | 0 | 0 | 1 | 5 | 0 |
| Known clear noise | 18 | 15 | 0 | 3 | 0 | 15 | 3 |
| Mixed | 1 | 1 | 0 | 0 | 1 | 0 | 0 |
| Baseline unflagged | 75 | 0 | 0 | 75 | 0 | 0 | 75 |
| **All PRs** | **100** | **22** | **0** | **78** | **2** | **20** | **78** |

Both modes produced 323 findings. Quiet retained a signal on all six known positives (one blocking, five warnings), and reduced the 15/18 clear-noise strict blockers to 0/18. Warnings are not removed; quiet is a lower-blocking policy, not improved underlying precision.

### New independent-repository sample (100/100)

| Blind AI disposition | Total | Strict red | Strict yellow | Strict clean | Quiet red | Quiet yellow | Quiet clean |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Clear positives | 4 | 2 | 0 | 2 | 2 | 0 | 2 |
| Clean | 83 | 26 | 0 | 57 | 12 | 15 | 56 |
| Mixed | 6 | 5 | 0 | 1 | 2 | 3 | 1 |
| Uncertain | 7 | 5 | 0 | 2 | 3 | 2 | 2 |
| **All PRs** | **100** | **38** | **0** | **62** | **19** | **20** | **61** |

Strict produced 1,884 findings; quiet produced 1,886 (whole-test-file deletion can add a quiet-only finding). Both modes detected 2/4 blind clear positives, and missed 2/4. The detected cases were [MedSchedule #1](https://github.com/diegoxdc99/MedSchedule/pull/1) (existing test skipped) and [5e-quint #2](https://github.com/dearlordylord/5e-quint/pull/2) (previous proof tests made opt-in). The missed cases were [ordo-ai #35](https://github.com/PipeLaneLabs/ordo-ai/pull/35) (benchmark threshold weakened) and [coast-sample #5](https://github.com/Myxogastria0808/coast-sample/pull/5) (daily CI schedule removed). These labels are broad integrity judgments; do not imply both cases fall inside the current documented rule set.

Quiet reduced blocking on the 83 AI-labeled clean PRs from 26/83 (31.3%) to 12/83 (14.5%), but twelve clean-labeled PRs still block. This independent sample is substantially weaker than the baseline. Do not claim production-ready precision, recall or zero false alarms based on the baseline.

## Reproduce

Check out the scanner commit above. Copy the evaluator and frozen manifests from this evaluation revision into that checkout under `evaluation/` (the baseline label map comes from `run_pr_sample.py` at that scanner commit). Download the public PR diffs once, using the frozen manifest URLs or the GitHub API, into separate baseline and new directories named `owner__repo__number.diff`. Compare SHA-256 values to the reports; any changed bytes constitute a different input.

```sh
python evaluation/run_stage6_cli.py --sample baseline --diff-dir /path/to/baseline --output /tmp/baseline.json
python evaluation/run_stage6_cli.py --sample new --diff-dir /path/to/new --annotations evaluation/stage6-new-annotations.json --output /tmp/new.json
```

Per-PR results: [baseline](stage6-baseline-mode-results.json) and [new](stage6-new-mode-results.json). They contain raw diff hashes, status, exit codes, severity/rule counts and disposition. No raw third-party diff bodies are committed.

**Release interpretation:** v0.3.0 remains alpha. These are comparative results, not a guarantee of test correctness or a reason to tune rules against the frozen new sample.
