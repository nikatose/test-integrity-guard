import json
from pathlib import Path
import tempfile
import unittest
from collect import Collector, ordered_target, eligible_paths, SameOriginRedirect, StopCollection

PATCH=b"""diff --git a/test_total.py b/test_total.py
--- a/test_total.py
+++ b/test_total.py
@@ -1 +1 @@
-assert total() == 5
+assert total() == 6
"""
DOC=PATCH.replace(b"test_total.py",b"README.md")

class FakeApi:
    def __init__(self, patches):
        self.patches=patches
        self.diff_calls=[]
    def diff(self,repo,number):
        self.diff_calls.append((repo,number))
        return self.patches[repo]
    def info(self,repo,number):
        return {"number":number,"merged":True,"merged_at":"2026-01-01T00:00:00Z","base":{"sha":"b","repo":{"private":False,"full_name":repo}},"head":{"sha":"h"},"merge_commit_sha":"m"}

def row(repo,number=1):
    return {"repo":repo,"number":number,"stratum":"general-01","merged_at":"2026-01-01T00:00:00Z"}

class CollectorTests(unittest.TestCase):
    def test_eligibility(self):
        self.assertEqual(eligible_paths(PATCH),["test_total.py"])
        self.assertEqual(eligible_paths(DOC),[])

    def test_round_robin(self):
        pools={"TIG001-2":[{"repo":"B/1"},{"repo":"B/2"}],"TIG001-1":[{"repo":"A/1"},{"repo":"A/2"}],"TIG002-1":[{"repo":"C/1"}]}
        self.assertEqual([r["repo"] for r in ordered_target(pools,"TIG001")],["A/1","B/1","A/2","B/2"])

    def test_selection_duplicates_and_exclusions(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp);inp=p/"input";inp.mkdir()
            (inp/"meta.json").write_text(json.dumps({"excluded":["old/repo"],"queries":{}}))
            (inp/"general-queue.json").write_text("{}")
            (inp/"known-patch-sha256.json").write_text("[]")
            (inp/"general-audit.jsonl").write_text("")
            api=FakeApi({"new/repo":PATCH,"copy/repo":PATCH,"docs/repo":DOC})
            c=Collector(inp,p/"out",api)
            self.assertFalse(c.candidate(row("old/repo")))
            self.assertFalse(c.candidate(row("docs/repo")))
            self.assertTrue(c.candidate(row("new/repo")))
            self.assertFalse(c.candidate(row("copy/repo")))
            self.assertFalse(c.candidate(row("new/repo",2)))
            self.assertEqual(api.diff_calls,[("docs/repo",1),("new/repo",1),("copy/repo",1)])
            self.assertEqual(len(c.selected),1)
            self.assertEqual((p/"out/raw/G-001.diff").read_bytes(),PATCH)

    def test_redirect_rejects_other_hosts(self):
        with self.assertRaises(StopCollection):
            SameOriginRedirect().redirect_request(None,None,302,"",{},"https://other.example/path")

if __name__=="__main__":
    unittest.main()
