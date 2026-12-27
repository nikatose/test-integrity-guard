"""One-shot read-only selection of public PR diffs.

Does not invoke TIG, execute PR source, change checks, or label candidates.
All raw bytes and candidate-level audit stay in an encrypted output archive.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import shlex
import subprocess
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener
import zipfile

MAX_DIFF = 4 * 1024 * 1024
MAX_SEARCH = 20 * 1024 * 1024
REPO = re.compile(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+\Z")
SOURCES = {'.py','.js','.jsx','.ts','.tsx','.mjs','.cjs','.mts','.cts','.go','.rs','.rb','.java','.kt','.cs','.php'}

class StopCollection(RuntimeError):
    pass

class ApiUnavailable(Exception):
    def __init__(self, code):
        self.code = code

class Oversize(Exception):
    pass

class SameOriginRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        url = urlsplit(newurl)
        if url.scheme != "https" or url.hostname != "api.github.com" or url.port not in (None, 443):
            raise StopCollection("Cross-origin redirect rejected")
        return super().redirect_request(req, fp, code, msg, headers, newurl)

def dump(path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def eligible_paths(raw):
    paths = set()
    for line in raw.decode("utf-8").splitlines():
        if line.startswith(("--- ", "+++ ")):
            name = line[4:].split("\t", 1)[0]
            if name.startswith('"'):
                try:
                    name = shlex.split(name)[0]
                except (ValueError, IndexError):
                    continue
            if name.startswith(("a/", "b/")):
                paths.add(name[2:])
        elif line.startswith(("rename from ", "rename to ")):
            paths.add(line.split(" ", 2)[-1])
    def eligible(p):
        path = PurePosixPath(p.lower())
        if (p.startswith(".github/workflows/") and path.suffix in {".yml", ".yaml"}) or path.name in {".gitlab-ci.yml", "pytest.ini", "pyproject.toml", "tox.ini", "setup.cfg", "package.json", "makefile"} or re.match(r"^(jest|vitest)\.config\.", path.name):
            return True
        if path.suffix not in SOURCES:
            return False
        s = path.stem
        return bool(set(path.parts[:-1]) & {"test", "tests", "__tests__", "spec"}) or s.startswith("test_") or s.endswith(("_test", "_tests", "_spec", ".test", ".spec", "test", "tests")) or s in {"test", "tests", "spec", "conftest"}
    return sorted(p for p in paths if eligible(p))

class Api:
    def __init__(self, token):
        self.token = token
        self.opener = build_opener(SameOriginRedirect())

    def get(self, endpoint, accept, max_bytes, search=False):
        if not endpoint.startswith("/") or endpoint.startswith("//"):
            raise StopCollection("Invalid endpoint")
        url = "https://api.github.com" + endpoint
        for attempt in range(4):
            time.sleep(3.2 if search else 0.55)
            req = Request(url, headers={"Authorization": "Bearer " + self.token, "Accept": accept, "User-Agent": "TIG-precision-frozen-collection", "X-GitHub-Api-Version": "2022-11-28"})
            try:
                with self.opener.open(req, timeout=90) as response:
                    data = response.read(max_bytes + 1)
                    if len(data) > max_bytes:
                        raise Oversize()
                    return data
            except HTTPError as exc:
                if exc.code in {404, 406, 422}:
                    raise ApiUnavailable(exc.code)
                if exc.code in {401}:
                    raise StopCollection("GitHub authentication failure")
                if exc.code in {403, 429, 500, 502, 503, 504}:
                    if attempt == 3:
                        raise StopCollection(f"GitHub HTTP {exc.code}; stopped without replacing candidate")
                    wait = 60 if exc.code in {403,429} else min(2**attempt, 30)
                    try:
                        wait = max(wait, int(exc.headers.get("Retry-After", "0")))
                        if exc.headers.get("X-RateLimit-Remaining") == "0":
                            wait = max(wait, int(exc.headers["X-RateLimit-Reset"]) - int(time.time()) + 2)
                    except (ValueError, KeyError):
                        pass
                    if wait > 300:
                        raise StopCollection("Rate limit recovery exceeds bounded wait; checkpoint preserved")
                    print(f"GitHub HTTP {exc.code}; waiting {wait}s", flush=True)
                    time.sleep(wait)
                    continue
                raise StopCollection(f"GitHub HTTP {exc.code}; unexpected request failure")
            except (URLError, TimeoutError, OSError):
                if attempt == 3:
                    raise StopCollection("Network retrieval failed; stopped without replacing candidate")
                time.sleep(2**attempt)
        raise StopCollection("No response")

    def search(self, query):
        params = urlencode({"q": query, "sort": "created", "order": "desc", "per_page": 100, "page": 1})
        data = json.loads(self.get("/search/issues?" + params, "application/vnd.github+json", MAX_SEARCH, search=True))
        if data.get("incomplete_results"):
            raise StopCollection("GitHub reported incomplete search result")
        rows = []
        for i, item in enumerate(data["items"]):
            url = item["html_url"]
            m = re.fullmatch(r"https://github\.com/([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)/pull/([0-9]+)", url)
            if not m:
                raise StopCollection("Unexpected search identity")
            rows.append({"rank": i+1,"url":url,"repo":m.group(1),"number":int(m.group(2)),"title":item["title"],"merged_at":item.get("pull_request",{}).get("merged_at"),"created_at":item["created_at"]})
        return rows

    def diff(self, repo, number):
        if not REPO.fullmatch(repo) or type(number) is not int or number < 1:
            raise StopCollection("Invalid repository or PR identity")
        return self.get(f"/repos/{repo}/pulls/{number}", "application/vnd.github.diff", MAX_DIFF)

    def info(self, repo, number):
        return json.loads(self.get(f"/repos/{repo}/pulls/{number}", "application/vnd.github+json", MAX_SEARCH))

def ordered_target(pools, family):
    # Fixed round-robin by result rank, then query number; search family is not a label.
    for i in range(max((len(pools[k]) for k in pools if k.startswith(family+"-")), default=0)):
        for k in sorted(k for k in pools if k.startswith(family+"-")):
            if i < len(pools[k]):
                yield dict(pools[k][i], stratum=family, query=k)

class Collector:
    def __init__(self, inp, out, api):
        self.inp, self.out, self.api = inp, out, api
        out.mkdir(parents=True, exist_ok=True)
        (out/"raw").mkdir(exist_ok=True)
        self.meta = json.loads((inp/"meta.json").read_text())
        if (inp/"general-queue.json").exists():
            self.queue = json.loads((inp/"general-queue.json").read_text())
        else:
            self.queue = {p.stem.removesuffix("-queue"):json.loads(p.read_text()) for p in sorted(inp.glob("general-??-queue.json"))}
        self.known = set(json.loads((inp/"known-patch-sha256.json").read_text()))
        self.excluded = {x.lower() for x in self.meta["excluded"]}
        self.audit = [json.loads(s) for s in (inp/"general-audit.jsonl").read_text().splitlines()]
        self.selected = [r for r in self.audit if r["decision"] == "selected"]
        self.seen = {(r["repo"].lower(),r["number"]) for r in self.audit}
        self.repos = {r["repo"].lower() for r in self.selected}
        self.hashes = self.known | {r["sha256"] for r in self.selected}
        self.pools = {p.stem: json.loads(p.read_text()) for p in inp.glob("TIG*.json")}
        self.original_ids = {r["id"] for r in self.selected}
        self.attempts = []
        self.persist()

    def persist(self):
        txt = "".join(json.dumps(r, ensure_ascii=False)+"\n" for r in self.audit)
        (self.out/"audit.jsonl").write_text(txt, encoding="utf-8")
        dump(self.out/"selected.json", self.selected)
        dump(self.out/"targeted-pools.json", self.pools)
        dump(self.out/"search-attempts.json", self.attempts)

    def candidate(self, p):
        key = (p["repo"].lower(), p["number"])
        if key in self.seen:
            return False
        row = dict(p)
        if key[0] in self.excluded or key[0] in self.repos:
            row["decision"] = "excluded-or-selected-repository"
        elif not p.get("merged_at"):
            row["decision"] = "missing-merge-date"
        else:
            try:
                raw = self.api.diff(p["repo"],p["number"])
            except ApiUnavailable as exc:
                row.update(decision="unavailable-complete-diff",http_status=exc.code)
            except Oversize:
                row["decision"] = "oversize"
            else:
                row.update(sha256=sha(raw),bytes=len(raw),retrieval="GitHub REST API unified diff bytes")
                try:
                    paths = eligible_paths(raw)
                except UnicodeError:
                    paths = []
                    row["decision"] = "non-utf8"
                row["eligible_paths"] = paths
                if "decision" not in row:
                    if not raw.startswith(b"diff --git "):
                        row["decision"] = "not-unified-diff"
                    elif not paths:
                        row["decision"] = "no-test-or-config-path"
                    elif row["sha256"] in self.hashes:
                        row["decision"] = "duplicate-raw"
                    else:
                        res = subprocess.run(["git","apply","--numstat","-z","-"],input=raw,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,check=False,timeout=30)
                        if res.returncode:
                            row["decision"] = "unified-diff-validation-failed"
                        else:
                            try:
                                info = self.api.info(p["repo"],p["number"])
                            except ApiUnavailable as exc:
                                row.update(decision="unavailable-metadata",http_status=exc.code)
                            else:
                                base_repo=info.get("base",{}).get("repo") or {}
                                if (not info.get("merged") or info.get("merged_at") != p["merged_at"]
                                        or info.get("number") != p["number"]
                                        or base_repo.get("private") is not False
                                        or base_repo.get("full_name","").lower() != p["repo"].lower()):
                                    row["decision"] = "metadata-mismatch"
                                else:
                                    general = p["stratum"].startswith("general-")
                                    prefix = "G" if general else "T"
                                    count = sum(r["id"].startswith(prefix+"-") for r in self.selected)
                                    row.update(decision="selected",id=f"{prefix}-{count+1:03}",base_sha=info["base"]["sha"],head_sha=info["head"]["sha"],merge_commit_sha=info.get("merge_commit_sha"))
                                    if sum(f.stat().st_size for f in (self.out/"raw").glob("*.diff")) + len(raw) > 256 * 1024 * 1024:
                                        raise StopCollection("Aggregate raw archive limit reached; partial checkpoint preserved")
                                    (self.out/"raw"/(row["id"]+".diff")).write_bytes(raw)
                                    self.selected.append(row)
                                    self.repos.add(key[0])
                                    self.hashes.add(row["sha256"])
                                    print(f"Selected {len(self.selected)} total",flush=True)
        self.audit.append(row)
        self.seen.add(key)
        self.persist()
        return row["decision"] == "selected"

    def general(self):
        for month in sorted(self.queue):
            quota = 9 if int(month[-2:]) <= 4 else 8
            for p in self.queue[month]:
                if sum(r["stratum"]==month for r in self.selected) >= quota:
                    break
                self.candidate(dict(p,stratum=month))
        # Deterministic chronological backfill only for shortfalls.
        for month in sorted(self.queue):
            for p in self.queue[month]:
                if sum(r["id"].startswith("G-") for r in self.selected) >= 100:
                    return
                self.candidate(dict(p,stratum=month,backfill=True))

    def targeted(self):
        for k,q in sorted(self.meta["queries"].items()):
            if k.startswith("TIG") and k not in self.pools:
                rows = self.api.search(q)
                self.pools[k] = rows
                self.attempts.append({"query":k,"count":len(rows),"status":"retrieved"})
                self.persist()
                print(f"Target query pools: {len(self.pools)}",flush=True)
        for n in range(1,10):
            family=f"TIG00{n}"
            quota=18 if n in {3,4,8} else 16
            for p in ordered_target(self.pools,family):
                if sum(r["stratum"]==family for r in self.selected) >= quota:
                    break
                self.candidate(p)

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--input",type=Path,required=True)
    parser.add_argument("--output",type=Path,required=True)
    a=parser.parse_args()
    token=os.environ.get("GITHUB_TOKEN")
    if not token: raise SystemExit("GITHUB_TOKEN missing")
    c=Collector(a.input,a.output,Api(token))
    status="complete"
    try:
        c.general()
        c.targeted()
    except (StopCollection, Oversize, ApiUnavailable, subprocess.TimeoutExpired) as exc:
        status="partial"
        print(f"Collection stopped: {type(exc).__name__}",flush=True)
    c.persist()
    counts={k:sum(r["stratum"]==k for r in c.selected) for k in sorted({r["stratum"] for r in c.selected})}
    report={"status":status,"general":sum(r["id"].startswith("G-") for r in c.selected),"targeted":sum(r["id"].startswith("T-") for r in c.selected),"counts":counts,"new_raw":len(list((a.output/"raw").glob("*.diff"))),"audit_records":len(c.audit),"targeted_pools":len(c.pools),"no_labels_or_scans":True}
    if report["general"]!=100 or report["targeted"]!=150:
        report["status"]="partial"
    dump(a.output/"summary.json",report)
    print(json.dumps(report),flush=True)

if __name__=="__main__":
    main()
