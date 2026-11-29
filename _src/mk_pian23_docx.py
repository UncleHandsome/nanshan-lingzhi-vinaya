# -*- coding: utf-8 -*-
"""行事鈔資持記 第02、03篇 Word（白話對照本，含小辭典直接放該段下面）。

資料：
  對位：行事鈔資持記_原文重編材料_第02_03篇_20261129/對位_第0X篇.json
  原文：同資料夾 材料對照.json
  白話＋小辭典：行事鈔資持記_翻譯材料_第02_03篇_20261129/new2.txt（篇2）、new3.txt（篇3）
"""
import io
import json
import os
import re

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MAT = os.path.join(B, '行事鈔資持記_原文重編材料_第02_03篇_20261129', '材料對照.json')
SRC = os.path.join(B, '行事鈔資持記_原文重編材料_第02_03篇_20261129')
TRD = os.path.join(B, '行事鈔資持記_翻譯材料_第02_03篇_20261129')
OUT = os.path.join(B, '合編本_第2第3篇_重出_20261129')

HEAD_RE = re.compile(r'^(\d+\s*)?釋[\u4e00-\u9fff]{1,8}篇(?:\([^)]*\))?\s*釋[\u4e00-\u9fff]{1,8}篇\s*')
LABEL_RE = re.compile(r'^\s*(?:【[^】]+】\s*)+')

FONT = 'DFKai-SB'
C_INK = RGBColor(0x1F, 0x1B, 0x16)
C_SRC = RGBColor(0x6B, 0x5B, 0x4A)
C_CAO = RGBColor(0x7A, 0x5C, 0x3E)
C_JI = RGBColor(0x3F, 0x6F, 0x8F)
C_TITLE = RGBColor(0x3C, 0x2A, 0x1A)
C_ACCENT = RGBColor(0x8B, 0x5E, 0x3C)
C_GRAY = RGBColor(0x66, 0x66, 0x66)
C_DICT = RGBColor(0x55, 0x4A, 0x40)

CHAPTERS = [
    dict(no=2, title='第2篇\u3000集僧通局', name='集僧通局篇', trf='new2.txt',
         align='對位_第02篇.json'),
    dict(no=3, title='第3篇\u3000足數眾相', name='足數眾相篇', trf='new3.txt',
         align='對位_第03篇.json'),
]


def load_jsonl(p):
    rows = []
    for line in io.open(p, encoding='utf-8'):
        line = line.strip().rstrip(',')
        if not line.startswith('{'):
            continue
        try:
            r = json.loads(line)
        except Exception:
            continue
        if 'key' in r:
            rows.append(r)
    return rows


def set_font(run, size, color, bold=False, eastasia=FONT):
    run.font.name = eastasia
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.color.rgb = color
    rPr = run._element.get_or_add_rPr()
    rFonts = rPr.find(qn('w:rFonts'))
    if rFonts is None:
        rFonts = rPr.makeelement(qn('w:rFonts'), {})
        rPr.insert(0, rFonts)
    rFonts.set(qn('w:eastAsia'), eastasia)


def new_doc():
    doc = Document()
    st = doc.styles['Normal']
    st.font.name = FONT
    st.font.size = Pt(14)
    rPr = st.element.get_or_add_rPr()
    rFonts = rPr.find(qn('w:rFonts'))
    if rFonts is None:
        rFonts = rPr.makeelement(qn('w:rFonts'), {})
        rPr.insert(0, rFonts)
    rFonts.set(qn('w:eastAsia'), FONT)
    pf = st.paragraph_format
    pf.space_before = Pt(0)
    pf.space_after = Pt(2)
    pf.line_spacing = 1.06
    s = doc.sections[0]
    s.page_width = Cm(21.0)
    s.page_height = Cm(29.7)
    s.left_margin = Cm(1.5)
    s.right_margin = Cm(1.5)
    s.top_margin = Cm(1.5)
    s.bottom_margin = Cm(1.4)
    return doc


def para(doc, text='', size=14, color=C_INK, bold=False, align=None,
         before=0, after=2, indent=None, eastasia=FONT):
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.space_before = Pt(before)
    pf.space_after = Pt(after)
    if align is not None:
        p.alignment = align
    if indent is not None:
        pf.left_indent = Cm(indent)
    if text:
        r = p.add_run(text)
        set_font(r, size, color, bold, eastasia)
    return p


def pick_translations(entries):
    by = {}
    for e in entries:
        by.setdefault(e['key'], []).append(e)
    out = {}
    for k, lst in by.items():
        ok = [e for e in lst if e.get('status') == 'ok' and (e.get('translation') or '').strip()]
        out[k] = ok[-1] if ok else lst[-1]
    return out


def add_title_page(doc, ch):
    para(doc, '', size=12, after=0)
    para(doc, '四分律行事鈔資持記合編', size=24, color=C_TITLE, bold=True,
         align=WD_ALIGN_PARAGRAPH.CENTER, before=76, after=4)
    para(doc, '白話對照本', size=16, color=C_ACCENT, bold=True,
         align=WD_ALIGN_PARAGRAPH.CENTER, after=8)
    para(doc, '', size=12, after=0)
    para(doc, ch['title'], size=15, color=C_SRC, bold=True,
         align=WD_ALIGN_PARAGRAPH.CENTER, after=3)
    para(doc, '南山三大部・句級合編\u3000唐·道宣律師\u3000撰／述', size=10.5,
         color=C_GRAY, align=WD_ALIGN_PARAGRAPH.CENTER, after=2)
    para(doc, '標楷體 14pt‧依 2026-11-29 對位與新譯重出', size=9.5,
         color=C_GRAY, align=WD_ALIGN_PARAGRAPH.CENTER, after=0)
    doc.add_page_break()


def add_section(doc, kind, src, entry):
    """kind: '鈔' or '記'；src 原文；entry 譯文（含 glossary）。"""
    label = '【鈔文】' if kind == '鈔' else '【記文】'
    color = C_CAO if kind == '鈔' else C_JI
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.space_before = Pt(1)
    pf.space_after = Pt(1)
    r = p.add_run(label)
    set_font(r, 10.5, color, True)
    r2 = p.add_run(src)
    set_font(r2, 14, C_SRC)

    tr = LABEL_RE.sub('', (entry.get('translation') or '').strip())
    if tr:
        for i, seg in enumerate(re.split(r'\n+', tr)):
            para(doc, seg, size=14, color=C_INK, after=(4 if i == 0 else 2))
    else:
        note = (entry.get('note') or '').strip()
        note = note if len(note) <= 220 else note[:220] + '…'
        seg = doc.add_paragraph()
        pf = seg.paragraph_format
        pf.space_before = Pt(0)
        pf.space_after = Pt(3)
        r = seg.add_run('（存疑待查，暫未定稿）' + (('：' + note) if note else ''))
        set_font(r, 10.5, C_GRAY)

    gl = entry.get('glossary') or []
    gl = [g for g in gl if (g.get('term') or '').strip() and (g.get('desc') or '').strip()]
    if gl:
        p = doc.add_paragraph()
        pf = p.paragraph_format
        pf.space_before = Pt(2)
        pf.space_after = Pt(6)
        pf.left_indent = Cm(0.45)
        r = p.add_run('小辭典：')
        set_font(r, 9.5, C_ACCENT, True)
        for gi, g in enumerate(gl):
            if gi:
                p.add_run().add_break()
            r1 = p.add_run(g['term'].strip())
            set_font(r1, 10, C_ACCENT, True)
            r2 = p.add_run('——' + g['desc'].strip())
            set_font(r2, 10, C_DICT)


def build_chapter(ch, mat):
    doc = new_doc()
    add_title_page(doc, ch)
    para(doc, ch['title'], size=16, color=C_ACCENT, bold=True, after=3)
    para(doc, ch['name'], size=12.5, color=C_SRC, bold=True, before=8, after=3)

    ch_data = [c for c in mat['chapters'] if c['no'] == ch['no']][0]
    cmap = {r['key']: r['source'] for r in ch_data['chao']}
    jmap = {u['p']: u for u in ch_data['ji']}
    align = json.load(io.open(os.path.join(SRC, ch['align']), encoding='utf-8'))
    trans = pick_translations(load_jsonl(os.path.join(TRD, ch['trf'])))

    first = ch_data['ji'][0]
    m = HEAD_RE.match(first.get('full') or '')
    head = m.group(0).strip() if m else ''
    if head:
        para(doc, '（篇首科文，不譯）' + head, size=10, color=C_GRAY, after=4)

    n_sec = 0
    n_dict = 0
    n_missing = 0
    for u in align['units']:
        for k in u['chao']:
            add_section(doc, '鈔', cmap[k], trans.get('鈔' + k, {}))
            n_sec += 1
            if trans.get('鈔' + k, {}).get('glossary'):
                n_dict += 1
            if not (trans.get('鈔' + k, {}).get('translation') or '').strip():
                n_missing += 1
        for p in u['ji']:
            add_section(doc, '記', jmap[p]['source'], trans.get('P' + p, {}))
            n_sec += 1
            if trans.get('P' + p, {}).get('glossary'):
                n_dict += 1
            if not (trans.get('P' + p, {}).get('translation') or '').strip():
                n_missing += 1
    return doc, n_sec, n_dict, n_missing


def main():
    if not os.path.isdir(OUT):
        os.makedirs(OUT)
    mat = json.load(io.open(MAT, encoding='utf-8'))
    for ch in CHAPTERS:
        doc, n_sec, n_dict, n_missing = build_chapter(ch, mat)
        fname = '四分律行事鈔資持記合編_%s.docx' % ch['title'].replace('\u3000', '')
        path = os.path.join(OUT, fname)
        doc.save(path)
        print(fname, 'paragraphs', len(doc.paragraphs), 'sections', n_sec,
              'with_dict', n_dict, 'missing_tr', n_missing)


if __name__ == '__main__':
    main()
