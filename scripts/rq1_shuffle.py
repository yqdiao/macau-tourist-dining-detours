"""Selection diagnostic for the common-10-minute cohort in the local project.

Shuffle a trip's entire set of reported stores as a unit within size strata.
Then reapply eligibility (every reported store within 10 minutes). Compare
score signs for the same retained trips as candidate menus expand. The sign
of the score at zero gives the direction of a one-predictor conditional fit.
Works from tables 01,03,05,09. Requires NumPy and no network access.
"""
from collections import defaultdict
from argparse import ArgumentParser
from pathlib import Path
import csv
import os
import numpy as np

root = Path(__file__).resolve().parents[1]
folder, = (root.parent / '02_爬取数据与建模').glob('澳门*建模数据')
out = root / '.local' / '第五轮'
os.umask(0o077)
out.mkdir(exist_ok=True,parents=True)


def read(num):
    path, = folder.glob(f'{num:02d}_*.csv')
    with path.open(encoding='utf-8-sig',newline='') as f:
        yield from csv.DictReader(f)


def assemble():
    info = {r['itinerary_id']:r for r in read(1)
            if r['route_state']=='complete' and int(r['report_meal_records'])>0
            and r['report_meal_records']==r['eligible_inventory_meal_records']}
    ids = sorted(info)
    pos = {i:j for j,i in enumerate(ids)}
    known = defaultdict(set)
    for r in read(3):
        i = r['itinerary_id']
        if i in info:
            known[i].add(r['restaurant_id'])
    stores = {s:j for j,s in enumerate(sorted(set.union(*known.values())))}
    n = len(ids)
    k = np.array([len(known[i]) for i in ids])
    # Infinity means outside the 20-minute table, not necessarily unreachable.
    x = np.full((n,len(stores)),np.inf)
    num = np.zeros((n,3))
    den = np.zeros((n,3))
    for r in read(5):
        if r['itinerary_id'] not in pos:
            continue
        j = pos[r['itinerary_id']]
        minutes = float(r['min_detour_min'])
        if r['restaurant_id'] in stores:
            x[j,stores[r['restaurant_id']]] = minutes
        for col,t in enumerate((10,15,20)):
            if r[f'in_{t}min']=='1':
                num[j,col] += minutes
                den[j,col] += 1
    assert np.all(den > k[:,None])
    # M[i,j] is the sum on route i for the full store set reported on route j.
    total = np.empty((n,n))
    worst = np.empty((n,n))
    for j,i in enumerate(ids):
        part = x[:,[stores[s] for s in sorted(known[i])]]
        total[:,j], worst[:,j] = part.sum(axis=1), part.max(axis=1)
    mask = np.diag(worst) <= 10
    assert {ids[j] for j in np.flatnonzero(mask)} == {r['itinerary_id'] for r in read(9)}
    assert {ids[j] for j in np.flatnonzero(np.diag(worst)<=15)} == {
        i for i in info if info[i]['eligible_15min']=='1'}
    print('complete, within 15, within 10, positives at 10, candidate rows',
          n, (np.diag(worst)<=15).sum(),mask.sum(),k[mask].sum(),den[mask].sum(axis=0))
    return ids,info,k,total,worst,num/den


def summarize(draws, k, total, worst, means):
    route = np.arange(len(k))
    keep = worst[route,draws] <= 10
    val = np.where(keep,total[route,draws],0.).sum(axis=1)
    size = keep.sum(axis=1)
    assert (size > 0).all()
    result = {'eligible':size}
    # Under equal utilities and fixed k, each candidate has inclusion probability k/J.
    for j,cap in enumerate((10,15,20)):
        result[str(cap)] = (val - (keep * (k*means[:,j])).sum(axis=1)) / size
    return result


def main(reps):
    ids, info, k, total, worst, means = assemble()
    n = len(ids)
    actual = summarize(np.arange(n)[None,:],k,total,worst,means)
    print('actual mean score at zero per eligible trip',{key:float(v[0]) for key,v in actual.items()})
    for mode in ('size','size_platform_date'):
        chunks = defaultdict(list)
        for j,i in enumerate(ids):
            r = info[i]
            year = r['visit_date'][:4]
            era = 'unknown' if not year.isdigit() else 'pre2020' if int(year)<2020 else '2020plus'
            label = (k[j], '4travel' if r['platform']=='4travel' else 'other',era)
            chunks[label if mode != 'size' else k[j]].append(j)
        seed = 609100 if mode=='size' else 609101
        rng = np.random.default_rng(seed)
        draws = np.broadcast_to(np.arange(n,dtype=np.int32),(reps,n)).copy()
        for part in chunks.values():
            draws[:,part] = rng.permuted(draws[:,part],axis=1)
        assert np.all(k[draws] == k)
        for j in (0,reps-1):
            assert np.array_equal(np.sort(draws[j]), np.arange(n))
        res = summarize(draws,k,total,worst,means)
        print(mode, 'seed, draws, strata sizes',seed,reps,list(map(len,chunks.values())))
        for key,v in res.items():
            print(key, np.quantile(v,[.025,.5,.975]))
        flip = ((res['10']>0) & (res['15']<0) & (res['20']<0))
        print('positive at 10 and negative at 15 and 20:', int(flip.sum()), '/', reps)
        with (out / ('置换诊断'+mode+'.csv')).open('w',encoding='utf-8-sig',newline='') as stream:
            w = csv.writer(stream)
            w.writerow(['rep',*res])
            w.writerows((j+1,*(v[j] for v in res.values())) for j in range(reps))


if __name__ == '__main__':
    parser = ArgumentParser()
    parser.add_argument('--reps',type=int,default=10000)
    main(parser.parse_args().reps)
