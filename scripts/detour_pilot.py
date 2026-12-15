"""Pilot diagnostic for RQ1. Uses only the project's local tables and OSM snapshot.
Run with the dependencies of meal_leg_check.py, NumPy and SciPy. Prints aggregates.
No traveler time constraint, queue or commitment is inferred in this script.
"""
from collections import defaultdict
from contextlib import redirect_stdout
from itertools import combinations
from pathlib import Path
import io
import runpy
import numpy as np
from scipy.optimize import minimize_scalar
from scipy.special import logsumexp


def logprob(beta, minutes, chosen):
    """Conditional log probability of the reported subset, given its size."""
    u = beta * minutes
    k = len(chosen)
    if k == 1:
        return u[chosen[0]] - np.logaddexp.reduce(u)
    # At step m each entry represents all size-m subsets with that last index.
    # Prefixes only include strictly earlier indices. No duplicated combinations.
    ending = u
    for m in range(1, k):
        ending = u[m:] + np.logaddexp.accumulate(ending)[:-1]
    return u[chosen].sum() - np.logaddexp.reduce(ending)


def fit(groups):
    def loss(b):
        return -sum(logprob(b, x, y) for x, y in groups)
    opt = minimize_scalar(loss, bounds=(-3, 3), method='bounded',
                          options={'xatol': 1e-8})
    if not opt.success or abs(opt.x) > 2.999:
        raise RuntimeError('No interior estimate. Check separation.')
    return opt.x, -opt.fun


def day_panel(rows):
    block = defaultdict(list)
    for r in rows:
        block[r['itinerary_id']].append(r)
    groups = []
    for g in block.values():
        x = np.array([float(r['min_detour_min']) for r in g])
        y = np.flatnonzero([int(r['y_reported']) for r in g])
        assert 0 < y.size < x.size and np.isfinite(x).all()
        groups.append((x, y))
    b, ll = fit(groups)
    print('day: groups, rows, shops, positives, b/min, logL',
          len(groups), len(rows), len({r['restaurant_id'] for r in rows}),
          sum(len(y) for x, y in groups), round(b, 6), round(ll, 3))


def paired(rows):
    # One identified meal in each group. Another meal on the same trip is
    # not coded as a positive for this specific event.
    assert all(np.isfinite(day).all() and np.isfinite(leg).all()
               and len(day) == len(leg) and 0 <= j < len(day)
               for day, leg, j, _ in rows)
    print('matched trips, fixed menu rows, leg <=15 rows, focal leg over 15:',
          len(rows), sum(len(r[0]) for r in rows),
          sum(int((r[1] <= 15).sum()) for r in rows),
          sum(int(r[1][r[2]] > 15) for r in rows))
    loo = []
    for col in (0, 1):
        groups = [(r[col], [r[2]]) for r in rows]
        b, ll = fit(groups)
        scores = np.array([logprob(fit(groups[:i]+groups[i+1:])[0], x, y)
                           for i, (x, y) in enumerate(groups)])
        loo.append(scores)
        print(('day', 'leg')[col], 'b/min, logL, leave-one-trip-out mean logP',
              round(b, 6), round(ll, 3), round(scores.mean(), 5))
    delta = loo[1] - loo[0]
    print('mean delta logP, leg wins, day wins:', round(delta.mean(), 5),
          int((delta > 1e-8).sum()), int((delta < -1e-8).sum()))


if __name__ == '__main__':
    # Check the conditional denominator against exhaustive subset enumeration.
    x = np.array([0., 0., 2., 3., 8., 10.])
    for k in range(1, 5):
        for b in (-1., 0., .2):
            denom = logsumexp([b * x[list(s)].sum() for s in combinations(range(6), k)])
            assert np.isclose(logprob(b, x, list(range(k))), b * x[:k].sum() - denom)
    with redirect_stdout(io.StringIO()):
        source = runpy.run_path(str(Path(__file__).with_name('meal_leg_check.py')))
    read = source['read']
    day_panel(read(6))
    common = read(9)
    for t in (10, 15, 20):
        day_panel([r for r in common if r['in_'+str(t)+'min'] == '1'])
    blocks = list(source['comparison'].values())
    paired(blocks)
    paired([r for r in blocks if not r[3]])
    print('Sensitivity: same focal meals, both metrics finite, no time cutoff')
    paired(list(source['all_shops'].values()))
