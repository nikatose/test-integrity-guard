# Benchmark protocol

The benchmark measures the analyzer against labeled unified diffs. It is separate from
the unit-test suite: regression tests protect known behavior, while the benchmark estimates
how often the current rules match independently labeled examples.

## Case format

The corpus is a JSON Lines manifest at `benchmarks/cases.jsonl`. Each line is one case:

- `id`: stable, unique case identifier.
- `diff`: path to a unified diff, relative to the benchmark directory.
- `source_type`: `synthetic` or `real_world`.
- `language` and `framework`: the language/framework represented by the diff.
- `expected_rules`: exact set of rule IDs expected from the analyzer; an empty array means
  the case is expected to be clean.
- `provenance`: optional explanation and source URL for real-world cases.

A case may exercise more than one rule. Keep cases small enough that each expected finding
has an unambiguous cause. Synthetic cases must be labeled as synthetic; do not present them
as evidence from an external repository. Real-world cases must include a public source URL
and a short description of how the fixture was reduced or rewritten.

See [case.schema.json](case.schema.json) for the machine-readable field contract.

## Evaluation

For every rule, each case contributes one binary decision:

- true positive: the rule was expected and reported;
- false positive: the rule was not expected but reported;
- false negative: the rule was expected but not reported;
- true negative: the rule was neither expected nor reported.

Report precision and recall per rule, plus micro-averaged totals and exact-case accuracy.
Undefined precision or recall is reported as `null`, not zero. Exact-case accuracy requires
the complete set of reported rule IDs to equal the expected set.

Do not use aggregate accuracy alone: the many clean cases can hide weak detection. Always
publish per-rule precision and recall, case counts, and the corpus composition by source type.

## Dataset policy

- Keep the initial smoke corpus clearly labeled as small; it is not a performance claim.
- Grow toward 100–150 independently reviewed cases before drawing conclusions.
- Include positive, clean, and mixed cases across supported rules, languages, and frameworks.
- Include realistic changes from public pull requests/issues where licensing and provenance
  permit; reduce fixtures to the smallest relevant diff and cite the source.
- Keep synthetic adversarial cases for edge conditions and known false-positive risks.
- Label expected findings independently of the analyzer output. Do not generate labels by
  running the analyzer and copying its results.
- Record intentional limitations rather than changing labels to make the analyzer look better.
- Keep benchmark cases stable. When behavior intentionally changes, update labels only with
  a written rationale and review the before/after metric impact.

The first benchmark run is a baseline, not a release gate. Do not claim a precision target
until the corpus is large and diverse enough to support it.

## Current corpus

The corpus contains 113 cases: 40 synthetic examples and 73 reduced real-world fixtures.
The synthetic set spans Go, Rust, Java/JUnit 5, TypeScript/Jest, Python/unittest, and Python/pytest.
Real-world fixtures are reduced test-only changes from public CPython, Flask, Jest, Matplotlib, Node.js, Prometheus, pytest, Requests, pandas, NumPy, scikit-learn, Tokio, and Vitest PRs;
each manifest entry records its source and the nature of the reduction. The expanded set covers expected-failure and skip-marker additions, removed tests and assertions, clean skip removals and refactors, focused-test modifiers, parameterized cases, cross-framework regression tests, preserved assertion refactors, approximate assertion changes, platform-specific concurrency guards, clean Matplotlib ECDF coverage using pandas DataFrame weights, configuration-based test exclusions (TIG008), and early-return regressions (TIG009).

The corpus is still small and real-world coverage is concentrated in Python/pytest. It must not be used to
claim production precision or recall. The current benchmark is a regression corpus, not a blind holdout.

Run from the repository root:

```bash
python benchmarks/run.py
python benchmarks/run.py --json
```

The next data-collection pass should add independently reviewed examples across frameworks
and include real-world cases that exercise each rule, until the corpus reaches roughly 100–150.
