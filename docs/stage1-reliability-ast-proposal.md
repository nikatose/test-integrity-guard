# Stage 1: reliability diagnosis and full-file Python AST proposal

Development input only: the previously published targeted sample at scanner `8413be6`; original manifests, annotations and results remain immutable. Replayed all originally missed positives (18) and quiet false blocks (8) from the retained exact diff archive, matching SHA-256 against frozen records. At v0.3.1 source, ten of the 18 are now red, one of eight false blocks is clear. This is known-case replay, **not** release precision or recall.

## Cause inventory

| Cases (frozen IDs, traceability only) | General cause | Proposed action |
| --- | --- | --- |
| TIG003-007, TIG008-002, TIG008-007, TIG008-021, TIG008-036 | Removed direct/reusable CI test invocation | Already covered by existing generalized regressions; replay red. |
| TIG008-012 | Existing test job becomes literal false | Already covered; replay red. |
| TIG008-033, TIG008-040 | Workflow moved outside active discovery | Already covered; replay red. |
| TIG003-032, TIG003-039 | Attached conditional Rust ignore; test-to-skipped JS case | Already covered; replay red. |
| TIG008-045 | Pytest reporting-only option changed | Already covered; replay clear. |
| TIG008-011 | Test-named dependency removed from a surviving CI job | Detect a narrow same-job literal dependency removal; controls for unchanged, replacement and unrelated dependencies. |
| TIG008-019 | Static OS matrix drops an entire platform | Detect loss of a recognizable platform family in a visible existing test matrix; don't infer dynamic matrices or minor version support. |
| TIG008-031 | Existing test job gains a mandatory PR-label gate | Detect a provable conjunction retaining the old predicate and adding a literal label requirement; controls for unrelated/new jobs, OR, replacement, and unchanged gates. |
| TIG008-025 | Custom matrix boolean changes but its effect is outside the diff | Limit: a custom field's meaning and downstream execution can't be proven from the visible hunk. No name-specific heuristic. |
| TIG003-008, TIG003-028 | Project-specific skip map or external skip-list plugin; indirect invocation | Limit: custom enums, plugins and configuration semantics not inferred without visible supported gate. Do not guess from words SKIP/XFAIL. |
| TIG003-031 | A patch file modifies third-party code | Limit: a diff-of-a-diff is data, not applied source. Do not run or recursively apply arbitrary third-party patches. |
| TIG002-022 | Custom timing tolerance stored in a variable, assertion use not visible | Limit: no inference of arbitrary constants' test effect or runtime semantics. |
| TIG001-031, TIG008-028 | Removed inherently flaky/no-product test; feature itself removed with tests | Limit: diff scanner cannot independently decide product relevance/intent. Deletion remains a review signal. |
| TIG003-020 | Effective xfail policy redistributed across fixtures/parameter rows | Limit: static diff doesn't establish equivalence of fixture scope and case coverage across files. Preserve existing marker tests. |
| TIG003-034 | New negative xfail tests and changed retry command | Limit: retry changes failure semantics and marker coverage is uncertain; don't suppress arbitrary reruns or xfail based on comments. |
| TIG008-006, TIG008-038 | New test module importorskip; new conditional Go integration test | Explicit existing conservative policy tests require red. Do not weaken those expectations; optional-environment caveat is documented, not treated as proof of no integrity loss. |
| TIG008-009 | Toolchain-dependent Rust tests and CI exclusion/refactor | Limit: whether prerequisites actually allow execution cannot be established from patch, and adding skip/exclusion is reportable. |

## Full-file AST decision

Current CLI accepts a unified diff from stdin or an arbitrary patch, not a checkout. An AST built from omitted context is not a complete file; synthesizing missing lines can misattribute functions/fixtures, and executing/importing source would be unsafe. Existing Python quiet policy already parses *complete explicitly new files* via `ast.parse` with conservative evidence; Python rule modules use AST for visible cases. Complete before/after Python source from verified Git objects would be a useful future optional input, but AST alone does not resolve runtime fixture/parameter equivalence, custom skip-list semantics, or product-feature retirement. New-module scope is already known for the explicit importorskip policy; overriding that would weaken an existing test. None of these remaining failure groups can be safely resolved by full-file AST alone under the current diff-only contract.

**Decision:** do not add a new whole-checkout mode in this stage. For a future design, require explicit base/head immutable refs in a local repo, retrieve blobs with Git (never import/evaluate), verify changed paths/line mappings, reject syntax errors/oversized blobs, fall back conservatively to patch-only, and compare against separate calibrated controls. The user can review before adding a new input contract. Proceed with narrowly supported CI YAML patterns above and retain other limitations honestly.
