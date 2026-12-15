"""在本机接收公开可见的微博原创帖摘录并脱敏保存，无远程请求。"""
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from datetime import datetime, timezone
import re
import json
import hashlib
import os
from urllib.parse import parse_qs

root = Path(__file__).resolve().parents[1]
folder = root / '.local' / '微博'
folder.mkdir(exist_ok=True, parents=True)
raw = folder / '笔记.json'
port = 18750
origin = f'http://127.0.0.1:{port}'


def clean(s: str) -> str:
    s = re.sub(r'https?://[^\s]+', '[外链略]', s)
    s = re.sub(r'(?<!\d)1[3-9]\d{9}(?!\d)', '[电话略]', s)
    s = re.sub(r'@[\w\-\u4e00-\u9fff]+', '[@用户略]', s)
    return s.strip()


def fingerprint(s: str) -> str:
    return hashlib.sha256(re.sub(r'\s+', '', s).encode('utf-8')).hexdigest()


def load() -> dict:
    return json.loads(raw.read_text(encoding='utf-8')) if raw.exists() else {}


def store(items: list) -> tuple[int, int]:
    data = load()
    now = datetime.now(timezone.utc).isoformat(timespec='seconds')
    for row in items:
        if not isinstance(row, dict):
            raise ValueError('记录须为 JSON 对象')
        mid = str(row.get('mid', '')).strip()
        url = str(row.get('post_url', '')).split('?')[0].strip()
        body = clean(str(row.get('text', '')))
        photos = str(row.get('photo_count', '0')).strip()
        date_disp = str(row.get('date_display', '')).strip()
        q = clean(str(row.get('query', '')))
        if not re.fullmatch(r'\d{16,19}', mid) or not ('澳门' in q or '澳門' in q):
            raise ValueError(f'校验微博 mid 或检索词失败: {mid}')
        old = data.get(mid, {})
        if old.get('正文') and not body:
            continue
        canon_url = url if url.startswith('https://weibo.com/') else f'https://m.weibo.cn/detail/{mid}'
        data[mid] = dict(
            微博ID=mid,
            原帖定位=canon_url,
            正文=body,
            配图数=photos,
            发布显示=date_disp,
            检索词=q,
            采集UTC=old.get('采集UTC', now) if old.get('正文') else now,
            正文指纹=fingerprint(body) if body else '',
        )
    temp = raw.with_suffix('.tmp')
    temp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding='utf-8')
    temp.replace(raw)
    return len(data), sum(bool(v['正文']) for v in data.values())


page = """<!doctype html><meta charset="utf-8"><title>本机微博游记台账</title>
<style>body{margin:5% auto;max-width:720px;font:17px/1.7 system-ui;color:#194641;background:#faf9f5}textarea{width:95%;height:12em}button{padding:12px;background:#0f685c;color:white;border:0}</style>
<h1>澳门微博样本 · 本机脱敏录入</h1><p>接收公开页面可见的微博 mid、规范链接、正文、配图计数、日期显示及检索词。仅本机保存，自动隐去手机号、外链与 @提及。请勿输入登录凭据。</p>
<p role="status">{}</p><form method="post" action="/"><textarea name="data" aria-label="批次 JSON"></textarea><br><button>校验并保存到本机</button></form>"""


class Form(BaseHTTPRequestHandler):
    def reply(self, s: str):
        body = page.replace('{}', s).encode('utf-8')
        self.send_response(200)
        self.send_header('Content-Type', 'text/html; charset=utf-8')
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store')
        self.send_header(
            'Content-Security-Policy',
            "default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; frame-ancestors 'none'",
        )
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path != '/' or self.headers.get('Host') != origin[7:]:
            return self.send_error(404)
        self.reply('等待录入')

    def do_POST(self):
        if (
            self.headers.get('Origin') != origin
            or self.headers.get('Host') != origin[7:]
            or self.path != '/'
        ):
            return self.send_error(403)
        n = int(self.headers.get('Content-Length', 0))
        if not 0 < n < 8000000:
            return self.send_error(413)
        try:
            rows = json.loads(parse_qs(self.rfile.read(n).decode('utf-8'))['data'][0])
            counts = store(rows)
        except (ValueError, KeyError, TypeError):
            return self.reply('未保存，请检查 JSON 格式和字段')
        self.reply('累计去重 %d 篇，已取正文 %d 篇' % counts)


if __name__ == '__main__':
    os.umask(0o077)
    print(origin, flush=True)
    HTTPServer(('127.0.0.1', port), Form).serve_forever()
