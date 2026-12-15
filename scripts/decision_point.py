"""Compare decision positions on the project's local walking network.

Pass OSM point keys (including their n/w/r prefix) from the existing stop and
shop tables. Example syntax: python3 scripts/decision_point.py A R B --next-shop S
The node sequence represents an assumed path, not a GPS observation.
"""
import argparse
import io
import json
import runpy
import sys
import tempfile
from contextlib import redirect_stdout
from pathlib import Path

here = Path(__file__).resolve().parent


def network(names):
    with redirect_stdout(io.StringIO()):
        audit = runpy.run_path(str(here / 'evidence_audit.py'))
    src = audit['folder'] / '复现'
    sys.path[:0] = [str(src), str(here.parent / '.local' / 'route-lib')]
    import read_osm
    from build_pairs import pedestrian_graph, distance_arrays, SPEED
    points = {r['landmark_osm_id']:r for r in audit['read'](2)}
    points.update({r['osm_id']:r for r in audit['read'](4)})
    if any(k not in points or not k for k in names):
        raise ValueError('Key missing from project tables')
    v = {k:dict(kind=k[0], id=k[1:], lon=float(points[k]['lon']), lat=float(points[k]['lat']))
         for k in names}
    with tempfile.TemporaryDirectory() as tmp:
        raw = Path(tmp) / 'raw.json'
        with redirect_stdout(io.StringIO()):
            read_osm.main(src / '配置/macau-latest.osm.pbf', raw)
        osm = json.loads(raw.read_text())
    graph, snaps = pedestrian_graph(osm, list(v.values()))
    if any(snaps[k][0] is None for k in v):
        raise ValueError('Unmatched node')
    _, _, dist = distance_arrays(graph, {k:(p,None) for k,p in v.items()}, list(v.values()), snaps)
    return dist, SPEED


def compare(a, r, b, s=None):
    import math
    dist, speed = network([a,r,b] + ([s] if s else []))
    def length(*path):
        m = sum(dist[x][y] for x,y in zip(path,path[1:]))
        if not math.isfinite(m):
            raise ValueError('Route unavailable')
        return m
    values = {'A to B':length(a,b), 'A via R to B':length(a,r,b),
              'R extra from A': length(a,r,b)-length(a,b)}
    if s:
        values.update({'A via S to B':length(a,s,b), 'A via R and S to B':length(a,r,s,b),
                       'R to S':length(r,s), 'S to B':length(s,b),
                       'difference if decided at A':length(a,s,b)-length(a,r,b),
                       'difference if decided at R':length(r,s,b)-length(r,b)})
    for name,m in values.items():
        print(name, round(m,3),'m',round(m/(60*speed),4),'min')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('origin')
    parser.add_argument('first_shop')
    parser.add_argument('destination')
    parser.add_argument('--next-shop')
    args = parser.parse_args()
    compare(args.origin,args.first_shop,args.destination,args.next_shop)
