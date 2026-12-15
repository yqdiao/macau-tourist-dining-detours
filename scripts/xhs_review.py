"""对小红书本机台账进行离线复核与导出，无站外传输。"""
from pathlib import Path
import os
os.umask(0o077)
import csv, re, hashlib, json
from collections import Counter,defaultdict
from html import escape as esc
from difflib import SequenceMatcher

root=Path(__file__).resolve().parents[1]
folder=root/'.local'/'小红书'
posts=json.loads((folder/'笔记.json').read_text())
old,=(root.parent/'02_爬取数据与建模').glob('澳门*两机合并/04_*.csv')
with old.open(encoding='utf-8-sig',newline='') as stream:
    oldrows=list(csv.DictReader(stream))
previous={r['正文SHA256'] for r in oldrows if r['正文SHA256']}
urls={r[k].split('?')[0] for r in oldrows for k in ['原帖URL','规范链接']}
classes={'1':'赶时间调整用餐','2':'排队放弃或改选','3':'专程绕路寻店','4':'为保留用餐调整游览','5':'时间节点、景点顺序及餐厅信息'}
tags=defaultdict(set)
events=defaultdict(list)
with (folder/'事件判读.psv').open(encoding='utf8',newline='') as f:
    decisions=list(csv.DictReader(f,delimiter='|'))
for d in decisions:
    key=d['笔记ID']
    rec=posts[key]
    text=rec['正文']
    pos=text.find(d['正文定位'])
    assert pos>=0 and len(d['正文定位'])>0, key
    d['起始字符从1算']=str(pos+1)
    d['原帖定位']=rec['原帖定位']
    d['正文指纹']=rec['正文指纹']
    events[key].append(d)
    if d['验收分类']:
        assert d['验收分类'] in classes
        tags[key].add(d['验收分类'])

def output(name,rows):
    if not rows:return
    with (folder/name).open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]))
        w.writeheader()
        for r in rows:
            w.writerow({k:"'"+s if s.lstrip().startswith(('=','+','-','@')) else s for k,s in r.items()})

seen=set()
eligible=[]
summaries=[]
detail=[]
for key,r in posts.items():
    assert key==r['笔记ID'] and re.fullmatch('[0-9a-f]{24}',key)
    assert '?' not in r['原帖定位']
    body=r['正文']
    sha=r['正文指纹']
    if body:
        assert hashlib.sha256(re.sub(r'\s+','',body).encode()).hexdigest()==sha
    repeated=(bool(sha) and (sha in seen or sha in previous)) or r['原帖定位'] in urls
    if body:seen.add(sha)
    status=('仅检索线索' if not body else '重复待核' if repeated else '五类初核通过' if tags[key] else '有事件记录，未计入' if events.get(key) else '已读正文，待进一步核验')
    label='、'.join(k+' '+classes[k] for k in sorted(tags[key]))
    assert not label or (not repeated and body)
    chosen=[d for d in events.get(key,[]) if d['验收分类']]
    item=dict(笔记ID=key,题名=r['标题'],状态=status,分类=label,原帖定位=r['原帖定位'],检索词=r['检索词'],
              采集UTC=r['采集UTC'],平台日期原显示=r['发布显示'],图序显示=r['图序显示'],正文字符数=str(len(body)),正文指纹=sha)
    summaries.append(item)
    if body:detail.append(dict(**item,可见正文=body))
    if label:
        accepted={k:' / '.join(d[k] for d in chosen) for k in ('事件','路线证据','时间信息','行动及理由','正文定位','未决项')}
        eligible.append(dict(**item,**accepted,可见正文=body))

# 仅检查重复风险，文本相似度不直接裁定行程是否相同。
near=[]
for n,a in enumerate(eligible):
    for b in eligible[:n]:
        u,v=(re.sub(r'\s+','',t['可见正文']) for t in (a,b))
        ratio=SequenceMatcher(None,u,v,autojunk=False).ratio()
        if ratio>=.75: near.append([a['笔记ID'],b['笔记ID'],round(ratio,3)])
counts={k:sum(k in s for s in tags.values()) for k in classes}
stats=dict(去重编号=len(posts),仅检索线索=len(posts)-len(detail),可见正文=len(detail),不同正文指纹=len(seen),
           有图序显示=sum(bool(x['图序显示']) for x in detail),逐图核验=0,事件行=len(decisions),事件涉及帖子=len({r['笔记ID'] for r in decisions}),
           五类并集=len(eligible),分类计数=counts,目标缺口=max(0,1000-len(eligible)),高相似对=near,
           旧台账行数=len(oldrows),规范链接相同=sum(r['原帖定位'] in urls for r in detail),
           可比较指纹相同=sum(r['正文指纹'] in previous for r in detail))
print(stats)
(folder/'进度.json').write_text(json.dumps(stats,ensure_ascii=False,indent=2))
output('01_五类初核.csv',eligible)
output('02_事件依据.csv',decisions)
output('03_正文台账.csv',detail)
output('04_检索去重台账.csv',summaries)
head="""<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="referrer" content="no-referrer"><title>澳门 · 小红书笔记复核</title>
<style>body{max-width:980px;margin:auto;padding:3vw;background:#f7f6ef;color:#1c3837;font:16px/1.7 system-ui}h1{font:700 32px serif}nav{display:flex;flex-wrap:wrap;gap:14px}a{color:#00635d}input,select{font:inherit;padding:7px}section{padding:14px 20px;border-radius:10px;background:white;margin:14px 0}p,h3{margin:.35em 0}small{color:#566660}b{color:#89471e}details{white-space:pre-wrap;overflow-wrap:anywhere}summary{cursor:pointer;color:#075b57}article{border-left:3px solid #88b9a9;padding-left:12px;margin:10px 0}</style>
<h1>澳门游记 · 小红书累计复核</h1>"""
head+=f'<p>目标 1,000 篇　初核 {len(eligible)} 篇　还差 {stats["目标缺口"]} 篇</p><p>已存可见正文 {len(detail)} 篇，另有 {stats["仅检索线索"]} 条只取得检索线索，部分缺标题，未计入。台账仅在本机。平台显示的相册分母不代表已看图。时间节点不自动等于用餐期限。原帖定位不包含会话参数，可能需按题名在站内重查。</p>'
head+='<nav>'+''.join(f'<a href="{f}">{f[3:-4]}</a>' for f in ['01_五类初核.csv','02_事件依据.csv','03_正文台账.csv','04_检索去重台账.csv'])+'</nav>'
head+='<p><select id="stage"><option>五类初核通过</option><option>有事件记录，未计入</option><option>已读正文，待进一步核验</option><option value="">全部有正文</option></select> <input id="query" placeholder="查店名、证据、标题或编号"> <span id="result"></span></p>'
parts=[]
for s in sorted(detail,key=lambda s:(not bool(s['分类']),s['笔记ID'] not in events)):
    key=s['笔记ID']
    notes=''
    for d in events.get(key,[]):
        notes+=f"""<article><b>{esc(d['事件'])}</b>　{esc(d['分组'])}<br>{esc(d['路线证据'])}<br>{esc(d['时间信息'])} · {esc(d['行动及理由'])}<br><small>定位词「{esc(d['正文定位'])}」 · 字符 {d['起始字符从1算']} 起 · {esc(d['未决项'])}</small></article>"""
    parts.append(f"""<section data-status="{s['状态']}"><small>{esc(s['分类'] or s['状态'])}　{key}　相册 {esc(s['图序显示'] or '未显示')}</small>
<h3><a target="_blank" rel="noreferrer" href="{esc(s['原帖定位'])}">{esc(s['题名'])}</a></h3>{notes}
<details><summary>查看采集时的可见正文及校验值</summary>{esc(s['可见正文'])}<br><small>SHA-256　{s['正文指纹']}</small></details></section>""")
tail="""<script>
const filter=document.querySelector('#stage'),q=document.querySelector('#query');
function refresh(){let total=0;for(const s of document.querySelectorAll('section')){s.hidden=Boolean((filter.value&&filter.value!==s.dataset.status)||!s.textContent.toLowerCase().includes(q.value.toLowerCase()));if(!s.hidden)total++}document.querySelector('#result').textContent=total+' 篇'}
filter.onchange=refresh;q.oninput=refresh;refresh();</script></html>"""
(folder/'核查页.html').write_text(head+''.join(parts)+tail)
