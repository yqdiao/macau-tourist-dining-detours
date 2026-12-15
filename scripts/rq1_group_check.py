"""Stress-test prediction gains against concentration by store and route.

Each fold omits every training record of the held-out target-store or ordered
endpoint group. Counts come from disjoint trips outside the anchored set and
are rebuilt in each bootstrap draw. A target-store fold does not hide a store
from the frequency reference. No web access, no initial panel label changes.
"""
from argparse import ArgumentParser
from collections import Counter
import numpy as np
from scipy.special import logsumexp
from rq1_diagnostics import build, save
from rq1_benchmark import train


def score(events, keys, draw, counts):
    by_group = Counter(draw)
    if len(by_group) < 2:
        raise RuntimeError('insufficient groups')
    rows = [(i, d, leg, np.log(counts[mask]+.5), j)
            for i,d,leg,mask,j in events]
    expanded = [idx for idx,g in enumerate(keys) for _ in range(by_group[g])]
    results = []
    for g in by_group:
        training = [rows[k] for k in expanded if keys[k] != g]
        bd, bl = (train(training, k) for k in (1,2))
        for k in expanded:
            if keys[k] != g:
                continue
            i,d,l,base,j = rows[k]
            ld, ll = [v[j] - logsumexp(v) for v in (base+bd*d, base+bl*l)]
            results.append((ll-ld, i))
    return np.array([v for v,_ in results])


def main(reps):
    audit, single, day, segments, chosen, actual = build()
    ref = np.array([chosen[i] for i in sorted(single-set(actual))])
    n_stores = len(next(iter(day.values())))
    events = []
    for i in sorted(actual):
        if len(segments[i]) == 1:
            continue
        mask = day[i] <= 15
        assert mask[chosen[i]]
        events.append((i, day[i][mask], segments[i][actual[i],mask], mask, int(mask[:chosen[i]].sum())))
    for index, label in enumerate(('目标店','有向端点')):
        if index == 0:
            keys = [chosen[e[0]] for e in events]
        else:
            keys = [audit['trios'][e[0]][:2] for e in events]
        groups = sorted(set(keys))
        point = score(events, keys, groups, np.bincount(ref, minlength=n_stores))
        print(label, 'n, groups, maximum cluster, point, wins',
              len(point),len(groups),max(Counter(keys).values()),
              point.mean(),(point > 1e-8).sum(),flush=True)
        if not reps:
            continue
        seed = 20261501+index
        rng = np.random.default_rng(seed)
        failures = 0
        stats = []
        for b in range(reps):
            draw = [groups[k] for k in rng.integers(len(groups),size=len(groups))]
            prior = np.bincount(rng.choice(ref,len(ref)), minlength=n_stores)
            try:
                result = score(events,keys,draw,prior)
            except RuntimeError:
                failures += 1
                continue
            stats.append(dict(rep=b+1, gain=result.mean()))
            if (b+1) % 500 == 0:
                print(label,b+1,'failures',failures,flush=True)
        save('频数联合重抽'+label,stats)
        print(label,'seed, complete, failures, quantiles',seed,len(stats),failures,
              np.quantile([r['gain'] for r in stats],[.025,.5,.975]),flush=True)


if __name__ == '__main__':
    parser = ArgumentParser()
    parser.add_argument('--reps',type=int,default=0)
    main(parser.parse_args().reps)
