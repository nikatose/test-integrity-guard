import unittest

from test_integrity_guard.analyzers import _is_test_path


class PythonTestPathDetectionTests(unittest.TestCase):
    def test_recognizes_common_python_test_filename_patterns(self):
        for path in (
            "test_payment.py",
            "testPayment.py",
            "TestPayment.py",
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

    def test_test_directory_still_takes_precedence(self):
        self.assertTrue(_is_test_path("tests/testimony.py"))

    def test_recognizes_java_and_php_test_suffixes(self):
        for path in ("src/PaymentTest.java", "src/PaymentTest.php", "test.java", "test.php"):
            with self.subTest(path=path):
                self.assertTrue(_is_test_path(path))

    def test_does_not_treat_unrelated_words_ending_in_test_as_test_files(self):
        for path in ("src/Contest.java", "src/latest.php", "Contest.java", "latest.php"):
            with self.subTest(path=path):
                self.assertFalse(_is_test_path(path))


if __name__ == "__main__":
    unittest.main()
