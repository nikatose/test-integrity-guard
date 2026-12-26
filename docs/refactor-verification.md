# Task 3 refactor: exact output contract

This is a mechanical equivalence check, **not accuracy evaluation**.
Before moving any scanner code, freeze every available repository and
archive diff, then retain complete stdout, stderr, status and input hash
for each mode. Do not alter the frozen inputs or expected answers.

Baseline source: `0381458315fd5194b0879e892bfed6fa36d324a1` (after
robustness/security fixes, before refactoring). Stage 4 only modifies
tests/CI/docs. Python 3.12.16 Linux. Two independently generated baseline
snapshots have identical bytes.

Input inventory:

- 113 main and 13 external regression benchmark files.
- 2 additional repository real-world test fixtures and 2 examples.
- 280 raw patches from the v0.4.0 archive.
- 178 available raw targeted patches and 99 available raw general patches
  from the earlier frozen holdouts. Original unavailable retrievals were
  not fabricated. No live external refetch or relabeling.

All 687 inputs in strict and quiet, full JSON. For the 130 in-repository
diffs also compare text and GitHub formats in both modes: **1,894 full
runs**. Each comparison is byte-for-byte, including order, findings,
severity, evidence, exit code, stderr. Private archive source stays in the
owner's retained files, not republished on GitHub. The full compressed
baseline is saved privately as `tig-refactor-baseline.json.gz`:

- Uncompressed SHA-256:
  `ba61cd9d481b68f7c64e490cb8d703aa6101661147eb28997a5a37fd2f7d0a89`
- Compressed SHA-256:
  `5321c993a0a332305fd0f614626b0997ef7dadd1fd721523b6e3e2353e944175`

Reproduce from a reviewed source checkout and the owner's three
hash-verified archives. `benchmarks/replay_snapshot.py` verifies their exact
SHA-256 and input counts; it reads diff bytes only (never executes any
archived scripts or changed code).

```sh
PYTHONPATH=src python benchmarks/replay_snapshot.py \
  --archive /path/tig-v040-fresh-holdout-freeze.zip \
  --archive /path/tig-targeted-holdout-20261226-freeze.zip \
  --archive /path/tig-next-holdout-20261225-raw.zip \
  --output /tmp/tig-refactor-current.json.gz \
  --expect /path/tig-refactor-baseline.json.gz
```

Without `--expect`, create a snapshot; with it, any byte difference fails.
No rewrite of tests, expectations, output sorting, severities or thresholds
to obtain a match.

| Change | Exact matches | Status |
|---|---:|---|
| Baseline repeated without source change | 1,894/1,894 | identical |
| Extract lexical masking from analyzers to lexical.py | 1,894/1,894 | identical |
| Extract language patterns and preservation matching into signals.py/matching.py | 1,894/1,894 | identical |
| Extract CI shared patterns, command identity and job scopes into ci_common/ci_commands/ci_scope | 1,894/1,894 | identical |
| Extract quiet policy and text/GitHub rendering from cli.py | 1,894/1,894 | identical |

All 75 original top-level function ASTs across analyzers.py (20), config_rules.py
(34) and cli.py (21) match the extracted functions exactly. Cumulative source
SHA-256 (sorted module names and bytes, NUL-separated):
`3120a38a9bfeb39c2028fcf1b8025a537a3b69548f6897a9488b70cdcec38c3e`.
No existing test changes or moved expectations.
