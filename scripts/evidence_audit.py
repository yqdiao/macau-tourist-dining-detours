"""只读项目内已保存资料。运行 python3 scripts/evidence_audit.py。仅输出汇总，不写原文。
可选 --review 在本机印出候选行程号和匹配的路段，供回查。"""
from pathlib import Path
import csv, json, re, sys, zipfile
from collections import Counter,defaultdict
root=Path(__file__).resolve().parents[2]/"02_爬取数据与建模"
folder,=root.glob('澳门*建模数据')
def read(n,base=folder):
    f,=base.glob(f'{n:02d}_*.csv')
    with f.open(encoding='utf-8-sig') as h:return list(csv.DictReader(h))
a=read(1)
u=[r for r in a if r['eligible_15min']=='1']
ids={r['itinerary_id'] for r in u}
meals=[r for r in read(3) if r['itinerary_id'] in ids]
legs=defaultdict(list)
for r in read(11):legs[r['itinerary_id']].append(r)
d={(r['itinerary_id'],r['restaurant_id']):r for r in read(6) if r['y_reported']=='1'}
assert len(meals)==len(d)==len(set((r['itinerary_id'],r['restaurant_id']) for r in meals))
print("全部行程、主样本、已报告餐饮记录",len(a),len(u),len(meals))
types={'.jpg','.jpeg','.png','.gif','.webp','.heic','.avif','.bmp','.mov','.mp4','.m4v','.webm'}
raw=[p for p in root.rglob('*') if p.is_file()]
print("目录常见图像视频文件",sum(p.suffix.lower() in types for p in raw))
for z in sorted(root.rglob('*.zip')):
    with zipfile.ZipFile(z) as f:print('压缩包内常见媒体文件',sum(Path(p).suffix.lower() in types for p in f.namelist()))
body={}
fields=set()
for p in sorted(root.glob('本机*/local_cache*/posts.jsonl')):
    for line in p.open(encoding='utf-8'):
        if not line.strip():continue
        ob=json.loads(line)
        fields.update(ob)
        if ob.get('url') and (ob.get('body') or '').strip():
            body[ob['url']]=ob['body']
print('缓存字段',sorted(fields))
print('全表URL精确匹配',sum(r['post_url'] in body for r in a))
texts={r['itinerary_id']:body[r['post_url']] for r in u if r['post_url'] in body}
print('主表正文数、其中4travel',len(texts),sum(r['platform']=='4travel' and r['itinerary_id'] in texts for r in u))
clock=re.compile(r'(?<!\d)(?:[01]?\d|2[0-3])[:：][0-5]\d(?!\d)')
print('至少两个不同钟点格式的帖子',sum(len(set(clock.findall(s)))>=2 for s in texts.values()))
timecue=re.compile(r'時間がない|時間が無い|時間がなく|時間もなく|時間があまり|時間の関係|時間が足り|時間が限|タイムリミット|集合時間|自由時間|時間に余裕|時間が余|時間があった|时间不够|時間不夠|趕時間|赶时间|來不及|来不及')
food=re.compile(r'エッグ|タルト|ワンタン|雲呑|[麺麵面粥餅]|食べ|食事|飲食|食堂|お店|料理|レストラン|カフェ|朝食|夕食|ランチ|ご飯|牛乳|ミルク|パステル|マカオ名物|昼食|昼ごはん|店家|吃|蛋[撻挞]|茶餐廳|餐厅|美食|猪扒|豬扒')
hits=Counter()
for key,s in texts.items():
    for m in timecue.finditer(s):
        if food.search(''.join(s[max(m.start()-65,0):m.end()+65].split())):hits[key]+=1
print('时间和餐饮邻近命中数、篇数',sum(hits.values()),len(hits))
print('关系字段空、泛指同段、含数字分钟或时分',sum(not r['itinerary_relation'] for r in meals),sum(r['itinerary_relation']=='same_segment' for r in meals),sum(bool(re.search(r'\d+分钟|[时點点]\d+分',r['itinerary_relation'])) for r in meals))
def norm(s):
    s=re.sub('（[^）]*）','',s)
    for long,short in [('玫瑰圣母堂','玫瑰堂'),('大三巴牌坊','大三巴'),('市政署大楼','市政署'),('议事亭前地','议事亭')]:
        s=s.replace(long,short)
    return s.strip()
unique=[]
for r in meals:
    k=r['itinerary_id']
    rel=norm(r['itinerary_relation'])
    # 只接受明确的 X 后 Y 前、X 与 Y 之间，且顺序只匹配一段
    match=[s for s in legs[k] if re.fullmatch(re.escape(norm(s['from_stop']))+r'(?:之?后[、,，]?(?:往|至|前往)?'+re.escape(norm(s['to_stop']))+r'之?前|[、与至]'+re.escape(norm(s['to_stop']))+r'之间)',rel)]
    if len(match)!=1:continue
    s=match[0]
    m=d[k,r['restaurant_id']]
    unique.append((k,s['leg_start_order'],m['best_leg_start_order'],rel))
print('严格标记的用餐记录、行程数、有正文记录数、匹配段序与最小段序不同、同帖有邻近词',len(unique),len(set(i[0] for i in unique)),sum(i[0] in texts for i in unique),sum(i[1]!=i[2] for i in unique),sum(i[0] in hits for i in unique))
if '--review' in sys.argv:
    print(sorted(hits))
    for item in unique:print(*item)

# 同一有向路段和同店在表05的距离可复用，不拷贝其他行程的标签。
trios={}
for k,n,b,rel in unique:
    leg=next(r for r in legs[k] if r['leg_start_order']==n)
    shop=next(r for r in meals if r['itinerary_id']==k and norm(r['itinerary_relation'])==rel)
    trios[k]=(leg['from_landmark_osm_id'],leg['to_landmark_osm_id'],shop['restaurant_id'])
wanted=set(trios.values())
dist={}
p,=folder.glob('05_*.csv')
with p.open(encoding='utf-8-sig') as h:
    for r in csv.DictReader(h):
        key=(r['from_landmark_osm_id'],r['to_landmark_osm_id'],r['restaurant_id'])
        if key in wanted:
            val=float(r['min_detour_min'])
            if key in dist:assert abs(dist[key]-val)<1e-5
            dist[key]=val
pairs={k:(float(d[k,trio[-1]]['min_detour_min']),dist[trio]) for k,trio in trios.items() if trio in dist}
assert all(b-a>=-1e-5 for a,b in pairs.values())
print('三元组查回、超1分钟、跨10分钟线',len(pairs),sum(b-a>1 for a,b in pairs.values()),sum(a<=10<b for a,b in pairs.values()))
if '--review' in sys.argv:
    print([(i,round(a,2),round(b,2)) for i,(a,b) in pairs.items() if b-a>1])

merged,=root.glob("澳门*两机合并")
diff={r["主表行程ID"] for r in read(7,merged)}
print('双机差异行程',len(ids&diff),'明确日期',sum(bool(r['visit_date']) for r in u))
print('排除有差异行程后严格匹配、查回、有差异超过1分钟、跨10分钟线',sum(i[0] not in diff for i in unique),len(set(pairs)-diff),sum(b-a>1 for k,(a,b) in pairs.items() if k not in diff),sum(a<=10<b for k,(a,b) in pairs.items() if k not in diff))
if '--review' in sys.argv:
    print('需回看：原帖中的预约、队列、赶时间或放弃线索，不等于命中具体一餐')
    for k,_,_,_ in unique:
        if k in texts:
            cues=sorted(set(re.findall(r'予約|行列|あきらめ|時間がなかった|時間がない|断念|赶时间|趕時間|預約|预约|排隊|排队',texts[k])))
            if cues:print(k,cues)
