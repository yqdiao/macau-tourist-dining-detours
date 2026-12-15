"""Sensitivity checks using the existing local Macao route tables and OSM snapshot.

Usage from the repository: python3 scripts/rq1_diagnostics.py
Requires the same local data and Python libraries as detour_pilot.py.
Only aggregate output is printed. Per-trip diagnostics stay in .local/.
"""
import csv
import io
import os
import re
import runpy
from contextlib import redirect_stdout
from collections import Counter
from pathlib import Path
import sys
import tempfile
import json
import numpy as np
from scipy.special import logsumexp
from detour_pilot import fit, logprob

here = Path(__file__).resolve().parent
work = here.parent / '.local' / '第五轮'
os.umask(0o077)
work.mkdir(exist_ok=True, parents=True)


def save(name, records):
    with (work / (name + '.csv')).open('w', encoding='utf-8-sig', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(records[0]))
        w.writeheader()
        w.writerows(records)


def extra_trios(audit):
    """Apply the unchanged two-endpoint grammar to rows outside table 06."""
    norm = audit['norm']
    state = {r['itinerary_id']:r['route_state'] for r in audit['a']}
    found = []
    trios = {}
    for r in audit['read'](3):
        i = r['itinerary_id']
        if r['eligible_inventory'] != '1' or i in audit['ids']:
            continue
        rel = norm(r['itinerary_relation'])
        def matched(leg):
            a,b = (re.escape(norm(leg[k])) for k in ('from_stop','to_stop'))
            return re.fullmatch(a+r'(?:之?后[、,，]?(?:往|至|前往)?'+b+r'之?前|[、与至]'+b+r'之间)',rel)
        choices = [leg for leg in audit['legs'][i] if matched(leg)]
        if len(choices) != 1:
            continue
        leg = choices[0]
        found.append(dict(itinerary=i, meal=r['meal_record_id'], relation=rel, store=r['matched_restaurant'],
                          day=r['min_detour_min'], route=state[i], n_legs=len(audit['legs'][i])))
        if state[i] != 'complete' or len(audit['legs'][i]) <= 1:
            continue
        assert i not in trios
        trios[i] = (leg['from_landmark_osm_id'],leg['to_landmark_osm_id'],r['restaurant_id'])
    print('additional matches / complete multi-leg', len(found), len(trios))
    save('主表外严格线索',found)
    return trios


def build(extend=False):
    with redirect_stdout(io.StringIO()):
        audit = runpy.run_path(str(here / 'evidence_audit.py'))
    read, legs, trios = (audit[k] for k in ('read', 'legs', 'trios'))
    if extend:
        trios = {**trios, **extra_trios(audit)}
    src = audit['folder'] / '复现'
    sys.path[:0] = [str(src), str(work.parent / 'route-lib')]
    import read_osm
    from build_pairs import pedestrian_graph, distance_arrays, min_detours, SPEED

    # Do not select trips by the detour threshold for the single-report analysis.
    single = {r['itinerary_id'] for r in audit['a'] if r['route_state'] == 'complete'
              and r['report_meal_records'] == r['eligible_inventory_meal_records'] == '1'}
    target = {r['itinerary_id']: r['restaurant_id'] for r in read(3)
              if r['itinerary_id'] in single}
    assert len(target) == len(single)
    for i, (_, _, j) in trios.items():
        assert i not in target or target[i] == j
        target[i] = j

    def point(row, field):
        k = row[field]
        return dict(kind=k[0], id=k[1:], lon=float(row['lon']), lat=float(row['lat']))

    shops = {r['restaurant_id']: point(r, 'osm_id') for r in read(4)
             if r['eligible_inventory_2026'] == '1'}
    needed = {r[k] for i in target for r in legs[i]
              for k in ('from_landmark_osm_id', 'to_landmark_osm_id')}
    stops = {r['landmark_osm_id']: (point(r, 'landmark_osm_id'), None)
             for r in read(2) if r['landmark_osm_id'] in needed}
    with tempfile.TemporaryDirectory() as tmp:
        raw = Path(tmp) / 'extract.json'
        with redirect_stdout(io.StringIO()):
            read_osm.main(src / '配置/macau-latest.osm.pbf', raw)
        osm = json.loads(raw.read_text())
    graph, snaps = pedestrian_graph(osm, [v[0] for v in stops.values()] + list(shops.values()))
    to, back, direct = distance_arrays(graph, stops, list(shops.values()), snaps)
    original = {(r['itinerary_id'], r['restaurant_id']): float(r['min_detour_min'])
                for r in read(3) if r['itinerary_id'] in target and r['eligible_inventory'] == '1'}
    day, segments, chosen, actual = {}, {}, {}, {}
    for i in sorted(target):
        route = [(r['leg_start_order'], r['from_landmark_osm_id'], r['to_landmark_osm_id'])
                 for r in legs[i]]
        assert all(abs(direct[x][y] - float(r['base_leg_m'])) < .001
                   for (_, x, y), r in zip(route, legs[i]))
        day[i] = min_detours(route, to, back, direct, len(shops))[0] / (60 * SPEED)
        chosen[i] = list(shops).index(target[i])
        assert abs(day[i][chosen[i]] - original[i, target[i]]) < 1e-5
        if i in trios:
            segments[i] = np.vstack([min_detours([r], to, back, direct, len(shops))[0]
                                     / (60 * SPEED) for r in route])
            positions = [pos for pos, (_, x, y) in enumerate(route) if (x, y) == trios[i][:2]]
            assert len(positions) == 1
            actual[i] = positions[0]
            assert np.allclose(segments[i].min(axis=0), day[i])
    for r in read(6):
        i = r['itinerary_id']
        if i in day:
            assert abs(day[i][list(shops).index(r['restaurant_id'])] -
                       float(r['min_detour_min'])) < 1e-5
    return audit, single, day, segments, chosen, actual


def single_report(day, chosen, ids):
    ids = sorted(ids)
    y = np.array([chosen[i] for i in ids])
    x = np.stack([day[i] for i in ids])
    n = len(ids)
    obs = x[np.arange(n), y]
    assert np.isfinite(obs).all()
    print('complete single-report trips / unique shops / most frequent share',
          n, len(set(y)), Counter(y).most_common(1)[0][1] / n)
    # Varying group selection vs fixed same groups. Both screen on the outcome.
    for label, keep in [('threshold-specific', np.ones(n, bool)), ('fixed10', obs <= 10)]:
        for cap in (10, 15, 20, np.inf):
            rows = []
            for k in np.flatnonzero(keep & (obs <= cap)):
                mask = np.isfinite(x[k]) & (x[k] <= cap)
                rows.append((x[k, mask], [int(mask[:y[k]].sum())]))
            b, ll = fit(rows)
            print(label, cap, len(rows), sum(len(r[0]) for r in rows), round(b, 5))
    # For each pair of different reported stores compare the observed allocation
    # and the swapped allocation. In the difference additive shop intercepts cancel.
    # All four distances must meet the same cap. Pairs share trips and shops.
    cross = x[:, y]
    ii, jj = np.triu_indices(n, 1)
    same = y[ii] == y[jj]
    max4 = np.maximum.reduce([obs[ii], obs[jj], cross[ii, jj], cross[jj, ii]])
    gap = cross[ii, jj] + cross[jj, ii] - obs[ii] - obs[jj]
    top = Counter(y).most_common(1)[0][0]
    results = []
    for cap in (10, 15, 20, np.inf):
        mask = (~same) & np.isfinite(max4) & (max4 <= cap)
        for label, sel in [('all', mask), ('drop_top', mask & (y[ii] != top) & (y[jj] != top))]:
            g = gap[sel]
            a, b = ii[sel], jj[sel]
            score = .5 + .5 * np.sign(np.where(abs(g) < 1e-6, 0., g))
            freq = np.bincount(np.r_[a, b], minlength=n)
            sums = np.bincount(np.r_[a, b], weights=np.r_[score, score], minlength=n)
            unique = freq > 0
            by_trip = np.mean(sums[unique] / freq[unique])
            results.append(dict(cap=cap, sample=label, trips=int(unique.sum()), pairs=len(g),
                                shorter=int(sum(g > 1e-6)), tied=int(sum(abs(g) <= 1e-6)),
                                longer=int(sum(g < -1e-6)), pair_score=round(score.mean(), 5),
                                trip_score=round(by_trip, 5), mean_gap=round(g.mean(), 5)))
            print('swap', *results[-1].values())
    save('交叉配对', results)


def anchored(audit, day, segments, chosen, actual):
    # Same identified meal and same alternatives in both fits. With a single
    # segment the features are identical even if pooled coefficients differ.
    ids = sorted(actual)
    records = []
    for i in ids:
        menu = day[i] <= 15
        matrix = segments[i][:, menu]
        j = int(menu[:chosen[i]].sum())
        assert menu[chosen[i]] and np.isfinite(matrix).all()
        records.append((i, day[i][menu], matrix[actual[i]], j, matrix))
    def evaluate(name, rows, cluster=False):
        estimates = []
        for k, (i, d, leg, j, matrix) in enumerate(rows):
            train = [r for r in rows if (chosen[r[0]] != chosen[i] if cluster else r[0] != i)]
            bd, bl = [fit([(r[c], [r[3]]) for r in train])[0] for c in (1, 2)]
            ld = logprob(bd, d, [j])
            ll = logprob(bl, leg, [j])
            all_scores = bl * matrix[:, j] - logsumexp(bl * matrix, axis=1)
            assert np.isclose(all_scores[actual[i]], ll)
            others = np.delete(all_scores, actual[i])
            estimates.append(dict(itinerary=i, shop=audit['trios'][i][-1], legs=len(matrix),
                                  selected=actual[i]+1, day=ld, leg=ll, gain=ll-ld,
                                  other_mean=others.mean() if others.size else '',
                                  edge=ll-others.mean() if others.size else ''))
        gain = np.array([r['gain'] for r in estimates])
        edge = np.array([r['edge'] for r in estimates if r['edge'] != ''])
        print(name, 'n, shops, gain, wins, median, top3 removed, other-leg n, edge, wins',
              len(gain), len(set(chosen[r[0]] for r in rows)), round(gain.mean(), 5),
              int(sum(gain > 1e-8)), round(np.median(gain), 5),
              round(np.sort(gain)[:-3].mean(), 5), len(edge), round(edge.mean(), 5),
              int(sum(edge > 1e-8)))
        save(name, estimates)
    multi = [r for r in records if len(r[-1]) > 1]
    evaluate('原41', records)
    evaluate('多段', multi)
    evaluate('多段按目标店分折', multi, True)
    evaluate('多段无版本分歧', [r for r in multi if r[0] not in audit['diff']])
    evaluate('多段有正文', [r for r in multi if r[0] in audit['texts']])
    evaluate('多段单报告', [r for r in multi if sum(m['itinerary_id'] == r[0] for m in audit['meals']) == 1])
    return multi


if __name__ == '__main__':
    audit, single, day, segments, chosen, actual = build()
    single_report(day, chosen, single)
    anchored(audit, day, segments, chosen, actual)
