# -*- coding: utf-8 -*-
"""黑白影印版：每冊 ≤300 頁、封面首頁、鏡像裝訂邊（奇頁左／偶頁右）。

設計取捨（2026-12-21）：
- 只做單欄：黑白影印以閱讀清晰度優先；若需要雙欄可另加。
- 分批單位：六書依「卷→chunk（分卷）」，合編依「卷→篇」，避免把一篇拆到兩冊；
  單一分卷／篇過大時才在內部按段落數切開。
- 頁數估算：借既有單欄 PDF 的頁數作比例估算（起算頁 4、末頁為版權頁）。
  影印版字級較小、無凡例目錄，實測頁數約為原版的 0.73～0.75，故用 0.75
  估算、目標 285 頁；轉出後逐一驗證 ≤300，超標即中止不產出。
- 黑白：所有字、線、標籤一律黑／灰，無棕色、藍色等彩色。
- 裝訂邊：Word 設定 mirrorMargins，內側 2.2cm、外側 1.2cm；
  實測 LibreOffice 轉 PDF 後奇頁左邊距 2.2cm、偶頁右邊距 2.2cm。
- 封面為第 1 頁（左右對稱、無頁眉頁尾）；正文自新頁起，頁碼從 1 重算。

產出：白話對照本/影印版/{PDF,DOCX}/<書名>_影印版_第NN冊.{pdf,docx}
執行：python -X utf8 _src/export_photocopy_books.py
"""
import argparse
import io
import json
import os
import re
import shutil
import subprocess
import uuid
from collections import OrderedDict

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

import export_kaiti_books as EK
import export_hebian_books as EH

B = EK.B
FONT = 'DFKai-SB'
SOFFICE = EK.SOFFICE
OUT_DIR = os.path.join(B, '白話對照本', '影印版')
PDF_DIR = os.path.join(OUT_DIR, 'PDF')
DOCX_DIR = os.path.join(OUT_DIR, 'DOCX')

MAX_PAGES = 300
TARGET_PAGES = 285
PAGE_FACTOR = 0.75   # 影印版实测页数／原单栏页数
BODY_PT = 13
TR_PT = 12
LABEL_PT = 10

INK = RGBColor(0x11, 0x11, 0x11)
GREY = RGBColor(0x44, 0x44, 0x44)
LIGHT = RGBColor(0x77, 0x77, 0x77)

# 與 expose 版一致，但不帶任何彩色
BOOKS = [(b, t, s) for b, t, s in EK.BOOKS] + [
    ('hebian', EH.TITLE, EH.SERIES)]
SHORT = {
    'xingshichao': '行事鈔', 'jieshu': '戒疏', 'yeshu': '業疏',
    'nicao': '尼鈔', 'yichao': '義鈔', 'zhichi': '資持記', 'hebian': '合編',
}
SRC_PDF = os.path.join(B, '白話對照本', '標楷_單欄_PDF')


def set_run(run, size=BODY_PT, bold=False, color=INK):
    run.font.name = FONT
    run._element.get_or_add_rPr().rFonts.set(qn('w:eastAsia'), FONT)
    run.font.size = Pt(size)
    run.bold = bold
    if color is not None:
        run.font.color.rgb = color


def left_border(par):
    pPr = par._p.get_or_add_pPr()
    pbdr = pPr.find(qn('w:pBdr'))
    if pbdr is None:
        pbdr = OxmlElement('w:pBdr')
        pPr.append(pbdr)
    left = OxmlElement('w:left')
    left.set(qn('w:val'), 'single')
    left.set(qn('w:sz'), '8')
    left.set(qn('w:space'), '4')
    left.set(qn('w:color'), '666666')
    pbdr.append(left)


def bottom_border(par, color='777777', sz='6'):
    pPr = par._p.get_or_add_pPr()
    pbdr = OxmlElement('w:pBdr')
    bt = OxmlElement('w:bottom')
    bt.set(qn('w:val'), 'single')
    bt.set(qn('w:sz'), sz)
    bt.set(qn('w:space'), '2')
    bt.set(qn('w:color'), color)
    pbdr.append(bt)
    pPr.append(pbdr)


def clear_part(part):
    ps = part.paragraphs
    for extra in list(ps)[1:]:
        extra._element.getparent().remove(extra._element)
    p0 = ps[0]
    for r in list(p0.runs):
        r._element.getparent().remove(r._element)
    for child in list(p0._element):
        if child.tag.endswith('}pPr'):
            continue
        p0._element.remove(child)


def page_field(par):
    run = par.add_run()
    f1 = OxmlElement('w:fldChar'); f1.set(qn('w:fldCharType'), 'begin')
    it = OxmlElement('w:instrText'); it.set(qn('xml:space'), 'preserve'); it.text = 'PAGE'
    f2 = OxmlElement('w:fldChar'); f2.set(qn('w:fldCharType'), 'end')
    run._r.append(f1); run._r.append(it); run._r.append(f2)
    set_run(run, 9, False, GREY)


def setup_document(doc):
    st = doc.styles['Normal']
    st.font.name = FONT
    st.element.rPr.rFonts.set(qn('w:eastAsia'), FONT)
    st.font.size = Pt(BODY_PT)
    st.paragraph_format.space_before = Pt(0)
    st.paragraph_format.space_after = Pt(0)
    st.paragraph_format.line_spacing = 1.08
    for name, size in (('Heading 1', 15), ('Heading 2', 12)):
        hs = doc.styles[name]
        hs.font.name = FONT
        hs.element.rPr.rFonts.set(qn('w:eastAsia'), FONT)
        hs.font.size = Pt(size)
        hs.font.bold = True
        hs.font.color.rgb = INK
        hs.paragraph_format.space_before = Pt(8)
        hs.paragraph_format.space_after = Pt(3)
        hs.paragraph_format.keep_with_next = True
        hs.paragraph_format.line_spacing = 1.08
    # 文件級鏡像邊界：奇頁用左邊距、偶頁用右邊距當裝訂內側
    settings = doc.settings.element
    if settings.find(qn('w:mirrorMargins')) is None:
        settings.append(OxmlElement('w:mirrorMargins'))
    s0 = doc.sections[0]
    s0.page_width = Cm(21.0); s0.page_height = Cm(29.7)
    s0.top_margin = Cm(1.3); s0.bottom_margin = Cm(1.3)
    s0.left_margin = Cm(1.5); s0.right_margin = Cm(1.5)
    clear_part(s0.header); clear_part(s0.footer)


def setup_body_section(sec, short):
    sec.page_width = Cm(21.0); sec.page_height = Cm(29.7)
    sec.top_margin = Cm(1.3); sec.bottom_margin = Cm(1.3)
    # 裝訂內側（奇頁左／偶頁右）2.2cm，外側 1.2cm
    sec.left_margin = Cm(2.2); sec.right_margin = Cm(1.2)
    sec.header_distance = Cm(0.7); sec.footer_distance = Cm(0.7)
    # 頁碼從 1 起算（封面不計）
    sectPr = sec._sectPr
    pg = sectPr.find(qn('w:pgNumType'))
    if pg is None:
        pg = OxmlElement('w:pgNumType'); sectPr.append(pg)
    pg.set(qn('w:start'), '1')
    sec.header.is_linked_to_previous = False
    sec.footer.is_linked_to_previous = False
    clear_part(sec.header); clear_part(sec.footer)
    hp = sec.header.paragraphs[0]
    hp.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    set_run(hp.add_run(short + '　'), 8, False, GREY)
    bottom_border(hp)
    fp = sec.footer.paragraphs[0]
    fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
    page_field(fp)


def add_cover(doc, title, series, short, vol, booklet, local_no, local_total, span):
    p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(90)
    set_run(p.add_run(title), 25, True, INK)
    p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(14)
    set_run(p.add_run('黑白影印版'), 18, True, INK)
    p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(8)
    set_run(p.add_run('影印版第 %02d 冊' % booklet), 14, True, INK)
    p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(24)
    set_run(p.add_run('%s　（本卷 %d/%d）' % (vol, local_no, local_total)), 13, False, GREY)
    p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(4)
    set_run(p.add_run(span), 11, False, GREY)
    p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(60)
    set_run(p.add_run(series), 11, False, GREY)
    p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(4)
    set_run(p.add_run('A4・單欄・黑白影印・左（奇）右（偶）裝訂邊'), 9.5, False, LIGHT)
    p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(4)
    set_run(p.add_run('本版由定稿資料自動排版，篇章重新分配，每冊不超過 300 頁。'),
            9.5, False, LIGHT)


def add_heading(doc, text, level=1):
    p = doc.add_paragraph(style='Heading %d' % level)
    if level == 1:
        set_run(p.add_run(text), 15, True, INK)
        bottom_border(p)
    else:
        set_run(p.add_run(text), 12, True, INK)
    return p


def add_par(doc, label, src, tr, note=''):
    for i, line in enumerate((src or '').split('\n')):
        if not line.strip():
            continue
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.LEFT
        p.paragraph_format.space_before = Pt(1 if i == 0 else 0)
        p.paragraph_format.space_after = Pt(0)
        p.paragraph_format.line_spacing = 1.08
        if i == 0 and label:
            set_run(p.add_run('【%s】' % label), LABEL_PT, True, INK)
        set_run(p.add_run(line), BODY_PT, False, INK)
    for i, line in enumerate((tr or '').split('\n')):
        if not line.strip():
            continue
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.LEFT
        p.paragraph_format.left_indent = Cm(0.35)
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(3 if i == len((tr or '').split('\n')) - 1 else 0)
        p.paragraph_format.line_spacing = 1.08
        left_border(p)
        set_run(p.add_run(line), TR_PT, False, GREY)
    for line in [x.strip() for x in (note or '').split('\n') if x.strip()]:
        p = doc.add_paragraph()
        p.paragraph_format.left_indent = Cm(0.35)
        p.paragraph_format.space_before = Pt(1)
        p.paragraph_format.space_after = Pt(4)
        set_run(p.add_run('補註：' + line), 10, False, GREY)


def build_docx(title, series, short, vol, booklet, local_no, local_total, span, groups, is_hebian):
    doc = Document()
    setup_document(doc)
    add_cover(doc, title, series, short, vol, booklet, local_no, local_total, span)
    sec = doc.add_section(WD_SECTION.NEW_PAGE)
    setup_body_section(sec, short)
    first = True
    for heading, items in groups:
        if heading:
            add_heading(doc, heading, 2 if not first else 2)
        first = False
        for it in items:
            if is_hebian:
                # ('p', label, src, tr, note)
                add_par(doc, it[1], EK.clean(it[2]), EK.clean(it[3]), it[4])
            else:
                for lab, src, tr in EK.parts(it):
                    add_par(doc, lab, EK.clean(src), EK.clean(tr), '')
    return doc


def src_pages(book_title, vol):
    p = os.path.join(SRC_PDF, '%s_%s_白話對照本_單欄.pdf' % (book_title, vol))
    if not os.path.exists(p):
        return None
    from pypdf import PdfReader
    return len(PdfReader(p).pages)


def make_groups(book, vol, items, is_hebian):
    """items: 六書為 row list；合編為 load_vol 的 item list。回傳 [(heading,[items])]。"""
    groups = []
    if is_hebian:
        cur_head = ''
        cur = []
        for it in items:
            if it[0] == 'h':
                if cur:
                    groups.append((cur_head, cur))
                cur_head = it[1]; cur = []
            else:
                cur.append(it)
        if cur:
            groups.append((cur_head, cur))
    else:
        cur_head = None
        cur = []
        for r in items:
            ch = EK.chunk_label(r.get('chunk') or '') or vol
            if ch != cur_head:
                if cur:
                    groups.append((cur_head, cur))
                cur_head = ch; cur = []
            cur.append(r)
        if cur:
            groups.append((cur_head, cur))
    return groups


def split_oversized(groups, est):
    """單一 group 過大時，按段落比例再切（盡量不發生）。"""
    out = []
    for head, items in groups:
        e = est.get(id(items), 0)
        if e <= TARGET_PAGES:
            out.append((head, items)); continue
        n = max(2, int(e / TARGET_PAGES) + 1)
        size = (len(items) + n - 1) // n
        for i in range(0, len(items), size):
            out.append((head, items[i:i + size]))
    return out


def partition(groups, est):
    """貪心分冊：盡量整篇／整分卷不拆。"""
    out = []
    cur, cur_e = [], 0
    for g in groups:
        e = est.get(id(g[1]), 0)
        if cur and cur_e + e > TARGET_PAGES:
            out.append(cur); cur, cur_e = [], 0
        cur.append(g); cur_e += e
    if cur:
        out.append(cur)
    return out


def convert_pdf(docx_path, pdf_path):
    tmp = os.path.join(os.environ.get('TEMP', r'C:\Temp'),
                       'lo_pc_' + uuid.uuid4().hex[:8])
    os.makedirs(tmp, exist_ok=True)
    prof = 'file:///C:/Temp/lo_pc_' + uuid.uuid4().hex[:8]
    cmd = [SOFFICE, '--headless', '--norestore', '-env:UserInstallation=' + prof,
           '--convert-to', 'pdf', '--outdir', tmp, docx_path]
    try:
        subprocess.run(cmd, capture_output=True, timeout=1800)
    except subprocess.TimeoutExpired:
        return False
    src = os.path.join(tmp, os.path.splitext(os.path.basename(docx_path))[0] + '.pdf')
    ok = False
    if os.path.exists(src):
        shutil.move(src, pdf_path); ok = True
    shutil.rmtree(tmp, ignore_errors=True)
    return ok


def process_volume(book, title, series, vol, rows, is_hebian, state, only_pdf=False):
    groups = make_groups(book, vol, rows, is_hebian)
    if not groups:
        return []
    n = src_pages(title, vol)
    if not n:
        n = 4 + sum(len(ek_parts) for _h, its in groups for it in its
                    for ek_parts in ([EK.parts(it)] if not is_hebian else [[]]))
        n = max(n, 4 + len(rows) // 12)
    usable = max(1, n - 5)  # 封面/凡例/目錄/版權頁不算
    total_items = sum(len(its) for _h, its in groups)
    est = {}
    for h, its in groups:
        est[id(its)] = max(1, int(usable * len(its) / max(1, total_items) * PAGE_FACTOR))
    groups = split_oversized(groups, est)
    # 重新估算（切開後 id 變了）
    est = {}
    for h, its in groups:
        est[id(its)] = max(1, int(usable * len(its) / max(1, total_items) * PAGE_FACTOR))
    parts = partition(groups, est)
    # 不得漏段：分冊前後段落總數必須一致（合編的 ('h',篇章名) 是標題不是段落）
    expected = sum(1 for it in rows if it[0] == 'p') if is_hebian else len(rows)
    assert sum(len(its) for grp in parts for _h, its in grp) == expected, \
        '分冊後段落數與來源不一致：%s %s (%d/%d)' % (
            book, vol, sum(len(its) for grp in parts for _h, its in grp), expected)
    made = []
    for gi, grp in enumerate(parts, 1):
        state['no'] += 1
        no = state['no']
        heads = [h for h, _its in grp if h]
        span = ('　'.join(heads[:2]) + ('…' + heads[-1] if len(heads) > 2 else '')) or vol
        base = '%s_影印版_第%02d冊' % (title, no)
        docx = os.path.join(DOCX_DIR, base + '.docx')
        pdf = os.path.join(PDF_DIR, base + '.pdf')
        doc = build_docx(title, series, SHORT.get(book, book), vol,
                         no, gi, len(parts), span, grp, is_hebian)
        doc.save(docx)
        ok = convert_pdf(docx, pdf)
        if not ok:
            raise RuntimeError('PDF 轉換失敗：' + docx)
        from pypdf import PdfReader
        pages = len(PdfReader(pdf).pages)
        if pages > MAX_PAGES:
            raise RuntimeError('影印版 %s 共 %d 頁，超過 %d 頁上限' % (base, pages, MAX_PAGES))
        made.append((base, pages))
        print('  %s：%d 頁（%d 組）' % (base, pages, len(grp)), flush=True)
    return made


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--book', default='', help='只處理指定 book slug')
    ap.add_argument('--vol', default='', help='只處理指定卷')
    a = ap.parse_args()
    from canonical_guard import validate_all
    if not validate_all():
        raise SystemExit('定稿守門失敗，拒絕產生影印版')
    os.makedirs(PDF_DIR, exist_ok=True); os.makedirs(DOCX_DIR, exist_ok=True)
    state = {'no': 0}
    all_made = []
    for book, title, series in BOOKS:
        if a.book and a.book != book:
            continue
        if book == 'hebian':
            for vol in EH.VOLS:
                if a.vol and a.vol != vol:
                    continue
                print('hebian', vol, flush=True)
                all_made += process_volume(book, title, series, vol,
                                           EH.load_vol(vol), True, state)
        else:
            rows = EK.load_rows(book)
            vols = OrderedDict()
            for r in rows:
                vols.setdefault(r.get('vol') or '卷首', []).append(r)
            for vol, rs in vols.items():
                if a.vol and a.vol != vol:
                    continue
                print(book, vol, flush=True)
                all_made += process_volume(book, title, series, vol, rs, False, state)
    idx = {'max_pages': MAX_PAGES, 'target': TARGET_PAGES,
           'books': len(BOOKS), 'volumes': len(all_made),
           'items': [{'base': b, 'pages': p} for b, p in all_made]}
    io.open(os.path.join(OUT_DIR, 'index.json'), 'w', encoding='utf-8', newline='\n').write(
        json.dumps(idx, ensure_ascii=False, indent=1) + '\n')
    print('\n影印版完成：%d 冊，最多 %d 頁' %
          (len(all_made), max([p for _b, p in all_made] or [0])), flush=True)


if __name__ == '__main__':
    main()
