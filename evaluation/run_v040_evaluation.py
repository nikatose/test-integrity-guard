"""Evaluate already frozen v0.4.0 input and blind labels via actual TIG CLI.

No selection or relabeling here. Verify manifest/annotation membership and every
raw input SHA before running. Per-family detection is separate from PR CI status.
"""
from __future__ import annotations
import argparse, collections, concurrent.futures, hashlib, json, os, pathlib, subprocess, sys

def sha(data):return hashlib.sha256(data).hexdigest()
def status(rc, findings):
    if rc not in (0,1):return 'scan_error'
    return 'red' if rc==1 else ('yellow' if findings else 'clear')

def metric(label, records, mode, rule=None):
    relevant=[r for r in records if r['label']==label and (rule is None or label!='positive' or rule in r['expected_rules'])]
    counts=collections.Counter()
    for r in relevant:
        m=r['modes'][mode]
        if m['status']=='scan_error':counts['scan_error']+=1;continue
        if rule is None:
            counts[m['status']]+=1;continue
        f=m['by_rule'].get(rule,{})
        counts['red' if (sum(f.values())>0 if mode=='strict' else f.get('error',0)>0) else ('yellow' if sum(f.values()) else 'clear')]+=1
    return {'denominator':len(relevant),**{k:counts[k] for k in ('red','yellow','clear','scan_error')}}

def main():
    p=argparse.ArgumentParser();p.add_argument('--source',type=pathlib.Path,required=True);p.add_argument('--manifest',type=pathlib.Path,required=True);p.add_argument('--annotations',type=pathlib.Path,required=True);p.add_argument('--raw-dir',type=pathlib.Path,required=True);p.add_argument('--output',type=pathlib.Path,required=True);p.add_argument('--workers',type=int,default=6);a=p.parse_args()
    manifest_bytes=a.manifest.read_bytes();annotation_bytes=a.annotations.read_bytes()
    manifest=json.loads(manifest_bytes);annotation=json.loads(annotation_bytes)
    head=subprocess.check_output(['git','-C',str(a.source),'rev-parse','HEAD'],text=True).strip()
    if head!=manifest['scanner_commit']:raise SystemExit('Scanner ref differs from freeze.')
    if subprocess.check_output(['git','-C',str(a.source),'status','--porcelain','--untracked-files=no','--','src','pyproject.toml'],text=True).strip():raise SystemExit('Scanner source is modified.')
    rows=manifest['prs'];labels=annotation['annotations'];labelmap={x['id']:x for x in labels}
    if len(rows)!=len(labels) or len(labelmap)!=len(labels) or {r['id'] for r in rows}!=set(labelmap):raise SystemExit('Annotation membership mismatch.')
    if annotation.get('manifest_sha256')!=sha(manifest_bytes):raise SystemExit('Annotation does not refer to this manifest.')
    if len({r['repo'].lower() for r in rows})!=len(rows) or set(r['repo'].lower() for r in rows)&set(manifest['excluded_repositories']):raise SystemExit('Repository overlap.')
    allowed={f'TIG{x:03d}' for x in range(1,10)}
    inputs=[]
    for r in rows:
        l=labelmap[r['id']]
        if r['raw_sha256']!=l['raw_sha256'] or not set(l['expected_rules'])<=allowed or (l['label']=='positive' and not l['expected_rules']):raise SystemExit('Annotation validation failed.')
        data=(a.raw_dir/(r['id']+'.diff')).read_bytes()
        if sha(data)!=r['raw_sha256']:raise SystemExit('Raw hash mismatch: '+r['id'])
        inputs.append((r,l,data))
    def one(t):
        r,l,data=t
        out={'id':r['id'],'cohort':r['cohort'],'stratum':r['stratum'],'repo':r['repo'],'number':r['number'],'url':r['url'],'raw_sha256':r['raw_sha256'],'label':l['label'],'expected_rules':l['expected_rules'],'modes':{}}
        for mode in ('strict','quiet'):
            try:
                q=subprocess.run([sys.executable,'-m','test_integrity_guard','--mode',mode,'--format','json'],input=data,stdout=subprocess.PIPE,stderr=subprocess.PIPE,env={**os.environ,'PYTHONPATH':str(a.source/'src')},cwd=a.source,timeout=120)
                if q.returncode not in (0,1):raise ValueError(f'CLI exit {q.returncode}')
                f=json.loads(q.stdout)['findings'];by={}
                for item in f:
                    d=by.setdefault(item['rule_id'],{});d[item['severity']]=d.get(item['severity'],0)+1
                out['modes'][mode]={'status':status(q.returncode,f),'exit_code':q.returncode,'finding_count':len(f),'by_rule':by,
                    'locations':[{'rule_id':x['rule_id'],'severity':x['severity'],'path':x['path'],'line':x['line']} for x in f if mode=='strict' or x['severity']=='error'][:25]}
            except (ValueError,OSError,subprocess.TimeoutExpired) as ex:
                out['modes'][mode]={'status':'scan_error','reason':type(ex).__name__}
        return out
    with concurrent.futures.ThreadPoolExecutor(max_workers=a.workers) as pool:results=list(pool.map(one,inputs))
    metrics={}
    for cohort in ('general','targeted'):
        sample=[r for r in results if r['cohort']==cohort]
        metrics[cohort]={'label_counts':dict(collections.Counter(r['label'] for r in sample))}
        for mode in ('strict','quiet'):
            metrics[cohort][mode]={'positive':metric('positive',sample,mode),'clean':metric('clean',sample,mode),
                'other':{label:metric(label,sample,mode) for label in ('mixed','uncertain','out_of_scope','duplicate')},
                'per_rule':{rule:{'positive':metric('positive',sample,mode,rule),'clean':metric('clean',sample,mode,rule)} for rule in sorted(allowed)}}
    report={'scanner_commit':head,'manifest_sha256':sha(manifest_bytes),'annotation_sha256':sha(annotation_bytes),'status_definition':'red = CLI exit 1 (strict warnings block); yellow = CLI exit 0 with findings; clear = CLI exit 0 without findings; scan_error separate. Per-rule red means matched family blocks under that mode independently of unrelated findings. Per-rule clean denominator = all clean-labeled PRs in cohort.','records':results,'metrics':metrics}
    a.output.write_text(json.dumps(report,ensure_ascii=False,separators=(',',':'))+'\n')
    print(json.dumps(metrics,indent=2))
    return 1 if any(m['status']=='scan_error' for r in results for m in r['modes'].values()) else 0
if __name__=='__main__':raise SystemExit(main())
