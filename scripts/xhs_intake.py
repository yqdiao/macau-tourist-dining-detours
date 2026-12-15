"""在本机接收浏览器中公开显示的笔记摘录。无远程请求。"""
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from datetime import datetime, timezone
import csv, re, json, hashlib, os
from urllib.parse import parse_qs
root=Path(__file__).resolve().parents[1]
folder=root/'.local'/'小红书'
folder.mkdir(exist_ok=True,parents=True)
raw=folder/'笔记.json'
port=18749
origin='http://127.0.0.1:'+str(port)
def clean(s):
    s=re.sub(r'https?://[^\s]+','[外链略]',s)
    return re.sub(r'(?<!\d)1[3-9]\d{9}(?!\d)','[电话略]',s).strip()
def fingerprint(s):
    return hashlib.sha256(re.sub(r'\s+','',s).encode()).hexdigest()
def load():
    return json.loads(raw.read_text()) if raw.exists() else {}
def store(items):
    data=load()
    now=datetime.now(timezone.utc).isoformat(timespec='seconds')
    for row in items:
        if not isinstance(row,list) or len(row)!=6 or not all(isinstance(s,str) for s in row):
            raise ValueError('格式不符')
        code,title,body,photos,date,q=row
        if not re.fullmatch('[0-9a-f]{24}',code) or not ('澳门' in q or '澳門' in q):
            raise ValueError('校验笔记ID和检索词')
        old=data.get(code,{})
        if old.get('正文') and not body:continue
        body=clean(body)
        data[code]=dict(笔记ID=code,原帖定位='https://www.xiaohongshu.com/explore/'+code,标题=clean(title),正文=body,
                         图序显示=photos,发布显示=date,检索词=clean(q),采集UTC=old.get('采集UTC',now) if old.get('正文') else now,
                         正文指纹=fingerprint(body) if body else '')
    temp=raw.with_suffix('.tmp')
    temp.write_text(json.dumps(data,ensure_ascii=False,indent=1))
    temp.replace(raw)
    return len(data),sum(bool(v['正文']) for v in data.values())
page="""<!doctype html><meta charset="utf-8"><title>本机游记台账</title>
<style>body{margin:5% auto;max-width:720px;font:17px/1.7 system-ui;color:#194641;background:#faf9f5}textarea{width:95%;height:12em}button{padding:12px;background:#0f685c;color:white;border:0}</style>
<h1>澳门游记 · 本机录入</h1><p>接收公开页面可见的笔记编号、标题、正文、相册计数、日期显示及检索词。仅本地保存。请勿输入登录信息或带凭据的链接。</p>
<p role="status">{}</p><form method="post" action="/"><textarea name="data" aria-label="批次 JSON"></textarea><br><button>校验并保存到本机</button></form>"""
class Form(BaseHTTPRequestHandler):
    def reply(self,s):
        body=page.replace('{}',s).encode()
        self.send_response(200)
        self.send_header('Content-Type','text/html; charset=utf-8')
        self.send_header('Content-Length',str(len(body)))
        self.send_header('Cache-Control','no-store')
        self.send_header('Content-Security-Policy',"default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; frame-ancestors 'none'")
        self.end_headers()
        self.wfile.write(body)
    def do_GET(self):
        if self.path!='/' or self.headers.get('Host')!=origin[7:]:return self.send_error(404)
        self.reply('等待录入')
    def do_POST(self):
        if self.headers.get("Origin")!=origin or self.headers.get('Host')!=origin[7:] or self.path!='/':
            return self.send_error(403)
        n=int(self.headers.get('Content-Length',0))
        if not 0<n<8000000:return self.send_error(413)
        try:
            rows=json.loads(parse_qs(self.rfile.read(n).decode())['data'][0])
            counts=store(rows)
        except (ValueError,KeyError,TypeError):
            return self.reply("未保存，请检查格式和字段")
        self.reply("累计去重 %d 篇，已取正文 %d 篇"%counts)
if __name__=='__main__':
    os.umask(0o077)
    print(origin,flush=True)
    HTTPServer(('127.0.0.1',port),Form).serve_forever()
