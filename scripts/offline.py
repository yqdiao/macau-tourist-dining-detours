"""从项目研究稿生成本机离线入口，依赖 Python Markdown。"""
from pathlib import Path
import markdown
root=Path(__file__).resolve().parents[1]
head="""<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>游客用餐绕行决策 · 研究问题与引言</title>
<style>
*{box-sizing:border-box} body{margin:0;background:#faf9f5;color:#202b2a;font:17px/1.85 system-ui,-apple-system,sans-serif}
main,nav{max-width:990px;margin:auto;padding:0 5%}main{padding-bottom:5em}nav{display:flex;gap:20px;flex-wrap:wrap;font-size:14px;padding-top:20px}
a{color:#09675e;text-underline-offset:.25em}h1{font:700 clamp(24px,4vw,35px)/1.45 serif;margin:1.15em 0 .4em;letter-spacing:.02em}h2{margin-top:2.3em;padding-top:.7em;border-top:2px solid #185b53;color:#184e49;font-size:1.42em}h3{font-size:1.18em;margin:1.7em 0 .6em}p{margin:1em 0}blockquote{background:#e6f0ec;margin:1em 0;padding:.3em 1.4em;border-left:4px solid #09675e;font-weight:bold}table{width:100%;border-collapse:collapse;line-height:1.6;font-size:15px}td,th{text-align:left;vertical-align:top;padding:.7em;border-bottom:1px solid #bfcbc7}th{background:#e7eeec;color:#08483e}tr:nth-child(2n){background:#fff}td:first-child{min-width:115px}li{margin-bottom:8px}code{font-size:.9em}
@media(max-width:670px){table{display:block;overflow:auto}td{min-width:174px}body{font-size:16px}}@media print{body{font-size:11pt;background:white}nav{display:none}table{font-size:10pt}tr,h2,h3{break-inside:avoid}h2,h3{break-after:avoid}}
</style><nav><a href="引言与实证设计.html">最新引言与变量设计</a><a href="打开Overleaf项目.html">Overleaf 启动台</a><a href="literature/文献检索.html">检索 58 条文献</a><a href="literature/证据索引.csv">证据表</a><a href="prompts/研究任务.md">研究提示词</a><a href="https://github.com/yqdiao/macau-tourist-dining-detours">GitHub 仓库</a></nav><main>"""
for title, filename in [('微博与小红书联合梳理','微博与小红书联合梳理.html'),('一小时研究讨论','一小时研究讨论.html'),('实证诊断附录','实证诊断附录.html'),
                        ('游客决策三问与实证核查','游客决策三问与实证核查.html'),
                        ('引言初稿与研究设计','引言与实证设计.html'),('游客决策与引言复核','旧版引言复核.html'),('游记逐图核查','游记逐图核查.html'),('研究主线与机制设计','研究导航.html'),
                        ('研究逻辑总览','研究逻辑总览.html'),('小红书补充样本','小红书补充样本.html'),('微博补充样本','微博补充样本.html')]:
    content=(root/'research'/(title+'.md')).read_text()
    body=markdown.markdown(content,extensions=['tables'])
    for old,new in [('微博与小红书联合梳理.md','微博与小红书联合梳理.html'),('微博补充样本.md','微博补充样本.html'),('../literature/README.md','literature/文献检索.html'),('../scripts/','scripts/'),
                    ('../skills/','skills/'),('游客决策与引言复核.md','旧版引言复核.html'),('游记逐图核查.md','游记逐图核查.html'),
                    ('研究主线与机制设计.md','研究导航.html'),('小红书补充样本.md','小红书补充样本.html')]:
        body=body.replace(old,new)
    if title in ('微博与小红书联合梳理','一小时研究讨论','实证诊断附录','游客决策三问与实证核查','研究逻辑总览','小红书补充样本'):
        body=body.replace('游客决策三问与实证核查.md','游客决策三问与实证核查.html')
        body=body.replace('引言初稿与研究设计.md','引言与实证设计.html')
        body=body.replace('../literature/引言论据对照.md','literature/引言论据对照.md')
        body=body.replace('一小时研究讨论.md','一小时研究讨论.html')
        body=body.replace('实证诊断附录.md','实证诊断附录.html')
        body=body.replace('../用餐决策演示.html','用餐决策演示.html')
    header=head.replace('研究问题与引言',title).replace('<nav>', '<nav><a href="研究逻辑总览.html">研究逻辑总览</a><a href="研究导航.html">研究主线与机制</a>')
    if title in ('微博与小红书联合梳理','一小时研究讨论','实证诊断附录','小红书补充样本'):
        header=header.replace('<a href="研究逻辑总览.html">研究逻辑总览</a><a href="研究导航.html">研究主线与机制</a>',
                              '<a href="一小时研究讨论.html">本轮研究讨论</a><a href="实证诊断附录.html">实证诊断</a><a href="用餐决策演示.html">互动演示</a>')
    (root/filename).write_text(header+body+'</main></html>')
