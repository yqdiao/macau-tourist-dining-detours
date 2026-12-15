"""将 research/引言初稿与研究设计.md 转换为排版一致的可编辑 Word 稿（含变量定义表与公式）。"""
import re
from pathlib import Path
import docx
from docx.shared import Pt
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import qn, nsdecls

root = Path(__file__).resolve().parents[1]
md_path = root / 'research' / '引言初稿与研究设计.md'
docx_path = root / 'research' / '引言初稿与研究设计.docx'

doc = docx.Document(str(docx_path))
body = doc._element.body
for child in list(body):
    if child.tag != qn('w:sectPr'):
        body.remove(child)


def add_hyperlink(paragraph, text, url):
    part = paragraph.part
    r_id = part.relate_to(url, docx.opc.constants.RELATIONSHIP_TYPE.HYPERLINK, is_external=True)
    hyperlink = OxmlElement('w:hyperlink')
    hyperlink.set(qn('r:id'), r_id)
    new_run = OxmlElement('w:r')
    rPr = OxmlElement('w:rPr')
    c = OxmlElement('w:color')
    c.set(qn('w:val'), '164F62')
    rPr.append(c)
    new_run.append(rPr)
    t = OxmlElement('w:t')
    t.text = text
    new_run.append(t)
    hyperlink.append(new_run)
    paragraph._p.append(hyperlink)


def clean_tex(s: str) -> str:
    s = re.sub(r'\\frac\{([^{}]+)\}\{([^{}]+)\}', r'[\1 / \2]', s)
    replacements = [
        (r'\text{', ''),
        (r'\Pr', 'Pr'),
        (r'\mid', '|'),
        (r'\boldsymbol{\delta}', 'δ'),
        (r'\boldsymbol{\eta}', 'η'),
        (r'\mathbf{Z}', 'Z'),
        (r'\mathbf{W}', 'W'),
        (r'\alpha', 'α'),
        (r'\beta', 'β'),
        (r'\gamma', 'γ'),
        (r'\theta', 'θ'),
        (r'\mu', 'μ'),
        (r'\ln', 'ln '),
        (r'\times', '×'),
        (r'\in', '∈'),
        (r'\min', 'min'),
        (r'\mathcal{L}', 'L'),
        (r'\to', '→'),
        (r'\;', ' '),
        (r'\,', ' '),
    ]
    for old, new in replacements:
        s = s.replace(old, new)
    s = re.sub(r'[{}]', '', s)
    return s


token_re = re.compile(r'(\[[^\]]+\]\([^)]+\)|\*\*[^*]+\*\*|\*[^*]+\*|`[^`]+`|\$[^$]+\$)')


def append_formatted_text(p, text: str):
    pos = 0
    for m in token_re.finditer(text):
        if m.start() > pos:
            p.add_run(text[pos:m.start()])
        tok = m.group(0)
        if tok.startswith('['):
            lm = re.match(r'\[([^\]]+)\]\(([^)]+)\)', tok)
            add_hyperlink(p, lm.group(1), lm.group(2))
        elif tok.startswith('**'):
            r = p.add_run(tok[2:-2])
            r.bold = True
        elif tok.startswith('*'):
            r = p.add_run(tok[1:-1])
            r.italic = True
        elif tok.startswith('`'):
            r = p.add_run(tok[1:-1])
            r.font.name = 'Times New Roman'
        elif tok.startswith('$'):
            r = p.add_run(clean_tex(tok[1:-1]))
            r.italic = True
        pos = m.end()
    if pos < len(text):
        p.add_run(text[pos:])


raw_lines = md_path.read_text(encoding='utf-8').splitlines()
i = 0
while i < len(raw_lines):
    ln = raw_lines[i].strip()
    if not ln:
        i += 1
        continue
    if ln.startswith('|'):
        tbl_rows = []
        while i < len(raw_lines) and raw_lines[i].strip().startswith('|'):
            cells = [c.strip() for c in raw_lines[i].strip().strip('|').split('|')]
            if not all(set(c) <= {'-', ':'} for c in cells):
                tbl_rows.append(cells)
            i += 1
        if tbl_rows:
            t = doc.add_table(rows=len(tbl_rows), cols=len(tbl_rows[0]))
            t.style = 'Table Grid'
            for r_idx, row_cells in enumerate(tbl_rows):
                for c_idx, val in enumerate(row_cells):
                    cell = t.cell(r_idx, c_idx)
                    p = cell.paragraphs[0]
                    p.paragraph_format.space_after = Pt(3)
                    p.paragraph_format.space_before = Pt(3)
                    append_formatted_text(p, val)
                    for run in p.runs:
                        run.font.size = Pt(10.5)
                        if r_idx == 0:
                            run.bold = True
                    if r_idx == 0:
                        shading = parse_xml(f'<w:shd {nsdecls("w")} w:fill="E7EEEC"/>')
                        cell._tc.get_or_add_tcPr().append(shading)
        continue
    if ln.startswith('# '):
        raw = ln[2:].strip()
        if '——' in raw:
            t_main, t_sub = raw.split('——', 1)
            doc.add_paragraph(t_main, style='Title')
            doc.add_paragraph('——' + t_sub, style='Subtitle')
        else:
            doc.add_paragraph(raw, style='Title')
    elif ln.startswith('## '):
        doc.add_paragraph(ln[3:].strip(), style='Heading 1')
    elif ln.startswith('### '):
        doc.add_paragraph(ln[4:].strip(), style='Heading 2')
    elif re.match(r'^\[\d+\]\s', ln):
        p = doc.add_paragraph(style='Normal')
        pf = p.paragraph_format
        pf.left_indent = Pt(23)
        pf.first_line_indent = Pt(-23)
        pf.space_after = Pt(9)
        pf.keep_together = True
        append_formatted_text(p, ln)
    elif ln.startswith('> '):
        p = doc.add_paragraph(style='Normal')
        pf = p.paragraph_format
        pf.left_indent = Pt(14)
        pf.right_indent = Pt(14)
        pf.space_before = Pt(4)
        pf.space_after = Pt(8)
        append_formatted_text(p, ln[2:].strip())
        for run in p.runs:
            run.font.size = Pt(10.5)
    elif ln.startswith('$$') and ln.endswith('$$'):
        p = doc.add_paragraph(style='Normal')
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_before = Pt(4)
        p.paragraph_format.space_after = Pt(6)
        r = p.add_run(clean_tex(ln[2:-2]))
        r.italic = True
    elif ln.startswith('**') and ln.endswith('**') and '**：' not in ln:
        p = doc.add_paragraph(style='Normal')
        p.paragraph_format.space_before = Pt(6)
        p.paragraph_format.space_after = Pt(4)
        r = p.add_run(ln[2:-2])
        r.bold = True
    else:
        p = doc.add_paragraph(style='Normal')
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        p.paragraph_format.first_line_indent = Pt(24)
        p.paragraph_format.space_after = Pt(8)
        append_formatted_text(p, ln)
    i += 1

doc.save(str(docx_path))
check = docx.Document(str(docx_path))
print('Saved docx paragraphs:', len(check.paragraphs), 'tables:', len(check.tables))
