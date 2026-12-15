"""从已有表生成本机原帖入口。只读取表格，不访问网站，不保存媒体。"""
from pathlib import Path
from collections import defaultdict
from html import escape
from urllib.parse import urlsplit, urldefrag
import csv

repo = Path(__file__).resolve().parents[1]
data, = (repo.parent / "02_爬取数据与建模").glob("澳门*建模数据")


def read(num):
    path, = data.glob(f"{num:02d}_*.csv")
    with path.open(encoding="utf-8-sig", newline="") as stream:
        yield from csv.DictReader(stream)


# 图片归属于帖子中的具体事件，未必对应表中已到访的门店。
checks = {
    "MAC-I067": ("11443965", "午餐菜品，分店须另核", [(16, 57797135)]),
    "MAC-I376": ("11181481", "预约午餐，时间来自文字", [(36, 45971911), (37, 45971912)]),
    "MAC-I528": ("11150172", "另一次放弃蛋挞，图为广场，勿归给牛记", [(16, 44579535)]),
    "MAC-I671": ("10630212", "蛋挞店指向牌与巷道", [(41, 24079989), (42, 24079990)]),
}
trips = {r["itinerary_id"]: r for r in read(1) if r["eligible_15min"] == "1"}
meals = defaultdict(list)
for m in read(3):
    key = m["itinerary_id"]
    if key in trips:
        meals[key].append(escape(m["meal_record_id"] + "　" + (m["matched_restaurant"] or m["meal_name_raw"])))

rows = []
urls = set()
for key in sorted(trips, key=lambda k: (k not in checks, k)):
    trip = trips[key]
    url = trip["post_url"].strip()
    parsed = urlsplit(url)
    if parsed.scheme not in ("https", "http") or not parsed.hostname:
        raise ValueError(key)
    urls.add(url)
    info = "待核"
    if key in checks:
        page, note, photos = checks[key]
        if parsed.hostname != "4travel.jp" or parsed.path.rstrip("/") != "/travelogue/" + page:
            raise ValueError(f"原帖对应已变化 {key}")
        links = [f'<a href="{escape(urldefrag(url).url)}#photo_link_{pid}">图 {seq}</a>' for seq, pid in photos]
        info = "局部核读　" + "　".join(links) + "<br>" + note
    rows.append(f'<tr><td><a href="{escape(url)}">{escape(key)}</a><br>{escape(trip["platform"])}</td>'
                f'<td>{"<br>".join(meals[key])}</td><td>{info}</td></tr>')

head = """<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>原帖与餐饮记录</title><base target="_blank"><meta name="referrer" content="no-referrer">
<style>body{max-width:980px;margin:2em auto;padding:0 4%;font:16px/1.65 system-ui;color:#173331}
a{color:#096759}th,td{text-align:left;padding:.7em;border-bottom:1px solid #dde6e3;vertical-align:top}
table{width:100%;border-collapse:collapse}th{background:#e7f0ed;position:sticky;top:0}input{padding:.7em;font:inherit;width:65%;margin-bottom:1em}small{color:#50655e}</style>
<h1>澳门游记 · 原帖与餐饮记录</h1>"""
body = f"""<p>{len(trips)} 条行程 · {len(urls)} 个不同链接 · {sum(map(len, meals.values()))} 条餐饮记录</p>
<p>点击行程号查看原帖。表中餐厅来自建模记录，图号指向原帖正文中的特定段落。若网页未自动定位，请按图号查找。仅前四篇做了局部图文核读，尚未逐篇确认链接可访问性。</p>
<input type="search" placeholder="搜索行程号、平台、店名或局部核读" aria-label="筛选原帖">　<span>{len(rows)} 条</span>
<table><thead><tr><th>行程与平台</th><th>表中餐饮记录</th><th>原帖核读进度</th></tr></thead><tbody>"""
tail = """</tbody></table><script>
document.querySelector("input").oninput = function(){
 const query=this.value.trim().toLowerCase();
 let count=0;
 for(const row of document.querySelectorAll('tbody tr')){
  row.hidden=!row.textContent.toLowerCase().includes(query);
  if(!row.hidden)count++;
 }
 document.querySelector("span").textContent=count+" 条";
};
</script></html>"""
dest = repo / ".local" / "原帖索引.html"
dest.parent.mkdir(exist_ok=True)
dest.write_text(head + body + "".join(rows) + tail, encoding="utf-8")
print(dest, len(trips), len(urls), sum(map(len, meals.values())), len(trips.keys() & checks.keys()))
