# A weakened test, detected by TIG

This is an invented two-line test. Imagine a coding agent replaces its assertion with `pass` so that the test still runs but checks nothing. The input is a real `git diff --no-index` of these two files, not a change to any existing repository test.

With TIG installed, run from the repository root:

```sh
test-integrity-guard examples/weakened-test.diff --mode quiet --explain --lang en
```

The actual v0.4.0 output, verified byte-for-byte with installed v0.4.1, is saved in [weakened-test.en.txt](weakened-test.en.txt). Exit code: **1**. For Russian, replace `en` with `ru`; [actual Russian output](weakened-test.ru.txt). This is a reproducible synthetic scenario, not a live agent session or an accuracy measurement.

## Clean control

The real Git diff [clean-test.diff](clean-test.diff) adds a comment and retains the assertion. Run the same command with this file; actual output is `No test-integrity issues detected.` and exit code **0** (verified on v0.4.0 and released v0.4.1).

## v0.6.0 simple local check

Run the following after installing the pinned v0.6.0 release, in a new
temporary folder. No external Git repository is created and no test code runs.

```sh
DEMO=$(mktemp -d)
cd "$DEMO"
git init -q
printf 'def test_total():\n    assert 2 + 3 == 5\n' > test_total.py
git add test_total.py
git -c user.name='TIG demo' -c user.email='demo@example.invalid' commit -qm 'Demo baseline'
tig check --lang ru
printf 'def test_new():\n    assert 1 + 1 == 2\n' > test_new.py
tig check --lang ru
printf 'def test_total():\n    pass\n' > test_total.py
tig check --lang ru
```

Actual output reproduced from v0.6.0 source: [clean RU](simple-clean.ru.txt),
[clean EN](simple-clean.en.txt), [red RU](simple-red.ru.txt),
[red EN](simple-red.en.txt). Both the clean baseline and the new test
returned 0, the weakened check returned 1. English uses `tig check`.
The original detailed examples above remain historical output, not current
Russian text formatting. This is a local synthetic CLI trial, not a live agent
session or an accuracy estimate.
