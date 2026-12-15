"""用已核验 CSV 生成离线检索页。只带研究笔记，全文保留在本地。"""
import csv, html, re
from pathlib import Path
from urllib.parse import quote

lib=Path(__file__).resolve().parents[1]/'literature'
def read(name):
    with (lib/(name+'.csv')).open(encoding='utf-8-sig',newline='') as f:
        return list(csv.DictReader(f))
docs=read('证据索引')
copies=read('原件清单')
pages=read('逐页主题索引')
files={r['编号']: r['相对项目父目录的原文件路径'] for r in reversed(copies)}
allkeys={r['编号'] for r in docs}
assert len(allkeys)==len(docs)
assert all(k in allkeys for k in re.findall(r'\b[EL]\d\d\b',(lib.parent/'research/研究缺口与研究问题.md').read_text()))
assert {row['旧表'] for row in docs if row['旧表']}=={'R%02d'%n for n in range(1,40)}
assert {(r['编号'], n+1) for r in copies for n in range(int(r['PDF页数']))}=={(r['编号'],int(r['PDF页'])) for r in pages}
assert all(int(r['文本字符数'])>0 for r in pages)
top=['E17','L31','L28','L32','E20','L19','L14','E15','E16','E12','L21','E11']
s="""<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>澳门用餐绕行研究 · 证据索引</title>
<style>body{max-width:980px;margin:auto;padding:20px 6%;font:16px/1.65 system-ui;color:#193331;background:#faf9f4}h1{font:700 clamp(26px,4vw,39px)/1.35 serif;margin:.3em 0}a,b,small{color:#08655f}small{font-weight:600}section{position:sticky;top:0;padding:14px 0;background:#faf9f4;border-bottom:2px solid #315d55;display:flex;flex-wrap:wrap;gap:10px;align-items:center}input,select{font:inherit;border:1px solid #aabbb8;padding:6px;border-radius:4px;background:white}input{flex:1;min-width:155px}article{border-bottom:1px solid #becdc7;padding:20px 0}h3{margin:3px 0 8px;line-height:1.45}p{margin:6px 0}footer{font-size:14px;color:#536764}label{white-space:nowrap}a{margin-right:10px}em{font-style:normal;color:#7a431c}</style>
<small>澳门历史城区　 /　 文献证据索引</small><h1>游客为什么愿意为一餐绕路？</h1><p>按作者、编号、题名或中文概念筛选。前 12 条为推荐先读文献。页码链接需要本机保留原始文献目录，网络原文可能需要机构权限。</p>
<section><input aria-label="关键词" placeholder="搜索，例如 时限、L28、餐厅"><select aria-label="主题"><option value="">全部主题</option>"""
s+=''.join('<option>'+c+'</option>' for c in sorted({r['主题'] for r in docs}))
s+='</select><label><input type="checkbox">仅看先读</label><b id="count"></b></section>'
e=html.escape
for r in sorted(docs,key=lambda q:top.index(q['编号']) if q['编号'] in top else 100):
    k=r['编号']
    source=r['来源']
    links=''
    if k in files:
        for n in map(int,re.findall(r'\d+',r['定位'])):
            assert (k,str(n)) in [(p['编号'],p['PDF页']) for p in pages]
            links+=f'<a target="_blank" href="../../{quote(files[k])}#page={n}">本地 p.{n}</a>'
    if source.startswith('https://'):
        label='在线原件或入口' if k.startswith('E') else '出版页'
        links+=f'<a target="_blank" rel="noreferrer" href="{e(source)}">{label} ↗</a>'
    s+=f"""<article data-cat="{r['主题']}" data-top="{int(k in top)}"><small>{k}　{r['主题']}　·　{e(r['作者与年份'])}　 {r['旧表']}</small><h3>{e(r['题名或完整书目'])}</h3><p>{e(r['内容概括'])}</p><p><em>适用边界　</em>{e(r['推论边界'])}</p><footer>{e(r['定位'])}　·　{e(r['依据'])}　·　{e(r['核读范围'])}　{e(r['DOI或资料号'])}</footer>{links}</article>"""
s+="""<script>
const [q,check]=document.querySelectorAll('input'),sel=document.querySelector('select')
function show(){
let n=0
for(const a of document.querySelectorAll('article')){
a.hidden=(check.checked&&a.dataset.top!=='1')||(sel.value&&sel.value!==a.dataset.cat)||!a.textContent.toLowerCase().includes(q.value.trim().toLowerCase())
if(!a.hidden)n++
}
document.querySelector('#count').textContent=n+' 条'
}
document.addEventListener('input',show)
show()
</script></html>"""
(lib/'文献检索.html').write_text(s,encoding='utf-8')
print(len(docs),'篇资料',len(copies),'份原件',len(pages),'个页面记录')
