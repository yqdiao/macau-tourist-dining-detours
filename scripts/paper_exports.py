import csv, json, re, shutil
from pathlib import Path
ol=Path('overleaf')
q=Path('.local/paper')
refs=(ol/'references.bib').read_text()
s=(ol/'main.tex').read_text()
ans=json.loads((q/'analysis.json').read_text())
keys=re.findall(r'@\w+\{([^,]+),',refs)
assert set(keys)==set(','.join(re.findall(r'\\citep\{([^}]+)\}',s)).split(',')) and len(keys)==41
assert len(set(re.findall(r'doi\s*=\s*\{(.*?)\}',refs)))==39
old={r['编号']:r for r in csv.DictReader(open('literature/证据索引.csv',encoding='utf-8-sig'))}
src='L31 E17 L19 L21 L28 L16 L12 - E20 L32 - E10 L14 E01 E15'.split()
local=dict(zip(keys[:15],src))
web={'scott':'潜在路径区域与购物选择集','gps':'时间地理与GPS轨迹分类','intra':'旅游日内活动的时空条件','quan':'饮食的核心体验与支持作用','kim':'地方饮食动机的测量','stewart':'度假计划的多种构成','decrop':'度假安排的适应性','hui':'感知等待与可接受程度','lu':'排队与购买之间的关系','photo':'用户旅游照片的研究用途','yuan':'带地理位置图片与国际出游','score':'对数评分与概率预测','cv':'按组留出与目标泛化范围','joint':'混合研究的并列展示','mcfadden':'条件Logit形式'}
with (ol/'literature_matrix.csv').open('w',encoding='utf-8-sig',newline='') as f:
 wr=csv.writer(f,lineterminator="\n");wr.writerow(['引文键','年份','题目','核读来源与范围','定位','本文使用范围','正文所在小节','来源'])
 for entry in re.split(r'(?m)^@',refs)[1:]:
  k=entry.split(',')[0].split('{')[1]
  def field(n):
   m=re.search(r'(?m)^\s*'+n+r'\s*=\s*\{(.+)\},?\s*$',entry)
   return m.group(1).replace('{','').replace('}','') if m else ''
  key=local.get(k,k);r=old.get(key,{})
  loc=r.get('定位','网页摘要或书目')
  cite='专题补检，核对书目及可读页面，未逐页核读全文'
  if k in local or r:cite='原索引 '+key+' '+r.get('核读范围','原引言依据表及网页书目')
  if k in ('wang2023conceptualization','devries2018worth'):cite='原引言论据对照及期刊网页';loc='原引言论据对照第 '+('8' if k.startswith('wang') else '11')+' 项'
  uses=[]
  for m in re.finditer(r'\\citep\{([^}]+)\}',s):
   if k in m[1].split(','):uses.append(re.findall(r'\\(?:sub)?section\{([^}]+)\}',s[:m.start()])[-1])
  claim=web.get(k,r.get('内容概括','行前与旅中饮食行为' if k.startswith('wang') else '餐厅等待与顾客行动'))
  wr.writerow([k,field('year'),field('title'),cite,loc,claim,'、'.join(dict.fromkeys(uses)),('https://doi.org/'+field('doi')) if field('doi') else field('url') or 'https://escholarship.org/uc/item/0p99072q'])
with (ol/'model_results.csv').open('w',encoding='utf-8-sig',newline='') as f:
 wr=csv.writer(f,lineterminator="\n");wr.writerow('设定 餐数 验证组数 候选组合 斜率全天 斜率剩余 斜率当餐 平均对数分全天 平均对数分剩余 平均对数分当餐 剔除过去增益 剔除未来增益 当餐减全天 改善餐数 净改善中位数'.split())
 for k in ['10','15','20','15-store','15-text','15-interior']:
  r=ans[k];wr.writerow([k,r['n'],r['groups'],r['pairs'],*r['beta'],*r['scores'],*r['gain'],r['wins'],r['median_gain']])
with (ol/'evidence_summary.csv').open('w',encoding='utf-8-sig',newline='') as f:
 wr=csv.writer(f,lineterminator="\n");wr.writerow(['资料','分母','计数','说明'])
 for k,r in ans['posts'].items():
  for label,v in zip(['初核','前四类并集','事件登记行','第一类','第二类','第三类','第四类','第五类'],[r['eligible'],r['action'],r['entries'],*r['classes']]):wr.writerow([k,r['text'],v,label+'，计数有交叉，不能作为发生率'])
 for name,r in zip(['景点间午餐','预约午餐','返程前改店'],ans['photos'].values()):
  for f1,val in {'成功解码':r['loaded'],'已判读':sum(r['readings'].values()),**r['readings']}.items():wr.writerow([name,r['positions'],val,f1])
shutil.copy(q/'main.pdf','research/澳门游客用餐绕行实证论文.pdf')
