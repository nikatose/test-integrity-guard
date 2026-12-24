# Initial benchmark corpus

This is the first smoke corpus for validating the benchmark runner and establishing a
qualitative baseline. It is deliberately small and must not be used to claim production
precision or recall.

The manifest contains 17 cases:
- 15 synthetic cases: positive and negative examples for all seven rules, plus an
  exception-type mismatch boundary case.
- 2 reduced real-world cases with public provenance.

The real-world diffs are reduced and rewritten examples based on public Requests project
changes. They are not verbatim upstream patches. Synthetic cases are explicitly labeled
and must not be presented as evidence from external repositories.

Run from the repository root:

```bash
python benchmarks/run.py
python benchmarks/run.py --json
```

Review every label as an independent expected outcome. The synthetic examples are
purpose-built smoke tests, not a substitute for a diverse corpus of actual pull-request
changes. The next data-collection pass should add independently reviewed examples across
frameworks and languages until the corpus reaches roughly 100–150 cases.
