# -*- coding: utf-8 -*-
"""合編本（四分律行事鈔資持記・句級合編）→ 白話對照本 Word／PDF。

資料來源：`docs/hebian/<卷>.html`（由 定稿＋對位結果_20261125 生成，含【鈔文】／【記文】與白話）。
輸出到與六書相同的四個資料夾，檔名：
  四分律行事鈔資持記合編_<卷>_白話對照本_單欄.docx／pdf（雙欄同）

2026-12-20 排版體例根源改造：沿用 export_kaiti_books 的凡例、目錄（含頁碼）、
PDF 書籤、STYLEREF 動態頁眉（顯示當前篇名）、白話左邊線／縮排、篇另起新頁、
末頁寡行微調與版權頁。

用法：
  python -X utf8 _src/export_hebian_books.py                 # 全部 12 卷、兩種版面
  python -X utf8 _src/export_hebian_books.py --vol 卷上之一 --layout double --no-pdf
"""
import argparse
import glob
import html as H
import io
import json
import os
import re
import shutil
import subprocess
import uuid
from concurrent.futures import ThreadPoolExecutor

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Cm, Pt, RGBColor

import export_kaiti_books as EK

B = EK.B
OUT = EK.OUT
HB_DIR = os.path.join(B, 'docs', 'hebian')
TITLE = '四分律行事鈔資持記合編'
SERIES = '南山三大部・句級合編'
VOLS = ['卷上之一', '卷上之二', '卷上之三', '卷上之四',
        '卷中之一', '卷中之二', '卷中之三', '卷中之四',
        '卷下之一', '卷下之二', '卷下之三', '卷下之四']

NOTE_LABEL_COLOR = RGBColor(0x8B, 0x5E, 0x3C)
NOTE_COLOR = RGBColor(0x6B, 0x5B, 0x4A)


def _txt(s):
    s = s.replace('<br />', '\n').replace('<br/>', '\n').replace('<br>', '\n')
    s = re.sub(r'<[^>]+>', '', s)
    return H.unescape(s).strip()


# 新版 docs/hebian：p001..p035 章節頁（h2.sec + div.pair c/j）
PAIR_RE = re.compile(
    r'<div class="pair ([cj])[^"]*"[^>]*><div class="(?:o|o2)[^"]*">(.*?)</div>'
    r'<div class="t">(.*?)</div></div>', re.S)
# 同一段 pair 的 id 出現在開頭標籤；用來逐段判定所屬卷別，
# 不再用「整篇章節多數決」（同一章可能跨卷，舊做法會讓卷中之四／卷下之四變空檔）。
PAIR_ID_RE = re.compile(r'id="u([cj])-([^"]+)"')
NAV = json.load(io.open(os.path.join(B, 'docs', 'nav.json'), encoding='utf-8'))
HB_NAV = next(b for b in NAV['books'] if b.get('out') == 'hebian')
VOLS = ['卷上之一', '卷上之二', '卷上之三', '卷上之四',
        '卷中之一', '卷中之二', '卷中之三', '卷中之四',
        '卷下之一', '卷下之二', '卷下之三', '卷下之四']


def _rows_chunks():
    out = {}
    for bid in ('xingshichao', 'zhichi'):
        d = {}
        for line in io.open(os.path.join(B, '定稿', bid + '.jsonl'), encoding='utf-8'):
            r = json.loads(line)
            d[str(r['key'])] = r.get('chunk') or ''
        out[bid] = d
    return out


def _norm_zc(ch):
    m = re.match(r'^\d+[a-z]?_(上|中|下)([一二三四])', ch or '')
    if m:
        return '卷%s之%s' % (m.group(1), m.group(2))
    return ch if ch in VOLS else None


def _lookup_key(table, rest):
    key = re.sub(r'-h$', '', rest or '')
    if key in table:
        return key
    mm = re.match(r'^(.*)-\d+$', key)
    while mm:
        key = mm.group(1)
        if key in table:
            return key
        mm = re.match(r'^(.*)-\d+$', key)
    return None


def _pair_vol(side, rest, chunks):
    """逐段判定卷別：鈔文看行事鈔 chunk，記文看資持記 chunk。"""
    table = chunks['xingshichao' if side == 'c' else 'zhichi']
    key = _lookup_key(table, rest)
    if not key:
        return None
    ch = table.get(key, '')
    if side == 'c':
        if ch == '卷首':
            return '卷上之一'
        return ch if ch in VOLS else _norm_zc(ch)
    return _norm_zc(ch)


def _norm_pages(pages):
    """--page 可用 p2／p002／卷上之一__p2，統一轉成 nav 的 p002。"""
    out = set()
    for p in (pages or []):
        m = re.search(r'(?:__)?p0*(\d+)$', p)
        if m:
            out.add('p%03d' % int(m.group(1)))
        else:
            out.add(p)
    return out


def load_vol(vol, pages=None):
    items = []
    chunks = _rows_chunks()
    want = _norm_pages(pages)
    for cid, label, stem in HB_NAV['chapters']:
        if want and stem not in want:
            continue
        t = io.open(os.path.join(HB_DIR, stem + '.html'), encoding='utf-8').read()
        added = False
        for m in PAIR_RE.finditer(t):
            idm = PAIR_ID_RE.search(t, m.start(), m.start() + 300)
            if not idm:
                continue
            side, rest = idm.group(1), idm.group(2)
            if _pair_vol(side, rest, chunks) != vol:
                continue
            if not added:
                items.append(('h', label))
                added = True
            body = _txt(m.group(2))
            mm = re.match(r'^【([^】]+)】(.*)$', body, re.S)
            if mm:
                lab, src = mm.group(1), mm.group(2).strip()
            else:
                lab = '鈔文' if side == 'c' else '記文'
                src = body
            items.append(('p', lab, src, _txt(m.group(3)), ''))
    pairs = sum(1 for it in items if it[0] == 'p')
    if not pairs:
        raise RuntimeError('合編卷別 %s 沒有任何段落，拒絕產生空檔' % vol)
    return items


def _heading(doc, text, first=False):
    return EK._heading_par(doc, text, 1, first=first, page_break=(not first))


def _chapter(doc, text, page_break=True):
    p = doc.add_paragraph(style='Heading 2')
    pf = p.paragraph_format
    pf.space_before = Pt(4)
    pf.space_after = Pt(2)
    pf.keep_with_next = True
    pf.line_spacing = 1.0
    if page_break:
        pf.page_break_before = True
    EK.set_run(p.add_run(text), 12.5, True, RGBColor(0x6B, 0x5B, 0x4A))
    return p


def _note_lines(note):
    return [x.strip() for x in (note or '').split('\n') if x.strip()]


def _single_body(doc, items):
    first_chapter = True
    for it in items:
        if it[0] == 'h':
            _chapter(doc, it[1], page_break=(not first_chapter))
            first_chapter = False
            continue
        _h, label, src, tr, note = it
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.LEFT
        p.paragraph_format.space_before = Pt(1)
        p.paragraph_format.space_after = Pt(0)
        p.paragraph_format.line_spacing = 1.0
        EK.set_run(p.add_run('【%s】' % label), EK.LABEL_PT, True,
                   EK.LABEL_COLORS.get(label, EK.SRC_COLOR))
        EK.set_run(p.add_run(src), EK.BODY_PT, False, EK.SRC_COLOR)
        if tr:
            p2 = doc.add_paragraph()
            p2.alignment = WD_ALIGN_PARAGRAPH.LEFT
            p2.paragraph_format.left_indent = Cm(0.35)
            p2.paragraph_format.space_before = Pt(0)
            p2.paragraph_format.space_after = Pt(3)
            p2.paragraph_format.line_spacing = 1.0
            EK.left_border(p2)
            EK.set_run(p2.add_run(tr), EK.TR_PT, False, EK.TR_COLOR)
        if note:
            p3 = doc.add_paragraph()
            p3.alignment = WD_ALIGN_PARAGRAPH.LEFT
            p3.paragraph_format.left_indent = Cm(0.45)
            p3.paragraph_format.space_before = Pt(1)
            p3.paragraph_format.space_after = Pt(5)
            p3.paragraph_format.line_spacing = 1.0
            EK.set_run(p3.add_run('補註：'), 9.5, True, NOTE_LABEL_COLOR)
            for li, line in enumerate(_note_lines(note)):
                if li:
                    p3.add_run().add_break()
                EK.set_run(p3.add_run(line), 10, False, NOTE_COLOR)


def _flush_two_col(doc, pairs):
    if not pairs:
        return
    # 與網站同源字數計算：本區塊一條固定中線（Clamp 36~42%）
    LW, RW = EK.auto_col_cm([(EK.clean(src or ''), EK.clean(tr or ''))
                             for _lab, src, tr, _note in pairs])
    tbl = doc.add_table(rows=0, cols=2)
    tbl.autofit = False
    for i, w in enumerate((LW, RW)):
        tbl.columns[i].width = Cm(w)
    for label, src, tr, note in pairs:
        if EK.is_diagram(src, tr):
            # 框圖：跨兩欄全寬合併一列，避免擠在 6.84cm 窄欄折行錯亂
            row = tbl.add_row()
            EK.no_row_split(row)
            cell = row.cells[0].merge(row.cells[1])
            cell.width = Cm(18.0)
            first = True
            if label:
                lp = EK._cell_para(cell, first, gap=0)
                first = False
                lp.paragraph_format.line_spacing = 1.0
                EK.set_run(lp.add_run('【%s】' % label), EK.LABEL_PT, True,
                           EK.LABEL_COLORS.get(label, EK.SRC_COLOR))
            for line in [x for x in (src or '').split('\n') if x.strip()]:
                p = EK._cell_para(cell, first, gap=0)
                first = False
                p.paragraph_format.line_spacing = 1.0
                EK.set_run(p.add_run(line), 9, False, EK.SRC_COLOR)
            for line in [x for x in (tr or '').split('\n') if x.strip()]:
                p = EK._cell_para(cell, False, gap=0)
                p.paragraph_format.left_indent = Cm(0.3)
                p.paragraph_format.line_spacing = 1.0
                EK.set_run(p.add_run(line), 9, False, EK.TR_COLOR)
            EK._cell_bottom_border(cell)
            continue
        row = tbl.add_row()
        EK.no_row_split(row)
        left, right = row.cells[0], row.cells[1]
        left.width = Cm(LW); right.width = Cm(RW)
        first_l = first_r = True
        p = EK._cell_para(left, first_l)
        EK.set_run(p.add_run('【%s】' % label), EK.LABEL_PT, True,
                   EK.LABEL_COLORS.get(label, EK.SRC_COLOR))
        EK.set_run(p.add_run(src), EK.BODY_PT, False, EK.SRC_COLOR)
        if tr:
            p2 = EK._cell_para(right, first_r)
            p2.paragraph_format.left_indent = Cm(0.1)
            EK.set_run(p2.add_run(tr), EK.TR_PT, False, EK.TR_COLOR)
            EK._cell_left_border(right)
        if note:
            p3 = EK._cell_para(right, False)
            p3.paragraph_format.left_indent = Cm(0.15)
            p3.paragraph_format.space_before = Pt(1)
            p3.paragraph_format.space_after = Pt(2)
            EK.set_run(p3.add_run('補註：'), 9, True, NOTE_LABEL_COLOR)
            for li, line in enumerate(_note_lines(note)):
                if li:
                    p3.add_run().add_break()
                EK.set_run(p3.add_run(line), 9.5, False, NOTE_COLOR)
        EK._cell_bottom_border(left)
        EK._cell_bottom_border(right)


def _two_col_body(doc, items):
    cur = []
    first_chapter = True
    for it in items:
        if it[0] == 'h':
            _flush_two_col(doc, cur)
            cur = []
            _chapter(doc, it[1], page_break=(not first_chapter))
            first_chapter = False
        else:
            cur.append((it[1], it[2], it[3], it[4]))
    _flush_two_col(doc, cur)


def _entries(items, label):
    entries = [(label, 1)]
    for it in items:
        if it[0] == 'h':
            entries.append((it[1], 2))
    return entries


def _build_doc(label, items, two, pages, booklet=None):
    EK.set_layout_fonts(two)
    doc = Document()
    EK.setup_styles(doc)
    EK.page_setup(doc)
    # 首頁＝封面＋本冊目錄（同一頁，重新設計）
    EK.add_title(doc, TITLE, SERIES, label, '唐·道宣律師　撰／宋·元照律師　述',
                 booklet=booklet, ver_line=EK.version_line(two))
    entries = _entries(items, label)
    EK.add_toc(doc, entries, pages)
    # 正文
    doc.add_section(WD_SECTION.NEW_PAGE)
    _heading(doc, label, first=True)
    if two:
        _two_col_body(doc, items)
    else:
        _single_body(doc, items)
    layout = '雙欄' if two else '單欄'
    EK.add_colophon(doc, TITLE, SERIES, '唐·道宣律師　撰／宋·元照律師　述', layout)
    return doc, entries


def _setup_headers(doc, label, placeholder):
    for si, section in enumerate(doc.sections):
        if si == 0:
            EK.header_footer(section, TITLE, label, cover=True)  # 封面＋本冊目錄同頁
        else:
            EK.header_footer(section, TITLE, label, kind='body', placeholder=placeholder)


def build(vol, two, do_pdf=True, pages=None, label=None, outdir=None, booklet=None):
    label = label or vol
    items = load_vol(vol, pages)
    layout = '雙欄' if two else '單欄'
    ddir, pdir = OUT[layout]
    if outdir:
        ddir = pdir = outdir
    os.makedirs(ddir, exist_ok=True); os.makedirs(pdir, exist_ok=True)
    slug = label.replace('　', '').replace('・', '_').replace(' ', '')
    if outdir:
        base = '%s_%s' % (TITLE, slug)
    elif booklet:
        base = '%s_第%02d冊_%s_白話對照本_%s' % (TITLE, booklet, slug, layout)
    else:
        base = '%s_%s_白話對照本_%s' % (TITLE, slug, layout)
    docx = os.path.join(ddir, base + '.docx')
    pdf = os.path.join(pdir, base + '.pdf')
    entries0 = _entries(items, label)
    placeholder = entries0[1][0] if len(entries0) > 1 else label

    if not do_pdf:
        doc, entries = _build_doc(label, items, two, {}, booklet=booklet)
        _setup_headers(doc, label, placeholder)
        doc.save(docx)
        return docx, None, 'docx-only'

    tmpdir = os.path.join(os.environ.get('TEMP', r'C:\Temp'),
                          'lo_hb2_' + uuid.uuid4().hex[:8])
    os.makedirs(tmpdir, exist_ok=True)
    tight = False
    pages_map = {}
    for attempt in range(3):
        doc1, entries = _build_doc(label, items, two, {}, booklet=booklet)
        _setup_headers(doc1, label, placeholder)
        p1docx = os.path.join(tmpdir, 'p1.docx')
        p1pdf = os.path.join(tmpdir, 'p1.pdf')
        doc1.save(p1docx)
        if not EK._convert_pdf(p1docx, p1pdf):
            shutil.rmtree(tmpdir, ignore_errors=True)
            return docx, None, 'pdf-fail'
        outline, _n = EK._outline_pages(p1pdf)
        pages_map = EK._map_pages(outline, entries)
        try:
            from pypdf import PdfReader
            rr = PdfReader(p1pdf)
            body_last = rr.pages[-2] if len(rr.pages) >= 2 else rr.pages[-1]
            nchar = len((body_last.extract_text() or '').strip())
        except Exception:
            nchar = 9999
        if nchar < 110 and not tight and attempt < 2:
            tight = True
            continue
        break
    for fix in range(2):
        doc2, entries = _build_doc(label, items, two, pages_map, booklet=booklet)
        _setup_headers(doc2, label, placeholder)
        doc2.save(docx)
        if not EK._convert_pdf(docx, pdf):
            shutil.rmtree(tmpdir, ignore_errors=True)
            return docx, None, 'pdf-fail'
        outline2, _n = EK._outline_pages(pdf)
        pages2 = EK._map_pages(outline2, entries)
        if pages2 == pages_map:
            break
        pages_map = pages2
    shutil.rmtree(tmpdir, ignore_errors=True)
    return docx, pdf, 'ok'


def main():
    from canonical_guard import validate_all
    if not validate_all():
        raise SystemExit('定稿守門失敗，拒絕產生合編 Word/PDF')

    ap = argparse.ArgumentParser()
    ap.add_argument('--vol', default='')
    ap.add_argument('--layout', choices=('single', 'double'), default='')
    ap.add_argument('--no-pdf', action='store_true')
    ap.add_argument('--page', action='append', default=[], help='只輸出指定篇頁，可重複，如 卷上之一__p2')
    ap.add_argument('--label', default='', help='篇頁標題（預設同卷名），如 卷上之一・第2篇 集僧通局')
    ap.add_argument('--outdir', default='', help='輸出到指定資料夾（不放入正式對照本系列）')
    a = ap.parse_args()
    if a.page:
        vols = sorted({p.split('__p')[0] for p in a.page})
        for vol in vols:
            pages = [p for p in a.page if p.startswith(vol + '__p')]
            layouts = (False,) if a.layout == 'single' else ((True,) if a.layout == 'double' else (False, True))
            for two in layouts:
                print('build hebian', vol, pages, '雙欄' if two else '單欄', flush=True)
                docx, pdf, st = build(vol, two, not a.no_pdf, pages, a.label or None, a.outdir or None)
                print('->', docx, pdf or 'PDF FAIL', st, flush=True)
        return
    tasks = []
    for no, vol in enumerate(VOLS, 1):  # 合編一書，12 卷各自從第 01 冊起
        if a.vol and vol != a.vol:
            continue
        for two in (False, True):
            if a.layout == 'single' and two:
                continue
            if a.layout == 'double' and not two:
                continue
            tasks.append((vol, two, no))
    # 加速：分單欄／雙欄兩批並行，同批字級全域量固定、各轉換獨立 LO profile
    workers = max(1, min(6, int(os.environ.get('PDF_WORKERS', '4'))))
    for two in (False, True):
        grp = [t for t in tasks if t[1] == two]
        if not grp:
            continue
        EK.set_layout_fonts(two)

        def _one(t):
            vol, _two, no = t
            print('build hebian', vol, '第%02d冊' % no, '雙欄' if _two else '單欄', flush=True)
            docx, pdf, st = build(vol, _two, not a.no_pdf, booklet=no)
            print('->', docx, pdf or 'PDF FAIL', st, flush=True)
            return st

        with ThreadPoolExecutor(max_workers=workers) as ex:
            for st in ex.map(_one, grp):
                if st == 'pdf-fail':
                    raise SystemExit('PDF 轉換失敗，中止')


if __name__ == '__main__':
    main()
