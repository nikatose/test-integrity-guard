"""Re-run the frozen v0.2.0 public-PR sample against the current analyzer."""
from __future__ import annotations
import argparse, concurrent.futures, json, os, sys, time, urllib.error, urllib.request
from pathlib import Path
from github_http import open_api
from frozen_snapshots import load_snapshots
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"src"))
from test_integrity_guard.analyzers import analyze_diff
from test_integrity_guard.diff_parser import parse_unified_diff
SAMPLE=ROOT/"evaluation"/"v0.2.0-pr-sample.json"
POSITIVES={
("lucabose80-cmd/Frontline-Helion",86):"Exact-count assertion replaced by a check that only the first item is visible.",
("silverberdi/beastie-studio",44):"Landscape aspect-ratio assertion removed without an equivalent check.",
("respinozav/pedidos.distribuidoratridente.cl",71):"Payload-structure test removed and replaced by an unrelated fallback test.",
("amalali44/Cin-Match",1):"skipUnless guard added around Spark integration tests.",
("colemak1/mythras-character-forge",68):"Negative HP boundary expectation changed from -6 to -500, dropping the previous lower bound.",
("OscarMeMe/kompisduellen",98):"Invalid-card validation and rejected-state checks removed.",
}
NOISE={
("DeandreT/frico",192):"Loader-call assertions replaced by checks for new verifier calls.",
("Namitchuke/ai-pm-learning-system",9):"Assertion retained in rewritten line and an additional check added.",
("inno-rs/embedded_innodb",451):"Parameter values preserved in refactored tests; assertions equivalent or rewritten conditionally.",
("Sibhimanyu/squeak",577):"Test file moved; definitions and assertions reappeared at the new path.",
("GrochowskiMichal/Moduo",1057):"Test description renamed while the test remained.",
("nycguy/saco-coast-watch",9):"Text assertion replaced by semantic status-class check.",
("idodekerobo/draft",144):"Transcript tests refactored into paging and preview tests with equivalent or stronger coverage.",
("girapphe/memostem-plugins",75):"Expected enum values and error text updated; assertions remained.",
("apavlex/adhelloleadsos",458):"Prefetch tests rewritten for intent-only warming, not removed behavior checks.",
("JPBattaglia/NinoSite",52):"Variant-size expectations expanded and product assertions updated.",
("Mr-Tat/CE-Addition-simple",8):"Gradient assertion updated and an additional border assertion added.",
("mindlindevelopersia/factura",19):"Test renamed and assertion strengthened with explicit invalid-unit checks.",
("mitkogeorgiev17/StorageLens",92):"Test for obsolete unbuilt feature removed with the feature implementation.",
("yuliia1024/easy_cook.backend",19):"Same expected result rewritten multiline with a progress callback.",
("PodioTickets/backend",204):"Test descriptions changed; tests remained.",
("R4yHarris/github-agent-roster",98):"Assertions updated to new expected planner behavior.",
("acg-box/decodex",2166):"Rust assertions reformatted/type-qualified without changing expectations.",
("CivicTechTO/toronto-bids",232):"Tests for dead helper functions removed with those helpers.",
}
MIXED={("jorgeluis594/yoyos",707):"Large feature refactor with genuine coverage losses and refactor noise; frozen review marked 172/241 non-actionable and 69 mixed."}
def category(pr):
 k=(pr["repo"],pr["number"])
 for name,mapping in (("clear_positive",POSITIVES),("clear_noise",NOISE),("mixed",MIXED)):
  if k in mapping:return name,mapping[k]
 return "baseline_unflagged",None
def fetch(pr,token):
 url=f"https://api.github.com/repos/{pr['repo']}/pulls/{pr['number']}"
 req=urllib.request.Request(url,headers={"Accept":"application/vnd.github.diff","Authorization":f"Bearer {token}","User-Agent":"test-integrity-guard-evaluation","X-GitHub-Api-Version":"2022-11-28"})
 err=None
 for attempt in range(6):
  try:
   with open_api(req,timeout=90) as res:return res.read().decode("utf-8",errors="replace")
  except urllib.error.HTTPError as exc:
   err=f"HTTP {exc.code}: {exc.read(500).decode('utf-8',errors='replace')}"
   if exc.code not in {403,429,500,502,503,504}:break
  except (OSError,TimeoutError) as exc:err=f"{type(exc).__name__}: {exc}"
  time.sleep(min(2**attempt,30))
 raise RuntimeError(f"{pr['repo']}#{pr['number']}: {err}")
def evaluate(token,workers,offline_dir=None):
 manifest=json.loads(SAMPLE.read_text(encoding="utf-8")); prs=manifest["prs"]
 if len(prs)!=100 or len({p["repo"] for p in prs})!=100:raise ValueError("Expected 100 PRs from 100 repositories")
 snapshots,missing=(load_snapshots(offline_dir,prs,ROOT/"evaluation"/"stage6-baseline-mode-results.json")
                    if offline_dir is not None else (None,[]))
 results=[]; errors=[]
 with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as pool:
  fs=({pool.submit(fetch,p,token):p for p in prs} if snapshots is None else
      {pool.submit(snapshots.__getitem__,(p["repo"],p["number"])):p for p in prs
       if (p["repo"],p["number"]) in snapshots})
  for future in concurrent.futures.as_completed(fs):
   p=fs[future]
   try:
    diff=future.result(); findings=[f.to_dict() for f in analyze_diff(parse_unified_diff(diff))]
    cat,reason=category(p)
    item={"repo":p["repo"],"number":p["number"],"url":p["url"],"title":p["title"],"baseline_disposition":cat,"baseline_reason":reason,"diff_bytes":len(diff.encode()),"finding_count":len(findings),"findings":findings}
    if snapshots is not None:
     # Same scanner and explicit modes, independent of CLI's default mode.
     from test_integrity_guard.cli import scan_diff
     item["modes"]={}
     for mode in ("strict","quiet"):
      mode_findings=scan_diff(diff,mode)
      blocked=bool(mode_findings) if mode=="strict" else any(f.severity=="error" for f in mode_findings)
      item["modes"][mode]={"status":"red" if blocked else "yellow" if mode_findings else "clean",
                           "exit_code":int(blocked),"finding_count":len(mode_findings)}
    results.append(item)
   except Exception as exc:errors.append(f"{p['repo']}#{p['number']}: {type(exc).__name__}: {exc}")
 if errors:raise RuntimeError("Incomplete scan; report rejected:\n"+"\n".join(sorted(errors)))
 if snapshots is not None and (len(results)!=96 or len(missing)!=4):
  raise RuntimeError("Unexpected offline coverage")
 results.sort(key=lambda x:(x["repo"].lower(),x["number"]))
 groups={c:[r for r in results if r["baseline_disposition"]==c] for c in ("clear_positive","clear_noise","mixed","baseline_unflagged")}
 flagged=[r for r in results if r["finding_count"]]
 misses=[r for r in groups["clear_positive"] if not r["finding_count"]]
 noise=[r for r in groups["clear_noise"] if r["finding_count"]]
 new=[r for r in groups["baseline_unflagged"] if r["finding_count"]]
 report={"evaluation":"v0.2.0 frozen external PR sample","scanner_commit":os.environ.get("GITHUB_SHA","local"),"sample_count":len(prs),"scan_completed":len(results),"baseline_v0_2_0":{"flagged_prs":25,"findings":345,"clear_positive_prs":6,"clear_noise_prs":18,"mixed_prs":1},"current":{"flagged_prs":len(flagged),"findings":sum(r["finding_count"] for r in results),"clear_positive_prs_with_findings":6-len(misses),"clear_positive_misses":misses,"clear_noise_prs_still_flagged":noise,"mixed_pr":groups["mixed"],"previously_unflagged_prs_now_flagged":new},"per_pr":results}
 if snapshots is not None:
  from collections import Counter
  report["source"]="offline, historical hashes verified"
  report["not_scanned"]=missing
  report["mode_summary"]={m:dict(Counter(r["modes"][m]["status"] for r in results))
                          for m in ("strict","quiet")}
  # No relaxation of the six-positive legacy threshold. Also retain the
  # known-positive signals in both explicitly selected modes and the
  # historical Quiet red count on those six (one).
  positives=groups["clear_positive"]
  if len(positives)!=6:
   raise RuntimeError("Frozen positive denominator changed")
  report["mode_retention"]={m:{"positive_signals":sum(r["modes"][m]["status"] in ("red","yellow") for r in positives),
                               "positive_red":sum(r["modes"][m]["status"]=="red" for r in positives)}
                             for m in ("strict","quiet")}
 return report
def main():
 parser=argparse.ArgumentParser(description=__doc__);parser.add_argument("--output",type=Path,default=ROOT/"evaluation"/"current-results.json");parser.add_argument("--workers",type=int,default=4);parser.add_argument("--offline-dir",type=Path);args=parser.parse_args()
 token=os.environ.get("GITHUB_TOKEN")
 if not token and args.offline_dir is None:parser.error("GITHUB_TOKEN is required")
 report=evaluate(token,args.workers,args.offline_dir);args.output.parent.mkdir(parents=True,exist_ok=True);args.output.write_text(json.dumps(report,indent=2,ensure_ascii=False)+"\n",encoding="utf-8")
 cur=report["current"];print(f"Scanned: {report['scan_completed']}/{report['sample_count']}");
 if args.offline_dir is not None:
  print("Historical sources unavailable (not scanned; not clean):")
  for item in report["not_scanned"]:print(f"  {item['repo']}#{item['number']} — {item['reason']}")
  for mode,stats in report["mode_summary"].items():print(f"{mode}: {stats}; positive retention {report['mode_retention'][mode]}")
 print(f"Current findings: {cur['flagged_prs']} PRs / {cur['findings']} findings");print(f"Clear positives retained: {cur['clear_positive_prs_with_findings']}/6");print(f"Previously noisy PRs still flagged: {len(cur['clear_noise_prs_still_flagged'])}/18");print(f"Previously unflagged PRs newly flagged: {len(cur['previously_unflagged_prs_now_flagged'])}");print("\\nDETAILED FLAGGED PRS")
 for item in report["per_pr"]:
  if item["finding_count"]:
   print(f"\\n[{item['baseline_disposition']}] {item['repo']}#{item['number']} — {item['finding_count']} findings")
   if item["baseline_reason"]:print(f"Manual disposition: {item['baseline_reason']}")
   for finding in item["findings"]:
    print(f"  {finding['rule_id']} {finding['path']}:{finding['line']} — {finding['message']}" +
          (f" | {finding['evidence']}" if args.offline_dir is None else ""))
 print(f"\\nFull report: {args.output}")
 mode_loss=False
 if args.offline_dir is not None:
  retain=report["mode_retention"]
  original_quiet_red=next(r for r in report["per_pr"] if (r["repo"],r["number"])==("amalali44/Cin-Match",1))
  mode_loss=(retain["strict"]["positive_signals"]!=6 or retain["strict"]["positive_red"]!=6 or
             retain["quiet"]["positive_signals"]!=6 or original_quiet_red["modes"]["quiet"]["status"]!="red")
 return 1 if cur["clear_positive_misses"] or mode_loss else 0
if __name__=="__main__":raise SystemExit(main())
