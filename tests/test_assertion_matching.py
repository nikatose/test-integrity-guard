import unittest

from test_integrity_guard.assertion_rules import _delimiter_balance, find_weakened_assertions
from test_integrity_guard.models import DiffLine


class WeakenedAssertionMatchingTests(unittest.TestCase):
    def test_pairs_only_within_same_file_and_hunk(self):
        deleted = [
            DiffLine("tests/a_test.py", "delete", "assert value > 0", old_line=1, hunk_id=0),
            DiffLine("tests/b_test.py", "delete", "assert value > 0", old_line=1, hunk_id=0),
            DiffLine("tests/a_test.py", "delete", "assert value > 0", old_line=8, hunk_id=1),
        ]
        added = [
            DiffLine("tests/a_test.py", "add", "assert value >= 0", new_line=1, hunk_id=0),
            DiffLine("tests/b_test.py", "add", "assert value >= 0", new_line=1, hunk_id=0),
            DiffLine("tests/a_test.py", "add", "assert value >= 0", new_line=8, hunk_id=1),
        ]

        findings = find_weakened_assertions(deleted, added)

        self.assertEqual(len(findings), 3)
        self.assertEqual(
            [(old.path, old.hunk_id, new.path, new.hunk_id) for old, new, _ in findings],
            [
                ("tests/a_test.py", 0, "tests/a_test.py", 0),
                ("tests/b_test.py", 0, "tests/b_test.py", 0),
                ("tests/a_test.py", 1, "tests/a_test.py", 1),
            ],
        )

    def test_one_deleted_assertion_is_not_reused_for_multiple_additions(self):
        deleted = [
            DiffLine("tests/test_balance.py", "delete", "assert balance > 0", old_line=1, hunk_id=0)
        ]
        added = [
            DiffLine("tests/test_balance.py", "add", "assert balance >= 0", new_line=1, hunk_id=0),
            DiffLine("tests/test_balance.py", "add", "assert balance >= 0", new_line=2, hunk_id=0),
        ]

        findings = find_weakened_assertions(deleted, added)

        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0][1].new_line, 1)

    def test_unmatched_additions_do_not_consume_deleted_assertions(self):
        deleted = [
            DiffLine("tests/test_balance.py", "delete", "assert balance > 0", old_line=1, hunk_id=0),
            DiffLine("tests/test_balance.py", "delete", "assert amount > 0", old_line=2, hunk_id=0),
        ]
        added = [
            DiffLine("tests/test_balance.py", "add", "assert unrelated == True", new_line=1, hunk_id=0),
            DiffLine("tests/test_balance.py", "add", "assert amount >= 0", new_line=2, hunk_id=0),
        ]

        findings = find_weakened_assertions(deleted, added)

        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0][0].content, "assert amount > 0")


    def test_pairs_multiline_python_assertion_weakening(self):
        deleted = [
            DiffLine("tests/test_balance.py", "delete", "assert (", old_line=1, hunk_id=0),
            DiffLine("tests/test_balance.py", "delete", "    balance > 0", old_line=2, hunk_id=0),
            DiffLine("tests/test_balance.py", "delete", ")", old_line=3, hunk_id=0),
        ]
        added = [
            DiffLine("tests/test_balance.py", "add", "assert (", new_line=1, hunk_id=0),
            DiffLine("tests/test_balance.py", "add", "    balance >= 0", new_line=2, hunk_id=0),
            DiffLine("tests/test_balance.py", "add", ")", new_line=3, hunk_id=0),
        ]
        findings = find_weakened_assertions(deleted, added)
        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0][0], deleted[0])
        self.assertEqual(findings[0][1], added[0])
        self.assertIn("Strict comparison >", findings[0][2])

    def test_pairs_multiline_javascript_matcher_weakening(self):
        deleted = [
            DiffLine("src/payment.test.js", "delete", "expect(", old_line=1, hunk_id=0),
            DiffLine("src/payment.test.js", "delete", "  payment.status", old_line=2, hunk_id=0),
            DiffLine("src/payment.test.js", "delete", ").toBe(200);", old_line=3, hunk_id=0),
        ]
        added = [
            DiffLine("src/payment.test.js", "add", "expect(", new_line=1, hunk_id=0),
            DiffLine("src/payment.test.js", "add", "  payment.status", new_line=2, hunk_id=0),
            DiffLine("src/payment.test.js", "add", ").toBeTruthy();", new_line=3, hunk_id=0),
        ]
        findings = find_weakened_assertions(deleted, added)
        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0][0], deleted[0])
        self.assertEqual(findings[0][1], added[0])
        self.assertIn("toBe with an expected value", findings[0][2])

    def test_does_not_join_multiline_statements_across_line_gaps(self):
        deleted = [
            DiffLine("tests/test_balance.py", "delete", "assert (", old_line=1, hunk_id=0),
            DiffLine("tests/test_balance.py", "delete", "balance > 0", old_line=3, hunk_id=0),
        ]
        added = [
            DiffLine("tests/test_balance.py", "add", "assert (", new_line=1, hunk_id=0),
            DiffLine("tests/test_balance.py", "add", "balance >= 0", new_line=3, hunk_id=0),
        ]
        self.assertEqual(find_weakened_assertions(deleted, added), [])


    def test_multiline_python_triple_quoted_string_does_not_close_assertion(self):
        deleted = [
            DiffLine("tests/test_balance.py", "delete", "assert (", old_line=1, hunk_id=0),
            DiffLine("tests/test_balance.py", "delete", "    balance > 0 and", old_line=2, hunk_id=0),
            DiffLine("tests/test_balance.py", "delete", '    """text with ) and ]', old_line=3, hunk_id=0),
            DiffLine("tests/test_balance.py", "delete", '    still inside the string"""', old_line=4, hunk_id=0),
            DiffLine("tests/test_balance.py", "delete", ")", old_line=5, hunk_id=0),
        ]
        added = [
            DiffLine("tests/test_balance.py", "add", "assert (", new_line=1, hunk_id=0),
            DiffLine("tests/test_balance.py", "add", "    balance >= 0 and", new_line=2, hunk_id=0),
            DiffLine("tests/test_balance.py", "add", '    """text with ) and ]', new_line=3, hunk_id=0),
            DiffLine("tests/test_balance.py", "add", '    still inside the string"""', new_line=4, hunk_id=0),
            DiffLine("tests/test_balance.py", "add", ")", new_line=5, hunk_id=0),
        ]
        findings = find_weakened_assertions(deleted, added)
        self.assertEqual(len(findings), 1)
        self.assertIn("Strict comparison >", findings[0][2])

    def test_multiline_javascript_template_does_not_close_expect_call(self):
        tick = chr(96)
        deleted = [
            DiffLine("src/payment.test.js", "delete", "expect(", old_line=1, hunk_id=0),
            DiffLine("src/payment.test.js", "delete", "  [payment.status, " + tick + "text ) ] }", old_line=2, hunk_id=0),
            DiffLine("src/payment.test.js", "delete", "still inside template" + tick + "],", old_line=3, hunk_id=0),
            DiffLine("src/payment.test.js", "delete", ").toBe(200);", old_line=4, hunk_id=0),
        ]
        added = [
            DiffLine("src/payment.test.js", "add", "expect(", new_line=1, hunk_id=0),
            DiffLine("src/payment.test.js", "add", "  [payment.status, " + tick + "text ) ] }", new_line=2, hunk_id=0),
            DiffLine("src/payment.test.js", "add", "still inside template" + tick + "],", new_line=3, hunk_id=0),
            DiffLine("src/payment.test.js", "add", ").toBeTruthy();", new_line=4, hunk_id=0),
        ]
        findings = find_weakened_assertions(deleted, added)
        self.assertEqual(len(findings), 1)
        self.assertIn("toBe with an expected value", findings[0][2])


    def test_multiline_javascript_block_comment_does_not_close_expect_call(self):
        deleted = [
            DiffLine("src/payment.test.js", "delete", "expect(", old_line=1, hunk_id=0),
            DiffLine("src/payment.test.js", "delete", "  payment.status /* ) ] }", old_line=2, hunk_id=0),
            DiffLine("src/payment.test.js", "delete", "     still comment ) */", old_line=3, hunk_id=0),
            DiffLine("src/payment.test.js", "delete", ").toBe(200);", old_line=4, hunk_id=0),
        ]
        added = [
            DiffLine("src/payment.test.js", "add", "expect(", new_line=1, hunk_id=0),
            DiffLine("src/payment.test.js", "add", "  payment.status /* ) ] }", new_line=2, hunk_id=0),
            DiffLine("src/payment.test.js", "add", "     still comment ) */", new_line=3, hunk_id=0),
            DiffLine("src/payment.test.js", "add", ").toBeTruthy();", new_line=4, hunk_id=0),
        ]
        findings = find_weakened_assertions(deleted, added)
        self.assertEqual(len(findings), 1)
        self.assertIn("toBe with an expected value", findings[0][2])


    def test_nested_rust_block_comments_preserve_delimiter_balance(self):
        balance = 0
        quote = None
        escaped = False
        comment_depth = 0
        for line in [
            "assert!(",
            "    balance > 0 /* outer",
            "        /* nested ) ] } */",
            "    still comment */",
            ");",
        ]:
            delta, quote, escaped, comment_depth = _delimiter_balance(
                line, quote, escaped, comment_depth, nested_block_comments=True
            )
            balance += delta
        self.assertEqual(balance, 0)
        self.assertIsNone(quote)
        self.assertEqual(comment_depth, 0)


if __name__ == "__main__":
    unittest.main()
