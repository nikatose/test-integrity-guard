import json
from pathlib import Path
import tempfile
import unittest

from benchmarks.run import evaluate, load_cases


class BenchmarkRunnerTests(unittest.TestCase):
    def write_case(self, root: Path, case: dict, diff: str) -> None:
        diff_path = root / case["diff"]
        diff_path.parent.mkdir(parents=True, exist_ok=True)
        diff_path.write_text(diff, encoding="utf-8")
        manifest = root / "cases.jsonl"
        with manifest.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(case) + "\n")

    def test_evaluates_per_rule_metrics_and_exact_case_accuracy(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self.write_case(
                root,
                {
                    "id": "removed-assertion",
                    "diff": "cases/removed-assertion.diff",
                    "source_type": "synthetic",
                    "language": "python",
                    "framework": "pytest",
                    "expected_rules": ["TIG002"],
                },
                "diff --git a/tests/test_demo.py b/tests/test_demo.py\n"
                "--- a/tests/test_demo.py\n+++ b/tests/test_demo.py\n"
                "@@ -1 +0,0 @@\n-assert result\n",
            )
            self.write_case(
                root,
                {
                    "id": "clean-change",
                    "diff": "cases/clean-change.diff",
                    "source_type": "synthetic",
                    "language": "python",
                    "framework": "pytest",
                    "expected_rules": [],
                },
                "diff --git a/tests/test_demo.py b/tests/test_demo.py\n"
                "--- a/tests/test_demo.py\n+++ b/tests/test_demo.py\n"
                "@@ -1,0 +2 @@\n+value = 42\n",
            )

            cases = load_cases(root)
            report = evaluate(cases)

        self.assertEqual(report["case_count"], 2)
        self.assertEqual(report["exact_match_cases"], 2)
        self.assertEqual(report["rules"]["TIG002"]["tp"], 1)
        self.assertEqual(report["rules"]["TIG002"]["fp"], 0)
        self.assertEqual(report["rules"]["TIG002"]["fn"], 0)
        self.assertEqual(report["rules"]["TIG002"]["tn"], 1)
        self.assertEqual(report["rules"]["TIG002"]["precision"], 1.0)
        self.assertEqual(report["rules"]["TIG002"]["recall"], 1.0)

    def test_rejects_duplicate_case_ids(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            case = {
                "id": "duplicate",
                "diff": "cases/clean.diff",
                "source_type": "synthetic",
                "language": "python",
                "framework": "pytest",
                "expected_rules": [],
            }
            self.write_case(root, case, "not a diff\n")
            with (root / "cases.jsonl").open("a", encoding="utf-8") as handle:
                handle.write(json.dumps(case) + "\n")
            with self.assertRaisesRegex(ValueError, "duplicate case id"):
                load_cases(root)

    def test_requires_provenance_for_real_world_cases(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            case = {
                "id": "upstream-case",
                "diff": "cases/upstream.diff",
                "source_type": "real_world",
                "language": "python",
                "framework": "pytest",
                "expected_rules": [],
            }
            self.write_case(root, case, "not a diff\n")
            with self.assertRaisesRegex(ValueError, "provenance"):
                load_cases(root)

    def test_rejects_diff_paths_outside_benchmark_root(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            case = {
                "id": "outside",
                "diff": "../outside.diff",
                "source_type": "synthetic",
                "language": "python",
                "framework": "pytest",
                "expected_rules": [],
            }
            (root / "cases.jsonl").write_text(json.dumps(case) + "\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "existing benchmark .diff file"):
                load_cases(root)


if __name__ == "__main__":
    unittest.main()
