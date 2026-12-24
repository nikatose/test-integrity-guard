import unittest

from test_integrity_guard.analyzers import analyze_diff
from test_integrity_guard.assertion_rules import _split_call_arguments, _weakening
from test_integrity_guard.diff_parser import parse_unified_diff


class WeakenedAssertionTests(unittest.TestCase):
    def test_strict_comparison_becoming_inclusive_is_detected(self):
        message = _weakening("assert balance > 0", "assert balance >= 0")
        self.assertIn("weakened", message)

    def test_python_truthiness_assertion_weakened_to_non_none_is_detected(self):
        message = _weakening(
            "assert response",
            "assert response is not None",
        )
        self.assertIn("truthiness", message)

    def test_python_truthiness_change_with_different_expression_is_not_reported(self):
        self.assertIsNone(
            _weakening(
                "assert response",
                "assert result is not None",
            )
        )

    def test_argument_splitter_preserves_commas_after_escaped_quotes(self):
        backslash = chr(92)
        arguments = '"escaped ' + backslash + '", still string", actual'
        self.assertEqual(
            _split_call_arguments(arguments),
            ['"escaped ' + backslash + '", still string"', "actual"],
        )

    def test_junit_weakening_with_escaped_quote_and_comma_is_detected(self):
        backslash = chr(92)
        old = 'assertEquals("escaped ' + backslash + '", still string", actual)'
        new = 'assertNotNull(actual)'
        self.assertIn("no longer checked", _weakening(old, new))

    def test_unrelated_comparison_is_not_reported(self):
        self.assertIsNone(_weakening("assert balance > 0", "assert balance >= 1"))

    def test_expected_exception_broadened_to_exception_is_detected(self):
        message = _weakening(
            "with pytest.raises(ValueError):",
            "with pytest.raises(Exception):",
        )
        self.assertIn("broadened", message)

    def test_fully_qualified_builtin_exception_is_recognized_as_broad(self):
        message = _weakening(
            "with pytest.raises(builtins.ValueError):",
            "with pytest.raises(builtins.Exception):",
        )
        self.assertIn("broadened", message)

    def test_fully_qualified_base_exception_to_exception_is_not_broadening(self):
        self.assertIsNone(
            _weakening(
                "with pytest.raises(builtins.BaseException):",
                "with pytest.raises(Exception):",
            )
        )

    def test_fully_qualified_builtin_exception_to_short_name_is_not_reported(self):
        self.assertIsNone(
            _weakening(
                "with pytest.raises(builtins.Exception):",
                "with pytest.raises(Exception):",
            )
        )

    def test_exception_narrowing_is_not_reported(self):
        self.assertIsNone(
            _weakening(
                "with pytest.raises(Exception):",
                "with pytest.raises(ValueError):",
            )
        )

    def test_unittest_comparison_helper_is_detected(self):
        message = _weakening(
            "self.assertGreater(actual, 10)",
            "self.assertGreaterEqual(actual, 10)",
        )
        self.assertIn("weakened", message)

    def test_jest_exact_match_weakened_to_truthy(self):
        message = _weakening(
            "expect(response.status).toBe(200)",
            "expect(response.status).toBeTruthy()",
        )
        self.assertIn("toBeTruthy", message)

    def test_vitest_strict_equality_weakened_to_equality(self):
        message = _weakening(
            "expect(result).toStrictEqual(expected)",
            "expect(result).toEqual(expected)",
        )
        self.assertIn("toStrictEqual", message)

    def test_jest_to_equal_weakened_to_match_object(self):
        message = _weakening(
            "expect(result).toEqual(expected)",
            "expect(result).toMatchObject(expected)",
        )
        self.assertIn("toMatchObject", message)

    def test_vitest_to_strict_equal_weakened_to_match_object(self):
        message = _weakening(
            "expect(result).toStrictEqual(expected)",
            "expect(result).toMatchObject(expected)",
        )
        self.assertIn("toMatchObject", message)

    def test_analyzer_emits_tig004_for_jest_match_object_weakening(self):
        diff = (
            "diff --git a/src/payment.test.ts b/src/payment.test.ts\n"
            "--- a/src/payment.test.ts\n+++ b/src/payment.test.ts\n"
            "@@ -1 +1 @@\n"
            "-expect(result).toEqual(expected)\n"
            "+expect(result).toMatchObject(expected)\n"
        )
        findings = analyze_diff(parse_unified_diff(diff))
        self.assertEqual([item.rule_id for item in findings], ["TIG004"])

    def test_jest_specific_throw_expectation_broadened(self):
        message = _weakening(
            "expect(run).toThrow(TypeError)",
            "expect(run).toThrow()",
        )
        self.assertIn("specific expectation", message)

    def test_jest_changed_received_expression_is_not_reported(self):
        self.assertIsNone(
            _weakening(
                "expect(response.status).toBe(200)",
                "expect(response.code).toBeTruthy()",
            )
        )

    def test_jest_changed_expected_value_is_not_reported_as_same_matcher(self):
        self.assertIsNone(
            _weakening(
                "expect(response.status).toBe(200)",
                "expect(response.status).toBe(201)",
            )
        )

    def test_junit_assert_equals_weakened_to_not_null(self):
        message = _weakening(
            "assertEquals(200, response.status())",
            "assertNotNull(response.status())",
        )
        self.assertIn("assertNotNull", message)

    def test_junit_qualified_assertion_is_detected(self):
        message = _weakening(
            "Assertions.assertEquals(expected, actual)",
            "Assertions.assertNotNull(actual)",
        )
        self.assertIn("assertNotNull", message)

    def test_junit_typed_exception_broadened(self):
        message = _weakening(
            "assertThrows(IllegalArgumentException.class, () -> service.run())",
            "assertThrows(Exception.class, () -> service.run())",
        )
        self.assertIn("broadened", message)

    def test_kotlin_junit_typed_exception_broadened(self):
        message = _weakening(
            "Assertions.assertThrows(IllegalArgumentException::class.java, executable)",
            "Assertions.assertThrows(Exception::class.java, executable)",
        )
        self.assertIn("broadened", message)

    def test_junit_changed_actual_expression_is_not_reported(self):
        self.assertIsNone(
            _weakening(
                "assertEquals(200, response.status())",
                "assertNotNull(response.code())",
            )
        )

    def test_junit_changed_executable_is_not_reported(self):
        self.assertIsNone(
            _weakening(
                "assertThrows(IllegalArgumentException.class, () -> service.run())",
                "assertThrows(Exception.class, () -> service.stop())",
            )
        )

    def test_analyzer_emits_tig004_for_junit_java(self):
        diff = (
            "diff --git a/src/test/java/PaymentTest.java b/src/test/java/PaymentTest.java\n"
            "--- a/src/test/java/PaymentTest.java\n"
            "+++ b/src/test/java/PaymentTest.java\n"
            "@@ -1 +1 @@\n"
            "-assertEquals(200, response.status())\n"
            "+assertNotNull(response.status())\n"
        )
        findings = analyze_diff(parse_unified_diff(diff))
        self.assertEqual([item.rule_id for item in findings], ["TIG004"])

    def test_analyzer_emits_tig004_for_junit_kotlin(self):
        diff = (
            "diff --git a/src/test/kotlin/PaymentTest.kt b/src/test/kotlin/PaymentTest.kt\n"
            "--- a/src/test/kotlin/PaymentTest.kt\n"
            "+++ b/src/test/kotlin/PaymentTest.kt\n"
            "@@ -1 +1 @@\n"
            "-assertThrows<IllegalArgumentException> { service.run() }\n"
            "+assertThrows<Exception> { service.run() }\n"
        )
        findings = analyze_diff(parse_unified_diff(diff))
        self.assertEqual([item.rule_id for item in findings], ["TIG004"])

    def test_analyzer_emits_tig004_instead_of_tig002_for_jest(self):
        diff = (
            "diff --git a/src/payment.test.ts b/src/payment.test.ts\n"
            "--- a/src/payment.test.ts\n"
            "+++ b/src/payment.test.ts\n"
            "@@ -1 +1 @@\n"
            "-expect(response.status).toBe(200)\n"
            "+expect(response.status).toBeTruthy()\n"
        )
        findings = analyze_diff(parse_unified_diff(diff))
        self.assertEqual([item.rule_id for item in findings], ["TIG004"])

    def test_analyzer_emits_tig004_instead_of_tig002_for_vitest(self):
        diff = (
            "diff --git a/tests/payment.spec.js b/tests/payment.spec.js\n"
            "--- a/tests/payment.spec.js\n"
            "+++ b/tests/payment.spec.js\n"
            "@@ -1 +1 @@\n"
            "-expect(result).toStrictEqual(expected)\n"
            "+expect(result).toEqual(expected)\n"
        )
        findings = analyze_diff(parse_unified_diff(diff))
        self.assertEqual([item.rule_id for item in findings], ["TIG004"])

    def test_analyzer_emits_tig004_instead_of_tig002_for_typed_throw(self):
        diff = (
            "diff --git a/tests/payment.test.ts b/tests/payment.test.ts\n"
            "--- a/tests/payment.test.ts\n"
            "+++ b/tests/payment.test.ts\n"
            "@@ -1 +1 @@\n"
            "-expect(run).toThrow(TypeError)\n"
            "+expect(run).toThrow()\n"
        )
        findings = analyze_diff(parse_unified_diff(diff))
        self.assertEqual([item.rule_id for item in findings], ["TIG004"])

    def test_xunit_equal_weakened_to_not_null(self):
        message = _weakening(
            "Assert.Equal(200, response.StatusCode)",
            "Assert.NotNull(response.StatusCode)",
        )
        self.assertIn("non-null", message)

    def test_mstest_are_equal_weakened_to_is_not_null(self):
        message = _weakening(
            "Assert.AreEqual(expected, actual)",
            "Assert.IsNotNull(actual)",
        )
        self.assertIn("non-null", message)

    def test_nunit_equal_constraint_weakened_to_not_null(self):
        message = _weakening(
            "Assert.That(actual, Is.EqualTo(expected))",
            "Assert.That(actual, Is.Not.Null)",
        )
        self.assertIn("non-null", message)

    def test_csharp_typed_exception_broadened(self):
        message = _weakening(
            "Assert.Throws<ArgumentException>(() => service.Run())",
            "Assert.Throws<Exception>(() => service.Run())",
        )
        self.assertIn("broadened", message)

    def test_mstest_typed_exception_broadened(self):
        message = _weakening(
            "Assert.ThrowsException<ArgumentException>(() => service.Run())",
            "Assert.ThrowsException<Exception>(() => service.Run())",
        )
        self.assertIn("broadened", message)

    def test_csharp_changed_actual_is_not_reported(self):
        self.assertIsNone(
            _weakening(
                "Assert.Equal(200, response.StatusCode)",
                "Assert.NotNull(response.Status)",
            )
        )

    def test_csharp_changed_executable_is_not_reported(self):
        self.assertIsNone(
            _weakening(
                "Assert.Throws<ArgumentException>(() => service.Run())",
                "Assert.Throws<Exception>(() => service.Stop())",
            )
        )

    def test_analyzer_emits_tig004_for_xunit(self):
        diff = (
            "diff --git a/tests/PaymentTests.cs b/tests/PaymentTests.cs\n"
            "--- a/tests/PaymentTests.cs\n"
            "+++ b/tests/PaymentTests.cs\n"
            "@@ -1 +1 @@\n"
            "-Assert.Equal(200, response.StatusCode)\n"
            "+Assert.NotNull(response.StatusCode)\n"
        )
        findings = analyze_diff(parse_unified_diff(diff))
        self.assertEqual([item.rule_id for item in findings], ["TIG004"])

    def test_analyzer_emits_tig004_instead_of_tig002(self):
        diff = (
            "diff --git a/tests/test_balance.py b/tests/test_balance.py\n"
            "--- a/tests/test_balance.py\n"
            "+++ b/tests/test_balance.py\n"
            "@@ -1 +1 @@\n"
            "-    assert balance > 0\n"
            "+    assert balance >= 0\n"
        )
        findings = analyze_diff(parse_unified_diff(diff))
        self.assertEqual([item.rule_id for item in findings], ["TIG004"])
        self.assertEqual(findings[0].line, 1)


    def test_pairs_multiline_assertion_when_only_inner_line_changes(self):
        diff = (
            "diff --git a/tests/test_balance.py b/tests/test_balance.py\n"
            "--- a/tests/test_balance.py\n"
            "+++ b/tests/test_balance.py\n"
            "@@ -1,3 +1,3 @@\n"
            " assert (\n"
            "-    balance > 0\n"
            "+    balance >= 0\n"
            " )\n"
        )
        findings = analyze_diff(parse_unified_diff(diff))
        self.assertEqual([item.rule_id for item in findings], ["TIG004"])
        self.assertEqual(findings[0].line, 2)

    def test_multiline_assertion_with_python_floor_division_is_paired(self):
        diff = (
            "diff --git a/tests/test_balance.py b/tests/test_balance.py\n"
            "--- a/tests/test_balance.py\n"
            "+++ b/tests/test_balance.py\n"
            "@@ -1,5 +1,5 @@\n"
            " assert (\n"
            "     value // factory(\n"
            "         [1, 2]\n"
            "-    ) > 0\n"
            "+    ) >= 0\n"
            " )\n"
        )
        findings = analyze_diff(parse_unified_diff(diff))
        self.assertEqual([item.rule_id for item in findings], ["TIG004"])

    def test_assertions_in_separate_hunks_are_not_paired(self):
        diff = (
            "diff --git a/tests/test_balance.py b/tests/test_balance.py\n"
            "--- a/tests/test_balance.py\n"
            "+++ b/tests/test_balance.py\n"
            "@@ -10 +10,0 @@\n"
            "-    assert balance > 0\n"
            "@@ -11,0 +11 @@\n"
            "+    assert balance >= 0\n"
        )
        findings = analyze_diff(parse_unified_diff(diff))
        self.assertEqual([item.rule_id for item in findings], ["TIG002"])


class GenericAssertionArgumentTests(unittest.TestCase):
    def test_java_generic_commas_do_not_split_assertion_arguments(self):
        message = _weakening(
            "assertEquals(expected, factory.createMap<Key, Value>())",
            "assertNotNull(factory.createMap<Key, Value>())",
        )
        self.assertIn("assertNotNull", message)

    def test_nested_generic_commas_do_not_split_assertion_arguments(self):
        message = _weakening(
            "assertEquals(expected, factory.createMap<Key, List<Value>>())",
            "assertNotNull(factory.createMap<Key, List<Value>>())",
        )
        self.assertIn("assertNotNull", message)

    def test_generic_commas_are_handled_in_csharp_assertions(self):
        message = _weakening(
            "Assert.Equal(expected, factory.CreateMap<Key, Value>())",
            "Assert.NotNull(factory.CreateMap<Key, Value>())",
        )
        self.assertIn("non-null", message)

    def test_comparison_operators_do_not_create_generic_nesting(self):
        self.assertEqual(
            _split_call_arguments("left < limit, right > floor"),
            ["left < limit", "right > floor"],
        )


class JestRelationalWeakeningTests(unittest.TestCase):
    def test_greater_than_weakened_to_greater_than_or_equal(self):
        message = _weakening(
            "expect(score).toBeGreaterThan(10)",
            "expect(score).toBeGreaterThanOrEqual(10)",
        )
        self.assertIn("toBeGreaterThanOrEqual", message)

    def test_less_than_weakened_to_less_than_or_equal(self):
        message = _weakening(
            "expect(score).toBeLessThan(10)",
            "expect(score).toBeLessThanOrEqual(10)",
        )
        self.assertIn("toBeLessThanOrEqual", message)

    def test_changed_operand_is_not_reported(self):
        self.assertIsNone(
            _weakening(
                "expect(score).toBeGreaterThan(10)",
                "expect(score).toBeGreaterThanOrEqual(20)",
            )
        )

    def test_analyzer_emits_tig004_for_relational_matcher(self):
        diff = (
            "diff --git a/tests/score.test.ts b/tests/score.test.ts\n"
            "--- a/tests/score.test.ts\n+++ b/tests/score.test.ts\n"
            "@@ -1 +1 @@\n"
            "-expect(score).toBeGreaterThan(10)\n"
            "+expect(score).toBeGreaterThanOrEqual(10)\n"
        )
        findings = analyze_diff(parse_unified_diff(diff))
        self.assertEqual([item.rule_id for item in findings], ["TIG004"])


class PytestRaisesMessageWeakeningTests(unittest.TestCase):
    def test_removing_message_match_is_detected(self):
        message = _weakening(
            'with pytest.raises(ValueError, match="invalid")',
            "with pytest.raises(ValueError)",
        )
        self.assertIn("message matching was removed", message)

    def test_changed_exception_type_is_not_reported_as_match_removal(self):
        self.assertIsNone(
            _weakening(
                'with pytest.raises(ValueError, match="invalid")',
                "with pytest.raises(TypeError)",
            )
        )

    def test_different_match_argument_is_not_treated_as_removal(self):
        self.assertIsNone(
            _weakening(
                'with pytest.raises(ValueError, match="invalid")',
                'with pytest.raises(ValueError, match="bad")',
            )
        )

    def test_analyzer_emits_tig004_for_removed_message_match(self):
        diff = (
            "diff --git a/tests/test_parse.py b/tests/test_parse.py\n"
            "--- a/tests/test_parse.py\n"
            "+++ b/tests/test_parse.py\n"
            "@@ -1 +1 @@\n"
            '-with pytest.raises(ValueError, match="invalid")\n'
            "+with pytest.raises(ValueError)\n"
        )
        findings = analyze_diff(parse_unified_diff(diff))
        self.assertEqual([item.rule_id for item in findings], ["TIG004"])
