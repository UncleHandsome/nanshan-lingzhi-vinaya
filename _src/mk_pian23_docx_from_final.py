# -*- coding: utf-8 -*-
"""重出行事鈔資持記第2、3篇 Word（白話對照本）；資料直接取自 定稿。

原文：定稿/xingshichao.jsonl（鈔文）、定稿/zhichi.jsonl（記文）
對位：定稿/對位結果_20261125/pairs_v2_index.json（第02篇、第03篇 units）
輸出：合編本_第2第3篇_重出_20261201/四分律行事鈔資持記合編_第2篇集僧通局.docx
      同 第3篇足數眾相.docx
"""
import importlib.util
import io
import json
import os
import re

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
spec = importlib.util.spec_from_file_location('docx23', os.path.join(B, '_src', 'mk_pian23_docx.py'))
M = importlib.util.module_from_spec(spec)
spec.loader.exec_module(M)

IDX = json.load(io.open(os.path.join(B, '定稿', '對位結果_20261125', 'pairs_v2_index.json'),
                        encoding='utf-8'))
XS = {str(json.loads(l)['key']): json.loads(l)
      for l in io.open(os.path.join(B, '定稿', 'xingshichao.jsonl'), encoding='utf-8')}
ZC = {str(json.loads(l)['key']): json.loads(l)
      for l in io.open(os.path.join(B, '定稿', 'zhichi.jsonl'), encoding='utf-8')}
OUT = os.path.join(B, '合編本_第2第3篇_重出_20261201')

LABEL_RE = re.compile(r'^(?:\s*【[^】]+】\s*)+')
CHAPTERS = [
    dict(scope='第02篇', title='第2篇\u3000集僧通局', name='集僧通局篇',
         fname='四分律行事鈔資持記合編_第2篇集僧通局.docx'),
    dict(scope='第03篇', title='第3篇\u3000足數眾相', name='足數眾相篇',
         fname='四分律行事鈔資持記合編_第3篇足數眾相.docx'),
]


def clean(s):
    return LABEL_RE.sub('', (s or '').strip())


def title_page(doc, title):
    M.para(doc, '', size=12, after=0)
    M.para(doc, '四分律行事鈔資持記合編', size=24, color=M.C_TITLE, bold=True,
           align=M.WD_ALIGN_PARAGRAPH.CENTER, before=76, after=4)
    M.para(doc, '白話對照本', size=16, color=M.C_ACCENT, bold=True,
           align=M.WD_ALIGN_PARAGRAPH.CENTER, after=8)
    M.para(doc, '', size=12, after=0)
    M.para(doc, title, size=15, color=M.C_SRC, bold=True,
           align=M.WD_ALIGN_PARAGRAPH.CENTER, after=3)
    M.para(doc, '南山三大部・句級合編\u3000唐·道宣律師\u3000撰／述\u3000宋·元照律師\u3000撰記',
           size=10.5, color=M.C_GRAY, align=M.WD_ALIGN_PARAGRAPH.CENTER, after=2)
    M.para(doc, '標楷體 14pt‧依 2026-12-01 定稿重出', size=9.5,
           color=M.C_GRAY, align=M.WD_ALIGN_PARAGRAPH.CENTER, after=0)
    doc.add_page_break()


def add_pair(doc, label, src, tr, note=''):
    """label: 鈔文／記文；src 原文；tr 白話；note 補註。"""
    color = M.C_CAO if label == '鈔文' else M.C_JI
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.space_before = M.Pt(1)
    pf.space_after = M.Pt(1)
    r = p.add_run('【%s】' % label)
    M.set_font(r, 10.5, color, True)
    r2 = p.add_run(src)
    M.set_font(r2, 14, M.C_SRC)
    tr = clean(tr)
    if tr:
        for i, seg in enumerate(re.split(r'\n+', tr)):
            M.para(doc, seg, size=14, color=M.C_INK, after=(4 if i == 0 else 2))
    else:
        M.para(doc, '（本段尚無白話）', size=10.5, color=M.C_GRAY)
    note = (note or '').strip()
    if note:
        p = doc.add_paragraph()
        pf = p.paragraph_format
        pf.space_before = M.Pt(2)
        pf.space_after = M.Pt(6)
        r = p.add_run('補註：')
        M.set_font(r, 9.5, M.C_ACCENT, True)
        r2 = p.add_run(note)
        M.set_font(r2, 10, M.C_DICT)


def build(ch):
    doc = M.new_doc()
    title_page(doc, ch['title'])
    M.para(doc, ch['name'], size=12.5, color=M.C_SRC, bold=True, after=6)
    seen_ji = set()
    for u in IDX['units'][ch['scope']]:
        note = (u.get('note') or '').strip()
        for code in u.get('chao') or []:
            base, _, sidx = str(code).rpartition('-')
            r = XS.get(base)
            if not r:
                continue
            sl = r.get('segments') or []
            si = int(sidx) - 1 if sidx.isdigit() else 0
            if si < len(sl):
                s = sl[si]
                src = s.get('display_source') or s.get('source') or ''
                tr = s.get('translation') or ''
                add_pair(doc, '鈔文', src, tr, s.get('note') or '')
            else:
                add_pair(doc, '鈔文', r.get('source') or '', r.get('translation') or '',
                         r.get('note') or '')
        for j in u.get('ji') or []:
            k = str(j)
            if k in seen_ji:
                continue
            r = ZC.get(k)
            if not r:
                continue
            seen_ji.add(k)
            add_pair(doc, '記文', r.get('source') or '', r.get('translation') or '',
                     r.get('note') or '')
        if note:
            M.para(doc, '（%s）' % note, size=9.5, color=M.C_GRAY, after=4)
    os.makedirs(OUT, exist_ok=True)
    path = os.path.join(OUT, ch['fname'])
    doc.save(path)
    print('→', path, os.path.getsize(path), 'bytes')


if __name__ == '__main__':
    for ch in CHAPTERS:
        build(ch)
