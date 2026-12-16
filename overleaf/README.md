# 澳门历史城区游客用餐绕行研究

请用 XeLaTeX 编译 main.tex。文献使用 BibTeX 和 plainnat，匿名中文工作稿，2026 年 12 月 16 日。正文第 2 节是文献综述，第 3 节为假设，第 4 节为数据、变量与方法，第 5 节为结果，附录列明复核口径。

## 配套文件

- references.bib 含 41 项正文实际引用。literature_matrix.csv 按引文键对应书目、核读范围、使用目的和正文小节。
- model_results.csv 保存各模型的斜率、预测对数概率及净改善。10、15、20 指全天的候选条件，单位为分钟。store 为按店留出，text 为本机可回查正文的子样本，interior 为只取中间餐段。
- evidence_summary.csv 为两平台与 3 篇游记图像的汇总。配图数量不作视觉内容，事件登记包含对照。表中餐饮行动按帖计数，照片按图位计数。
- analysis.py 为本次聚合脚本，对应项目仓库 scripts/paper_analysis.py。复算时请在原研究工作区的仓库根目录运行该脚本，Overleaf 编译不调用 Python。依赖 scripts/rq1_diagnostics.py、rq1_timing.py、rq1_benchmark.py 及原始行程表、路网快照、本机核查表。没有随稿上传原始游记与个人影像。

## 方法与状态

SCI-Skills 实证类工作流程用于梳理证据与撰写。专题补检日期为 2026 年 12 月 16 日，采用问题导向的叙述性综述。沿用原稿 15 条，新增 11 条来自项目文献库，另补检 15 条。通过期刊网页、大学机构库和公开学术网页检索英文研究，检索组合包括 tourist intradiurnal mobility AND time geography、constrained destination choice AND shopping、tourist food motivation、vacation planning AND adaptability、restaurant waiting AND customer purchases、user-generated photos AND tourism、conditional logit、logarithmic score、grouped cross-validation、joint display。按标题和 DOI 去重，优先选用直接涉及决策、方法与测量限制的原始研究及相关综述。未实施穷尽式系统综述，新增网络文献没有全部逐页核读 PDF。

H1a 与 H1b 属于探索性估计和模型对比。H2 与 H3 已有过程线索，缺少可比组，未估计概率差或因果效应。保留这一差别是稿件的证据边界。本文未知作者信息、机构审查与再分发许可须在正式投稿前核定。
