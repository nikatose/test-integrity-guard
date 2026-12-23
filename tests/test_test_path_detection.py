import unittest

from test_integrity_guard.analyzers import _is_test_path


class PythonTestPathDetectionTests(unittest.TestCase):
    def test_recognizes_common_python_test_filename_patterns(self):
        for path in (
            "test_payment.py",
            "testPayment.py",
            "tests/test_payment.py",
            "payment_test.py",
            "payment_test.rb",
        ):
            with self.subTest(path=path):
                self.assertTrue(_is_test_path(path))

    def test_does_not_treat_arbitrary_test_prefix_as_a_test_file(self):
        self.assertFalse(_is_test_path("testimony.py"))
        self.assertFalse(_is_test_path("src/testimonial.py"))
        self.assertFalse(_is_test_path("src/contest.rb"))

    def test_recognizes_phpunit_and_junit_file_names_without_suffix_false_positives(self):
        for path in (
            "src/PaymentTest.php",
            "src/PaymentTests.php",
            "src/payment_test.php",
            "src/PaymentTest.java",
            "src/PaymentTests.java",
            "src/payment_test.java",
            "test.php",
            "test.java",
        ):
            with self.subTest(path=path):
                self.assertTrue(_is_test_path(path))

    def test_does_not_match_words_ending_in_test(self):
        for path in ("src/latest.php", "src/contest.java", "src/latest.java", "src/contest.php"):
            with self.subTest(path=path):
                self.assertFalse(_is_test_path(path))

    def test_test_directory_still_takes_precedence(self):
        self.assertTrue(_is_test_path("tests/testimony.py"))


if __name__ == "__main__":
    unittest.main()
