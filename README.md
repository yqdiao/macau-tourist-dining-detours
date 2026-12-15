# 时间约束下游客的用餐绕行决策研究——基于澳门历史城区公开游记与步行路网的分析

**论文写作（对标 *Tourism Management*）**　[三问递进引言与实证设计](research/引言初稿与研究设计.md)　[下载可编辑 Word 稿](research/引言初稿与研究设计.docx)　[十三条引文逐项核对](literature/引言论据对照.md)　[一键在 Overleaf 打开 LaTeX 项目](打开Overleaf项目.html)　[Overleaf 完整 .zip](overleaf/overleaf_tourism_management.zip)

本次引言升级为三问递进架构，依次检验轨迹聚合偏误（RQ1）、多维时间成本替代（RQ2）以及规划锚点层级下的顺路内生性（RQ3）。此前的汇报和机制稿保留原来的编排。

> 全天轨迹最小偏离会怎样扭曲单次用餐的顺路排序？面对后续活动时限，游客何时在步行绕行与排队、外带耗时之间替代？先定游线与先定餐厅为何在事后路网上留下相似的“低绕行”表象？

[高清脑图](research/用餐绕行研究脑图.png) · [单页 PDF](research/用餐绕行研究脑图.pdf) · [可编辑 Draw.io 源文件](research/用餐绕行研究脑图.drawio) · [矢量图](research/用餐绕行研究脑图.svg)

[导师汇报与逐页讲稿](research/导师汇报与逐页讲稿.md)　含两项研究问题、真实图文案例、路网复算、证据边界及出处。

**先读 [研究逻辑总览](research/研究逻辑总览.md)**，从研究角度、对象、逻辑和实际问题了解全篇。下载后可打开 [离线版总览](研究逻辑总览.html)。

**当前版本见 [研究主线与机制设计](research/研究主线与机制设计.md)**。下载后打开 [研究导航.html](研究导航.html) 可直接阅读。新稿将空间关联作为基准，正文研究游客时间分配，另列商家博弈的适用条件。此前的 [引言复核](research/游客决策与引言复核.md) 和 [缺口讨论](research/研究缺口与研究问题.md) 保留作对照。

## 阅读入口

| 想做什么 | 打开 |
| --- | --- |
| 了解哪些创新表述会被现有论文推翻 | [检索与核验](literature/检索与核验.md) |
| 按主题找原文、定位页码与适用范围 | [文献索引](literature/README.md) · [CSV](literature/证据索引.csv) |
| 在本机筛选文献、跳转本地 PDF 页 | [离线检索页](literature/文献检索.html)，在本地用浏览器打开 |
| 核查本地原件与逐页关键词 | [文件对应](literature/原件清单.csv) · [867 页主题索引](literature/逐页主题索引.csv) |
| 按原帖核对图片并检查缺失 | [逐图证据链与试跑结果](research/游记逐图核查.md) · [Skill](skills/post-photo-evidence/SKILL.md) |
| 核对小红书检索进度与五类验收规则 | [累计进度](research/小红书补充样本.md) |
| 继续研究或修订 | [任务与研究提示词](prompts/研究任务.md) · [版本记录](CHANGELOG.md) |

建议先读 Miller 的时空限制 [E17]、Lew 与 McKercher 的时间权衡 [L31]、Davis 等的绕行成本 [L28]、Liu 等的临时选店与取消 [L32]、Lim 与 Benjamin 的时间窗 [E20]，再读游记记录偏差 [E15]。资料编号可在文献索引内搜索。

## 复核

本仓库与原项目的 `03_参考文献` 目录并列。GitHub 只包含可分享的研究稿、索引、检索脚本和提示词。受限论文、游记原文、全文数据库、OCR 结果不上传。其他电脑仅克隆仓库时可查看书目和研究稿，本地原件链接需保留上述目录结构。

- 执行 `python3 scripts/catalog.py` 可验证证据编号、旧表映射和页面覆盖，重建离线检索页。仅使用 Python 标准库。
- 本机可执行 `python3 scripts/pages.py "commuting path"` 查询逐页全文。执行 `python3 scripts/pages.py` 可从本地原件重新提取，需要 PyMuPDF。扫描件使用本地 .local/ocr 内的文字旁文件，缺失会提示。逐页主题数字为关键词命中次数，不能直接用作引证。
- 研究稿更新后校验引用，更新变更记录与研究提示词，检查待提交范围，再同步 main 并对照 GitHub 提交号。此流程适用于在仓库内进行的研究修订，无后台同步进程。

- 运行 `python3 scripts/evidence_audit.py` 可用相邻的原项目数据目录复核时间和路段线索。运行 `python3 scripts/offline.py` 可重新生成离线入口，需安装 Python Markdown。下载版提供了生成结果。
- 在原项目旁运行 `python3 scripts/post_index.py`，生成本机 `.local/原帖索引.html`。可检索 394 条行程及其 463 条餐饮记录。打开原帖图片需要联网。完整链接表仅保留在本机，研究稿附 4 篇公开游记的图文核读示例。
