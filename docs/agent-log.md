# Agent log

## Stage 1 — pytest collection bypasses

- Base: `8071e7084f4ce548d5b9bc4f0aa2d164d0eadf6b`.
- Added regression coverage for module-level `__test__ = False`, function-level `test_a.__test__ = False`, same-scope duplicate test definitions that discard the original assertion, and module-level `skip(allow_module_level=True)` imported from pytest.
- Added clean controls for `__test__ = True`, same-named tests in separate classes, and a `skip` helper imported from a non-pytest module.
- Changed TIG003 detection to recognize pytest collection opt-outs and the explicit pytest module-level skip import.
- Changed same-scope redefinition handling so the duplicate definition does not hide deleted assertions from TIG002. Existing class methods are not treated as same-scope module-level redefinitions.
- Validation: pending GitHub Actions on the pull request; no tests or benchmark expectations were removed or weakened.
- Not done: no TIG009 edge cases or new language support added.
