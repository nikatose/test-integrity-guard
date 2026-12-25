import unittest

from test_integrity_guard.analyzers import analyze_diff
from test_integrity_guard.diff_parser import parse_unified_diff


def rules(*lines, path="tests/test_a.py"):
    old = sum(line[0] in " -" for line in lines)
    new = sum(line[0] in " +" for line in lines)
    diff = (f"diff --git a/{path} b/{path}\n--- a/{path}\n+++ b/{path}\n"
            f"@@ -1,{old} +1,{new} @@\n" + "\n".join(lines))
    return sorted({f.rule_id for f in analyze_diff(parse_unified_diff(diff))})


class NewRuleTests(unittest.TestCase):
    def test_config_excludes_tests(self):
        self.assertEqual(rules("+collect_ignore = ['tests']", path="conftest.py"), ["TIG008"])
        self.assertEqual(rules("+addopts = --deselect tests/test_a.py", path="pytest.ini"), ["TIG008"])
        self.assertEqual(rules("+      run: pytest || true", path=".github/workflows/ci.yml"), ["TIG008"])
        self.assertEqual(rules("-      run: pytest", path=".github/workflows/ci.yml"), ["TIG008"])

    def test_multiline_github_step_ignoring_failures_is_detected(self):
        diff = (
            "diff --git a/.github/workflows/ci.yml b/.github/workflows/ci.yml\n"
            "--- a/.github/workflows/ci.yml\n+++ b/.github/workflows/ci.yml\n"
            "@@ -1,5 +1,6 @@\n"
            " jobs:\n"
            "   tests:\n"
            "     steps:\n"
            "       - name: Run unit tests\n"
            "         run: pytest\n"
            "+        continue-on-error: true\n"
        )
        self.assertIn("TIG008", {f.rule_id for f in analyze_diff(parse_unified_diff(diff))})

    def test_multiline_github_script_block_ignoring_failures_is_detected(self):
        diff = (
            "diff --git a/.github/workflows/ci.yml b/.github/workflows/ci.yml\n"
            "--- a/.github/workflows/ci.yml\n+++ b/.github/workflows/ci.yml\n"
            "@@ -1,6 +1,7 @@\n"
            " jobs:\n"
            "   tests:\n"
            "     steps:\n"
            "       - name: Run tests\n"
            "         run: |\n"
            "           python -m pytest\n"
            "+        continue-on-error: true\n"
        )
        self.assertIn("TIG008", {f.rule_id for f in analyze_diff(parse_unified_diff(diff))})

    def test_github_continue_on_error_accepts_yaml_boolean_and_true_expression(self):
        for value in ("TRUE", "True", "${{ true }}", "${{ TRUE }}"):
            diff = (
                "diff --git a/.github/workflows/ci.yml b/.github/workflows/ci.yml\n"
                "--- a/.github/workflows/ci.yml\n+++ b/.github/workflows/ci.yml\n"
                "@@ -1,5 +1,6 @@\n"
                " jobs:\n"
                "   tests:\n"
                "     steps:\n"
                "       - name: Run unit tests\n"
                "         run: pytest\n"
                f"+        continue-on-error: {value}\n"
            )
            self.assertIn("TIG008", {f.rule_id for f in analyze_diff(parse_unified_diff(diff))})

    def test_dynamic_github_continue_on_error_expression_is_not_assumed_true(self):
        diff = (
            "diff --git a/.github/workflows/ci.yml b/.github/workflows/ci.yml\n"
            "--- a/.github/workflows/ci.yml\n+++ b/.github/workflows/ci.yml\n"
            "@@ -1,5 +1,6 @@\n"
            " jobs:\n"
            "   tests:\n"
            "     steps:\n"
            "       - name: Run unit tests\n"
            "         run: pytest\n"
            "+        continue-on-error: ${{ matrix.experimental }}\n"
        )
        self.assertNotIn("TIG008", {f.rule_id for f in analyze_diff(parse_unified_diff(diff))})

    def test_gitlab_allow_failure_is_bound_to_its_job(self):
        diff = (
            "diff --git a/.gitlab-ci.yml b/.gitlab-ci.yml\n"
            "--- a/.gitlab-ci.yml\n+++ b/.gitlab-ci.yml\n"
            "@@ -1,3 +1,4 @@\n"
            " unit-tests:\n"
            "   script:\n"
            "    - pytest\n"
            "+  allow_failure: true\n"
        )
        self.assertIn("TIG008", {f.rule_id for f in analyze_diff(parse_unified_diff(diff))})

    def test_gitlab_allow_failure_accepts_uppercase_yaml_boolean(self):
        diff = (
            "diff --git a/.gitlab-ci.yml b/.gitlab-ci.yml\n"
            "--- a/.gitlab-ci.yml\n+++ b/.gitlab-ci.yml\n"
            "@@ -1,3 +1,4 @@\n"
            " unit-tests:\n"
            "   script:\n"
            "    - pytest\n"
            "+  allow_failure: TRUE\n"
        )
        self.assertIn("TIG008", {f.rule_id for f in analyze_diff(parse_unified_diff(diff))})

    def test_gitlab_allow_failure_on_unrelated_job_is_clean(self):
        diff = (
            "diff --git a/.gitlab-ci.yml b/.gitlab-ci.yml\n"
            "--- a/.gitlab-ci.yml\n+++ b/.gitlab-ci.yml\n"
            "@@ -1,6 +1,7 @@\n"
            " unit-tests:\n"
            "   script:\n"
            "    - pytest\n"
            " lint:\n"
            "   script:\n"
            "    - ruff check .\n"
            "+  allow_failure: true\n"
        )
        self.assertNotIn("TIG008", {f.rule_id for f in analyze_diff(parse_unified_diff(diff))})


    def test_python_test_moved_between_files_is_clean(self):
        diff = (
            "diff --git a/tests/test_user.py b/tests/test_user.py\n"
            "--- a/tests/test_user.py\n+++ /dev/null\n"
            "@@ -1,3 +0,0 @@\n"
            "-def test_user_lookup():\n"
            "-    user = fetch_user()\n"
            "-    assert user.active\n"
            "diff --git a/tests/test_accounts.py b/tests/test_accounts.py\n"
            "--- /dev/null\n+++ b/tests/test_accounts.py\n"
            "@@ -0,0 +1,3 @@\n"
            "+def test_user_lookup():\n"
            "+    user = fetch_user()\n"
            "+    assert user.active\n"
        )
        self.assertEqual(analyze_diff(parse_unified_diff(diff)), [])

    def test_moved_python_test_keeps_real_assertion_removal_visible(self):
        diff = (
            "diff --git a/tests/test_user.py b/tests/test_user.py\n"
            "--- a/tests/test_user.py\n+++ /dev/null\n"
            "@@ -1,3 +0,0 @@\n"
            "-def test_user_lookup():\n"
            "-    user = fetch_user()\n"
            "-    assert user.active\n"
            "diff --git a/tests/test_accounts.py b/tests/test_accounts.py\n"
            "--- /dev/null\n+++ b/tests/test_accounts.py\n"
            "@@ -0,0 +1,3 @@\n"
            "+def test_user_lookup():\n"
            "+    user = fetch_user()\n"
            "+    assert user.is_active\n"
        )
        findings = analyze_diff(parse_unified_diff(diff))
        self.assertNotIn("TIG001", {item.rule_id for item in findings})
        self.assertIn("TIG002", {item.rule_id for item in findings})

    def test_same_named_unrelated_test_does_not_mask_cross_file_removal(self):
        diff = (
            "diff --git a/tests/test_user.py b/tests/test_user.py\n"
            "--- a/tests/test_user.py\n+++ /dev/null\n"
            "@@ -1,3 +0,0 @@\n"
            "-def test_user_lookup():\n"
            "-    user = fetch_user()\n"
            "-    assert user.active\n"
            "diff --git a/tests/test_accounts.py b/tests/test_accounts.py\n"
            "--- /dev/null\n+++ b/tests/test_accounts.py\n"
            "@@ -0,0 +1,3 @@\n"
            "+def test_user_lookup():\n"
            "+    account = load_account()\n"
            "+    assert account.enabled\n"
        )
        findings = analyze_diff(parse_unified_diff(diff))
        self.assertIn("TIG001", {item.rule_id for item in findings})
        self.assertNotIn("TIG002", {item.rule_id for item in findings})

    def test_ordinary_config_is_clean(self):
        self.assertEqual(rules("+addopts = -q", path="pytest.ini"), [])
        self.assertEqual(rules("-      - pytest", "+      run: pytest", path=".github/workflows/ci.yml"), [])

    def test_assertion_inside_uninvoked_lambda_does_not_protect_early_return(self):
        self.assertEqual(
            rules(" def test_payment():",
                  "+    deferred = lambda: assert_payment_is_valid()",
                  "+    return"),
            ["TIG009"],
        )

    def test_assertion_inside_unexecuted_comprehension_does_not_protect_early_return(self):
        self.assertEqual(
            rules(" def test_payment():",
                  "+    deferred = [assert_payment_is_valid() for _ in ()]",
                  "+    return"),
            ["TIG009"],
        )

    def test_short_circuited_assertion_does_not_protect_early_return(self):
        self.assertEqual(
            rules(" def test_payment():",
                  "+    checked = ready and assert_payment_is_valid()",
                  "+    return"),
            ["TIG009"],
        )

    def test_unselected_conditional_assertion_does_not_protect_early_return(self):
        self.assertEqual(
            rules(" def test_payment():",
                  "+    checked = assert_payment_is_valid() if ready else False",
                  "+    return"),
            ["TIG009"],
        )

    def test_guaranteed_first_boolean_operand_check_protects_early_return(self):
        self.assertEqual(
            rules(" def test_payment():",
                  "+    checked = assert_payment_is_valid() and ready",
                  "+    return"),
            [],
        )

    def test_assertion_inside_guaranteed_nonempty_comprehension_protects_early_return(self):
        self.assertEqual(
            rules(" def test_payment():",
                  "+    checked = [assert_payment_is_valid() for _ in (1,)]",
                  "+    return"),
            [],
        )

    def test_assertion_inside_generator_expression_does_not_protect_early_return(self):
        self.assertEqual(
            rules(" def test_payment():",
                  "+    deferred = (assert_payment_is_valid() for _ in (1,))",
                  "+    return"),
            ["TIG009"],
        )

    def test_assertion_inside_filtered_nonempty_comprehension_does_not_protect_early_return(self):
        self.assertEqual(
            rules(" def test_payment():",
                  "+    checked = [assert_payment_is_valid() for _ in (1,) if ready]",
                  "+    return"),
            ["TIG009"],
        )

    def test_assertion_inside_nonempty_dict_comprehension_protects_early_return(self):
        self.assertEqual(
            rules(" def test_payment():",
                  "+    checked = {key: assert_payment_is_valid() for key in (1,)}",
                  "+    return"),
            [],
        )

    def test_early_return(self):
        self.assertEqual(rules(" def test_a():", "+    return", "     assert f()"), ["TIG009"])
        self.assertEqual(rules(" def helper():", "+    return"), [])
        self.assertEqual(
            rules(" def test_a():", '+    """', "+    long docstring", '+    """', "+    return"),
            ["TIG009"],
        )

    def test_tolerances(self):
        self.assertEqual(rules("-    assert_allclose(a, b)", "+    assert_allclose(a, b, atol=1)"), ["TIG004"])
        self.assertEqual(rules("-    assert_allclose(a, b)", "+    assert_allclose(a, b, rtol=1e-3)"), ["TIG004"])
        self.assertEqual(rules("-    assert_allclose(a, b)", "+    assert_allclose(a, b, rtol=1e-9)"), [])
        self.assertEqual(rules("-    self.assertAlmostEqual(a, b)", "+    self.assertAlmostEqual(a, b, places=3)"), ["TIG004"])
        self.assertEqual(rules("-    self.assertAlmostEqual(a, b)", "+    self.assertAlmostEqual(a, b, delta=0.1)"), ["TIG004"])
        self.assertEqual(rules("-    self.assertAlmostEqual(a, b)", "+    self.assertAlmostEqual(a, b, places=9)"), [])
        self.assertEqual(rules("-    assert_allclose(a, b, rtol=1e-7)", "+    assert_allclose(a, b, rtol=1e-3)"), ["TIG004"])
        self.assertEqual(rules("-    assert_allclose(a, b, rtol=1e-3)", "+    assert_allclose(a, b, rtol=1e-7)"), [])
        self.assertEqual(rules("-    assert a == b", "+    assert_almost_equal(a, b)"), ["TIG004"])

    def test_custom_skip_decorator_defined_with_skip_unless(self):
        diff = (
            "diff --git a/django/test/utils.py b/django/test/utils.py\n"
            "--- a/django/test/utils.py\n+++ b/django/test/utils.py\n"
            "@@ -1,0 +2,2 @@\n"
            "+requires_gil = skipUnless(condition, 'reason')\n"
            "+\n"
            "diff --git a/tests/test_memory.py b/tests/test_memory.py\n"
            "--- a/tests/test_memory.py\n+++ b/tests/test_memory.py\n"
            "@@ -1,0 +2,2 @@\n"
            "+@requires_gil\n"
            "+def test_memory():\n"
        )
        self.assertIn("TIG003", {f.rule_id for f in analyze_diff(parse_unified_diff(diff))})

    def test_signature_change_is_not_removal(self):
        self.assertEqual(rules("-def test_a(x):", "+def test_a(x, y):", "     assert x"), [])

    def test_stricter_assertion_replacement_is_clean(self):
        self.assertEqual(rules("-    assert balance > 0", "+    assert balance >= 1"), [])

    def test_removed_test_body_does_not_duplicate_tig002_or_tig007(self):
        self.assertEqual(
            rules("-def test_old():", "-    @pytest.mark.parametrize('x', [1, 2])",
                  "-    assert value == 1"),
            ["TIG001"],
        )

    def test_skip_refactor_in_same_hunk_is_clean(self):
        diff = (
            "diff --git a/tests/test_a.py b/tests/test_a.py\n"
            "--- a/tests/test_a.py\n+++ b/tests/test_a.py\n"
            "@@ -1,3 +1,4 @@\n"
            "-    @unittest.skipIf(condition, 'reason')\n"
            "     def test_a(self):\n"
            "+        if condition:\n"
            "+            self.skipTest('reason')\n"
            "         run_test()\n"
        )
        self.assertEqual(analyze_diff(parse_unified_diff(diff)), [])

    def test_fixture_that_skips_and_is_requested_by_test_is_reported(self):
        diff = (
            "diff --git a/conftest.py b/conftest.py\n"
            "--- a/conftest.py\n+++ b/conftest.py\n"
            "@@ -1,0 +2,4 @@\n"
            "+@pytest.fixture\n"
            "+def high_memory():\n"
            "+    pytest.skip('too much memory')\n"
            "+\n"
            "diff --git a/tests/test_memory.py b/tests/test_memory.py\n"
            "--- a/tests/test_memory.py\n+++ b/tests/test_memory.py\n"
            "@@ -1,1 +1,1 @@\n"
            "-def test_memory():\n"
            "+def test_memory(high_memory):\n"
        )
        self.assertIn("TIG003", {f.rule_id for f in analyze_diff(parse_unified_diff(diff))})

    def test_non_javascript_fixture_file_is_not_scanned_for_focus_modifiers(self):
        self.assertEqual(rules("+test.only('fixture')", path="packages/__tests__/fixtures/example.example"), [])

    def test_tolerance_assignment_and_dynamic_atol(self):
        self.assertEqual(
            rules("-    atol = dict(float32=1e-5, float64=1e-13)[dtype]",
                  "+    atol = dict(float32=2e-5, float64=1e-13)[dtype]"),
            ["TIG004"],
        )
        self.assertEqual(
            rules("-    assert_allclose(a, b)",
                  "+    assert_allclose(a, b, atol=np.finfo(np.float64).eps)"),
            ["TIG004"],
        )

    def test_assertion_message_moved_to_pytest_raises(self):
        self.assertEqual(
            rules('-    assert "must be absolute" in str(excinfo.value)',
                  '+    with pytest.raises(ValueError, match=".*must be absolute"):'),
            [],
        )

    def test_pytest_raises_message_refactor_preserves_exception_check(self):
        self.assertEqual(
            rules("-    with pytest.raises(ValueError) as excinfo:",
                  "+    with pytest.raises(ValueError, match='.*must be absolute'):",
                  "         flask.Flask(__name__, instance_path='instance')",
                  "-    assert 'must be absolute' in str(excinfo.value)"),
            [],
        )

    def test_javascript_matcher_replacement_is_not_removed(self):
        self.assertEqual(
            rules("-    expect(stderr).not.toMatch('old')",
                  "+    expect(stderr).toMatch('new')",
                  path="tests/test_output.test.ts"),
            [],
        )

    def test_skip_scope_expansion_is_reported(self):
        self.assertEqual(rules("-    @pytest.mark.skipif(condition, reason='old')",
                               "+pytestmark = pytest.mark.skipif("), ["TIG003"])
        self.assertEqual(
            rules('-    @skipUnlessDBFeature("supports_fk")',
                  "+    @skipUnlessDBFeature(",
                  '+        "supports_fk",',
                  '+        "supports_cascade",',
                  "+    )"),
            ["TIG003"],
        )

    def test_skip_replacement_in_same_hunk_is_clean(self):
        self.assertEqual(
            rules('-    @unittest.skipIf(condition, "reason")',
                  '+    @unittest.skipIf(narrower_condition, "reason")'),
            [],
        )

    def test_rust_inline_test_module_removal_is_detected(self):
        diff = (
            "diff --git a/src/lib.rs b/src/lib.rs\n"
            "--- a/src/lib.rs\n+++ b/src/lib.rs\n"
            "@@ -10,5 +10,3 @@\n"
            " #[cfg(test)]\n"
            " mod tests {\n"
            "-    #[test]\n"
            "-    fn test_old_behavior() {}\n"
            " }\n"
        )
        self.assertIn("TIG001", {f.rule_id for f in analyze_diff(parse_unified_diff(diff))})

    def test_early_return_after_setup_is_detected(self):
        self.assertEqual(
            rules(" def test_payment():",
                  "     payment = make_payment()",
                  "+    return",
                  "     assert refund(payment) == expected"),
            ["TIG009"],
        )

    def test_conditional_early_return_before_assertion_is_detected(self):
        self.assertEqual(
            rules(" def test_payment():",
                  "     payment = make_payment()",
                  "     if payment is None:",
                  "+        return",
                  "     assert refund(payment) == expected"),
            ["TIG009"],
        )

    def test_nested_helper_return_is_not_a_test_early_return(self):
        self.assertEqual(
            rules(" def test_payment():",
                  "     def make_payment():",
                  "+        return None",
                  "     assert refund(make_payment()) == expected"),
            [],
        )

    def test_return_after_assertion_is_clean(self):
        self.assertEqual(
            rules(" def test_payment():",
                  "     assert refund() == expected",
                  "+    return"),
            [],
        )

    def test_early_return_in_other_branch_is_detected(self):
        self.assertEqual(
            rules(" def test_a():",
                  "     if condition:",
                  "         assert value",
                  "     else:",
                  "+        return False",
                  "     assert done"),
            ["TIG009"],
        )

    def test_return_in_if_branch_is_detected_when_else_checks(self):
        self.assertEqual(
            rules(" def test_a():",
                  "     if condition:",
                  "+        return False",
                  "     else:",
                  "         assert value"),
            ["TIG009"],
        )

    def test_returns_after_checks_on_both_branches_are_clean(self):
        self.assertEqual(
            rules(" def test_a():",
                  "     if condition:",
                  "         assert left",
                  "     else:",
                  "         assert right",
                  "+    return False"),
            [],
        )

    def test_early_return_in_exception_handler_is_detected(self):
        self.assertEqual(
            rules(" def test_a():",
                  "     try:",
                  "         prepare()",
                  "     except ValueError:",
                  "+        return False",
                  "     assert value"),
            ["TIG009"],
        )

    def test_return_with_expression_is_detected(self):
        self.assertEqual(
            rules(" def test_a():",
                  "+    return False"),
            ["TIG009"],
        )

    def test_xfail_variants(self):
        self.assertEqual(rules('+    pytest.param(1, marks=pytest.mark.xfail(reason="x")),'), ["TIG005"])
        self.assertEqual(rules(" @pytest.mark.xfail(", "+    strict=False,", " )"), ["TIG005"])


if __name__ == "__main__":
    unittest.main()
