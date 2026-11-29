# -*- coding: utf-8 -*-
"""用 xz233.txt（審核校閱後的最終回覆）重出第2、3篇 Word：
每段＝【鈔文】/【記文】原文 → 白話 → **補註**（有才加）。
版面沿用 mk_pian23_docx.py（標楷體 14pt、A4）。
"""
import importlib.util
import io
import json
import os
import re

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
spec = importlib.util.spec_from_file_location('docx23', os.path.join(B, '_src', 'mk_pian23_docx.py'))
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)

TR = os.path.join(B, '行事鈔資持記_翻譯材料_卷首_第03篇_20261129', 'xz233.txt')
NOTE_RE = re.compile(r'^\s*\*\*補註\*\*\s*[:：]\s*', re.M)


def parse(path):
    t = io.open(path, encoding='utf-8').read()
    parts = re.split(r'^## (\S+)\s*$', t, flags=re.M)
    out = {}
    for i in range(1, len(parts), 2):
        key = parts[i].strip()
        body = parts[i + 1]
        note = ''
        mm = NOTE_RE.search(body)
        if mm:
            note = body[mm.end():].strip()
            body = body[:mm.start()]
        body = re.sub(r'\n{3,}', '\n\n', body).strip()
        out[key] = dict(translation=apply_fixes(clean_md(body)),
                        note=apply_fixes(clean_md(note)))
    return out


def clean_md(s):
    """去掉殘留 markdown（粗體/斜體星號、行首 >／-、行內 code 反引號）。"""
    s = (s or '').replace('**', '').replace('*', '').replace('`', '')
    lines = []
    for ln in s.split('\n'):
        ln = re.sub(r'^\s*(?:>\s*)?[-–・]?\s*', '', ln)
        lines.append(ln.rstrip())
    return '\n'.join(lines).strip()


# 校閱回饋的修訂：內部段號改自然指代、錯字
FIXES = [
    ('（鈔134後半「又前四人若據自行……」）', '（上段鈔文後半「又前四人若據自行……」）'),
    ('（鈔136）', '（上一段鈔文）'),
    ('鈔136這段鈔文', '這段鈔文'),
    ('之一一衣', '之一衣'),
    ('（見下 P208）', '（見下段「二時至」釋）'),
    ('詳見下 P212 辨明', '詳見下段「七種集法」辨明'),
    ('詳見 P213 考辨', '詳見下段「梵號」考辨'),
    ('（見下 P219）', '（見下「長打」一節）'),
    ('（鈔162）', '（下段問答）'),
    ('（見下 P305「上句明異界非別，下句言通三業四儀」）',
     '（見下段「上句明異界非別，下句言通三業四儀」）'),
    ('（見下 P307）', '（見下段）'),
    ('（P313）', '（下段）'),
    ('（P314）', '（下段）'),
    ('前文（P311）', '前文'),
    ('（見 P321）', '（見下文）'),
    ('（P321）', '（下文）'),
]


def apply_fixes(s):
    for a, b in FIXES:
        s = s.replace(a, b)
    return s


def add_section(doc, kind, src, entry):
    label = '【鈔文】' if kind == '鈔' else '【記文】'
    color = m.C_CAO if kind == '鈔' else m.C_JI
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.space_before = m.Pt(1)
    pf.space_after = m.Pt(1)
    r = p.add_run(label)
    m.set_font(r, 10.5, color, True)
    r2 = p.add_run(src)
    m.set_font(r2, 14, m.C_SRC)

    tr = (entry.get('translation') or '').strip()
    if tr:
        for i, seg in enumerate(re.split(r'\n+', tr)):
            m.para(doc, seg, size=14, color=m.C_INK, after=(4 if i == 0 else 2))
    else:
        m.para(doc, '（尚無譯文）', size=10.5, color=m.C_GRAY, after=3)

    note = (entry.get('note') or '').strip()
    if note:
        p = doc.add_paragraph()
        pf = p.paragraph_format
        pf.space_before = m.Pt(2)
        pf.space_after = m.Pt(6)
        pf.left_indent = m.Cm(0.45)
        r = p.add_run('補註：')
        m.set_font(r, 9.5, m.C_ACCENT, True)
        lines = [x.strip() for x in note.split('\n') if x.strip()]
        for li, line in enumerate(lines):
            if li:
                p.add_run().add_break()
            r = p.add_run(line)
            m.set_font(r, 10, m.C_DICT)


def build(ch, mat, trans):
    doc = m.new_doc()
    m.add_title_page(doc, ch)
    m.para(doc, ch['title'], size=16, color=m.C_ACCENT, bold=True, after=3)
    m.para(doc, ch['name'], size=12.5, color=m.C_SRC, bold=True, before=8, after=3)

    ch_data = [c for c in mat['chapters'] if c['no'] == ch['no']][0]
    cmap = {r['key']: r['source'] for r in ch_data['chao']}
    jmap = {u['p']: u for u in ch_data['ji']}
    align = json.load(io.open(os.path.join(m.SRC, ch['align']), encoding='utf-8'))

    n_sec = n_note = n_missing = 0
    for u in align['units']:
        for k in u['chao']:
            e = trans.get('鈔' + k, {})
            add_section(doc, '鈔', cmap[k], e)
            n_sec += 1
            n_note += 1 if e.get('note') else 0
            n_missing += 0 if (e.get('translation') or '').strip() else 1
        for p in u['ji']:
            e = trans.get('P' + p, {})
            add_section(doc, '記', jmap[p]['source'], e)
            n_sec += 1
            n_note += 1 if e.get('note') else 0
            n_missing += 0 if (e.get('translation') or '').strip() else 1

    fn = os.path.join(m.OUT, '四分律行事鈔資持記合編_%s.docx' % ch['title'].replace('\u3000', ''))
    try:
        doc.save(fn)
    except PermissionError:
        fn = fn[:-5] + '_校訂.docx'      # 原檔被 Word 開著時改存新檔
        doc.save(fn)
        print('（原檔被鎖定，改存 %s）' % os.path.basename(fn))
    print('%s paragraphs=%d sections=%d notes=%d missing=%d' %
          (os.path.basename(fn), len(doc.paragraphs), n_sec, n_note, n_missing))
    return fn


def main():
    if not os.path.isdir(m.OUT):
        os.makedirs(m.OUT)
    trans = parse(TR)
    mat = json.load(io.open(m.MAT, encoding='utf-8'))
    print('xz233 段數', len(trans))
    for ch in m.CHAPTERS:
        build(ch, mat, trans)


if __name__ == '__main__':
    main()
