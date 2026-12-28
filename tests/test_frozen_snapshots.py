"""The offline gate cannot silently drop or replace a historical input."""
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "evaluation"))
from frozen_snapshots import load_snapshots, MISSING


class FrozenSnapshotsTests(unittest.TestCase):
    def setUp(self):
        self.prs = json.loads((ROOT / "evaluation/v0.2.0-pr-sample.json").read_text())["prs"]
        self.reference = ROOT / "evaluation/stage6-baseline-mode-results.json"
        self.source = ROOT / "evaluation/frozen-v020"

    def test_all_historical_hashes_and_explicit_missing(self):
        available, missing = load_snapshots(self.source, self.prs, self.reference)
        self.assertEqual(len(available), 96)
        self.assertEqual({(x["repo"], x["number"]) for x in missing}, MISSING)
        self.assertTrue(all(x["current_status"] == "not_scanned" for x in missing))

    def test_extra_missing_corrupt_or_changed_label_refused(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp) / "snapshots"
            shutil.copytree(self.source, directory)
            path = directory / "001.diff.gz"
            original = path.read_bytes()
            path.unlink()
            with self.assertRaises(ValueError):
                load_snapshots(directory, self.prs, self.reference)
            path.write_bytes(original)
            manifest_path = directory / "manifest.json"
            manifest = json.loads(manifest_path.read_text())
            manifest["entries"][0]["expected_sha256"] = "0" * 64
            manifest_path.write_text(json.dumps(manifest))
            with self.assertRaises(ValueError):
                load_snapshots(directory, self.prs, self.reference)
            shutil.copyfile(self.source / "manifest.json", manifest_path)
            # Swap one valid gzip file for another (valid encoding, wrong hash).
            path.write_bytes((directory / "002.diff.gz").read_bytes())
            with self.assertRaises(ValueError):
                load_snapshots(directory, self.prs, self.reference)
