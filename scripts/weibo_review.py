"""对微博本机台账进行离线五类复核、跨平台去重与导出，无站外传输。"""
from pathlib import Path
import os
import csv
import re
import hashlib
import json
from collections import defaultdict
from difflib import SequenceMatcher

os.umask(0o077)

root = Path(__file__).resolve().parents[1]
folder = root / '.local' / '微博'
posts = json.loads((folder / '笔记.json').read_text(encoding='utf-8'))

# 对照原 9,168 行筛选台账与本机小红书台账做跨库指纹排重
old_csv, = (root.parent / '02_爬取数据与建模').glob('澳门*两机合并/04_*.csv')
with old_csv.open(encoding='utf-8-sig', newline='') as stream:
    oldrows = list(csv.DictReader(stream))
previous_sha = {r['正文SHA256'] for r in oldrows if r.get('正文SHA256')}
previous_urls = {r[k].split('?')[0] for r in oldrows for k in ('原帖URL', '规范链接') if r.get(k)}

xhs_file = root / '.local' / '小红书' / '笔记.json'
xhs_sha = set()
if xhs_file.exists():
    xhs_posts = json.loads(xhs_file.read_text(encoding='utf-8'))
    xhs_sha = {v['正文指纹'] for v in xhs_posts.values() if v.get('正文指纹')}

classes = {
    '1': '赶时间调整用餐',
    '2': '排队放弃或改选',
    '3': '专程绕路寻店',
    '4': '为保留用餐调整游览',
    '5': '时间节点、景点顺序及餐厅信息',
}

tags = defaultdict(set)
events = defaultdict(list)
psv_path = folder / '事件判读.psv'
decisions = []
if psv_path.exists():
    with psv_path.open(encoding='utf-8', newline='') as f:
        decisions = list(csv.DictReader(f, delimiter='|'))

for d in decisions:
    key = d['微博ID']
    rec = posts[key]
    text = rec['正文']
    pos = text.find(d['正文定位'])
    assert pos >= 0 and len(d['正文定位']) > 0, f'定位失败: {key} -> {d["正文定位"]}'
    d['起始字符从1算'] = str(pos + 1)
    d['原帖定位'] = rec['原帖定位']
    d['正文指纹'] = rec['正文指纹']
    events[key].append(d)
    if d['验收分类']:
        assert d['验收分类'] in classes, d['验收分类']
        tags[key].add(d['验收分类'])


def output(name: str, rows: list):
    if not rows:
        return
    with (folder / name).open('w', encoding='utf-8-sig', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        for r in rows:
            w.writerow({
                k: "'" + s if str(s).lstrip().startswith(('=', '+', '-', '@')) else s
                for k, s in r.items()
            })


seen = set()
eligible = []
summaries = []
detail = []
for key, r in posts.items():
    assert key == r['微博ID'] and re.fullmatch(r'\d{16,19}', key)
    assert '?' not in r['原帖定位']
    body = r['正文']
    sha = r['正文指纹']
    if body:
        assert hashlib.sha256(re.sub(r'\s+', '', body).encode('utf-8')).hexdigest() == sha
    repeated = (
        (bool(sha) and (sha in seen or sha in previous_sha or sha in xhs_sha))
        or r['原帖定位'] in previous_urls
    )
    if body:
        seen.add(sha)
    status = (
        '仅检索线索' if not body
        else '重复待核' if repeated
        else '五类初核通过' if tags[key]
        else '有事件记录，未计入' if events.get(key)
        else '已读正文，无符合历史城区餐饮冲突或路线条件'
    )
    label = '、'.join(k + ' ' + classes[k] for k in sorted(tags[key]))
    assert not label or (not repeated and body)
    chosen = [d for d in events.get(key, []) if d['验收分类']]
    item = dict(
        微博ID=key,
        状态=status,
        分类=label,
        原帖定位=r['原帖定位'],
        检索词=r['检索词'],
        采集UTC=r['采集UTC'],
        平台日期原显示=r['发布显示'],
        配图数=r['配图数'],
        正文字符数=str(len(body)),
        正文指纹=sha,
    )
    summaries.append(item)
    if body:
        detail.append(dict(**item, 可见正文=body))
    if label:
        accepted = {
            k: ' / '.join(d[k] for d in chosen)
            for k in ('事件', '路线证据', '时间信息', '行动及理由', '正文定位', '未决项')
        }
        eligible.append(dict(**item, **accepted, 可见正文=body))

near = []
for n, a in enumerate(eligible):
    for b in eligible[:n]:
        u, v = (re.sub(r'\s+', '', t['可见正文']) for t in (a, b))
        ratio = SequenceMatcher(None, u, v, autojunk=False).ratio()
        if ratio >= 0.75:
            near.append([a['微博ID'], b['微博ID'], round(ratio, 3)])

counts = {k: sum(k in s for s in tags.values()) for k in classes}
stats = dict(
    去重微博数=len(posts),
    可见正文=len(detail),
    不同正文指纹=len(seen),
    含配图微博=sum(int(x['配图数']) > 0 for x in detail),
    事件登记行=len(decisions),
    事件涉及微博=len({r['微博ID'] for r in decisions}),
    五类并集通过=len(eligible),
    分类计数=counts,
    高相似对=near,
    与主库指纹重复=sum(r['正文指纹'] in previous_sha for r in detail),
    与小红书指纹重复=sum(r['正文指纹'] in xhs_sha for r in detail),
)
print(json.dumps(stats, ensure_ascii=False, indent=2))
(folder / '进度.json').write_text(json.dumps(stats, ensure_ascii=False, indent=2), encoding='utf-8')
output('01_五类初核.csv', eligible)
output('02_事件依据.csv', decisions)
output('03_正文台账.csv', detail)
output('04_检索去重台账.csv', summaries)
