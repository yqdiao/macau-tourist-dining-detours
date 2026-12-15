"""Compare detour models with a separate, fixed source of store reporting frequencies.

Run python3 scripts/rq1_benchmark.py [--reps 2000]. Does not use the network.
Optionally refits the comparison in trip-level bootstrap samples.
"""
from argparse import ArgumentParser
from collections import Counter
import csv
import numpy as np
from scipy.optimize import minimize_scalar
from scipy.special import logsumexp
from rq1_diagnostics import build, save, work


def train(rows, col):
    def loss(b):
        total = 0.
        for r in rows:
            u = r[3] + b * r[col]
            total += np.logaddexp.reduce(u) - u[r[4]]
        return total
    res = minimize_scalar(loss, method='bounded', bounds=(-3, 3), options={'xatol':1.e-7})
    if not res.success or abs(res.x) >= 2.999:
        raise RuntimeError('No interior optimum')
    return res.x


def evaluate(data, draw, report=False):
    freq = Counter(draw)
    records = []
    for k in freq:
        trainset = [data[i] for i in draw if i != k]
        if not trainset:
            raise RuntimeError('empty training set')
        bd, bl = train(trainset, 1), train(trainset, 2)
        i, d, leg, base, j = data[k]
        scores, ranks = [], []
        for u in (base, base + bd*d, base + bl*leg):
            scores.append(u[j] - logsumexp(u))
            ranks.append(1 + (u > u[j] + 1.e-7).sum() +
                         .5*((abs(u-u[j]) < 1.e-7).sum()-1))
        records.extend([dict(trip=i, base=scores[0], day=scores[1], leg=scores[2],
                             score_gain=scores[2]-scores[1], rank_base=ranks[0],
                             rank_day=ranks[1], rank_leg=ranks[2])] * freq[k])
    vals = np.array([r['score_gain'] for r in records])
    if report:
        print('  n, means (base, day, leg, gain), wins, median ranks, top5 (midrank)',
              len(vals), [round(float(np.mean([r[k] for r in records])), 5)
                          for k in ('base', 'day', 'leg', 'score_gain')],
              int(sum(vals > 1e-8)), [float(np.median([r['rank_'+k] for r in records]))
                                      for k in ('base','day','leg')],
              [int(sum(r['rank_'+k] <= 5 for r in records)) for k in ('base','day','leg')])
    return records, vals.mean()


def sample(rows, reps, label, seed):
    rng = np.random.default_rng(seed)
    stats, failures = [], 0
    for k in range(reps):
        sample_ids = rng.integers(len(rows), size=len(rows))
        try:
            _, gain = evaluate(rows, sample_ids)
            stats.append(dict(rep=k+1, gain=gain))
        except RuntimeError:
            failures += 1
        if (k+1) % 500 == 0:
            print('status', label, k+1, failures, flush=True)
    if not stats:
        raise RuntimeError('No fits completed')
    save('频数重抽' + label, stats)
    print('seed, failures, quantiles', seed, failures,
          np.quantile([s['gain'] for s in stats],[.025,.5,.975]), flush=True)


def main(reps):
    audit, single, day, segments, chosen, actual = build()
    outside = single - set(actual)
    counts = np.bincount([chosen[i] for i in sorted(outside)], minlength=len(next(iter(day.values()))))
    print('separate frequency reference: trips and positive stores', len(outside), (counts > 0).sum())
    all_rows = []
    for alpha in (.1, 1., .5):
        rows = []
        for i in sorted(actual):
            if len(segments[i]) <= 1:
                continue
            menu = day[i] <= 15
            assert menu[chosen[i]]
            base = np.log(counts[menu]+alpha)
            j = int(menu[:chosen[i]].sum())
            rows.append((i, day[i][menu], segments[i][actual[i], menu], base, j))
        print('pseudo-count', alpha, flush=True)
        rec, _ = evaluate(rows, range(len(rows)), True)
        if alpha == .5:
            save('门店频数基准', rec)
            all_rows = rows
    tests = [('多段',all_rows), ('无双机分歧',[r for r in all_rows if r[0] not in audit['diff']])]
    # Optional post-hoc screen. Does not change the main sample.
    file = work / '24餐原文复核.csv'
    if file.is_file():
        with file.open(encoding='utf-8-sig', newline='') as f:
            screen = {r['行程'] for r in csv.DictReader(f) if r['审核提示'] == '待核'}
        assert screen <= set(audit['texts']) & set(actual)
        tests.append(('文本敏感性',[r for r in all_rows if r[0] in screen]))
    for j,(label, sub) in enumerate(tests):
        print('comparison',label)
        evaluate(sub, range(len(sub)), True)
        if reps:
            sample(sub, reps, label, 20261215+j)


if __name__ == '__main__':
    parser = ArgumentParser()
    parser.add_argument('--reps',type=int,default=0)
    main(parser.parse_args().reps)
