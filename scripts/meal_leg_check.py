"""Recompute all store detours for strict meal segments. No label or source data edits."""
from pathlib import Path
from contextlib import redirect_stdout
import csv, io, json, runpy, sys, tempfile
here = Path(__file__).resolve().parent
local = here.parent / '.local'
local.mkdir(exist_ok=True)
with redirect_stdout(io.StringIO()):
    audit = runpy.run_path(str(here/'evidence_audit.py'))
read, legs, trios = (audit[x] for x in ('read','legs','trios'))
src = audit['folder']/'复现'
sys.path[:0] = [str(src),str(local/'route-lib')]
import numpy as np
import read_osm
from build_pairs import pedestrian_graph, distance_arrays, min_detours, SPEED
with tempfile.TemporaryDirectory() as tmp:
    raw = Path(tmp)/'extract.json'
    read_osm.main(src/'配置/macau-latest.osm.pbf',raw)
    osm = json.loads(raw.read_text())

def point(row, field):
    k = row[field]
    return {'kind':k[0], 'id':k[1:], 'lon':float(row['lon']), 'lat':float(row['lat'])}

shops = {r['restaurant_id']:point(r,'osm_id') for r in read(4) if r['eligible_inventory_2026']=='1'}
needed = {r[k] for i in trios for r in legs[i] for k in ('from_landmark_osm_id','to_landmark_osm_id')}
stops = {r['landmark_osm_id']:(point(r,'landmark_osm_id'),None) for r in read(2) if r['landmark_osm_id'] in needed}
vertices = {k:v[0] for k,v in stops.items()}
vertices.update({k.removeprefix('MAC-R-'):v for k,v in shops.items()})
graph, snaps = pedestrian_graph(osm,list(vertices.values()))
to, back, direct = distance_arrays(graph,stops,list(shops.values()),snaps)
old = {(r['itinerary_id'],r['restaurant_id']):float(r['min_detour_min']) for r in read(6) if r['itinerary_id'] in trios}
results = []
# Hold each itinerary’s original menu fixed for the within-meal comparison.
comparison = {}
all_shops = {}
checked = 0
for i,(a,b,shop) in trios.items():
    route = [(r['leg_start_order'],r['from_landmark_osm_id'],r['to_landmark_osm_id']) for r in legs[i]]
    assert all(abs(direct[x][y]-float(r['base_leg_m']))<.001 for (_,x,y),r in zip(route,legs[i]))
    day = min_detours(route,to,back,direct,len(shops))[0]/(60*SPEED)
    leg = min_detours([(0,a,b)],to,back,direct,len(shops))[0]/(60*SPEED)
    assert np.all(leg+1e-6>=day)
    for j,k in enumerate(shops):
        assert ((i,k) in old)==(day[j]<=15)
        if (i,k) in old:
            assert abs(old[i,k]-day[j])<1e-5
            checked+=1
    j = list(shops).index(shop)
    assert np.isfinite(leg[j])
    assert day[j] <= 15
    fixed = day <= 15
    comparison[i] = (day[fixed], leg[fixed], int(fixed[:j].sum()), i in audit['diff'])
    reachable = np.isfinite(day) & np.isfinite(leg)
    all_shops[i] = (day[reachable], leg[reachable], int(reachable[:j].sum()), i in audit['diff'])
    if i in audit['pairs']:
        assert abs(audit['pairs'][i][1]-leg[j])<1e-5
    row = dict(itinerary=i,shop=shop,conflict=int(i in audit['diff']),day=day[j],leg=leg[j],
               difference=leg[j]-day[j])
    for t in (10,15,20):
        row['day'+str(t)] = int((day<=t).sum())
        row['leg'+str(t)] = int((leg<=t).sum())
    # Same stores on both sides. Mid-rank fraction strictly nearer plus half of ties.
    # Exclude the target itself. Do not infer that the author considered any store.
    menu = day<=15
    menu[j] = False
    for label, v in [('rank_day',day),('rank_leg',leg)]:
        delta = v[menu]-v[j]
        row[label] = float(((delta < -1e-6).sum()+.5*(abs(delta)<=1e-6).sum())/len(delta))
    results.append(row)
assert checked==len(old)
print('核对原表组合',checked,'名录',len(shops),'行程',len(results))
for group in (results,[r for r in results if not r['conflict']]):
    print('样本',len(group),'差值>1分钟',sum(r['difference']>1 for r in group))
    shift=np.array([r['rank_leg']-r['rank_day'] for r in group])
    print('相对名次上升、持平、下降',sum(shift<0),sum(shift==0),sum(shift>0),
          '有至少10个百分点变化',sum(abs(shift)>=.10))
    for t in (10,15,20):
        print('阈值',t,'跨线',sum(r['day']<=t<r['leg'] for r in group),
              '两种口径候选数量中位数',*(np.median([r[k+str(t)] for r in group]) for k in ('day','leg')),
              '两种口径组合数',*(sum(r[k+str(t)] for r in group) for k in ('day','leg')))
print('例',next(r for r in results if r['itinerary']=='MAC-I067'))
with (local/'餐段复算.csv').open('w',encoding='utf-8-sig',newline='') as f:
    out=csv.DictWriter(f,fieldnames=list(results[0]))
    out.writeheader()
    out.writerows(results)
