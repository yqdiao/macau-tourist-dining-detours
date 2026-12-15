"""Locked prediction on additional events from other trips in the same source.
The extra events are not appended to the original estimation panel. The reported
target is scored among proxy candidates; the other rows are not confirmed refusals.
"""
from collections import Counter
import numpy as np
from scipy.special import logsumexp
from rq1_diagnostics import build, save
from rq1_benchmark import train


def main():
    audit, single, day, segments, chosen, actual = build(extend=True)
    learn = sorted(i for i in audit['trios'] if len(segments[i]) > 1)
    check = sorted(set(actual) - set(audit['trios']))
    outside = single - set(actual)
    assert set(check).isdisjoint(audit['ids'])
    counts = np.bincount([chosen[i] for i in sorted(outside)], minlength=len(day[learn[0]]))
    print('frequency reference, training, testing', len(outside), len(learn), len(check))
    print('test stores and top count', len(set(chosen[i] for i in check)),
          max(Counter(chosen[i] for i in check).values()))
    output = []
    for cap in (np.inf, 15):
        for offset in (False,True):
            def row(i):
                mask = np.isfinite(segments[i][actual[i]]) & np.isfinite(day[i]) & (day[i] <= cap)
                assert mask[chosen[i]]
                base = np.log(counts[mask]+.5) if offset else np.zeros(mask.sum())
                return i, day[i][mask], segments[i][actual[i], mask], base, int(mask[:chosen[i]].sum())
            training = [row(i) for i in learn]
            bd, bl = (train(training, col) for col in (1,2))
            results = []
            for i in check:
                if day[i][chosen[i]] > cap:
                    continue
                _, d, l, base, j = row(i)
                scores = [u[j] - logsumexp(u) for u in (base, base + bd*d, base + bl*l)]
                results.append(dict(trip=i, threshold=cap, offset=offset, n=len(d), day_min=d[j],
                                    leg_min=l[j], baseline=scores[0], day=scores[1], leg=scores[2],
                                    gain=scores[2]-scores[1],
                                    seen_shop=chosen[i] in {chosen[k] for k in learn}))
            output.extend(results)
            diff = np.array([r['gain'] for r in results])
            print('cap, prior, n, rows, day b, leg b, means base/day/leg/gain, wins, median',
                  cap,offset,len(results),sum(r['n'] for r in results),round(bd,4),round(bl,4),
                  [round(float(np.mean([r[k] for r in results])),5)
                   for k in ('baseline','day','leg','gain')],
                  int(sum(diff > 1.e-8)),round(float(np.median(diff)),5))
    save('主表外固定预测',output)


if __name__ == '__main__':
    main()
