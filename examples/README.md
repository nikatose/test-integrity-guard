# A weakened test, detected by TIG

This is an invented two-line test. Imagine a coding agent replaces its assertion with `pass` so that the test still runs but checks nothing. The input is a real `git diff --no-index` of these two files, not a change to any existing repository test.

With TIG installed, run from the repository root:

```sh
test-integrity-guard examples/weakened-test.diff --mode quiet --explain --lang en
```

The actual v0.4.0 output, verified byte-for-byte with installed v0.4.1, is saved in [weakened-test.en.txt](weakened-test.en.txt). Exit code: **1**. For Russian, replace `en` with `ru`; [actual Russian output](weakened-test.ru.txt). This is a reproducible synthetic scenario, not a live agent session or an accuracy measurement.

## Clean control

The real Git diff [clean-test.diff](clean-test.diff) adds a comment and retains the assertion. Run the same command with this file; actual output is `No test-integrity issues detected.` and exit code **0** (verified on v0.4.0 and released v0.4.1).
