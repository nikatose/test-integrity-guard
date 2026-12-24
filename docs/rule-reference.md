# Rule reference

Test Integrity Guard reports line-level signals in unified Git diffs. Every current finding uses warning severity. A finding is a prompt for human review, not a verdict that a change is incorrect.

## Where rules run

Rules are applied only to files matching the test-path conventions described in the [README](../README.md#scope-and-limitations). The analyzer examines changed diff lines; it does not load the repository, execute tests, resolve imports, or build an abstract syntax tree.

Full-line comments are filtered for the comment prefixes currently recognized by each language family. This is a lightweight filter, not a language parser. Comment-like text inside multiline blocks, string literals, generated code, and unusual formatting can still affect results.

## Rules

| ID | Signal | What is currently recognized | Important limitation |
| --- | --- | --- | --- |
| TIG001 | Removed test definition or test container | Common Python test functions/classes, including CamelCase `unittest` methods; JavaScript test and suite declarations; Go `TestXxx` functions; Rust test functions; Ruby RSpec examples/groups; Java, Kotlin, and C# test annotations/containers; PHP/PHPUnit `test*` methods. | A removed helper or dynamically registered test may not be recognized. Some suite/container declarations are intentionally treated as test structure. |
| TIG002 | Removed assertion or expected-exception check | Common Python assertions and `pytest.raises`; JavaScript/Jest-style expectations; Go testing and common testify/assert or testify/require methods; Rust assertion macros; selected Java, Kotlin, Ruby, and .NET assertion APIs. | Detection is based on recognized line patterns. Assertions split across lines, wrapped in helpers, or expressed through custom APIs may be missed. |
| TIG003 | Added skip or ignore behavior | Common pytest/unittest skip markers and calls; Jest/Vitest skip/todo declarations; Mocha skip calls; Rust `#[ignore]`; selected xUnit, NUnit, MSTest, JUnit, TestNG, and PHPUnit-style markers/calls. | The rule detects recognized additions, not every framework's skip mechanism. Conditional logic and indirect helpers may not be understood. |
| TIG004 | Weakened assertion | Selected strict-to-inclusive comparisons, broader exception expectations, removed pytest `raises(match=...)` constraints, selected truthiness changes, and known matcher weakenings in supported frameworks. | Only narrow, explicitly recognized transformations are reported. The rule does not compare arbitrary program semantics or infer whether a new assertion is equivalent. |
| TIG005 | Added expected-failure marker | Recognized pytest/unittest expected-failure markers/calls and Jest `test.failing()` / `it.failing()` declarations. | Framework-specific and custom expected-failure mechanisms outside the recognized patterns may be missed. |
| TIG006 | Added focused-test modifier | Recognized focused declarations such as Jest/Vitest `only` modifiers and common focused suite/test forms. | Dynamically constructed declarations and uncommon framework syntax may not be recognized. |
| TIG007 | Removed parameterized case or data source | Selected pytest/parameterized decorators, unittest subtests, Rust rstest case/value/matrix markers, Jest/Vitest `each` declarations, common JUnit/.NET data-source annotations, and PHPUnit `#[DataProvider]` / `#[DataProviderExternal]` attributes. | The rule recognizes a limited set of data-source forms. Removing data indirectly or changing data in place may not be detected. |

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

## TIG009: early return in a test

Python only. Flags a bare `return` before the test reaches an assertion or explicit skip, when the test `def` is visible in the diff context. Nested helper returns and returns after checks are ignored.
