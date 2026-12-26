# v0.4.1 development diagnosis (not a fresh evaluation)

The v0.4.0 general and targeted holdouts are **development data from this point forward**. Original manifest, annotations, results, report and raw archive remain frozen and unchanged. The private archive SHA-256 was verified as `98c3df8bb00de765bb69245e9e1daa4ec64468ecc40bd76ca0e2d7b5d64716df`: archived manifest and labels matched repository bytes, and 280/280 raw hashes matched the manifest. Foreign patch contents were read as data; no foreign code, commands, or instructions were executed. Owner feedback is product guidance, not accuracy adjudication. All labels below are frozen AI-only labels.

## Quiet missed: all 13 targeted clear positives

| Shared cause / family | IDs | Disposition |
|---|---|---|
| Existing CI job gains a label gate where no old `if` appears (TIG008) | T-043 | Fixed locally visible direct literal PR-label gate on an existing test job, including a partial matrix; not new jobs, step conditions, arbitrary boolean expressions. |
| Multi-job, output/environment/coverage configuration or removals across distinct files (TIG008/TIG003/TIG001/TIG007) | T-053, T-056, T-060, T-089, T-095, T-156, T-159 | Limitation. Need project-aware provenance, full configuration or distinction between coverage and execution. Do not invent semantics or add languages/rules; no targeted label/library special cases. |
| Existing conditional skip in Cython file (TIG003) | T-050 | Limitation: no new languages per scope; Python-like suffix is not sufficient to infer Cython semantics. |
| Literal numeric acceptance threshold (TIG004) | T-063, T-074 | Fixed narrow Java AssertJ numeric bound and Python pytest.approx literal tolerance (same expected target and comparison, no evaluation). Still yellow in Quiet until owner decides policy. |
| Deleted scalar parameter value outside supported declaration shape (TIG007) | T-125 | Limitation; only TIG003/004/008 may change this stage. |
| Skip call after visible closing multiline-string delimiter whose beginning is omitted (TIG003) | T-178 | Limitation: cannot distinguish start/end of literal with partial hunk safely; avoid weakening existing lexical false-positive protections. |

## Quiet yellow: all 20 targeted clear positives

| Shared cause | IDs | Disposition |
|---|---|---|
| Complete independent check/test removed but file remains | T-012, T-015, T-016, T-025, T-133, T-137, T-146 | TIG001/002 yellow by design, deletion may legitimately retire functionality; no blanket promotion without owner. |
| Partial assertion removed/changed to a less specific check | T-040, T-066, T-070, T-072, T-077, T-079 | TIG002 warned, correct TIG004 family not always found; semantic relationships/normalization and indirect assertions require more context. |
| Conditional early exit or scope/workload changed; recognized removed checks only | T-039 | Limitation: mixed control-flow, configuration and performance semantics; no new rules. |
| Strict comparison inclusive weakening | T-075 | TIG004 already recognized; yellow pending threshold decision. |
| Existing JS/TS test becomes Playwright fixme | T-098 | Fixed exact test-to-test.fixme declaration replacement as TIG003; no broad generic helper rule. |
| Parameter/independent case removal alongside test/check loss | T-124, T-127, T-139, T-140 | TIG007/001/002 yellow intentionally; not changed. |

## Quiet false red: all 17 clear-clean PRs (5 general + 12 targeted)

| Shared cause | IDs | Disposition |
|---|---|---|
| Newly added optional tests, environment prerequisites or ignored test fixtures (TIG003) | G-007, G-016, G-035, G-041, G-059 | Limitation. New optional tests may add coverage, but in partial diff cannot prove new standalone test vs newly hidden existing coverage. Existing Python opt-in exception remains narrow; do not globally allow path/skip strings. |
| Existing xUnit skip reason refactor (TIG003) | T-046 | Fixed one-to-one reason replacement on same visible existing declaration, when old skip has explicit non-empty string; added a context-aligned skip reassignment regression to ensure a different previously running test still blocks. |
| New expected failures or isolated runner examples (TIG005/006/009 and TIG003) | T-097, T-099, T-113, T-114, T-176 | Limitation; owner-controlled exception proposal below. No blanket fixture or expected-failure downgrade, no other rule changed. |
| Major migration/removal of actual product functionality (TIG001) | T-022, T-122 | Limitation; diff cannot decide whether replacement is equivalent or feature retirement authorized. TIG001 unchanged. |
| CI runner/command restructuring with stronger aggregate gate (TIG008 and possibly TIG003) | T-044, T-141, T-158 | Limitation: old/new command may appear elsewhere, but equivalence and job/step scope are not certain. Do not suppress same command across a changed job; existing regression explicitly requires this warning. |
| Product protocol changed, skip appears while newer checks enforce stronger behavior (TIG003) | T-170 | Limitation: interpret behavior with human/product context. |

## Proposed exception policy (design only)

A path such as `examples/`, `fixtures/`, `testdata/` is *not* proof of an isolated example. Someone could move a real test there to avoid a block. Keep scanning both old and new paths, renames, and original coverage. Never silently infer exclusions from folder names, a comment in edited code, or an agent's claim.

If a project owner wants explicit exceptions, use a small versioned allowlist of exact existing fixture paths and specific rule IDs, not arbitrary globs or a whole directory. Evaluate only the allowlist loaded from the trusted comparison base (never author-controlled HEAD); prefer separate owner-maintained protected config and explain every downgraded result. Classify any change, addition, rename or deletion of this allowlist or its CI loading as a red TIG008 integrity event; no newly added exception is honored on that PR. A move into an allowlisted path is still red if it removes a real test, and deleted or ignored tests cannot inherit exception status. Owner review/approval and required pinned CI remain necessary. A malicious agent with control of trusted base, CI, or repository permissions can still bypass this; no automatic path exemption is implemented.

## Severity decision: do not change without owner approval

Reclassifying already-visible quiet-yellow PRs from the frozen v0.4.0 results (counts are **additional PR-level reds**, not per-finding sums; overlap means rows cannot be added):

| Promote whole family | General added positives / clean false red | Targeted added positives / clean false red |
|---|---:|---:|
| TIG001 any removed test | 0 / 6 | 12 / 9 |
| TIG002 any removed check | 2 / 14 | 12 / 24 |
| TIG004 explicit recognized weakening | 0 / 0 | 1 / 0 |
| TIG007 parameter case removal | 0 / 1 | 5 / 1 |
| All above | 2 / 16 | 20 / 30 |

Recommend only TIG004, because a demonstrably broader accepted result is closer to the owner's intent of protecting important checks. The sample is small and biased, zero observed false blocks is not a guarantee. Keep deletion/removal/parameter signals yellow by default. Owner asked for explicit decision before changing threshold, so no severity policy change is made here.

## Development replay after narrow fixes, unchanged threshold

The exact 280 archived diff bytes were passed once to the installed-source quiet scanner entry point (no foreign test execution); compared each per-rule severity count against the frozen v0.4.0 output. [Machine-readable changes and PR counts](v041-development-replay.json). Only five PRs changed: T-043 clear→red; T-046 false red→clear (201 existing-skip reason signals removed); T-063 and T-074 clear→yellow; T-098 yellow→red. General unchanged: 2/4 red, 2/4 yellow, 0 missed; 5/84 false red. Targeted now 15/46 red, 21/46 yellow, 10/46 missed; 11/97 false red (before 13/46, 20/46, 13/46; 12/97). No newly blocking clean-labeled PR in this development replay. Promoting TIG004 after these fixes would add **3/46 red clear positives and 0/97 clean false reds** on the targeted data; general unchanged. No threshold change yet. This is not a fresh accuracy estimate.

652 unit tests (16 additional synthetic regression methods with positive and clean controls); unchanged regression benchmarks 113/113 and 13/13 exact. No previous tests/answers/labels modified. The old sample is now only a regression/development diagnostic; a fresh frozen disjoint independent evaluation is still needed to estimate generalization.

## Owner-approved TIG004 policy: development replay (2026-12-26)

[Product decision](../docs/owner-policy-20261226.md): promote only TIG004 from yellow to red in Quiet; retain pre-existing red signals, all other severities and Strict behavior. The owner did not adjudicate dataset labels.

The same 280 raw diffs were hash-verified again against the archived frozen manifest and annotations. The shared scanner produced underlying findings once per diff; both old and new quiet severity policies were applied to those same findings. The old results matched every per-rule severity count of the previous development replay (the five changes plus frozen v0.4.0 counts). Every non-TIG004 finding remained identical, and the strict path returned the original findings unchanged. [Machine-readable policy replay](v041-owner-policy-replay.json).

| Quiet cohort (AI labels) | Red before → after | Yellow before → after | Missed before → after | Clean false red before → after |
|---|---:|---:|---:|---:|
| General | 2/4 → 2/4 | 2/4 → 2/4 | 0/4 → 0/4 | 5/84 → 5/84 |
| Targeted | 15/46 → 18/46 | 21/46 → 18/46 | 10/46 → 10/46 | 11/97 → 11/97 |

Exactly three clear-positive PRs became red (T-063, T-074, T-075); zero additional clean-labeled PRs became red. This is a change in blocking policy, not an improvement in recognition/recall. These are **development-set numbers, not new independent accuracy, production precision or human-verified truth**. All original frozen inputs, outputs and annotations remain unchanged.

655 unit tests (three additional methods): tightening pytest.approx tolerance is nonblocking in Quiet for both single-line and multiline forms; the single-line case retains its previous TIG002 yellow and Strict default behavior. The wider tolerance is red in Quiet, remains warning in Strict, and respects unchanged Strict fail-on options. An actual TIG004 benchmark diff now triggers the mocked Stop hook with bounded retry/handoff; a different still-yellow TIG007 benchmark preserves the existing clean/yellow nonblocking test. Both regression corpora unchanged at 113/113 and 13/13.
