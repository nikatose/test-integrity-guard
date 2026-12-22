import unittest

from test_integrity_guard.assertion_rules import find_weakened_assertions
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


if __name__ == "__main__":
    unittest.main()
