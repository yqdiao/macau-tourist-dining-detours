"""Locate cues in already saved travel texts. No web access and no automatic acceptance.

Local outputs use 1-based character positions. A match merely locates a passage.
The cache and the XHS supplement remain separate. Never publish the local CSV.
"""
from pathlib import Path
from contextlib import redirect_stdout
import runpy
import io
import os
import csv
import json
import re
import hashlib
from collections import Counter, defaultdict

root = Path(__file__).resolve().parents[1]
local = root / '.local'
out = local / '第五轮'
os.umask(0o077)
out.mkdir(exist_ok=True, parents=True)
with redirect_stdout(io.StringIO()):
    z = runpy.run_path(str(root / 'scripts' / 'evidence_audit.py'))
xhs = json.loads((local / '小红书' / '笔记.json').read_text())
terms = {
    '时限': r'時間(?:が|は|も|に)?(?:ない|無い|なく|無く|なかっ|足り|限ら|余裕|迫|の関係|が無かった)|集合時間|間に合わ|間に合わせ|タイムリミット|時間切れ|時間が押|時間を節約|時間短縮|時間的に|時間の都合|時間に追われ|時間が心配|出発まで.{0,8}(?:分|時間)|赶时间|趕時間|沒時間|没时间|來不及|来不及|赶不上|趕不上|時間不夠|时间不够|时间有限|時間有限|节省时间|節省時間|趕船|赶船|赶高铁|赶飞机|趕飛機|趕車|赶车|時間緊|时间紧|時間關係|时间关系|不[耽誤误]{2}行程|趕著|赶着',
    '排队': r'行列|長蛇|[0-9０-９]+分待|並んで|並びたく|並ぶの|並んだ|排[隊队]|大長龍|大长龙|排很[长長久]|等位|輪候|取号|拿号|排了.{0,7}分|等了.{0,7}分',
    '换弃': r'諦め|あきらめ|断念|諦らめ|変更|やめて|やめた|やめました|止めて|止めた|あきらめ|あきらめて|諦めて|代わりに|他の店|別の店|次回に|見送る|断念|放[弃棄]|改去|改吃|改[到成]|改[買买]|轉戰|转战|没吃成|沒吃成|沒吃到|没吃到|沒買|没买|转头|換[一家店]|换[一家店]|不排了|直接略过|沒去成|没去成|作罢|作罷|跳過|跳过|只好|算了|不吃了|下一家|不想排|取消',
    '保餐': r'予約し|予約済|予約の時間|予約をして|絶対(?:に)?.{0,12}食べ|どうしても.{0,12}食べ|食べるため|食べにわざわざ|わざわざ|食べたくて|行く予定だっ|予定を変|予定を変更|事前に予約|訂了位|訂位|预订了|提前订|预约了|為了吃|为了吃|专程|專程|特地|特意|专门去|專門去|慕名|冲着|衝著|必須吃|一定要吃|原本想|本[来來]想',
    '方式': r'テイクアウト|持ち帰る|持ち帰り|持帰り|持ち帰っ|食べ歩き|外帶|外带|打包|外賣|外卖|边走边吃|邊走邊吃|即買即走|边吃边走',
    '路线': r'寄り道|回り道|遠回り|戻って|逆戻り|引き返|引き返す|遠すぎ|迂回|繞路|绕路|折返|回头路|回頭路|太远|太遠|顺路|順路|繞道|绕道|捨近求遠|舍近求远|就近',
}
pat = {k: re.compile(v) for k,v in terms.items()}
dining = re.compile(r'食べ|飲ん|食事|食堂|昼ご|昼飯|ごはん|夕飯|食す|レストラン|カフェ|グルメ|朝食|昼食|夕食|ランチ|ディナー|麺|蛋[撻挞]|エッグ|タルト|ポルトガル料理|ワンタン|牛乳|プリン|ナタ|お粥|雲呑|豬扒|猪扒|[面麵]家|餐|吃|咖啡|牛杂|牛雜|奶茶|冰室|小食|甜品|咖哩|茶樓|美食|雪糕|冰淇淋|蛋糕|點心|文记|安德魯|安德鲁')
index = {r['post_url']: r['itinerary_id'] for r in z['a']}
ids = z['ids']
source = [('主表' if i in ids else '其他行程', i, u, z['body'][u])
          for u, i in sorted(index.items(), key=lambda e:e[1]) if u in z['body']]
source += [('小红书', k, v['原帖定位'], v['正文']) for k,v in xhs.items() if v['正文']]
records = []
by_group = defaultdict(Counter)
for group, i, url, body in source:
    by_group[group]['正文'] += 1
    sha = hashlib.sha256(body.encode()).hexdigest()
    found = set()
    for kind, regex in pat.items():
        for match in regex.finditer(body):
            l, r = match.span()
            window = body[max(0,l-85):r+85]
            if not dining.search(window):
                continue
            others = [k for k,v in pat.items() if k != kind and v.search(window)]
            found.add(kind)
            records.append(dict(行号=len(records)+1,来源=group,编号=i,线索=kind,邻近其他线索='、'.join(others),
                                起始字符从1算=l+1,定位词=match.group(),复核窗口=window,原帖=url,原样正文指纹=sha))
            assert body[l:r] == match.group()
    for label in found:
        by_group[group][label] += 1
    if found:
        by_group[group]['含线索'] += 1
with (out / '跨库待判.csv').open('w',encoding='utf-8-sig',newline='') as f:
    w = csv.DictWriter(f, fieldnames=list(records[0]))
    w.writeheader()
    for rec in records:
        w.writerow({k:"'"+s if isinstance(s,str) and s.lstrip().startswith(('=', '+', '-', '@')) else s
                    for k,s in rec.items()})
print('cue hits, not events', len(records))
for group,c in by_group.items():
    print(group, dict(c))
