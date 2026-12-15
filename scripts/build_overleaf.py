"""打包 Tourism Management (Elsevier elsarticle) Overleaf 源码包并生成一键打开启动页。"""
import base64
import io
import zipfile
from pathlib import Path
from urllib.parse import quote

root = Path(__file__).resolve().parents[1]
ol_dir = root / 'overleaf'

main_tex = (ol_dir / 'main.tex').read_text(encoding='utf-8')
refs_bib = (ol_dir / 'references.bib').read_text(encoding='utf-8')
latexmkrc = (ol_dir / 'latexmkrc').read_text(encoding='utf-8')

intro_only_tex = (
    main_tex.split(r'\appendix')[0]
    + '\\bibliographystyle{elsarticle-harv}\n\\bibliography{references}\n\n\\end{document}\n'
)


def make_zip(tex_source: str, out_path: Path) -> str:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        zf.writestr('main.tex', tex_source)
        zf.writestr('references.bib', refs_bib)
        zf.writestr('latexmkrc', latexmkrc)
    raw = buf.getvalue()
    out_path.write_bytes(raw)
    return 'data:application/zip;base64,' + base64.b64encode(raw).decode('ascii')


full_data_uri = make_zip(main_tex, ol_dir / 'overleaf_tourism_management.zip')
intro_data_uri = make_zip(intro_only_tex, ol_dir / 'overleaf_intro_only.zip')

raw_full_zip_url = 'https://raw.githubusercontent.com/yqdiao/macau-tourist-dining-detours/main/overleaf/overleaf_tourism_management.zip'
raw_intro_zip_url = 'https://raw.githubusercontent.com/yqdiao/macau-tourist-dining-detours/main/overleaf/overleaf_intro_only.zip'
public_overleaf_full = 'https://www.overleaf.com/docs?engine=xelatex&snip_uri=' + quote(raw_full_zip_url, safe='')
public_overleaf_intro = 'https://www.overleaf.com/docs?engine=xelatex&snip_uri=' + quote(raw_intro_zip_url, safe='')

html_page = f"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>一键在 Overleaf 打开 · Tourism Management 论文项目</title>
<style>
*{{box-sizing:border-box}}
body{{margin:0;background:#faf9f5;color:#202b2a;font:16px/1.75 system-ui,-apple-system,sans-serif}}
main{{max-width:880px;margin:auto;padding:36px 5% 72px}}
small{{color:#09675e;font-weight:600;letter-spacing:.03em}}
h1{{font:700 clamp(24px,3.6vw,34px)/1.4 serif;margin:.35em 0 .6em;color:#163835}}
.card{{background:#fff;border:1px solid #cad6d2;border-radius:10px;padding:24px 26px;margin:20px 0;box-shadow:0 2px 8px rgba(15,55,50,.04)}}
.card h2{{margin:0 0 8px;font-size:1.2em;color:#154c46}}
.card p{{margin:6px 0 16px;color:#425653;font-size:15px}}
.actions{{display:flex;flex-wrap:wrap;gap:12px;align-items:center}}
button,.btn{{appearance:none;border:none;border-radius:6px;padding:11px 20px;font:600 15px/1.3 system-ui,-apple-system,sans-serif;cursor:pointer;text-decoration:none;display:inline-block}}
.primary{{background:#138a07;color:#fff}}
.primary:hover{{background:#0f7005}}
.secondary{{background:#e6f0ec;color:#08554d;border:1px solid #b5ccc5}}
.secondary:hover{{background:#d7e8e1}}
code{{background:#eef3f1;padding:2px 6px;border-radius:4px;font-size:.9em;word-break:break-all}}
.note{{font-size:14px;color:#556b68;border-left:3px solid #09675e;padding-left:12px;margin-top:14px}}
</style>
</head>
<body>
<main>
  <small>Tourism Management (Elsevier elsarticle · XeLaTeX · Author–Year) ｜ 生成模型：Gemini 4 Carbon (Medium)</small>
  <h1>时间约束下游客的用餐绕行决策研究 · Overleaf 启动台</h1>
  <p>本版本由 <strong>Gemini 4 Carbon (Medium)</strong>（Google Antigravity）于 2026-12-15 生成同步，已内置 <code>main.tex</code>、15 条已核验文献 <code>references.bib</code> 及自动指定 XeLaTeX 编译器的 <code>latexmkrc</code>。下方按钮可通过 Overleaf 官方接口一键创建完整多文件项目。</p>

  <div class="card">
    <h2>方案一：完整论文架构稿（引言正文 + 15 条参考文献 + 全文六节结构 + H1–H3 假设 + 变量表与四个计量模型）</h2>
    <p>适合与导师或合作者审阅整篇实证论文的游客决策主线、因变量/自变量/调节/控制变量体系及递进回归方程。</p>
    <div class="actions">
      <form action="https://www.overleaf.com/docs" method="post" target="_blank">
        <input type="hidden" name="snip_uri" value="{full_data_uri}">
        <input type="hidden" name="engine" value="xelatex">
        <input type="hidden" name="snip_name" value="Macau_Dining_Detours_TM_Full">
        <button class="primary" type="submit">在 Overleaf 中一键创建完整项目 ↗</button>
      </form>
      <a class="btn secondary" href="overleaf/overleaf_tourism_management.zip" download>下载完整 .zip 包</a>
    </div>
  </div>

  <div class="card">
    <h2>方案二：期刊纯净正文版（仅标题摘要 + 引言正文 + 15 条作者年份制参考文献）</h2>
    <p>剥离内部讨论附录，严格保留对标 <em>Tourism Management</em> 的正文引言结构与 <code>elsarticle-harv</code> 引文格式。</p>
    <div class="actions">
      <form action="https://www.overleaf.com/docs" method="post" target="_blank">
        <input type="hidden" name="snip_uri" value="{intro_data_uri}">
        <input type="hidden" name="engine" value="xelatex">
        <input type="hidden" name="snip_name" value="Macau_Dining_Detours_TM_Intro">
        <button class="primary" type="submit">在 Overleaf 中一键创建纯净引言版 ↗</button>
      </form>
      <a class="btn secondary" href="overleaf/overleaf_intro_only.zip" download>下载纯净版 .zip 包</a>
    </div>
  </div>

  <div class="card">
    <h2>方案三：公开链接直达（适用于 GitHub 仓库设为 Public 时直接外发）</h2>
    <p>若 <code>yqdiao/macau-tourist-dining-detours</code> 设为公开仓库，可直接复制或点击下方短链接在任意设备上打开 Overleaf：</p>
    <p><strong>完整版直链：</strong><br><a href="{public_overleaf_full}" target="_blank" rel="noreferrer"><code>{public_overleaf_full}</code></a></p>
    <p><strong>纯净引言版直链：</strong><br><a href="{public_overleaf_intro}" target="_blank" rel="noreferrer"><code>{public_overleaf_intro}</code></a></p>
    <div class="note">提示：若仓库为私有（Private），外部服务器无法直接拉取 <code>raw.githubusercontent.com</code>，请直接使用上方“方案一 / 方案二”绿色按钮，或将下载的 <code>.zip</code> 在 Overleaf 首页选择 <em>New Project → Upload Project</em> 上传。</div>
  </div>
</main>
</body>
</html>
"""

(root / '打开Overleaf项目.html').write_text(html_page, encoding='utf-8')
print('Built Overleaf packages and 打开Overleaf项目.html successfully.')
