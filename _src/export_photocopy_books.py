# -*- coding: utf-8 -*-
"""黑白影印版：每冊 ≤400 頁、封面＋本冊目錄首頁、鏡像裝訂邊、右上角動態篇名。

體例（2026-12-22 定稿）：
- 資料夾扁平命名，比照 標楷_單欄_DOCX：
    白話對照本/影印版_{單欄|雙欄}_{DOCX|PDF}/
- 統一字級直接作為正式影印版（單欄／雙欄皆 原文 13/白話 12）。
- 冊號：每本書各自從 001 起連續編號，檔名先書名再編號。
- 首頁＝封面＋本冊目錄（與一般版共用 add_title／add_toc 設計，雙欄附頁碼、不截斷）；
  正文頁碼從 1 重算，頁眉右上角以 STYLEREF "Heading 2" 動態顯示當前篇名。
- 分批：以「整篇」為最小單位（實測 PDF 頁數）DP 平衡裝冊，每冊 ≤400 頁，
  單篇超過上限才在篇內切；不為了平均而拆篇。
- 裝訂邊：Word `w:mirrorMargins`，內側 1.5cm、外側 0.8cm，上下 0.8cm、頁眉頁腳 0.30cm
  （內文 18.7×28.1cm）；黑白灰階。
- 行事鈔／資持記只出句級合編，不單獨出書。

執行：python -X utf8 _src/export_photocopy_books.py
"""
import argparse
import io
import json
import math
import os
import re
import shutil
import subprocess
import tempfile
import threading
import uuid
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_TAB_ALIGNMENT, WD_TAB_LEADER
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

import export_kaiti_books as EK
import export_hebian_books as EH

B = EK.B
FONT = 'DFKai-SB'
SOFFICE = EK.SOFFICE
ROOT = os.path.join(B, '白話對照本')
INDEX = os.path.join(ROOT, '影印版_index.json')
TEST_ROOT = ''   # 部分重建時設為測試目錄，避免污染正式產出

MAX_PAGES = 400
CAP_PAGES = 400          # 裝冊上限（與 MAX_PAGES 對齊；measure_pian_pages 實測與正式排版一致）
TARGET_PAGES = 360       # DP 平衡目標（實測落點約 280–392）
MEASURE_TAG = '@@PM%03d@@'
LABEL_PT = 10

# 版本：(資料夾前綴, 版面中文, two, 原文pt, 白話pt)
# 2026-12-26：白話加大 1pt，原文／白話同為 13pt（單欄／雙欄皆 13/13）
EDITIONS = [
    ('影印版', '單欄', False, 13, 13),
    ('影印版', '雙欄', True,  13, 13),
]
BODY_PT, TR_PT = 13, 13
# 緊湊行距：改用固定值（字級+2pt）取代倍數 1.0。Word/LibreOffice 的倍數 1.0
# 對中文字體仍保留完整 ascent/descent，約 19.8pt；固定 15pt 明顯更緊且不壓字。
LINE_PT = 15

INK = RGBColor(0x11, 0x11, 0x11)
TR_INK = INK  # 2026-12-27：白話與原文同色，黑白影印不變淺
GREY = RGBColor(0x44, 0x44, 0x44)
LIGHT = RGBColor(0x77, 0x77, 0x77)

# 影印版只出：戒疏、業疏、尼鈔、義鈔、合編
# beilan（備覽略編）為一般版新增書，不在影印版範圍，排除以免 SHORT/QA 誤報。
BOOKS = [(b, t, s) for b, t, s in EK.BOOKS
         if b not in ('xingshichao', 'zhichi', 'beilan')] + [('hebian', EH.TITLE, EH.SERIES)]
SHORT = {
    'xingshichao': '行事鈔', 'jieshu': '戒疏', 'yeshu': '業疏',
    'nicao': '尼鈔', 'yichao': '義鈔', 'zhichi': '資持記', 'hebian': '合編',
}


def set_layout_fonts(body_pt, tr_pt):
    global BODY_PT, TR_PT, LINE_PT
    BODY_PT, TR_PT = body_pt, tr_pt
    LINE_PT = max(body_pt, tr_pt) + 2   # 固定行距：較大字級 +2pt（使用者選定）


# 頁面與邊距（2026-12-27：上下 0.8cm 維持，頁眉頁腳距改 0.5cm）
PAGE_W_CM, PAGE_H_CM = 21.0, 29.7
# 上邊距受頁眉（0.5cm＋8pt 字高）限制不能再縮；下邊距由頁腳頁碼（0.5cm＋13pt）決定，
# 0.8cm 會被 LibreOffice 再推高到約 1.54cm，故上下分開設：上 0.8、下 0.5cm。
MARGIN_T_CM, MARGIN_B_CM, MARGIN_IN_CM, MARGIN_OUT_CM, HDR_FTR_CM = 0.8, 0.5, 1.5, 0.8, 0.5

# 雙欄「原文欄：白話欄」寬度比（總寬由邊距推導：21.0-1.5-0.8=18.7cm）
# 2026-12-26 以第001冊逐整數實測最少頁：合編原為 31:69；
# 2027-01-02 科判目錄版三版平行實測（31:69／32:68／33:67），33:67 原文欄較寬、
# 同段科名＋原文少折行，總頁數最少（1859→1843，單冊最多 379→376），使用者定案採用 33:67。
COL_RATIO = {'yeshu': (38, 62), 'jieshu': (38, 62), 'hebian': (33, 67)}
COL_TOTAL_CM = round(PAGE_W_CM - MARGIN_IN_CM - MARGIN_OUT_CM, 2)
_col_local = threading.local()

# 行事鈔科判目錄測試（--kepan-test，僅 hebian，不影響正式產出）
KEPAN_TEST = False
KEPAN_NO_SPLIT = False
LEFT_RATIO_ADD = 0
KEPAN_ALIGN = os.path.join(B, '定稿', 'xingshichao_kepan_align.json')
_KEPAN_MAP = None


def set_col_widths(book):
    """依書設定當前執行緒的雙欄欄寬（cm），供 add_two_col 與量測共用。"""
    a, b = COL_RATIO.get(book, (40, 60))
    left = round(COL_TOTAL_CM * a / (a + b), 2)
    if KEPAN_TEST and book == 'hebian' and LEFT_RATIO_ADD:
        a, b = a + LEFT_RATIO_ADD, b - LEFT_RATIO_ADD
        left = round(COL_TOTAL_CM * a / (a + b), 2)
    _col_local.left = left
    _col_local.right = round(COL_TOTAL_CM - left, 2)


def col_widths():
    l = getattr(_col_local, 'left', 7.0)
    r = getattr(_col_local, 'right', 10.6)
    return l, r


# ---------- 行事鈔科判測試：對位座標 → 內文段落 ----------
def load_kepan_map():
    """回傳 (by_coord, rows)：by_coord[(stem, ord)] = 依 (off, depth) 排序的科判列。

    資料來源為人工對位權威 定稿/xingshichao_kepan_align.json（只讀，不跑 DP）。
    """
    rows = json.load(io.open(KEPAN_ALIGN, encoding='utf-8'))
    by_coord = {}
    for r in rows:
        by_coord.setdefault((r['stem'], int(r['ord'])), []).append(r)
    for lst in by_coord.values():
        lst.sort(key=lambda x: (int(x.get('off') or 0), int(x.get('depth') or 0), x['path']))
    return by_coord, rows


def kepan_coords():
    """依 EH.load_vol 遍歷順序，回傳 9291 個內文段落的 (stem, ord) 座標。

    與 docs/hebian/pNNN.html 的 .pair 順序逐段一致（實測 9291/9291、0 差異）。
    """
    coords = []
    for _cid, _label, stem in EH.HB_NAV['chapters']:
        t = io.open(os.path.join(EH.HB_DIR, stem + '.html'), encoding='utf-8').read()
        coords += [(stem, i) for i in range(len(EH.PAIR_RE.findall(t)))]
    return coords


def kepan_booklet_rows(bunits, by_coord):
    """依本冊內文順序回傳 [(row, 篇名)]，供內文前雙欄科判目錄與封面目錄共用。"""
    coord2head = {}
    for _vol, pian, it in bunits:
        if len(it) > 5 and it[5] is not None:
            coord2head[it[5]] = pian
    coords = sorted(coord2head)
    out = []
    for c in coords:
        for r in by_coord.get(c, ()):
            out.append((r, coord2head[c]))
    return out


FRONT_TOC_DEPTH = 4   # 內文前「本冊科判目錄」最多列第 4 層（可由 --front-toc-depth 覆寫）
COVER_TOC_DEPTH = 2   # 封面目錄最多列第 2 層科判（加篇共 3 階縮排）
# 縮排與頁碼對齊（2027-01-02）：tab stop 在 Word 中是從儲存格左緣起算的絕對位置，
# 不可減去 left_indent（會讓深層頁碼往左偏、不齊右緣）。固定右緣定位點即可全層對齊。
FRONT_TOC_INDENT = 0.50   # 內文前目錄每層縮排 cm（4 層最深 2.0 cm，欄寬 9.0 cm）
FRONT_TOC_TAB = 8.55      # 內文前目錄右對齊定位點（9.0 − 0.19 內邊距 − 0.26 餘量）
COVER_TOC_TAB = 8.25      # 封面目錄右對齊定位點（8.7 − 0.19 內邊距 − 0.26 餘量）


def kp_depth(r):
    return int(r.get('depth') or 0)


def build_front_kepan_toc(doc, kp, pages):
    """內文前「本冊科判目錄」：雙欄、最多四層、逐層縮排、附頁碼（kp=[(row, 篇名)]）。"""
    p = doc.add_paragraph(style='Heading 1')
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(6)
    p.paragraph_format.space_after = Pt(8)
    p.paragraph_format.page_break_before = True
    add_text(p, '本冊科判目錄', 14, True, INK)
    if not kp:
        return
    PER_COL = 68   # 8.5pt 固定行距下單欄單頁約 68 列
    # 過多時切成多個表格列（每列兩欄各 PER_COL 行），跨頁自然延續
    chunks = []
    for i in range(0, len(kp), PER_COL * 2):
        chunks.append(kp[i:i + PER_COL * 2])
    tbl = doc.add_table(rows=len(chunks), cols=2)
    tbl.autofit = False
    for ci in range(2):
        tbl.columns[ci].width = Cm(9.0)
    for ri, chunk in enumerate(chunks):
        row = tbl.rows[ri]
        mid = (len(chunk) + 1) // 2
        for ci, part in enumerate((chunk[:mid], chunk[mid:])):
            cell = row.cells[ci]
            cell.width = Cm(9.0)
            for j, (r, _head) in enumerate(part):
                p = cell.paragraphs[0] if j == 0 else cell.add_paragraph()
                pf = p.paragraph_format
                pf.space_before = Pt(0)
                pf.space_after = Pt(0)
                pf.line_spacing = Pt(10.5)
                d = kp_depth(r)
                pf.left_indent = Cm(min(max(d, 1), FRONT_TOC_DEPTH) * FRONT_TOC_INDENT)
                pf.tab_stops.add_tab_stop(Cm(FRONT_TOC_TAB),
                                          WD_TAB_ALIGNMENT.RIGHT, WD_TAB_LEADER.DOTS)
                add_text(p, r['t'], 8.5, d <= 2, INK)
                gi = ri * PER_COL * 2 + (0 if ci == 0 else mid) + j
                pg = pages.get(gi)
                add_text(p, '\t' + str(pg if pg is not None else ''), 8.5, False, GREY)


COVER_CAP = 96     # 封面一頁（11pt 固定行距雙欄，每欄 48 列）上限；超出即由兩層降為一層


def add_cover_toc(doc, entries, pages):
    """測試模式封面目錄：固定行距、單頁不溢出，依 level 逐層縮排顯出階層。"""
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(6)
    p.paragraph_format.space_after = Pt(4)
    p.paragraph_format.line_spacing = 1.0
    add_text(p, '本冊目錄', 12, True, INK)
    if not entries:
        return
    n = len(entries)
    left_n = (n + 1) // 2
    cols = [list(enumerate(entries[:left_n])),
            [(i + left_n, e) for i, e in enumerate(entries[left_n:])]]
    tbl = doc.add_table(rows=1, cols=2)
    tbl.autofit = False
    for ci in range(2):
        tbl.columns[ci].width = Cm(8.7)
    row = tbl.rows[0]
    EK.no_row_split(row)
    for ci, col in enumerate(cols):
        cell = row.cells[ci]
        cell.width = Cm(8.7)
        first = True
        for i, (text, level) in col:
            p = cell.paragraphs[0] if first else cell.add_paragraph()
            first = False
            pf = p.paragraph_format
            pf.space_before = Pt(0)
            pf.space_after = Pt(0)
            pf.line_spacing = Pt(11)
            # level 0＝篇；1、2＝科判層級。用真實縮排＋字級／粗細區分，不用全形空白充數
            indent = Cm(0 if level == 0 else 0.50 + 0.45 * (level - 1))
            pf.left_indent = indent
            pf.tab_stops.add_tab_stop(Cm(COVER_TOC_TAB),
                                      WD_TAB_ALIGNMENT.RIGHT, WD_TAB_LEADER.DOTS)
            add_text(p, text, 9.5 if level == 0 else (8.5 if level == 1 else 8.2),
                     level <= 1, INK if level <= 1 else GREY)
            pg = (pages or {}).get(i, '')
            add_text(p, '\t' + str(pg), 8.5, False, GREY)


def build_cover_kepan_entries(heads, kp, kp_page, head_page):
    """封面目錄：篇＋科判逐層縮排。

    層級選擇：先試全量 COVER_TOC_DEPTH 層，超出降 1 層；仍超出時改為
    「第 1 層科判每篇截斷」（每篇最多 cap 條、餘以「……」收尾），保證任何
    冊的封面都有科判階層（2027-01-02 根治：原行為超大冊會一路降成只列篇，
    使用者反映「封面目錄科判怎麼沒有階層」）；篇本身超過 COVER_CAP 才退回
    只列篇。

    回傳 (entries, pages, used_level)：entries=[(文字, level)]，level=0 為篇，
    level=1..used_level 為科判深度；used_level=-1 表示截斷模式（仍為 1 層）。
    """
    idx_by_head = {}
    for ri, (_r, head) in enumerate(kp):
        idx_by_head.setdefault(head, []).append(ri)
    rows_by_head = {}
    for hi, h in enumerate(heads):
        rows_by_head[h] = [(ri, kp_depth(kp[ri][0])) for ri in idx_by_head.get(h, ())]
    for level in (COVER_TOC_DEPTH, 1):
        entries, pages = [], {}
        for hi, h in enumerate(heads):
            entries.append((h, 0))
            pages[len(entries) - 1] = head_page.get(hi, '')
            for ri, d in rows_by_head[h]:
                if d <= 0 or d > level:
                    continue
                entries.append((kp[ri][0]['t'], d))
                pages[len(entries) - 1] = kp_page.get(ri, '')
        if len(entries) <= COVER_CAP:
            return entries, pages, level
    # 截斷模式：第 1 層科判每篇最多 cap 條（預留每篇 1 行「……」與 1 行篇本身的餘量）
    cap = max(2, (COVER_CAP - 2 * len(heads)) // max(1, len(heads)))
    entries, pages = [], {}
    for hi, h in enumerate(heads):
        entries.append((h, 0))
        pages[len(entries) - 1] = head_page.get(hi, '')
        rows = [(ri, d) for ri, d in rows_by_head[h] if d == 1]
        for ri, _d in rows[:cap]:
            entries.append((kp[ri][0]['t'], 1))
            pages[len(entries) - 1] = kp_page.get(ri, '')
        if len(rows) > cap:
            entries.append(('……', 1))
    if len(entries) <= COVER_CAP:
        return entries, pages, -1
    return ([(h, 0) for h in heads],
            {i: head_page.get(i, '') for i in range(len(heads))}, 0)


def inline_kepan_pages(pdf, bunits, by_coord, is_hebian):
    """內文科判已與原文同段，無 Heading 3 書籤；以原文起首 12 漢字在 PDF 文字層
    定位各「最後一層科判」所在頁，回傳 {path: 頁碼} 供目錄回填。"""
    import subprocess
    # 必須用 -raw：-layout 會把左右欄逐行交錯，左欄原文被右欄白話截斷而無法定位
    txt = subprocess.run(['pdftotext', '-raw', pdf, '-'], capture_output=True,
                         text=True, encoding='utf-8', errors='replace').stdout
    # 兩邊一律只取漢字：snip 已是 12 漢字，PDF 文字層保留標點／書名號／原註括號，
    # 若只去空白會導致「原文：…」與「snip」永遠對不上（實測命中 34/1455）。
    pages = [''.join(c for c in p if '\u4e00' <= c <= '\u9fff') for p in txt.split('\f')]
    snips = {}
    for _vol, _pian, it in bunits:
        if len(it) <= 5 or it[5] is None:
            continue
        for _lab, src, _tr, _note in iter_segments([it], is_hebian):
            h = ''.join(c for c in src if '\u4e00' <= c <= '\u9fff')
            if len(h) >= 8:
                snips[it[5]] = h[:12]
                break
    out = {}
    for coord, snip in snips.items():
        rows = by_coord.get(coord) or []
        if not rows:
            continue
        leaf = rows[-1]
        for pi, ptxt in enumerate(pages, 1):
            if snip in ptxt:
                out[leaf['path']] = pi
                break
    return out


def map_kp_toc_pages(kp, leaf_page):
    """四層目錄每條取子科首次出現頁（依 path 前綴），無命中則留空。"""
    paths = sorted((p, pg) for p, pg in leaf_page.items())
    res = {}
    for i, (r, _h) in enumerate(kp):
        path = r['path']
        for p, pg in paths:
            if p == path or p.startswith(path + '/'):
                res[i] = pg
                break
    return res


def edition_dirs(prefix, two):
    """扁平資料夾：影印版_{單欄|雙欄}_{DOCX|PDF}。"""
    name = '雙欄' if two else '單欄'
    stem = '%s_%s' % (prefix, name)
    root = TEST_ROOT or ROOT
    return (os.path.join(root, stem + '_DOCX'),
            os.path.join(root, stem + '_PDF'))


# ---------- 基本排版工具（黑白） ----------
def set_run(run, size=BODY_PT, bold=False, color=INK):
    run.font.name = FONT
    run._element.get_or_add_rPr().rFonts.set(qn('w:eastAsia'), FONT)
    run.font.size = Pt(size)
    run.bold = bold
    if color is not None:
        run.font.color.rgb = color


# 罕見字字體回退：與一般版／合編共用 EK.add_text 與 EK.FONT_FALLBACK
# （標楷體未收 155 字／2724 次，逐字指定 w:eastAsia 回退字體，根治 PDF 開天窗）。
add_text = EK.add_text
FONT_FALLBACK = EK.FONT_FALLBACK


def left_border(par):
    pPr = par._p.get_or_add_pPr()
    pbdr = pPr.find(qn('w:pBdr'))
    if pbdr is None:
        pbdr = OxmlElement('w:pBdr'); pPr.append(pbdr)
    left = OxmlElement('w:left')
    left.set(qn('w:val'), 'single'); left.set(qn('w:sz'), '8')
    left.set(qn('w:space'), '4'); left.set(qn('w:color'), '666666')
    pbdr.append(left)


def bottom_border(par, color='777777', sz='6'):
    pPr = par._p.get_or_add_pPr()
    pbdr = OxmlElement('w:pBdr')
    bt = OxmlElement('w:bottom')
    bt.set(qn('w:val'), 'single'); bt.set(qn('w:sz'), sz)
    bt.set(qn('w:space'), '2'); bt.set(qn('w:color'), color)
    pbdr.append(bt)
    # OOXML schema 要求 pBdr 在 tabs 之前；頁首有定位點時須順序插入，
    # 否則 LibreOffice 會忽略 w:tabs，使「原文／白話對照」被擠成換行。
    tabs = pPr.find(qn('w:tabs'))
    if tabs is not None:
        tabs.addprevious(pbdr)
    else:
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


def add_field(par, instr, placeholder='', size=8, color=GREY):
    """插入 Word 域（STYLEREF 等），LibreOffice 轉 PDF 亦會解析。"""
    run = par.add_run()
    f1 = OxmlElement('w:fldChar'); f1.set(qn('w:fldCharType'), 'begin')
    it = OxmlElement('w:instrText'); it.set(qn('xml:space'), 'preserve'); it.text = instr
    f2 = OxmlElement('w:fldChar'); f2.set(qn('w:fldCharType'), 'separate')
    t = OxmlElement('w:t'); t.text = placeholder
    f3 = OxmlElement('w:fldChar'); f3.set(qn('w:fldCharType'), 'end')
    for el in (f1, it, f2, t, f3):
        run._r.append(el)
    set_run(run, size, False, color)
    return run


def setup_document(doc):
    st = doc.styles['Normal']
    st.font.name = FONT
    st.element.rPr.rFonts.set(qn('w:eastAsia'), FONT)
    st.font.size = Pt(BODY_PT)
    st.paragraph_format.space_before = Pt(0)
    st.paragraph_format.space_after = Pt(0)
    st.paragraph_format.line_spacing = Pt(LINE_PT)
    for name, size in (('Heading 1', 15), ('Heading 2', 12)):
        hs = doc.styles[name]
        hs.font.name = FONT
        hs.element.rPr.rFonts.set(qn('w:eastAsia'), FONT)
        hs.font.size = Pt(size)
        hs.font.bold = True
        hs.font.color.rgb = INK
        hs.paragraph_format.space_before = Pt(5)
        hs.paragraph_format.space_after = Pt(2)
        hs.paragraph_format.keep_with_next = True
        hs.paragraph_format.line_spacing = 1.0
    if KEPAN_TEST:
        hs3 = doc.styles['Heading 3']
        hs3.font.name = FONT
        hs3.element.rPr.rFonts.set(qn('w:eastAsia'), FONT)
        hs3.font.size = Pt(9)
        hs3.font.bold = True
        hs3.font.color.rgb = INK
        hs3.paragraph_format.space_before = Pt(1)
        hs3.paragraph_format.space_after = Pt(0)
        hs3.paragraph_format.keep_with_next = True
        hs3.paragraph_format.line_spacing = 1.0
    # LibreOffice 計算 PAGE／STYLEREF 域時套用 Footer／Header 樣式而非域 run 字級，
    # 若不明設會繼承 Normal 13pt，使頁碼／動態篇名變大、把內文上下頂高；
    # 明設與 page_field(9pt)、add_field(8pt) 一致。
    hs2 = doc.styles['Header']
    hs2.font.name = FONT
    hs2.element.rPr.rFonts.set(qn('w:eastAsia'), FONT)
    hs2.font.size = Pt(8)
    hs2.font.color.rgb = GREY
    hs2.paragraph_format.space_before = Pt(0)
    hs2.paragraph_format.space_after = Pt(0)
    hs2.paragraph_format.line_spacing = 1.0
    fs = doc.styles['Footer']
    fs.font.name = FONT
    fs.element.rPr.rFonts.set(qn('w:eastAsia'), FONT)
    fs.font.size = Pt(9)
    fs.font.color.rgb = GREY
    fs.paragraph_format.space_before = Pt(0)
    fs.paragraph_format.space_after = Pt(0)
    fs.paragraph_format.line_spacing = 1.0
    settings = doc.settings.element
    if settings.find(qn('w:mirrorMargins')) is None:
        settings.append(OxmlElement('w:mirrorMargins'))
    # 鏡像邊界下，偶數頁外側在左；啟用奇偶頁不同頁眉，讓頁眉始終落在外側
    doc.settings.odd_and_even_pages_header_footer = True
    s0 = doc.sections[0]
    s0.page_width = Cm(PAGE_W_CM); s0.page_height = Cm(PAGE_H_CM)
    s0.top_margin = Cm(MARGIN_T_CM); s0.bottom_margin = Cm(MARGIN_B_CM)
    s0.left_margin = Cm(1.5); s0.right_margin = Cm(1.5)
    clear_part(s0.header); clear_part(s0.even_page_header)
    clear_part(s0.footer); clear_part(s0.even_page_footer)


def _add_two_col_header_line(par, short, placeholder):
    """雙欄頁首單行：左起「原文｜白話對照」依欄寬對齊，接續書名＋動態篇名。

    2026-12-28：欄名改置頁首（不佔內文高度），取代原跨頁重複的 w:tblHeader
    表格列；奇偶頁一致，使欄名固定落在兩欄起點，且頁首仍維持 8pt 單行。
    LibreOffice 會忽略頁首段落的第二個 tab，故僅用單一定位點對齊右欄起點。
    """
    lw, _rw = col_widths()
    pf = par.paragraph_format
    pf.tab_stops.add_tab_stop(Cm(round(lw + 0.15, 2)), WD_TAB_ALIGNMENT.LEFT)
    set_run(par.add_run('原文'), 8, True, GREY)
    r = par.add_run()
    r._r.append(OxmlElement('w:tab'))
    set_run(r, 8, False, GREY)
    set_run(par.add_run('白話對照　'), 8, True, GREY)
    set_run(par.add_run(short + '　'), 8, False, GREY)
    add_field(par, 'STYLEREF "Heading 2" \\* MERGEFORMAT', placeholder, 8, GREY)


def setup_body_section(sec, short, placeholder='', two=False):
    sec.page_width = Cm(PAGE_W_CM); sec.page_height = Cm(PAGE_H_CM)
    sec.top_margin = Cm(MARGIN_T_CM); sec.bottom_margin = Cm(MARGIN_B_CM)
    sec.left_margin = Cm(MARGIN_IN_CM); sec.right_margin = Cm(MARGIN_OUT_CM)
    sec.header_distance = Cm(HDR_FTR_CM); sec.footer_distance = Cm(HDR_FTR_CM)
    sectPr = sec._sectPr
    pg = sectPr.find(qn('w:pgNumType'))
    if pg is None:
        pg = OxmlElement('w:pgNumType'); sectPr.append(pg)
    pg.set(qn('w:start'), '1')
    sec.header.is_linked_to_previous = False
    sec.footer.is_linked_to_previous = False
    sec.even_page_header.is_linked_to_previous = False
    sec.even_page_footer.is_linked_to_previous = False
    clear_part(sec.header); clear_part(sec.footer)
    clear_part(sec.even_page_header); clear_part(sec.even_page_footer)
    hp = sec.header.paragraphs[0]
    if two:
        hp.alignment = WD_ALIGN_PARAGRAPH.LEFT
        _add_two_col_header_line(hp, short, placeholder)
    else:
        hp.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        set_run(hp.add_run(short + '　'), 8, False, GREY)
        # 右上角動態篇名（與一般版一致，跟隨 Heading 2 篇標題）
        add_field(hp, 'STYLEREF "Heading 2" \\* MERGEFORMAT', placeholder, 8, GREY)
    bottom_border(hp)
    # 偶數頁：單欄同內容靠左配合 mirrorMargins 落外側；雙欄與奇數頁一致，
    # 讓「原文｜白話對照」欄名固定對齊兩欄起點。
    clear_part(sec.even_page_header)
    ehp = sec.even_page_header.paragraphs[0]
    if two:
        ehp.alignment = WD_ALIGN_PARAGRAPH.LEFT
        _add_two_col_header_line(ehp, short, placeholder)
    else:
        ehp.alignment = WD_ALIGN_PARAGRAPH.LEFT
        set_run(ehp.add_run(short + '　'), 8, False, GREY)
        add_field(ehp, 'STYLEREF "Heading 2" \\* MERGEFORMAT', placeholder, 8, GREY)
    bottom_border(ehp)
    fp = sec.footer.paragraphs[0]
    fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
    page_field(fp)
    # 偶數頁頁腳同樣置中放 PAGE 域（奇偶頁不同頁眉頁腳啟用後，偶數頁頁腳預設為空）
    efp = sec.even_page_footer.paragraphs[0]
    efp.alignment = WD_ALIGN_PARAGRAPH.CENTER
    page_field(efp)


def add_cover(doc, title, series, short, prefix, vol_span, booklet, local_no,
              local_total, heads, two, book='', pages=None,
              cover_entries=None, cover_size=None):
    """首頁＝封面＋本冊目錄，與一般版共用 add_title／add_toc 設計（黑白）。"""
    edition = '白話對照本・黑白影印（%s）' % ('雙欄' if two else '單欄')
    author = ('唐·道宣律師　撰／宋·元照律師　述' if book == 'hebian'
              else EK.BOOK_AUTHORS.get(book))
    # 2026-12-27：封面恢復建置時間與 commit（EK.version_line 與一般版同源）。
    EK.add_title(doc, title, series, vol_span, author, None, booklet=booklet,
                 edition_label=edition, mono=True, booklet_pad=3,
                 ver_line=EK.version_line(two, BODY_PT, TR_PT, mono=True))
    entries = cover_entries if cover_entries is not None else [(h, 2) for h in heads]
    if cover_entries is not None:
        add_cover_toc(doc, entries, pages)
    else:
        # 2026-12-27：封面仍有充裕空間，目錄左右均分並加大字級，避免全擠左欄右半留白
        is_nicao = (book == 'nicao')
        EK.add_toc(doc, entries, pages, two_col=True, mono=True,
                   size=15 if is_nicao else 14, half=True)


def pian_no(head):
    """取篇標題開頭篇號（如「第14篇　隨戒釋相（一）」→ 14）；卷首／無篇號回傳 None。"""
    m = re.match(r'^\s*第(\d+)篇', head or '')
    return int(m.group(1)) if m else None


def add_heading(doc, text, page_break=True):
    """篇標題：篇號變動時另起一頁；同篇各卷（如隨戒釋相（一）～（四））接續排，避免章末孤行與大留白。"""
    p = doc.add_paragraph(style='Heading 2')
    if page_break:
        p.paragraph_format.page_break_before = True
    # 影印版版面緊湊：標題上下間距收為 3pt／0pt，避免卷末或冊末只剩 1–2 行孤頁。
    p.paragraph_format.space_before = Pt(3)
    p.paragraph_format.space_after = Pt(0)
    add_text(p, text, 12, True, INK)
    return p


def iter_segments(items, is_hebian):
    """回傳 (label, src, tr, note)。"""
    for it in items:
        if is_hebian:
            yield it[1], EK.clean(it[2] or ''), EK.clean(it[3] or ''), it[4]
        else:
            for lab, src, tr in EK.parts(it):
                yield lab, EK.clean(src or ''), EK.clean(tr or ''), ''


def add_single(doc, items, is_hebian, kepan_by_coord=None):
    for it in items:
        kp_rows = (kepan_by_coord.get(it[5]) or ()) if (
            KEPAN_TEST and kepan_by_coord is not None and len(it) > 5) else ()
        inline = kp_rows[-1] if kp_rows else None
        for lab, src, tr, note in iter_segments([it], is_hebian):
            lines = [x for x in src.split('\n') if x.strip()]
            diag = EK.is_diagram(src, tr)
            dsz = min([EK._fit_pt(x) for x in lines] or [9.0]) if diag else BODY_PT
            for i, line in enumerate(lines):
                p = doc.add_paragraph()
                p.alignment = WD_ALIGN_PARAGRAPH.LEFT
                p.paragraph_format.space_before = Pt(0)
                p.paragraph_format.space_after = Pt(0)
                p.paragraph_format.line_spacing = Pt(dsz + 2) if diag else Pt(LINE_PT)
                if i == 0 and inline is not None:
                    add_text(p, inline['t'] + '　', 9, True, INK)
                if i == 0 and lab:
                    add_text(p, '【%s】' % lab, LABEL_PT, True, INK)
                add_text(p, line, dsz, False, INK, font=EK.DIAG_FONT if diag else None)
            tlines = [x for x in tr.split('\n') if x.strip()]
            for i, line in enumerate(tlines):
                p = doc.add_paragraph()
                p.alignment = WD_ALIGN_PARAGRAPH.LEFT
                p.paragraph_format.left_indent = Cm(0.35)
                p.paragraph_format.space_before = Pt(0)
                p.paragraph_format.space_after = Pt(1 if i == len(tlines) - 1 else 0)
                p.paragraph_format.line_spacing = Pt(LINE_PT)
                left_border(p)
                add_text(p, line, TR_PT, False, TR_INK)
            for line in [x.strip() for x in (note or '').split('\n') if x.strip()]:
                p = doc.add_paragraph()
                p.paragraph_format.left_indent = Cm(0.35)
                p.paragraph_format.space_before = Pt(1)
                p.paragraph_format.space_after = Pt(2)
                add_text(p, '補註：' + line, 10, False, TR_INK)


def cell_border(cell, side, color='888888', sz='4'):
    tcPr = cell._tc.get_or_add_tcPr()
    borders = tcPr.find(qn('w:tcBorders'))
    if borders is None:
        borders = OxmlElement('w:tcBorders'); tcPr.append(borders)
    el = OxmlElement('w:' + side)
    el.set(qn('w:val'), 'single'); el.set(qn('w:sz'), sz)
    el.set(qn('w:space'), '0'); el.set(qn('w:color'), color)
    borders.append(el)


def add_two_col(doc, items, is_hebian, kepan_by_coord=None):
    LW, RW = col_widths()
    tbl = None

    def emit_full(lab, src, tr):
        """圖表：跨兩欄全寬合併列，與一般版／合編共用 EK.emit_diagram_full。"""
        def _diag_border(cell):
            cell_border(cell, 'left', color='888888', sz='4')
            cell_border(cell, 'right', color='888888', sz='4')
            cell_border(cell, 'bottom')
        EK.emit_diagram_full(
            tbl, lab, src, tr, total_cm=COL_TOTAL_CM,
            src_color=INK, tr_color=TR_INK, label_color=INK,
            border_fn=_diag_border)

    def emit_pair(lab, src, tr, note, kepan_rows=()):
        row = tbl.add_row()
        # 2026-12-28 依使用者決定：影印版雙欄不使用 w:cantSplit。
        # 加 cantSplit 雖可消除跨頁「單欄空白＋孤兒短行」，但頁利用率下降使
        # 原本 362–397 頁的雙欄冊越過 MAX_PAGES=400，被 emit_booklet 對半切分，
        # 雙欄由 12 冊增至 19 冊（全線 26→33 冊）。為維持「每冊 ≤400 頁、26 冊」
        # 規格，此處不設 cantSplit；欄名改置頁首，不佔內文高度。
        # 一般版（export_kaiti_books／export_hebian_books）不受影響，仍保留 no_row_split。
        left, right = row.cells[0], row.cells[1]
        left.width = Cm(LW); right.width = Cm(RW)
        # 只取最後一層科判，與原文同一段、後面直接接原文，不另起一行
        inline = kepan_rows[-1] if kepan_rows else None
        for i, line in enumerate([x for x in src.split('\n') if x.strip()]):
            p = left.paragraphs[0] if i == 0 and len(left.paragraphs) == 1 \
                and not left.paragraphs[0].text else left.add_paragraph()
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT
            p.paragraph_format.space_before = Pt(0)
            p.paragraph_format.space_after = Pt(0)
            p.paragraph_format.line_spacing = Pt(LINE_PT)
            if i == 0 and inline is not None:
                add_text(p, inline['t'] + '　', 9, True, INK)
            if i == 0 and lab:
                add_text(p, '【%s】' % lab, LABEL_PT, True, INK)
            add_text(p, line, BODY_PT, False, INK)
        for i, line in enumerate([x for x in tr.split('\n') if x.strip()]):
            p = right.paragraphs[0] if i == 0 and len(right.paragraphs) == 1 \
                and not right.paragraphs[0].text else right.add_paragraph()
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT
            p.paragraph_format.space_before = Pt(0)
            p.paragraph_format.space_after = Pt(0)
            p.paragraph_format.line_spacing = Pt(LINE_PT)
            add_text(p, line, TR_PT, False, TR_INK)
        if tr.strip():
            cell_border(right, 'left', color='777777', sz='8')
        cell_border(left, 'left', color='888888', sz='4')
        cell_border(right, 'right', color='888888', sz='4')
        cell_border(left, 'bottom')
        cell_border(right, 'bottom')
        if note:
            p = right.add_paragraph()
            add_text(p, '補註：' + note.strip().replace('\n', ' '), 10, False, TR_INK)

    if KEPAN_TEST and kepan_by_coord is not None:
        seg_groups = [(kepan_by_coord.get(it[5], ()) if len(it) > 5 else (),
                       list(EK.coalesce_diagram_items(list(iter_segments([it], is_hebian)))))
                      for it in items]
    else:
        seg_groups = [((), list(EK.coalesce_diagram_items(list(iter_segments(items, is_hebian)))))]
    for kepan_rows, segs in seg_groups:
        for lab, src, tr, note in segs:
            if not src.strip() and not tr.strip():
                continue
            if tbl is None:
                tbl = doc.add_table(rows=0, cols=2)
                tbl.autofit = False
                # 覆寫 Word 預設 108 twips(0.19cm) 儲存格左右內邊距，避免中央欄線兩側空白過多
                cm = OxmlElement('w:tblCellMar')
                for side, val in (('top', '0'), ('left', '28'), ('bottom', '0'), ('right', '28')):
                    e = OxmlElement('w:' + side)
                    e.set(qn('w:w'), val); e.set(qn('w:type'), 'dxa'); cm.append(e)
                tbl._tbl.tblPr.append(cm)
                tbl.columns[0].width = Cm(LW); tbl.columns[1].width = Cm(RW)
                # 2026-12-28：欄名「原文｜白話對照」改置頁首（_add_two_col_header_line），
                # 不另加 w:tblHeader 表格列，避免每頁多一列高度而把雙欄冊數逼過 400 頁上限。
            if EK.is_diagram(src, tr):
                # 原文散文、白話附重繪框圖：拆成對照列＋全寬圖列，保留雙欄對照線
                if sum(1 for c in src if c in EK.DIAGRAM_CHARS) < 2:
                    prose, diagram = EK.split_diagram_block(tr)
                    if diagram:
                        emit_pair(lab, src, prose, note, kepan_rows)
                        emit_full('', '', diagram)
                        continue
                emit_full(lab, src, tr)
                continue
            emit_pair(lab, src, tr, note, kepan_rows)


def build_cover_docx(title, series, short, prefix, vol_span, booklet, local_no,
                     local_total, heads, two, book='', pages=None,
                     cover_entries=None, cover_size=None):
    """封面＋本冊目錄單獨一份 DOCX（單頁，與內文分開便于單獨印製）。"""
    doc = Document()
    setup_document(doc)
    add_cover(doc, title, series, short, prefix, vol_span, booklet, local_no,
              local_total, heads, two, book, pages, cover_entries, cover_size)
    return doc


def build_body_docx(title, series, short, heads, groups, is_hebian, two,
                    kepan_by_coord=None, kp=None, kp_pages=None):
    """內文單獨一份 DOCX：第 1 頁即正文第 1 頁，無封面／空白分節。"""
    doc = Document()
    setup_document(doc)
    # 直接把首節設為正文節（不另加 NEW_PAGE 分節，否則會多一張空白首頁）
    setup_body_section(doc.sections[0], short, heads[0] if heads else '', two=two)
    if KEPAN_TEST and kp is not None:
        build_front_kepan_toc(doc, kp, kp_pages or {})
    last_head = None
    for _vol, head, items in groups:
        if head != last_head:
            # 同篇不同卷（如「第14篇　隨戒釋相（一）～（四）」）接續排，
            # 只在篇號變動時強制分頁：消除卷尾孤行頁與 2/3 留白。
            brk = last_head is not None and pian_no(head) != pian_no(last_head)
            add_heading(doc, head, page_break=brk)
            last_head = head
        if two:
            add_two_col(doc, items, is_hebian, kepan_by_coord)
        else:
            add_single(doc, items, is_hebian, kepan_by_coord)
    return doc


# ---------- 以「篇」為單位分批 ----------
def make_pian_groups(book, vols_data, is_hebian):
    """一篇一群，依原文順序回傳 [(篇名, [(卷, 段落)…])]。"""
    groups = OrderedDict()
    if is_hebian:
        for vol, items in vols_data:
            head = None
            for it in items:
                if it[0] == 'h':
                    head = it[1]
                    groups.setdefault(head, [])
                else:
                    groups.setdefault(head or vol, []).append((vol, it))
    else:
        p = os.path.join(B, '定稿', '%s_key_pian.json' % book)
        pmap = json.load(io.open(p, encoding='utf-8')) if os.path.exists(p) else {}
        for vol, items in vols_data:
            for r in items:
                key = str(r.get('key') or '')
                pian = (pmap.get(key) or {}).get('pian') or vol
                groups.setdefault(pian, []).append((vol, r))
    return [(pian, its) for pian, its in groups.items() if its]


def build_units(pian_groups):
    """[(篇名, [(卷, 段落)…])] → [(卷, 篇名, 段落)]（保留篇順序）。"""
    return [(vol, pian, it) for pian, pairs in pian_groups
            for vol, it in pairs]


def item_chars(it, is_hebian):
    if is_hebian:
        return len(EK.clean(it[2] or '')) + len(EK.clean(it[3] or ''))
    return sum(len(EK.clean(s or '')) + len(EK.clean(t or ''))
               for _lab, s, t in EK.parts(it))


def measure_pian_pages(title, series, short, units, is_hebian, two):
    """整書渲染一次（每篇前加隱藏 ASCII 標記），從 PDF 讀出每篇實際頁數。"""
    doc = Document()
    setup_document(doc)
    sec = doc.add_section(WD_SECTION.NEW_PAGE)
    setup_body_section(sec, short)
    by_pian = OrderedDict()
    for vol, pian, it in units:
        by_pian.setdefault(pian, []).append(it)
    prev_pian = None
    for idx, (pian, its) in enumerate(by_pian.items()):
        mp = doc.add_paragraph()
        mp.paragraph_format.space_before = Pt(0)
        mp.paragraph_format.space_after = Pt(0)
        mp.paragraph_format.line_spacing = Pt(1)
        # 量測與正式排版一致：篇號變動時另起一頁，同篇各卷接續排
        if prev_pian is not None and pian_no(pian) != pian_no(prev_pian):
            mp.paragraph_format.page_break_before = True
        prev_pian = pian
        set_run(mp.add_run(MEASURE_TAG % idx), 5, False, LIGHT)
        if two:
            add_two_col(doc, its, is_hebian)
        else:
            add_single(doc, its, is_hebian)
    tmp = tempfile.mkdtemp(prefix='pcmeasure_')
    try:
        dx = os.path.join(tmp, 'm.docx')
        pdf = os.path.join(tmp, 'm.pdf')
        doc.save(dx)
        if not convert_pdf(dx, pdf):
            raise RuntimeError('量測 PDF 轉換失敗：' + title)
        from pypdf import PdfReader
        reader = PdfReader(pdf)
        starts = {}
        for pno, page in enumerate(reader.pages):
            txt = page.extract_text() or ''
            for m in re.finditer(r'@@PM(\d+)@@', txt):
                starts.setdefault(int(m.group(1)), pno)
        total = len(reader.pages)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    keys = sorted(starts)
    names = list(by_pian.keys())
    if not keys:
        avg = max(1, total // max(1, len(names)))
        return OrderedDict((p, avg) for p in names)
    pages = OrderedDict()
    for i, k in enumerate(keys):
        end = starts[keys[i + 1]] if i + 1 < len(keys) else total
        pages[names[k]] = max(1, end - starts[k])
    for p in names:
        pages.setdefault(p, 1)
    return pages


def units_to_groups(bunits):
    """[(卷, 篇名, 段落)] → 產生器吃的 [(卷, 篇名, [段落…])]。"""
    out = []
    for vol, pian, it in bunits:
        if out and out[-1][0] == vol and out[-1][1] == pian:
            out[-1][2].append(it)
        else:
            out.append((vol, pian, [it]))
    return out


# 指定分冊切點（2026-12-22 使用者確認）：合編只拆第14篇壓到 5 冊、戒疏拆第1篇到 3 冊。
# 每項是「該冊起點」的原文／篇名錨點，用語意定位而非寫死 unit 索引，底本微調亦不錯位；
# 其餘書（業疏／尼鈔／義鈔）不在此表，仍走 pack_whole_pian 的整篇 DP 平衡。
# 錨點格式：('pian', 篇名子串) 或 ('src', 原文子串)；第 1 冊固定從 0 起。
CUT_ANCHORS = {
    'hebian': [                      # 5 冊：只拆第14篇（2 刀），其餘全在篇界
        ('pian', '第8篇'),            # 冊2 起：卷首～第7篇／第8篇～
        # 冊3 起：第14篇（一）內科判起，拆第14篇第1刀
        # 2026-12-25：改錨在「四明發戒多少」（全書唯一，鈔文起、記文隨），
        # 前後為「三明發戒緣境寬狹」圓滿收結 → 「四明發戒多少」另起大科，
        # 不拆鈔／記對、不切戒條。舊錨點「非色者，非塵大所成，以五義來證」
        # 落在無作戒體「非色非心」論述中段，且雙欄第 3 段 408 頁超上限
        # 致 emit_booklet 對半再切，雙欄合編多出 1 冊（6 冊）；改錨後
        # 雙欄第 2／3 冊各約 389 頁，收斂為 5 冊、與單欄一致。
        ('src', '四明發戒多少'),
        # 冊4 起：第14篇（四）戒條標目，拆第14篇第2刀。
        # 2026-12-26：圖表原圖還原＋統一字級後本段增至 405 頁逾 MAX_PAGES=400，
        # 第2刀由「不受諫戒五十四」後移至下一真實戒條起點「怖比丘戒五十五」，
        # 使第3／4段各約 395／395 頁，收斂回 5 冊（26 冊總數不變）。
        ('src', '疑惱比丘戒六十三'),
        ('pian', '第18篇'),           # 冊5 起：第17篇後篇界
    ],
    # 2026-12-26：縮邊距＋白話 13pt 後「卷首 235＋第1篇 162＝397 頁」≤400，
    # 不必再拆第1篇；改由 glue=('卷首','第1篇') 綁定，交 pack_whole_pian DP 裝冊。
    'yeshu': [                       # 2 冊：第3篇（續）大門第五科判起切，約 383／362 頁
        ('src', '大門第五、明通塞者'),
    ],
}


def pack_by_anchors(units, anchors, is_hebian):
    """依 CUT_ANCHORS 的語意錨點把 units 切成各冊，回傳 bunits 列表。"""
    cuts = [0]
    for kind, val in anchors:
        found = None
        for i in range(1, len(units)):
            _vol, pian, it = units[i]
            if kind == 'pian' and val in pian:
                found = i
                break
            if kind == 'src':
                if is_hebian:
                    if val in (it[2] or ''):
                        found = i
                        break
                else:
                    if any(val in (s or '') for _l, s, _t in EK.parts(it)):
                        found = i
                        break
        if found is None:
            raise RuntimeError('分冊錨點找不到：%s %s' % (kind, val))
        cuts.append(found)
    bounds = cuts + [len(units)]
    return [units[bounds[i]:bounds[i + 1]] for i in range(len(bounds) - 1)]


def pack_whole_pian(by_pian, pian_pages, is_hebian, maxp=CAP_PAGES,
                    target=TARGET_PAGES, glue=()):
    """整篇為最小單位，用 DP 平衡裝冊：篇不拆、各冊頁數接近，不留小冊。

    - 每篇視為一顆不可分割的 chunk（篇 >maxp 才依字數切細）；
      這樣合編第 8 篇（141 頁）等整篇完整落在一冊，不會被拆到兩冊。
    - 以實測篇頁數為權重，DP 最小化各冊與平均值差的平方和，
      比「順序塞滿」更能避免尾冊只剩二三十頁。
    """
    chunks = []   # [(pian, units, pages)]
    for pian, its in by_pian.items():
        pp = max(1, pian_pages.get(pian, 1))
        if pp <= maxp:
            chunks.append((pian, its, pp))
            continue
        # 單篇本身就超過上限：依字數權重切成數段
        ch = [max(1, item_chars(u[2], is_hebian)) for u in its]
        tot = sum(ch)
        nseg = max(2, math.ceil(pp / maxp))
        goal = tot / nseg
        pieces, buf, acc = [], [], 0
        for u, c in zip(its, ch):
            buf.append(u); acc += c
            if acc >= goal and len(pieces) < nseg - 1 and len(buf) < len(its):
                pieces.append(buf); buf, acc = [], 0
        if buf:
            pieces.append(buf)
        for part in pieces:
            pj = max(1, int(round(pp * sum(item_chars(u[2], is_hebian)
                                          for u in part) / max(1, tot))))
            chunks.append((pian, part, pj))

    n = len(chunks)
    if not n:
        return []
    # 強制綁定的連續篇（例如業疏「第1篇＋第2篇」合併成一顆不可分割 chunk）
    # 2026-12-22：改為可從任意位置開始匹配連續篇。原邏輯只能綁開頭連續篇；
    # 篇界改回底本座標後卷首變長（93 頁），卷首+第1+第2=407 頁超過上限，
    # 故改綁「第1篇+第2篇」（314 頁）讓兩篇同冊，卷首交給 DP 與其他篇合併。
    if glue:
        glen = len(glue)
        found = -1
        for si in range(len(chunks) - glen + 1):
            if all(chunks[si + i][0].startswith(glue[i]) for i in range(glen)):
                found = si
                break
        if found >= 0 and sum(c[2] for c in chunks[found:found + glen]) <= maxp:
            merged = chunks[found:found + glen]
            gu = [u for c in merged for u in c[1]]
            gp = sum(c[2] for c in merged)
            chunks = chunks[:found] + [(glue[0], gu, gp)] + chunks[found + glen:]
            n = len(chunks)
    w = [c[2] for c in chunks]
    total = sum(w)
    pre = [0]
    for x in w:
        pre.append(pre[-1] + x)
    INF = float('inf')

    def solve(k):
        dp = [[INF] * (k + 1) for _ in range(n + 1)]
        cut = [[0] * (k + 1) for _ in range(n + 1)]
        dp[0][0] = 0.0
        avg = total / k
        for j in range(1, k + 1):
            for i in range(j, n + 1):
                for t in range(j - 1, i):
                    if dp[t][j - 1] == INF:
                        continue
                    pgs = pre[i] - pre[t]
                    if pgs > maxp:
                        continue
                    cost = dp[t][j - 1] + (pgs - avg) ** 2
                    if cost < dp[i][j]:
                        dp[i][j] = cost; cut[i][j] = t
        return dp[n][k], cut

    k = max(1, math.ceil(total / target))
    while k <= n:
        cost, cut = solve(k)
        if cost != INF:
            break
        k += 1
    else:
        # 極端：每篇各成一冊
        return [[u for c in chunks[i:i + 1] for u in c[1]] for i in range(n)]

    bounds, i = [], n
    for j in range(k, 0, -1):
        t = cut[i][j]
        bounds.append((t, i)); i = t
    bounds.reverse()
    return [[u for c in chunks[a:b] for u in c[1]] for a, b in bounds]


# ---------- 產出 ----------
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
        shutil.rmtree(tmp, ignore_errors=True)
        return False
    src = os.path.join(tmp, os.path.splitext(os.path.basename(docx_path))[0] + '.pdf')
    ok = False
    if os.path.exists(src):
        shutil.move(src, pdf_path); ok = True
    shutil.rmtree(tmp, ignore_errors=True)
    return ok


BIG3 = ('hebian', 'jieshu', 'yeshu')   # 大的三本（多冊、按篇重組）：合編／戒疏／業疏


def pian_range(heads):
    """從本冊篇標題抽出「第X篇~第Y篇」範圍（單篇只標第X篇），供檔名辨識內容。"""
    ns = []
    for h in heads or []:
        m = re.search(r'第(\d+)篇', h)
        if m:
            ns.append(int(m.group(1)))
    if not ns:
        return ''
    lo, hi = min(ns), max(ns)
    return '第%d篇' % lo if lo == hi else '第%d篇~第%d篇' % (lo, hi)


def name_suffix(heads, book):
    """檔尾標註：含「卷首」就加卷首；大的三本再加「第X篇~第X篇」。"""
    parts = []
    if any('卷首' in (h or '') for h in heads):
        parts.append('卷首')
    if book in BIG3:
        pr = pian_range(heads)
        if pr:
            parts.append(pr)
    return ('_' + '_'.join(parts)) if parts else ''


def emit_booklet(bunits, title, series, short, prefix, layout, is_hebian, two,
                 state, gi, total, book):
    """產出一冊並驗證 ≤300；若超標就把內容依字數權重對半切開重產（遞迴）。"""
    no = state['no'] + 1
    vols = []
    for vol, _p, _it in bunits:
        if vol not in vols:
            vols.append(vol)
    vol_span = vols[0] if len(vols) == 1 else (vols[0] + '～' + vols[-1])
    heads = []
    for _vol, pian, _it in bunits:
        if pian not in heads:
            heads.append(pian)
    docx_dir, pdf_dir = edition_dirs(prefix, two)
    os.makedirs(pdf_dir, exist_ok=True); os.makedirs(docx_dir, exist_ok=True)
    # 檔案名：內文 `<base>`、封面＋目錄 `<base>_封面`（各有 DOCX／PDF）
    base = '%s_%s_第%03d冊_%s' % (title, layout, no, prefix) + name_suffix(heads, book)
    cover_base = base + '_封面'
    docx = os.path.join(docx_dir, base + '.docx')
    pdf = os.path.join(pdf_dir, base + '.pdf')
    cdocx = os.path.join(docx_dir, cover_base + '.docx')
    cpdf = os.path.join(pdf_dir, cover_base + '.pdf')
    groups = units_to_groups(bunits)
    kp, cover_entries, cover_pages, cover_size = None, None, None, None
    by_coord = None
    if KEPAN_TEST and book == 'hebian':
        global _KEPAN_MAP
        if _KEPAN_MAP is None:
            _KEPAN_MAP = load_kepan_map()[0]
        by_coord = _KEPAN_MAP
        kp = kepan_booklet_rows(bunits, by_coord)
    # 內文先產一份（書籤即正文真實頁碼），再用它回填封面／科判目錄頁碼
    doc = build_body_docx(title, series, short, heads, groups, is_hebian, two,
                          kepan_by_coord=by_coord, kp=kp, kp_pages=None)
    doc.save(docx)
    if not convert_pdf(docx, pdf):
        raise RuntimeError('PDF 轉換失敗：' + docx)
    outline, _n = EK._outline_pages(pdf)
    # 內文第 1 頁即印刷第 1 頁（無封面／空白分節），目錄印刷頁碼 = PDF 頁碼
    toc_pages = EK._map_pages(outline, [(h, 2) for h in heads], offset=0)
    if kp is not None:
        leaf_page = inline_kepan_pages(pdf, bunits, by_coord, is_hebian)
        kp_page = map_kp_toc_pages(kp, leaf_page)
        front_idx = [i for i, (r, _h) in enumerate(kp) if kp_depth(r) <= FRONT_TOC_DEPTH]
        kp_front = [kp[i] for i in front_idx]
        kp_front_pages = {j: kp_page.get(i) for j, i in enumerate(front_idx)}
        # 第 2 次產內文：把真實頁碼填進「本冊科判目錄」（四層；頁數不變，僅數字）
        doc = build_body_docx(title, series, short, heads, groups, is_hebian, two,
                              kepan_by_coord=by_coord, kp=kp_front, kp_pages=kp_front_pages)
        doc.save(docx)
        if not convert_pdf(docx, pdf):
            raise RuntimeError('PDF 轉換失敗（回填頁碼）：' + docx)
        cover_entries, cover_pages, level = build_cover_kepan_entries(
            heads, kp, kp_page, toc_pages)
        cover_size = 9.5 if level else 14
        print('    科判 %d 科（內文前目錄 %d 科／%d 層）；封面目錄 %d 列（科判 %s）' %
              (len(kp), len(kp_front), FRONT_TOC_DEPTH, len(cover_entries),
               ('%d 層' % level) if level >= 0 else '1 層・每篇截斷'), flush=True)
    cdoc = build_cover_docx(title, series, short, prefix, vol_span, no, gi, total,
                            heads, two, book, cover_pages if cover_pages is not None else toc_pages,
                            cover_entries=cover_entries, cover_size=cover_size)
    cdoc.save(cdocx)
    if not convert_pdf(cdocx, cpdf):
        raise RuntimeError('封面 PDF 轉換失敗：' + cdocx)
    from pypdf import PdfReader
    pages = len(PdfReader(pdf).pages)
    if pages > MAX_PAGES and KEPAN_NO_SPLIT:
        print('    ⚠ 內文 %d 頁 > %d 頁：測試模式依指示不拆冊' % (pages, MAX_PAGES), flush=True)
    elif pages > MAX_PAGES:
        if len(bunits) > 1:
            for p in (docx, pdf, cdocx, cpdf):
                if os.path.exists(p):
                    os.remove(p)
            weights = [max(1, item_chars(u[2], is_hebian)) for u in bunits]
            half = sum(weights) / 2
            acc, mid = 0, 1
            for i, w in enumerate(weights):
                acc += w
                if acc >= half and i + 1 < len(bunits):
                    mid = i + 1
                    break
            return (emit_booklet(bunits[:mid], title, series, short, prefix,
                                 layout, is_hebian, two, state, gi, total, book) +
                    emit_booklet(bunits[mid:], title, series, short, prefix,
                                 layout, is_hebian, two, state, gi, total, book))
        raise RuntimeError('單一內容超過 %d 頁，無法分冊：%s' % (MAX_PAGES, base))
    state['no'] = no
    print('  %s：內文 %d 頁＋封面 1 頁（%d 篇）' % (base, pages, len(heads)), flush=True)
    return [{'base': base, 'cover_base': cover_base, 'cover_pages': 1,
             'pages': pages, 'layout': layout, 'edition': prefix,
             'book': book, 'no': no, 'heads': heads}]


def prune_stale(all_made):
    """全量重建後清除影印版目錄中不在本次產出的過時檔。

    分冊隨欄寬／分頁變動時，舊命名（如「第003冊_第4篇~第8篇」）不再產生，
    若不清會殘留並被 make_bundles 的 glob 一併打包進 ZIP。以本次 index 的
    base 集合為準，只刪 .docx/.pdf。
    """
    made_bases = {it['base'] for it in all_made}
    made_bases |= {it['cover_base'] for it in all_made if it.get('cover_base')}
    n = 0
    for prefix, layout, two, _b, _t in EDITIONS:
        ddocx, dpdf = edition_dirs(prefix, two)
        for d in (ddocx, dpdf):
            if not os.path.isdir(d):
                continue
            for fn in sorted(os.listdir(d)):
                if not fn.endswith(('.docx', '.pdf')):
                    continue
                if fn.rsplit('.', 1)[0] not in made_bases:
                    os.remove(os.path.join(d, fn))
                    print('  清除過時孤兒：%s' % fn, flush=True)
                    n += 1
    return n


def collect_vols(book):
    if book == 'hebian':
        return [(vol, EH.load_vol(vol)) for vol in EH.VOLS]
    rows = EK.load_rows(book)
    vols = OrderedDict()
    for r in rows:
        vols.setdefault(r.get('vol') or '卷首', []).append(r)
    return list(vols.items())


def main():
    global TEST_ROOT, KEPAN_TEST, KEPAN_NO_SPLIT, LEFT_RATIO_ADD, FRONT_TOC_DEPTH
    ap = argparse.ArgumentParser()
    ap.add_argument('--book', default='', help='只處理指定 book slug（寫入測試版）')
    ap.add_argument('--vol', default='', help='只處理指定卷（寫入測試版）')
    ap.add_argument('--edition', default='', help='只處理指定版本前綴（影印版）')
    ap.add_argument('--layout', choices=('single', 'double'), default='')
    ap.add_argument('--official', action='store_true',
                    help='配合部分重建，仍寫入正式目錄並合併更新 index.json')
    ap.add_argument('--kepan-test', action='store_true',
                    help='行事鈔科判目錄測試（封面科判兩層／內文前雙欄全科判目錄／逐科嵌原文前）')
    ap.add_argument('--no-split', action='store_true', help='超過 400 頁不拆冊（僅警示）')
    ap.add_argument('--left-ratio', type=int, default=0,
                    help='測試：合編原文欄比例 +N（現行基準 33:67，−1 為 32:68、−2 為 31:69）')
    ap.add_argument('--test-tag', default='', help='測試輸出子目錄後綴（避免多組互相覆蓋）')
    ap.add_argument('--front-toc-depth', type=int, default=0,
                    help='測試：內文前科判目錄層數（預設 4，可試 5／6 層）')
    a = ap.parse_args()
    KEPAN_TEST = a.kepan_test
    KEPAN_NO_SPLIT = a.no_split
    LEFT_RATIO_ADD = a.left_ratio
    if a.front_toc_depth > 0:
        FRONT_TOC_DEPTH = a.front_toc_depth
    test = (bool(a.book or a.vol or a.layout or a.edition or a.kepan_test)
            and not a.official)
    if test:
        TEST_ROOT = os.path.join(B, '白話對照本',
                                 '影印版_測試' + ('_' + a.test_tag if a.test_tag else ''))
        print('部分重建：寫入 %s（不影響正式影印版）' % TEST_ROOT, flush=True)
    if KEPAN_TEST:
        if a.book and a.book != 'hebian':
            raise SystemExit('--kepan-test 目前僅支援行事鈔合編（--book hebian）')
        r = COL_RATIO['hebian']
        print('行事鈔科判目錄測試：欄比 %d:%d、超 400 頁%s' %
              (r[0] + LEFT_RATIO_ADD, r[1] - LEFT_RATIO_ADD,
               '不拆' if KEPAN_NO_SPLIT else '自動拆'), flush=True)
    from canonical_guard import validate_all
    if not validate_all():
        raise SystemExit('定稿守門失敗，拒絕產生影印版')
    print('影印版範圍：戒疏、業疏、尼鈔、義鈔、合編（行事鈔／資持記僅供合編來源，不單獨出）',
          flush=True)
    os.makedirs(ROOT, exist_ok=True)
    all_made = []
    for prefix, layout, two, body_pt, tr_pt in EDITIONS:
        if a.edition and a.edition != prefix:
            continue
        if a.layout == 'single' and two:
            continue
        if a.layout == 'double' and not two:
            continue
        set_layout_fonts(body_pt, tr_pt)
        print('\n版本：%s（%s，原文 %dpt／白話 %dpt）' %
              (prefix, layout, body_pt, tr_pt), flush=True)
        # 加速：同版本內各書獨立（各自 state／輸出目錄），並行量測與裝冊；
        # 同批字級全域量固定、每次轉換獨立 LO profile，ex.map 保序。
        def _one_book(bts):
            book, title, series = bts
            set_col_widths(book)   # 依書設定雙欄原文／白話欄寬（執行緒隔離）
            # 每本書各自從 001 起編號
            state = {'no': 0}
            vols_data = collect_vols(book)
            if KEPAN_TEST and book == 'hebian':
                coords = iter(kepan_coords())
                vols_data = [(v, [it + (next(coords),) if it[0] == 'p' else it
                                  for it in items])
                             for v, items in vols_data]
                assert next(coords, None) is None, '科判座標數與合編段落數不符'
            if a.vol:
                vols_data = [(v, its) for v, its in vols_data if v == a.vol]
                if not vols_data:
                    return []
            is_hebian = (book == 'hebian')
            pian_groups = make_pian_groups(book, vols_data, is_hebian)
            if not pian_groups:
                return []
            units = build_units(pian_groups)
            expected = (sum(1 for _v, items in vols_data for it in items if it[0] == 'p')
                        if is_hebian else sum(len(items) for _v, items in vols_data))
            assert len(units) == expected, \
                '分冊後段落數與來源不一致：%s %s %s' % (book, prefix, layout)
            by_pian = OrderedDict()
            for u in units:
                by_pian.setdefault(u[1], []).append(u)
            if book in CUT_ANCHORS and not a.vol:
                # 合編／戒疏：依使用者確認的語意錨點切分，省去整書量測
                print('  錨點切分 %s %s（%d 冊）…' %
                      (book, layout, len(CUT_ANCHORS[book]) + 1), flush=True)
                booklets = pack_by_anchors(units, CUT_ANCHORS[book], is_hebian)
            else:
                print('  量測 %s %s（%d 篇）…' % (book, layout, len(pian_groups)), flush=True)
                pian_pages = measure_pian_pages(title, series, SHORT[book], units,
                                                is_hebian, two)
                # 戒疏雙欄「卷首＋第1篇」綁定同冊：2026-12-26 縮邊距後實測 235+162=397 頁 ≤400，
                # 可完整不拆第1篇；glue 作為保險，避免 DP 把 397 頁的兩篇分開而誤拆篇。
                glue = ('卷首', '第1篇') if (book == 'jieshu' and two) else ()
                booklets = pack_whole_pian(by_pian, pian_pages, is_hebian, glue=glue)
            assert sum(len(b) for b in booklets) == len(units), \
                '分冊後段落數與來源不一致：%s %s %s' % (book, prefix, layout)
            made = []
            for gi, bunits in enumerate(booklets, 1):
                made += emit_booklet(bunits, title, series, SHORT[book],
                                     prefix, layout, is_hebian, two, state,
                                     gi, len(booklets), book)
            return made

        if a.book:
            book_list = [x for x in BOOKS if x[0] == a.book]
        elif KEPAN_TEST:
            book_list = [x for x in BOOKS if x[0] == 'hebian']
        else:
            book_list = BOOKS
        workers = max(1, min(6, int(os.environ.get('PDF_WORKERS', '4'))))
        ed_made = []
        with ThreadPoolExecutor(max_workers=workers) as ex:
            for made in ex.map(_one_book, book_list):
                ed_made += made
        all_made += ed_made
    if not test:
        made = all_made
        if a.official and os.path.exists(INDEX):
            # 只替換本次重建的 (edition, layout) 項目，其餘版本保留
            hit = set()
            for prefix, layout, two, _b, _t in EDITIONS:
                if a.edition and a.edition != prefix:
                    continue
                if a.layout == 'single' and two:
                    continue
                if a.layout == 'double' and not two:
                    continue
                hit.add((prefix, layout))
            old = json.load(io.open(INDEX, encoding='utf-8'))
            # 部分重建只替換本次涵蓋的 (edition, layout, book)，其餘版本／書保留
            kept = [it for it in old['items']
                    if (it.get('edition'), it.get('layout')) not in hit
                    or (a.book and it.get('book') != a.book)]
            made = kept + all_made
        idx = {'max_pages': MAX_PAGES, 'editions': len(EDITIONS),
               'books': len(BOOKS), 'volumes': len(made), 'items': made}
        io.open(INDEX, 'w', encoding='utf-8', newline='\n').write(
            json.dumps(idx, ensure_ascii=False, indent=1) + '\n')
        # 僅完整全量重建（無局部過濾、非 --official 合併）清過時孤兒，以最終完整清單為準
        if not (a.book or a.vol or a.edition or a.layout or a.official):
            prune_stale(made)
    final = all_made if test else made
    print('\n影印版完成：%d 冊，最多 %d 頁（單欄／雙欄，每本各自從 001 起）' %
          (len(final), max([x['pages'] for x in final] or [0])), flush=True)


if __name__ == '__main__':
    main()
