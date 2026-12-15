"""从本地 PDF 生成逐页主题表和私有全文数据库。扫描件无文字时读取本机 OCR 旁文件。"""
from pathlib import Path
import csv, hashlib, re, sqlite3, sys, unicodedata
root = Path(__file__).resolve().parents[1]
lib = root/'literature'
local = root/'.local'
local.mkdir(exist_ok=True)
db = sqlite3.connect(local/'全文.sqlite')
groups = {
    '时间限制':r'time (?:budget|pressure|constraint|limit|scarc|window)|deadline|time[- ]space|space[-– ]time',
    '餐饮':r'restaurant|\bdining\b|\bmeal|lunch|dinner|food consumption',
    '绕行与步行':r'detour|additional travel|commuting path|walk(?:ing|ability)|pedestrian|deviat\w* from',
    '行程顺序':r'trip chain|chained trip|itinerar|visit(?:ing)? order|sequential|stopover',
    '事前与临时':r'pre[- ]trip|prior plan|unplanned|cancel(?:l|ing)|on[- ]site decision|spontaneous',
    '记录与选择':r'reporting bias|sample selection|self[- ]report|choice set|consideration set|search cost',
    '寻路':r'wayfinding|landmark|signage|navigation'}
def norm(s):
    s=unicodedata.normalize("NFKC",s).replace("\xad","")
    return ' '.join(re.sub(r'(?<=\w)-\s*\n(?=\w)','',s).split())
def build():
    import fitz
    files=list(csv.DictReader((lib/'原件清单.csv').open(encoding='utf-8-sig')))
    found={}
    for r in files:
        p=root.parent/r['相对项目父目录的原文件路径']
        if p.is_file() and hashlib.sha256(p.read_bytes()).hexdigest()==r['SHA256']:
            found.setdefault(r['编号'],p)
    assert len(found)==len(set(r['编号'] for r in files)), '有 PDF 缺失或哈希值不符'
    data=[]
    rows=[]
    for k,p in found.items():
        with fitz.open(p) as doc:
            for i,page in enumerate(doc):
                s=norm(page.get_text())
                ocr=local/'ocr'/f'scan{int(k[1:])}-{i}.png.txt'
                method='文本层'
                if len(s)<80 and ocr.exists():
                    s=norm(ocr.read_text())
                    method='OCR'
                if not s:method='无文本'
                data.append((k,i+1,s))
                rows.append([k,i+1,method,len(s),*[len(re.findall(rx,s,re.I)) for rx in groups.values()]])
    print('记录页数',len(rows),'OCR 页数',sum(r[2]=='OCR' for r in rows),'空页',sum(not r[3] for r in rows))
    with db:
        db.execute('CREATE TABLE IF NOT EXISTS pages(id TEXT,page INTEGER,body TEXT,PRIMARY KEY(id,page))')
        db.execute('DELETE FROM pages')
        db.executemany('INSERT INTO pages VALUES(?,?,?)',data)
    if any(not r[3] for r in rows):
        print('缺文字页，保留版本库原主题表。扫描本须在本地补做 OCR。')
        return
    with (lib/'逐页主题索引.csv').open('w',encoding='utf-8-sig',newline='') as f:
        csv.writer(f,lineterminator="\n").writerows([['编号','PDF页','来源','文本字符数',*groups],*rows])
if __name__=='__main__':
    if len(sys.argv)==1:build()
    else:
        needle=' '.join(sys.argv[1:]).lower()
        for k,n,s in db.execute('SELECT * FROM pages ORDER BY id,page'):
            i=s.lower().find(needle)
            if i>=0:print(k,n,s[max(i-45,0):i+len(needle)+58])
