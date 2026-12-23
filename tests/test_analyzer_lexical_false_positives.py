import unittest

from test_integrity_guard.analyzers import analyze_diff
from test_integrity_guard.diff_parser import parse_unified_diff


class AnalyzerLexicalFalsePositiveTests(unittest.TestCase):
    def analyze(self, path, changed_line):
        diff = (
            f"diff --git a/{path} b/{path}\n"
            f"--- a/{path}\n+++ b/{path}\n"
            "@@ -1,0 +2 @@\n"
            f"+{changed_line}\n"
        )
        return analyze_diff(parse_unified_diff(diff))

    def test_ignores_skip_signal_inside_javascript_template_literal(self):
        signal = "test" + ".skip"
        findings = self.analyze(
            "src/payment.test.js",
            f"const docs = `{signal}('temporarily disabled')`;",
        )
        self.assertEqual(findings, [])

    def test_ignores_skip_signal_in_trailing_python_comment(self):
        signal = "pytest" + ".skip"
        findings = self.analyze(
            "tests/test_payment.py",
            f"value = 1  # {signal}('temporary')",
        )
        self.assertEqual(findings, [])

    def test_ignores_skip_signal_in_trailing_javascript_comment(self):
        signal = "test" + ".skip"
        findings = self.analyze(
            "src/payment.test.js",
            f"const value = 1; // {signal}('temporary')",
        )
        self.assertEqual(findings, [])

    def test_keeps_skip_call_outside_trailing_comment(self):
        signal = "test" + ".skip"
        findings = self.analyze(
            "src/payment.test.js",
            f"{signal}('temporary', () => {{}}); // explanation",
        )
        self.assertEqual([item.rule_id for item in findings], ["TIG003"])


    def test_detects_skip_call_inside_javascript_template_interpolation(self):
        signal = "test" + ".skip"
        findings = self.analyze(
            "src/payment.test.js",
            "const docs = " + chr(96) + "status: " + "${" + signal + "('disabled')}" + chr(96) + ";",
        )
        self.assertEqual([item.rule_id for item in findings], ["TIG003"])

    def test_ignores_escaped_javascript_template_interpolation(self):
        signal = "test" + ".skip"
        findings = self.analyze(
            "src/payment.test.js",
            "const docs = " + chr(96) + "literal: \\${" + signal + "()" + "}" + chr(96) + ";",
        )
        self.assertEqual(findings, [])

    def test_detects_skip_call_inside_multiline_javascript_template_interpolation(self):
        signal = "test" + ".skip"
        diff = (
            "diff --git a/src/payment.test.js b/src/payment.test.js\n"
            "--- a/src/payment.test.js\n+++ b/src/payment.test.js\n"
            "@@ -0,0 +1,4 @@\n"
            "+const docs = " + chr(96) + "status: ${\n"
            f"+  {signal}('disabled')\n"
            "+}" + chr(96) + ";\n"
            "+const active = true;\n"
        )
        findings = analyze_diff(parse_unified_diff(diff))
        self.assertEqual([item.rule_id for item in findings], ["TIG003"])
        self.assertEqual(findings[0].line, 2)

    def test_detects_skip_call_inside_single_line_triple_quoted_fstring(self):
        signal = "pytest" + ".skip"
        diff = (
            "diff --git a/tests/test_payment.py b/tests/test_payment.py\n"
            "--- a/tests/test_payment.py\n+++ b/tests/test_payment.py\n"
            "@@ -0,0 +1 @@\n"
            f'+message = f"""prefix {{{signal}("disabled")}} suffix"""\n'
        )
        findings = analyze_diff(parse_unified_diff(diff))
        self.assertEqual([item.rule_id for item in findings], ["TIG003"])

    def test_ignores_skip_text_inside_single_line_triple_quoted_fstring_literal(self):
        signal = "pytest" + ".skip"
        diff = (
            "diff --git a/tests/test_payment.py b/tests/test_payment.py\n"
            "--- a/tests/test_payment.py\n+++ b/tests/test_payment.py\n"
            "@@ -0,0 +1 @@\n"
            f'+message = f"""{signal}("documentation only")"""\n'
        )
        self.assertEqual(analyze_diff(parse_unified_diff(diff)), [])

    def test_ignores_skip_call_inside_single_quoted_ruby_heredoc(self):
        diff = (
            "diff --git a/test/payment_test.rb b/test/payment_test.rb\n"
            "--- a/test/payment_test.rb\n+++ b/test/payment_test.rb\n"
            "@@ -0,0 +1,4 @@\n"
            "+docs = <<~'DOC'\n"
            '+skip "documentation only"\n'
            "+DOC\n"
            '+skip "real skip"\n'
        )
        findings = analyze_diff(parse_unified_diff(diff))
        self.assertEqual([item.rule_id for item in findings], ["TIG003"])
        self.assertEqual(findings[0].line, 4)

    def test_ignores_skip_call_inside_indented_single_quoted_ruby_heredoc(self):
        diff = (
            "diff --git a/test/payment_test.rb b/test/payment_test.rb\n"
            "--- a/test/payment_test.rb\n+++ b/test/payment_test.rb\n"
            "@@ -0,0 +1,3 @@\n"
            "+docs = <<-'DOC'\n"
            '+  skip "documentation only"\n'
            "+  DOC\n"
        )
        self.assertEqual(analyze_diff(parse_unified_diff(diff)), [])

    def test_detects_skip_call_inside_multiline_python_fstring_expression(self):
        diff = (
            "diff --git a/tests/test_payment.py b/tests/test_payment.py\n"
            "--- a/tests/test_payment.py\n+++ b/tests/test_payment.py\n"
            "@@ -0,0 +1,5 @@\n"
            '+message = f"""\n'
            '+    before\n'
            '+    {pytest.skip("disabled")}\n'
            '+    after\n'
            '+"""\n'
        )
        findings = analyze_diff(parse_unified_diff(diff))
        self.assertEqual([item.rule_id for item in findings], ["TIG003"])
        self.assertEqual(findings[0].line, 3)

    def test_ignores_skip_text_inside_multiline_python_fstring_literal(self):
        signal = "pytest" + ".skip"
        diff = (
            "diff --git a/tests/test_payment.py b/tests/test_payment.py\n"
            "--- a/tests/test_payment.py\n+++ b/tests/test_payment.py\n"
            "@@ -0,0 +1,3 @@\n"
            '+message = f"""\n'
            f'+    {signal}("documentation only")\n'
            '+"""\n'
        )
        self.assertEqual(analyze_diff(parse_unified_diff(diff)), [])

    def test_detects_multiline_expression_inside_multiline_python_fstring(self):
        diff = (
            "diff --git a/tests/test_payment.py b/tests/test_payment.py\n"
            "--- a/tests/test_payment.py\n+++ b/tests/test_payment.py\n"
            "@@ -0,0 +1,5 @@\n"
            '+message = f"""\n'
            '+    {(\n'
            '+        pytest.skip("disabled")\n'
            '+    )}\n'
            '+"""\n'
        )
        findings = analyze_diff(parse_unified_diff(diff))
        self.assertEqual([item.rule_id for item in findings], ["TIG003"])
        self.assertEqual(findings[0].line, 3)

    def test_ignores_skip_signal_inside_multiline_python_string(self):
        signal = "pytest" + ".skip"
        diff = (
            "diff --git a/tests/test_payment.py b/tests/test_payment.py\n"
            "--- a/tests/test_payment.py\n+++ b/tests/test_payment.py\n"
            "@@ -0,0 +1,4 @@\n"
            '+message = """\n'
            f"+{signal}('documentation only')\n"
            '+"""\n'
            f"+{signal}('real skip')\n"
        )
        findings = analyze_diff(parse_unified_diff(diff))
        self.assertEqual([item.rule_id for item in findings], ["TIG003"])
        self.assertEqual(findings[0].line, 4)

    def test_ignores_skip_signal_inside_multiline_javascript_template(self):
        signal = "test" + ".skip"
        diff = (
            "diff --git a/src/payment.test.js b/src/payment.test.js\n"
            "--- a/src/payment.test.js\n+++ b/src/payment.test.js\n"
            "@@ -0,0 +1,4 @@\n"
            "+const docs = " + chr(96) + "\n"
            f"+{signal}('documentation only')\n"
            "+" + chr(96) + ";\n"
            f"+{signal}('real skip', () => {{}});\n"
        )
        findings = analyze_diff(parse_unified_diff(diff))
        self.assertEqual([item.rule_id for item in findings], ["TIG003"])
        self.assertEqual(findings[0].line, 4)


    def test_ignores_test_definition_inside_multiline_python_string(self):
        diff = (
            "diff --git a/tests/test_payment.py b/tests/test_payment.py\n"
            "--- a/tests/test_payment.py\n+++ b/tests/test_payment.py\n"
            "@@ -0,0 +1,3 @@\n"
            '+documentation = """\n'
            "+def test_not_a_real_test():\n"
            '+"""\n'
        )
        self.assertEqual(analyze_diff(parse_unified_diff(diff)), [])


    def test_ignores_removed_test_definition_inside_multiline_python_string(self):
        diff = (
            "diff --git a/tests/test_payment.py b/tests/test_payment.py\n"
            "--- a/tests/test_payment.py\n+++ b/tests/test_payment.py\n"
            "@@ -1,3 +0,0 @@\n"
            '-documentation = """\n'
            "-def test_not_a_real_test():\n"
            '-"""\n'
        )
        self.assertEqual(analyze_diff(parse_unified_diff(diff)), [])

    def test_ignores_skip_signal_inside_multiline_javascript_block_comment(self):
        signal = "test" + ".skip"
        diff = (
            "diff --git a/src/payment.test.js b/src/payment.test.js\n"
            "--- a/src/payment.test.js\n+++ b/src/payment.test.js\n"
            "@@ -0,0 +1,3 @@\n"
            "+/*\n"
            f"+{signal}('documentation only')\n"
            "+*/\n"
        )
        self.assertEqual(analyze_diff(parse_unified_diff(diff)), [])

    def test_triple_quote_marker_inside_short_python_string_does_not_open_multiline_string(self):
        signal = "pytest" + ".skip"
        diff = (
            "diff --git a/tests/test_payment.py b/tests/test_payment.py\n"
            "--- a/tests/test_payment.py\n+++ b/tests/test_payment.py\n"
            "@@ -0,0 +1,2 @@\n"
            "+message = '\"\"\"'\n"
            f"+{signal}('real skip')\n"
        )
        findings = analyze_diff(parse_unified_diff(diff))
        self.assertEqual([item.rule_id for item in findings], ["TIG003"])



    def test_ignores_skip_signal_inside_java_text_block(self):
        signal = "pytest" + ".skip"
        diff = (
            "diff --git a/src/PaymentTest.java b/src/PaymentTest.java\n"
            "--- a/src/PaymentTest.java\n+++ b/src/PaymentTest.java\n"
            "@@ -0,0 +1,4 @@\n"
            '+String docs = """\n'
            f"+{signal}('documentation only')\n"
            '+""";\n'
            f"+{signal}('real skip')\n"
        )
        findings = analyze_diff(parse_unified_diff(diff))
        self.assertEqual([item.rule_id for item in findings], ["TIG003"])
        self.assertEqual(findings[0].line, 4)

    def test_ignores_skip_signal_inside_kotlin_raw_string(self):
        signal = "pytest" + ".skip"
        diff = (
            "diff --git a/src/PaymentTest.kt b/src/PaymentTest.kt\n"
            "--- a/src/PaymentTest.kt\n+++ b/src/PaymentTest.kt\n"
            "@@ -0,0 +1,4 @@\n"
            '+val docs = """\n'
            f"+{signal}('documentation only')\n"
            '+""";\n'
            f"+{signal}('real skip')\n"
        )
        findings = analyze_diff(parse_unified_diff(diff))
        self.assertEqual([item.rule_id for item in findings], ["TIG003"])
        self.assertEqual(findings[0].line, 4)

    def test_ignores_skip_signal_inside_csharp_raw_string(self):
        signal = "pytest" + ".skip"
        diff = (
            "diff --git a/src/PaymentTests.cs b/src/PaymentTests.cs\n"
            "--- a/src/PaymentTests.cs\n+++ b/src/PaymentTests.cs\n"
            "@@ -0,0 +1,4 @@\n"
            '+var docs = """\n'
            f"+{signal}('documentation only')\n"
            '+""";\n'
            f"+{signal}('real skip')\n"
        )
        findings = analyze_diff(parse_unified_diff(diff))
        self.assertEqual([item.rule_id for item in findings], ["TIG003"])
        self.assertEqual(findings[0].line, 4)




    def test_ignores_skip_signal_inside_php_heredoc_and_keeps_real_skip(self):
        signal = "pytest" + ".skip"
        diff = (
            "diff --git a/tests/PaymentTest.php b/tests/PaymentTest.php\n"
            "--- a/tests/PaymentTest.php\n+++ b/tests/PaymentTest.php\n"
            "@@ -0,0 +1,4 @@\n"
            "+$docs = <<<DOC\n"
            f"+{signal}('documentation only')\n"
            "+DOC;\n"
            f"+{signal}('real skip');\n"
        )
        findings = analyze_diff(parse_unified_diff(diff))
        self.assertEqual([item.rule_id for item in findings], ["TIG003"])
        self.assertEqual(findings[0].line, 4)

    def test_ignores_skip_signal_inside_php_nowdoc(self):
        signal = "pytest" + ".skip"
        diff = (
            "diff --git a/tests/PaymentTest.php b/tests/PaymentTest.php\n"
            "--- a/tests/PaymentTest.php\n+++ b/tests/PaymentTest.php\n"
            "@@ -0,0 +1,3 @@\n"
            "+$docs = <<<'DOC'\n"
            f"+{signal}('documentation only')\n"
            "+DOC;\n"
        )
        self.assertEqual(analyze_diff(parse_unified_diff(diff)), [])

    def test_ignores_skip_signal_inside_multiline_csharp_verbatim_string(self):
        signal = "pytest" + ".skip"
        diff = (
            "diff --git a/src/PaymentTests.cs b/src/PaymentTests.cs\n"
            "--- a/src/PaymentTests.cs\n+++ b/src/PaymentTests.cs\n"
            "@@ -0,0 +1,5 @@\n"
            '+var docs = @"\n'
            f"+{signal}('documentation only')\n"
            '+    ""quoted text""\n'
            '+";\n'
            f"+{signal}('real skip')\n"
        )
        findings = analyze_diff(parse_unified_diff(diff))
        self.assertEqual([item.rule_id for item in findings], ["TIG003"])
        self.assertEqual(findings[0].line, 5)


    def test_detects_skip_call_after_php_heredoc_terminator_on_same_line(self):
        signal = "pytest" + ".skip"
        diff = (
            "diff --git a/tests/PaymentTest.php b/tests/PaymentTest.php\n"
            "--- a/tests/PaymentTest.php\n+++ b/tests/PaymentTest.php\n"
            "@@ -0,0 +1,3 @@\n"
            "+$docs = <<<DOC\n"
            f"+{signal}('documentation only')\n"
            f"+DOC; {signal}('real skip');\n"
        )
        findings = analyze_diff(parse_unified_diff(diff))
        self.assertEqual([item.rule_id for item in findings], ["TIG003"])
        self.assertEqual(findings[0].line, 3)

if __name__ == "__main__":
    unittest.main()
