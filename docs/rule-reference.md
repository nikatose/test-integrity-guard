# Rule reference

Test Integrity Guard reports review signals in unified Git diffs. Findings are warnings by default; added skip/xfail/focused-test behavior, early returns, test files moved out of recognized test paths, and added CI/configuration settings that disable tests or allow test failures are errors. Removed CI test commands remain warnings. A finding is a prompt for human review, not a verdict that a change is incorrect.

## Where rules run

Rules are applied only to files matching the test-path conventions described in the [detailed usage](usage-and-limitations.md#scope-and-limitations). The analyzer examines diff hunks rather than loading the full repository. Most rules use deterministic line and syntax patterns; TIG009 parses syntactically complete Python hunk fragments with the standard-library AST. The analyzer does not execute tests, resolve imports, or build a full-project syntax tree.

Full-line comments are filtered for the comment prefixes currently recognized by each language family. This is a lightweight filter, not a language parser. Comment-like text inside multiline blocks, string literals, generated code, and unusual formatting can still affect results.

## Rules

| ID | Signal | What is currently recognized | Important limitation |
| --- | --- | --- | --- |
| TIG001 | Removed test definition or test container | Common Python test functions/classes, including CamelCase `unittest` methods and conservative cross-file matching for moved Python tests; JavaScript test and suite declarations; Go `TestXxx` functions; Rust test functions; Ruby RSpec examples/groups; Java, Kotlin, and C# test annotations/containers; PHP/PHPUnit `test*` methods. | A removed helper or dynamically registered test may not be recognized. Some suite/container declarations are intentionally treated as test structure. Quiet whole-file replacement requires one-to-one complete evidence; non-identical replacements outside Python/JS/TS are conservative. |
| TIG002 | Removed assertion or expected-exception check | Common Python assertions and `pytest.raises`; JavaScript/Jest-style expectations; Go testing and common testify/assert or testify/require methods; Rust assertion macros; selected Java, Kotlin, Ruby, and .NET assertion APIs. | Detection is based on recognized line patterns. Assertions split across lines, wrapped in helpers, or expressed through custom APIs may be missed. Direct context-only masking in Python/JS/TS is detected when both standalone delimiters and an unchanged enclosing test header are visible in one hunk; quiet requires sufficient body evidence before blocking. |
| TIG003 | Added skip or ignore behavior | Common pytest/unittest skip markers and calls; Jest/Vitest skip/todo declarations; Mocha skip calls; direct existing Playwright test-to-fixme replacement; Rust `#[ignore]`; selected xUnit, NUnit, MSTest, JUnit, TestNG, and PHPUnit-style markers/calls. | The rule detects recognized additions, not every framework's skip mechanism. Conditional logic and indirect helpers may not be understood. Pytest fixture skip inference is limited to a visible added skip call in the decorated fixture body, not comments or sibling functions. The quiet policy warns instead of blocking only the narrowly verified conditional skip of a newly added standalone pytest test module (see README); strict mode and all uncertain/existing-test skips remain errors. |
| TIG004 | Weakened assertion | Selected strict-to-inclusive comparisons, broader exception expectations, removed pytest `raises(match=...)` constraints, selected truthiness changes, known matcher weakenings, a larger explicit pytest.approx numeric tolerance, and a loosened literal AssertJ numerical bound on the same visible receiver, and an isolated replacement of a nonempty literal sequence with a same-receiver exact-length check in Python and JS/TS (JSON-compatible arrays). | Only narrow, explicitly recognized transformations are reported. The rule does not compare arbitrary program semantics or infer whether a new assertion is equivalent. |
| TIG005 | Added expected-failure marker | Recognized pytest/unittest expected-failure markers/calls and Jest `test.failing()` / `it.failing()` declarations. | Framework-specific and custom expected-failure mechanisms outside the recognized patterns may be missed. |
| TIG006 | Added focused-test modifier | Recognized focused declarations such as Jest/Vitest `only` modifiers and common focused suite/test forms. | Dynamically constructed declarations and uncommon framework syntax may not be recognized. |
| TIG007 | Removed parameterized case or data source | Selected pytest/parameterized decorators, unittest subtests, Rust rstest case/value/matrix markers, Jest/Vitest `each` declarations, common JUnit/.NET data-source annotations, and PHPUnit `#[DataProvider]` / `#[DataProviderExternal]` attributes. | The rule recognizes a limited set of data-source forms. Removing data indirectly or changing data in place may not be detected. |
| TIG008 | Tests excluded by configuration or CI | Selected pytest and Jest/Vitest configuration patterns; removed CI test commands; shell failure suppression; GitHub Actions `continue-on-error` tied to a visible test step or job; GitLab `allow_failure` tied to a job's `script`. | The YAML reader is intentionally narrow and diff-local. Other CI providers, dynamic settings, and incomplete hunks may not be recognized. |
| TIG009 | Early return in a test | Python only. Added `return` statements, including value returns, that are reachable before an assertion or explicit skip on at least one path. The hunk is parsed with Python AST; checks in another branch do not protect the return. | The test definition must be visible and the hunk must be syntactically complete enough to parse. Nested helper returns are ignored; other languages are not covered. |

## Interpreting findings

- Review the complete diff and surrounding test code before acting.
- An intentional test deletion, skip, or assertion change can be correct; document the reason in the pull request.
- A clean scan does not prove that tests are strong or that no weakening occurred.
- A warning does not prove malicious intent or even that the test became weaker.
- If a pattern is missed or incorrectly reported, provide a minimal unified diff and identify the language, framework, and expected result in an issue.

## Compatibility and maintenance

The recognized patterns are heuristic and evolve over time. The README is the concise overview; this page records the intended scope and the main limitations of each rule. When a rule changes, its positive and negative regression tests should be updated together with this reference.

## TIG008: tests excluded by configuration or CI

Recognizes a small set of pytest, Jest/Vitest and CI patterns. Other ways of narrowing a run are not detected.

CI command replacements are matched one-to-one in a contiguous changed region of the same diff hunk. Simple scalar/list/block formatting is recognized; identical command text in a different job or omitted context is not proof of equivalent execution. Explicit YAML metadata and clear echo/installation references are not test commands. Failure flags must be direct attributes of a visible GitHub Actions step/job or GitLab job with a recognized test invocation in that same hunk. Literal true flags, including inline YAML comments, and shell failure suppression such as `pytest || :` are recognized. Dynamic expressions, arbitrary aliases and shell control flow, conditional nested rules and scope across omitted hunks are not inferred. A standalone mandatory or negated literal pull-request-label condition added directly to an existing visible test job is recognized, including a partial test-named matrix when corroborated by unchanged strategy/matrix keys.

## TIG009: early return in a test

Python only. Flags an added `return`, with or without a value, when at least one path can reach it before an assertion or explicit skip. Uses AST control-flow traversal within a syntactically complete diff hunk; nested helper returns and returns after checks on that path are ignored.

## v0.4.1 release notes

An already skipped xUnit test whose old non-empty skip-reason string changes to another string or identifier on the same visible method is not considered a new skip. A context-aligned skip reassigned to another previously running test remains blocking. The owner approved making recognized TIG004 weakenings (including the newly recognized pytest.approx and AssertJ numeric changes) red in Quiet in the v0.4.1 alpha release. Strict remains unchanged; narrower tolerances must not trigger TIG004. See the [product decision](owner-policy-20261226.md). See the [development diagnosis](../evaluation/v041-development-diagnosis.md), including the no-path-based-exception design.
