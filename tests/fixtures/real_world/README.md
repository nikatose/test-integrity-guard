# Real-world diff fixtures

These fixtures are small, reviewable regression inputs based on public changes in
external projects. They are intentionally reduced and rewritten rather than
copied as complete upstream patches.

## Current cases

- `requests-digest-auth-addition.diff`: clean test-only addition modeled on
  [psf/requests#7095](https://github.com/psf/requests/pull/7095). The upstream
  pull request adds a regression test for normalizing a request path used by
  digest authentication. Expected result: no findings.

This is an initial smoke-test corpus, not a representative benchmark of all
rules or languages. Add cases only with a source reference and an explicit
expected outcome.
