"""Index one public travel post at a time. Raw evidence stays under --out."""
import argparse
import csv
import hashlib
import io
import ipaddress
import json
import re
import socket
import time
from collections import Counter
from datetime import datetime, timezone
from html import escape
from pathlib import Path
from urllib.parse import urljoin, urlsplit, urldefrag

import requests
from bs4 import BeautifulSoup
from PIL import Image

def stamp():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")

def digest(data):
    return hashlib.sha256(data).hexdigest()

def save(path, obj):
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf8")
    temp.replace(path)

def read(path):
    return json.loads(path.read_text(encoding="utf8"))

def fetch(url, limit):
    for _ in range(5):
        p = urlsplit(url)
        if p.scheme != "https" or not p.hostname or p.username or p.password or p.port not in (None, 443):
            raise ValueError("仅支持公开 HTTPS 默认端口")
        ips = [ipaddress.ip_address(x[4][0]) for x in socket.getaddrinfo(p.hostname, 443)]
        # Some local HTTPS proxies return synthetic DNS for public 4travel hosts.
        trusted = p.hostname in {"4travel.jp","www.4travel.jp","cdn.4t-prd.com"}
        if not all(ip.is_global or (trusted and any(ip in ipaddress.ip_network(n) for n in ("198.18.0.0/15","2001:2::/48"))) for ip in ips):
            raise ValueError("非公共地址")
        with requests.get(url, timeout=(8, 18), stream=True, allow_redirects=False) as res:
            if res.is_redirect:
                url = urljoin(url, res.headers["Location"])
                continue
            if res.status_code != 200:
                raise ValueError("HTTP " + str(res.status_code))
            data = bytearray()
            for part in res.iter_content(65536):
                data.extend(part)
                if len(data) > limit:
                    raise ValueError("响应过大")
            return bytes(data), res.url
    raise ValueError("重定向过多")

def extract(raw, url):
    doc = BeautifulSoup(raw, "html.parser")
    four = urlsplit(url).hostname in ("4travel.jp", "www.4travel.jp")
    rows, warnings = [], []
    counts = {}
    def add(kind, num, node, anchor, sources, caption, origin):
        choices = []
        for src in sources:
            if not src or re.search(r'image_loading|placeholder|^data:|spacer\.gif', src, re.I):
                continue
            full = urljoin(url, src)
            if urlsplit(full).scheme == "https" and full not in choices:
                choices.append(full)
        rows.append(dict(key="cover" if kind=="封面" else f"p{num:04d}", kind=kind,
                         number=num, anchor=anchor, link=url+"#"+anchor if anchor else url,
                         sources=choices, caption=caption, caption_from=origin,
                         element_sha256=digest(str(node).encode()), state="待取", attempts=[]))
    if four:
        blocks = doc.select("#photo_list > li.photoBox")
        anchors = doc.select('a[id^="photo_link_"]')
        gallery = doc.select('a[rel~="travelogue_pic_gallery"]')
        covers = doc.select("#photo_cover_link")
        imgs = doc.select("#photo_list img")
        counts = dict(body_blocks=len(blocks), body_anchors=len(anchors), body_imgs=len(imgs),
                      gallery=len(gallery), covers=len(covers))
        if (not blocks or len(blocks)!=len(anchors) or len(gallery)!=len(blocks)+len(covers)
                or len(covers)>1 or len(imgs)!=len(blocks)):
            warnings.append("图块、图片、相册或锚点计数异常，须回查原页")
        if doc.select_one('a[rel~=next], .pagination a, .pager a, a[href*="?page="]'):
            warnings.append("可能有分页，逐页核对")
        for i, block in enumerate(covers + blocks, 1-len(covers)):
            cover = block in covers
            a = block if cover else block.select_one('a[id^="photo_link_"]')
            img = block.find("img")
            cap = None if cover else block.select_one(".contentsDescription")
            aid = a.get("id","") if a else ""
            if not cover and (aid != "photo_link_"+block.get("id","").removeprefix("photo_")
                              or len(block.select("a[id^=photo_link_]"))!=1 or not img):
                warnings.append(f"图块 {i} 结构不一致")
            add("封面" if cover else "正文",i,block,aid,
                [a.get("href") if a else None, img.get("data-src") if img else None,
                 img.get("src") if img else None],
                cap.get_text(" ",strip=True) if cap else "", "同图块文字" if cap else "无独立图注")
        if len({r["anchor"] for r in rows}) != len(rows):
            warnings.append("重复锚点")
    else:
        warnings.append("通用静态解析，仅为候选清单，须核对正文边界、封面、分页和动态图片")
        body = doc.select_one("#main-content, .article-content, .post-body, .entry-content, article, main")
        if not body:
            warnings.append("未定位正文")
        else:
            for node in body.select("img, a[href]"):
                if node.name=="a":
                    u=node.get("href","")
                    if node.find("img") or not re.search(r'\.(png|jpe?g|webp|gif|avif)(\?|$)',u,re.I):
                        continue
                    srcs=[u]
                else:
                    srcs=[node.get(k) for k in ("data-original","data-src","data-lazy-src","src")]
                figure=node.find_parent("figure")
                cap=figure.find("figcaption") if figure else None
                add("候选",len(rows)+1,node,node.get("id",""),srcs,
                    cap.get_text(" ",strip=True) if cap else node.get("alt",""),
                    "figcaption" if cap else "alt，非独立图注")
            counts["static_candidates"]=len(rows)
    if not rows:
        warnings.append("未解析到图片，不能判定无图")
    return dict(counts=counts,warnings=warnings,rows=rows)

def resolve(source, data):
    if source.startswith("https://"):
        return "", urldefrag(source).url
    path, = data.glob("澳门*建模数据/01_*.csv")
    with path.open(encoding="utf-8-sig",newline="") as f:
        row, = (r for r in csv.DictReader(f) if r["itinerary_id"]==source)
    return source, urldefrag(row["post_url"].strip()).url

def download(base, manifest):
    cache=base/"images"
    cache.mkdir(exist_ok=True)
    for row in manifest["rows"]:
        if row["state"]=="已解码":
            continue
        row["state"]="未能读取"
        for idx, url in enumerate(row["sources"]):
            time.sleep(0.55)
            attempt={"time":stamp(),"url":url}
            row["attempts"].append(attempt)
            try:
                buf, actual = fetch(url, 20971520)
                with Image.open(io.BytesIO(buf)) as im:
                    if im.width*im.height>35000000 or min(im.size)<48:
                        raise ValueError("尺寸异常")
                    ext={"JPEG":"jpg","PNG":"png","WEBP":"webp","GIF":"gif","AVIF":"avif"}[im.format]
                    im.load()
                    width,height=im.size
                    frames=getattr(im,"n_frames",1)
                sha=digest(buf)
                rel="images/"+sha+"."+ext
                (base/rel).write_bytes(buf)
                row.update(sha256=sha,file=rel,actual_url=actual,width=width,height=height,
                           frames=frames,state="已解码",source_rank=idx+1,read_at=stamp())
                attempt["result"]="已解码"
                break
            except Exception as exc:
                attempt["result"]=str(exc)[:240]
                if "HTTP 429" in str(exc) or "HTTP 403" in str(exc):
                    save(base/"manifest.json",manifest)
                    return
        save(base/"manifest.json",manifest)

def scan(base, source, data):
    code,url=resolve(source,data)
    if base.exists() and any(base.iterdir()):
        raise SystemExit("目录已有内容，使用新的 --out 或 resume")
    base.mkdir(parents=True,exist_ok=True)
    try:
        raw,final=fetch(url,6000000)
    except Exception as exc:
        save(base/"failure.json",dict(url=url,at=stamp(),error=str(exc)[:240]))
        raise
    (base/"page.html").write_bytes(raw)
    m=dict(itinerary=code,url=url,final=final,at=stamp(),page_sha256=digest(raw),**extract(raw,final))
    save(base/"manifest.json",m)
    download(base,m)
    return m

def verify(base, m):
    raw=(base/"page.html").read_bytes()
    if digest(raw)!=m["page_sha256"]:
        raise ValueError("原帖快照变化")
    original=extract(raw,m["final"])
    if (m["counts"]!=original["counts"] or m["warnings"]!=original["warnings"] or
            len(m["rows"])!=len(original["rows"])):
        raise ValueError("图位统计不符")
    for row, first in zip(m["rows"],original["rows"]):
        if any(row.get(k)!=v for k,v in first.items() if k not in ("state","attempts")):
            raise ValueError("图位、来源或图注变化 "+first["key"])
        if row["state"]=="已解码":
            f=Path(row["file"])
            if f.parent!=Path("images") or f.stem!=row["sha256"] or digest((base/f).read_bytes())!=row["sha256"]:
                raise ValueError("文件指纹变化 "+row["key"])
            if row["attempts"][-1]["url"] != row["sources"][row["source_rank"]-1]:
                raise ValueError("图片来源不符")

def review(base,m,notes=None):
    path=base/"reviews.jsonl"
    index={r["key"]:r for r in m["rows"]}
    latest={}
    if path.exists():
        for line in path.read_text(encoding="utf8").splitlines():
            item=json.loads(line)
            if (item["page"]!=m["page_sha256"] or item["sha"]!=index[item["key"]].get("sha256")):
                raise ValueError("旧判读与图像版本不符")
            latest[item["key"]]=item
    if notes:
        batch=[]
        for entry in read(notes):
            key,prefix,visible,relation,event,reason=entry
            r=index[key]
            if (r["state"]!="已解码" or len(prefix)<10 or not r["sha256"].startswith(prefix)
                    or not visible.strip() or not reason.strip() or relation not in
                    {"相符","补充","无关","冲突","无法判断"}):
                raise ValueError("检查判读字段或文件指纹 "+key)
            item=dict(key=key,page=m["page_sha256"],sha=r["sha256"],at=stamp(),
                      visible=visible,relation=relation,event=event,reason=reason)
            if all(latest.get(key,{}).get(k)==v for k,v in item.items() if k!="at"):
                continue
            latest[key]=item
            batch.append(item)
        with path.open("a",encoding="utf8") as f:
            for item in batch:
                f.write(json.dumps(item,ensure_ascii=False)+"\n")
    return latest

def cell(s):
    s=str(s)
    return "'"+s if s.lstrip().startswith(("=","+","-","@")) else s

def report(base,m,notes=None):
    verify(base,m)
    reviews=review(base,m,notes)
    rows=m["rows"]
    good=[r for r in rows if r["state"]=="已解码"]
    unique=len(set(r["sha256"] for r in good))
    issues=list(m["warnings"])
    if len(good)!=unique:
        issues.append("相同文件出现多次，请核对重复使用或占位图")
    if any(r["frames"]>1 for r in good):
        issues.append("动态图片仅检查首帧")
    if any(r["source_rank"]>1 for r in good):
        issues.append("部分图位使用备用版本")
    summary=dict(itinerary=m["itinerary"],source=m["url"],page=m["page_sha256"],counts=m["counts"],
                 positions=len(rows),decoded=len(good),unique=unique,reviewed=len(reviews),
                 unread=[r["key"] for r in rows if r["state"]!="已解码"],
                 pending=[r["key"] for r in good if r["key"] not in reviews],issues=issues)
    save(base/"summary.json",summary)
    e=escape
    def link(url,label):
        if urlsplit(url).scheme not in ("https",""):return "不可用链接"
        return f'<a href="{e(url)}" target="_blank" rel="noreferrer">{e(label)}</a>'
    page=["""<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="referrer" content="no-referrer">
<title>游记逐图核查</title><style>
body{max-width:1050px;margin:auto;padding:3vw;background:#f8f7f1;color:#183c39;font:16px/1.65 system-ui}h1{font:700 30px serif}a{color:#09675e}header{border-top:4px solid #09675e}section{display:grid;grid-template-columns:36% 1fr;gap:22px;background:white;margin:16px 0;padding:20px;border-radius:12px}img{width:100%;max-height:330px;object-fit:contain}code,small{font-size:13px;overflow-wrap:anywhere;color:#496760}h3{margin:0}p{margin:8px 0}summary{cursor:pointer;color:#17635b}select{padding:8px;font:inherit}strong{color:#92431c} @media(max-width:650px){section{display:block}}
</style><header><h1>游记逐图核查</h1>""",
          f'{e(m["itinerary"])}　{link(m["url"],"打开原帖")}　{e(m["at"])}<p>图位 {len(rows)}　解码 {len(good)}　不同文件 {unique}　已判读 {len(reviews)}　未读到 {len(rows)-len(good)}</p>',
          f'<small>快照 SHA-256　{m["page_sha256"]}</small><p>{e(str(m["counts"]))}</p>',
          '<strong>'+e(" · ".join(issues))+'</strong></header>',
          """<p>统计范围为本次快照识别出的图位。展开原文可复核图注，点击图片查看本地文件。</p>
<select onchange="for(const s of document.querySelectorAll('section'))s.hidden=!!this.value&&!s.dataset.tags.includes(this.value)">
<option value="">全部图位</option><option>待判读</option><option>未读到</option><option>已判读</option><option>有事件</option><option>冲突</option><option>无法判断</option></select><style>section[hidden]{display:none}</style>"""]
    with (base/"evidence.csv").open("w",newline="",encoding="utf-8-sig") as fp:
        w=csv.writer(fp)
        w.writerow("行程 原帖 快照时间 快照SHA256 图位 类型 序号 锚点 定位页 图注来源 原文 图片来源 实际读取地址 解码时间 文件 文件SHA256 宽 高 状态 可见事实 图文关系 事件 解释及边界 判读时间 读取记录".split())
        for r in rows:
            key=r["key"]
            v=reviews.get(key,{})
            status="已判读" if v else ("待判读" if r.get("file") else "未读到")
            src=r.get("actual_url","")
            msg=" / ".join(a["result"] for a in r["attempts"])
            w.writerow(map(cell,[m["itinerary"],m["url"],m["at"],m["page_sha256"],key,r["kind"],r["number"],r["anchor"],r["link"],r["caption_from"],r["caption"]," | ".join(r["sources"]),src,r.get("read_at",""),r.get("file",""),r.get("sha256",""),r.get("width",""),r.get("height",""),status,*[v.get(k,"") for k in ("visible","relation","event","reason","at")],msg]))
            img=(f'<a href="{e(r["file"])}"><img loading="lazy" src="{e(r["file"])}" alt="{key}"></a>' if r.get("file") else e(msg or "无可用地址或待取"))
            rel=v.get("relation","")
            event=v.get("event","")
            tag=status+rel+("有事件" if event else "")
            page.append(f"""<section id="{key}" data-tags="{e(tag)}"><div>{img}</div><div>
<h3>{r['kind']} {key}　{status}　{e(rel)}</h3>{link(r["link"],"回原帖")}　{link(src,"图片来源") if src else ""}
<p>{e(v.get("visible",""))}</p><strong>{e(event)}</strong><p>{e(v.get("reason",""))}</p>
<details><summary>{e(r["caption_from"])}与校验信息</summary><p>{e(r["caption"])}</p><small>{e(msg)}　{e(v.get("at",""))}<br>SHA-256　{e(r.get("sha256",""))}</small></details></div></section>""")
    (base/"index.html").write_text("".join(page)+"</html>",encoding="utf8")
    print("图位",len(rows),"已解码",len(good),"不同文件",unique,"已判读",len(reviews),"警示",issues,base/"index.html")

def invalidate(base,reason):
    # Never present an earlier successful export as the current verification.
    save(base/"summary.json",dict(valid=False,checked=stamp(),error=str(reason)))
    (base/"index.html").write_text(
        '<!doctype html><meta charset="utf-8"><h1 style="color:#a00">校验失败，原报告暂停使用</h1><p>'
        +escape(str(reason))+'</p>请恢复原始文件后重新运行 report。',encoding="utf8")
    csv_path=base/"evidence.csv"
    if csv_path.is_file():
        csv_path.replace(base/"evidence.previous-unverified.csv")

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("mode",choices=["scan","resume","report"])
    parser.add_argument("source",nargs="?")
    parser.add_argument("--out",required=True,type=Path)
    parser.add_argument("--data",type=Path,default=Path("../02_爬取数据与建模"))
    parser.add_argument("--notes",type=Path)
    args=parser.parse_args()
    if args.mode=="scan":
        if not args.source:parser.error("需要行程编号或原帖 HTTPS URL")
        m=scan(args.out,args.source,args.data)
    else:
        try:
            m=read(args.out/"manifest.json")
            verify(args.out,m)
            review(args.out,m)
        except (ValueError, OSError, KeyError, IndexError, TypeError) as exc:
            if (args.out/"manifest.json").is_file() and (args.out/"summary.json").is_file():
                invalidate(args.out,exc)
            raise SystemExit("校验失败 "+str(exc)) from exc
        if args.mode=="resume":
            download(args.out,m)
    report(args.out,m,args.notes)

if __name__=="__main__":
    main()
