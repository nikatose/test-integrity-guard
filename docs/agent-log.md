# Agent log

## Stage 1 — pytest collection bypasses

- Base: `8071e7084f4ce548d5b9bc4f0aa2d164d0eadf6b`.
- Added regression coverage for module-level `__test__ = False`, function-level `test_a.__test__ = False`, same-scope duplicate test definitions that discard the original assertion, and module-level `skip(allow_module_level=True)` imported from pytest.
- Added clean controls for `__test__ = True`, function-local `__test__ = False`, same-named tests in separate classes, and a `skip` helper imported from a non-pytest module.
- Changed TIG003 detection to recognize pytest collection opt-outs and the explicit pytest module-level skip import.
- Changed same-scope redefinition handling so the duplicate definition does not hide deleted assertions from TIG002. Existing class methods are not treated as same-scope module-level redefinitions.
- Validation: PR #291 commit `4b96f7b48be6c3774eab75e5e542d873bf3ea790` passed all GitHub Actions jobs: Python 3.10–3.13 test matrix, labeled benchmark, external evaluation v1, and the pinned scanner workflow. The suite adds 8 regression tests to the 400-test baseline (408 expected total). No tests or benchmark expectations were removed or weakened.
- Measured: the benchmark and external-evaluation jobs both completed successfully; the workflow reported no regression. The run did not expose per-PR external sample measurements because that sample is reserved for Stage 2.
- Follow-up commit: `9ae93f42fdbf92716c4f7f685c36aa26c0081463` limits `__test__ = False` detection to top-level statements and adds a clean local-variable regression test.
- Not done: no TIG009 edge cases or new language support added.
