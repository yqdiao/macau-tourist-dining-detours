"""Recompute paper aggregates from local research files. No network access.
Run from repo root with the route dependencies for rq1_timing.py installed.
"""
from pathlib import Path
import csv, json, hashlib, os, re
from collections import Counter
import numpy as np
from rq1_diagnostics import build
from rq1_benchmark import train
from rq1_timing import compare

root=Path(__file__).resolve().parents[1]
private=root/'.local'
out=private/'paper'
out.mkdir(exist_ok=True)
os.umask(0o077)
def read(p):
    with p.open(encoding='utf-8-sig',newline='') as f:
        return list(csv.DictReader(f))
def vector(a):
    return [round(float(t),6) for t in a]
def check_posts():
    ans={}
    hashes=set()
    for platform,key in [('微博','微博ID'),('小红书','笔记ID')]:
        path=private/platform
        raw=json.loads((path/'笔记.json').read_text())
        chosen=read(next(path.glob('01_*.csv')))
        events=read(next(path.glob('02_*.csv')))
        for t in events:
            b=raw[t[key]]['正文']
            assert b[int(t['起始字符从1算'])-1:].startswith(t['正文定位'])
            assert hashlib.sha256(re.sub(r'\s+','',b).encode()).hexdigest()==t['正文指纹']
        assert {t[key] for t in events if t['验收分类']}=={t[key] for t in chosen}
        hashes.update(t['正文指纹'] for t in chosen)
        ans[platform]=dict(text=sum(bool(t['正文']) for t in raw.values()),eligible=len(chosen),
            action=sum(not r['分类'].startswith('5') for r in chosen),entries=len(events),
            classes=[sum(str(i) in r['分类'] for r in chosen) for i in range(1,6)])
    assert len(hashes)==sum(g['eligible'] for g in ans.values())
    return ans
def check_photos():
    ans={}
    for p in sorted((private/'photo-audit').glob('*/manifest.json')):
        m=json.loads(p.read_text())
        rs=m['rows']
        for r in rs:
            if r.get('file'):
                assert hashlib.sha256((p.parent/r['file']).read_bytes()).hexdigest()==r['sha256']
        ev=p.parent/'evidence.csv'
        ans[p.parent.name]=dict(positions=len(rs),loaded=sum(bool(t.get('file')) for t in rs),
            readings=dict(Counter(t['图文关系'] for t in read(ev) if t['图文关系'])) if ev.exists() else {})
    return ans

def study():
    audit,single,day,segments,chosen,actual=build()
    ref=sorted(single-set(actual))
    freq=np.bincount([chosen[i] for i in ref],minlength=len(next(iter(day.values()))))
    src=private/'第五轮'
    readable={r['行程'] for r in read(src/'24餐原文复核.csv')}
    def data(cut):
        rows=[]
        for i in sorted(actual):
            mat=segments[i]
            if len(mat)==1:continue
            j=chosen[i]
            mask=(day[i]<=cut)&np.isfinite(day[i])
            if not mask[j]:continue
            p=actual[i]
            rows.append((i,day[i][mask],mat[p:,mask].min(0),mat[p,mask],
                         np.log(freq[mask]+.5),int(mask[:j].sum()),p,len(mat)))
        return rows
    report={'frequency_reference':len(ref),'posts':check_posts(),'photos':check_photos()}
    for name,rows,byshop in [('10',data(10),False),('15',data(15),False),('20',data(20),False),
        ('15-store',data(15),True),('15-text',[r for r in data(15) if r[0] in readable],False),
        ('15-interior',[r for r in data(15) if 0<r[6]<r[7]-1],False)]:
        keys=[chosen[r[0]] if byshop else r[0] for r in rows]
        results,gain=compare(rows,keys,sorted(set(keys)),True)
        fits=[train([(r[0],r[c],None,r[4],r[5]) for r in rows],1) for c in (1,2,3)]
        scores=[np.mean([r[k] for r in results]) for k in ['log_day','log_remaining','log_current']]
        report[name]=dict(n=len(rows),groups=len(set(keys)),pairs=sum(len(r[1]) for r in rows),
          beta=vector(fits),scores=vector(scores),gain=vector(gain),wins=sum(bool(r['net']>0) for r in results),
          median_gain=float(np.median([r['net'] for r in results])))
        if name=='15':
            # Resample whole trips with the frequency reference held fixed.
            # This interval is for the full-sample current-leg slope, not prediction gain.
            rng=np.random.default_rng(16122026)
            x=[(r[0],r[3],None,r[4],r[5]) for r in rows]
            draws=[train([x[i] for i in rng.integers(len(x),size=len(x))],1)
                   for _ in range(2000)]
            report['slope_quantiles']=vector(np.quantile(draws,[.025,.975]))
            old={r['itinerary']:r for r in read(src/'剩余路线按行程.csv')}
            assert all(abs(r['net']-float(old[r['itinerary']]['net']))<1e-6 for r in results)
            for k in ['按行程','按店']:
                boot=read(src/('剩余重抽'+k+'.csv'))
                report['fixed_bootstrap_'+k]=[len(boot),vector(np.quantile([float(t['net']) for t in boot],[.025,.975]))]
    return report
if __name__=='__main__':
    ans=study()
    (out/'analysis.json').write_text(json.dumps(ans,ensure_ascii=False,indent=2))
    print(json.dumps(ans,ensure_ascii=False))
