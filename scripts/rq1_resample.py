"""Refit the two single-predictor route models in grouped bootstrap samples.

No external access. Run from the repository after installing the local routing
dependencies. The intervals describe sensitivity to resampling the observed
groups; they do not correct selection or prove an underlying causal effect.
"""
from collections import Counter
import argparse
import numpy as np
from scipy.special import logsumexp
from rq1_diagnostics import build, fit, logprob, save

SEED = 12152026


def matrix_rows(audit, day, segments, chosen, actual):
    data = []
    for i in sorted(actual):
        if len(segments[i]) == 1:
            continue
        menu = day[i] <= 15
        assert menu[chosen[i]]
        j = int(menu[:chosen[i]].sum())
        X = segments[i][:, menu]
        assert np.isfinite(X).all()
        data.append((i, chosen[i], day[i][menu], X[actual[i]], j, X, actual[i]))
    return data


def refit(data, keys, draw, extra=False):
    # Hold out ALL repetitions of the validation trip or target store.
    weights = Counter(draw)
    sample = [i for i in range(len(data)) if keys[i] in weights]
    gains, neighbor, within = [], [], []
    for group in weights:
        train = [data[i] for i in sample if keys[i] != group
                 for _ in range(weights[keys[i]])]
        if not train:
            raise RuntimeError('No training groups')
        bd, bl = (fit([(r[c], [r[4]]) for r in train])[0] for c in (2, 3))
        for i in sample:
            if keys[i] != group:
                continue
            name, _, day, leg, j, X, pos = data[i]
            gain = logprob(bl, leg, [j]) - logprob(bd, day, [j])
            gains.extend([gain] * weights[group])
            if extra:
                scores = bl * X[:, j] - logsumexp(bl * X, axis=1)
                adj = [v for v in (pos-1, pos+1) if 0 <= v < len(X)]
                neighbor.append(scores[pos] - scores[adj].mean())
                within.append(dict(trip=name, gain=gain, adjacent_gap=neighbor[-1],
                                   actual_pos=pos+1, n=len(X), day_slope=bd, leg_slope=bl))
    if extra:
        print('adjacent control n, wins, mean, median', len(neighbor),
              int(sum(x > 1e-8 for x in neighbor)), np.mean(neighbor), np.median(neighbor))
        save('相邻餐段对照' + ('按店' if len(weights) < len(data) else '按行程'), within)
    return np.mean(gains)


def main(reps):
    audit, single, day, segments, chosen, actual = build()
    data = matrix_rows(audit, day, segments, chosen, actual)
    for c in (0, 1):
        keys = [r[c] for r in data]
        groups = sorted(set(keys))
        rng = np.random.default_rng(SEED + c)
        print('units', len(data), 'groups', len(groups), 'point', refit(data, keys, groups, True))
        stats, failures = [], 0
        for b in range(reps):
            draw = [groups[k] for k in rng.integers(len(groups), size=len(groups))]
            try:
                stats.append(dict(rep=b+1, gain=refit(data, keys, draw)))
            except RuntimeError:
                failures += 1
            if (b+1) % 250 == 0:
                print('completed', b+1, 'failed fits', failures, flush=True)
        values = np.array([r['gain'] for r in stats])
        if not len(values):
            raise RuntimeError('No completed samples')
        save('重抽按' + ('店' if c else '行程'), stats)
        print('seed, reps, failures, quantiles', SEED+c, reps, failures,
              np.quantile(values, [.025, .5, .975]), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--reps', type=int, default=2000)
    main(parser.parse_args().reps)
