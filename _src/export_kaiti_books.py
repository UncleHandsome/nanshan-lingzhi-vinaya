# -*- coding: utf-8 -*-
"""六書白話對照本：標楷體 14pt、緊湊排版、單欄／雙欄 DOCX＋PDF。

2026-12-20 排版體例根源改造：
- 封面→凡例→目錄（含頁碼）→正文→版權說明；封面無頁首頁尾頁碼。
- 標題使用 Heading 1／2（大綱層級），LibreOffice 轉 PDF 自動產生書籤。
- 頁眉以 STYLEREF 動態顯示當前分卷／篇名。
- 目錄頁碼以兩趟產生（先轉 PDF 讀書籤頁碼，再回填目錄重轉）。
- 白話段落略縮字級、縮排並加淡色左邊線，與原文視覺區隔。
- 各分卷（篇）另起新頁；末頁寡行時自動微調行距重排一次。

執行：
  python -X utf8 _src/export_kaiti_books.py
"""
import argparse
import io
import json
import os
import re
import shutil
import subprocess
import sys
import unicodedata
import uuid
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.text import (WD_ALIGN_PARAGRAPH, WD_TAB_ALIGNMENT,
                            WD_TAB_LEADER)
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


SOFFICE = shutil.which('soffice') or r'C:\Program Files\LibreOffice\program\soffice.exe'
FONT = 'DFKai-SB'  # 標楷體
BODY_PT = 13       # 單欄／雙欄皆 原文 13／白話 12（與影印版一致）
TR_PT = 12
LABEL_PT = 10.5


def set_layout_fonts(two):
    """一般版與影印版共用字級：單欄／雙欄皆 原文 13／白話 12。"""
    global BODY_PT, TR_PT
    BODY_PT, TR_PT = 13, 12


def build_stamp():
    """回傳 (commit 短碼, 產生時間字串)，供封面版本資訊行使用。"""
    import subprocess
    import time
    h = (os.environ.get('BOOKS_STAMP') or '').strip()
    if not h:
        try:
            h = subprocess.run(['git', 'rev-parse', '--short', 'HEAD'], cwd=B,
                               capture_output=True, text=True).stdout.strip()
        except Exception:
            pass
    return (h or 'nogit'), time.strftime('%Y-%m-%d %H:%M')


def version_line(two, body_pt=None, tr_pt=None, mono=False):
    """封面版本資訊行：字體／字級／版面／定稿 commit／時間（一般版與影印版共用）。"""
    _h, _ts = build_stamp()
    bp = BODY_PT if body_pt is None else body_pt
    tp = TR_PT if tr_pt is None else tr_pt
    lay = '雙欄' if two else '單欄'
    tag = '黑白影印・' if mono else ''
    return '標楷體 原文 %gpt／白話 %gpt・%s・%s緊湊排版・定稿 commit %s・%s' % (
        bp, tp, lay, tag, _h, _ts)
SRC_COLOR = RGBColor(0x6B, 0x5B, 0x4A)
TR_COLOR = RGBColor(0x1F, 0x1B, 0x16)
GREY = RGBColor(0x66, 0x66, 0x66)
VOL_COLOR = RGBColor(0x8B, 0x5E, 0x3C)
CHUNK_COLOR = RGBColor(0x6B, 0x5B, 0x4A)
TR_BORDER = 'C9BFAE'
LABEL_COLORS = {
    '疏文': RGBColor(0x8B, 0x5E, 0x3C),
    '記文': RGBColor(0x3F, 0x6F, 0x8F),
    '鈔文': RGBColor(0x7A, 0x5C, 0x3E),
    '律文': RGBColor(0x7A, 0x6A, 0x3A),
    '註文': RGBColor(0x6B, 0x6B, 0x6B),
    '序文': RGBColor(0x8A, 0x5A, 0x7A),
    '跋文': RGBColor(0x7A, 0x5A, 0x8A),
    '羯磨文': RGBColor(0x5A, 0x6F, 0x7A),
}
LABELS = tuple(LABEL_COLORS)
OUT = {
    '單欄': (os.path.join(B, '白話對照本', '標楷_單欄_DOCX'), os.path.join(B, '白話對照本', '標楷_單欄_PDF')),
    '雙欄': (os.path.join(B, '白話對照本', '標楷_雙欄_DOCX'), os.path.join(B, '白話對照本', '標楷_雙欄_PDF')),
}
# 行事鈔／資持記不再單獨出書，只出句級合編本
BOOKS = [
    ('jieshu', '四分律含注戒本疏行宗記', '南山三大部之二'),
    ('yeshu', '四分律刪補隨機羯磨疏', '南山三大部之三'),
    ('nicao', '四分比丘尼鈔', '南山五大部之四'),
    ('yichao', '四分律拾毗尼義鈔', '南山五大部之五'),
    ('beilan', '南山律在家備覽略編', '南山律在家備覽略編'),
]


def set_run(run, size=BODY_PT, bold=False, color=None):
    run.font.name = FONT
    run._element.get_or_add_rPr().rFonts.set(qn('w:eastAsia'), FONT)
    run.font.size = Pt(size)
    run.bold = bold
    if color is not None:
        run.font.color.rgb = color


# ---------- 罕見字字體回退（一般版／合編／影印版共用） ----------
# 標楷體 DFKai-SB（kaiu.ttf，22186 字）未收錄定稿中的 155 個罕見字（2724 次）。
# LibreOffice 轉 PDF 時對這些字走系統回退，但同一字在不同位置時而畫出、時而空白
# （實測影印版 p.346 的 𬖴／𪍿 與一般版合編第07冊皆有開天窗），且字體跳動。
# 根治：在 DOCX 層對每個缺字「逐字」以 w:eastAsia 指定一個確含該字形的系統字體。
# 下表由 fontTools 掃描系統字庫 cmap＋真實輪廓產生（2026-12-24），執行期不需 fontTools。
FALLBACK_GROUPS = {
    'SimSun': '〇㐫㐸㓟㗘㗱㘅㝃㝢㝹㡌㡘㢡㨗㭊㮈㮏㮯㲉㲩㲪㲲㳂㵎㷈㸑㹀㺲㽳㿈㿗䇿䊩䍃䏶䐗䐡䑛䔉䔧䖍䗈䗍䙡䜴䞋䟦䟺䟽䠒䥫䦘䩕䩙䩛䩭䩺䬸䭾䮬䴬䴰䴵䵃',
    'SimSun-ExtB': '𠎝𠓛𠨬𠻳𠽋𠽢𡐊𡨥𡩴𢇲𢡠𢣢𢴤𢶀𢷤𣫍𣭱𣯊𣯟𣯫𣰆𣰽𣼎𣾴𤆬𤘽𤛆𤬛𥇒𥎞𥜒𥢶𥯤𥱼𦁊𦘕𦙄𦚻𦟛𦦨𧂐𧈪𧏙𧙕𧚉𧜼𧝡𧧺𧫎𧵍𧻙𨁑𨃓𨃥𨄔𨤲𨩲𨫼𨶮𨷲𨽻𩍓𩰖𪍿𪟄𪭺𫝽𬖴𭉨𭟎𭡠𭢎𭣋𭮒𭲸𮌎𮒂𮖢𮞏𮡆𮢏𮪏',
    'SimSun-ExtG': '𲇚',
    'Noto Serif SC': '㉠㉡㉢',
}
FONT_FALLBACK = {ch: fam for fam, chars in FALLBACK_GROUPS.items() for ch in chars}


def add_text(par, text, size=BODY_PT, bold=False, color=None, font=None):
    """加入文字；DFKai-SB 未收的罕見字逐字指定回退字體，避免 PDF 開天窗／跳字。

    font 可指定基礎字體（如圖表段的 NSimSun）；缺字仍以 FONT_FALLBACK 指定的字體渲染。
    """
    if not text:
        return
    # 注音符号连续片段内部插 U+2060 WORD JOINER，避免窄栏将「ㄒㄧㄥˊ」拆成两行；
    # LibreOffice 转 PDF 时不输出该零宽字符，文本层仍可得完整音节。
    text = re.sub(
        r'(?<=[\u3105-\u3129\u02C9\u02CA\u02C7\u02CB\u02D9])'
        r'(?=[\u3105-\u3129\u02C9\u02CA\u02C7\u02CB\u02D9])',
        '\u2060', text)
    base = font or FONT
    buf, cur = [], None
    for ch in text:
        fam = FONT_FALLBACK.get(ch, base)
        if fam != cur:
            if buf:
                _add_run(par, ''.join(buf), cur, size, bold, color)
            buf, cur = [ch], fam
        else:
            buf.append(ch)
    if buf:
        _add_run(par, ''.join(buf), cur, size, bold, color)


def _add_run(par, text, font, size, bold, color):
    run = par.add_run(text)
    run.font.name = font
    run._element.get_or_add_rPr().rFonts.set(qn('w:eastAsia'), font)
    run.font.size = Pt(size)
    run.bold = bold
    if color is not None:
        run.font.color.rgb = color
    return run


def shade(par, fill):
    pPr = par._p.get_or_add_pPr()
    shd = OxmlElement('w:shd')
    shd.set(qn('w:fill'), fill)
    pPr.append(shd)


def bottom_border(par, color='D9D2C5', sz='6'):
    pPr = par._p.get_or_add_pPr()
    pbdr = OxmlElement('w:pBdr')
    bottom = OxmlElement('w:bottom')
    bottom.set(qn('w:val'), 'single')
    bottom.set(qn('w:sz'), sz)
    bottom.set(qn('w:space'), '2')
    bottom.set(qn('w:color'), color)
    pbdr.append(bottom)
    pPr.append(pbdr)


def left_border(par, color=TR_BORDER, sz='12'):
    """白話段落淡色左邊線。"""
    pPr = par._p.get_or_add_pPr()
    pbdr = pPr.find(qn('w:pBdr'))
    if pbdr is None:
        pbdr = OxmlElement('w:pBdr')
        pPr.append(pbdr)
    left = OxmlElement('w:left')
    left.set(qn('w:val'), 'single')
    left.set(qn('w:sz'), sz)
    left.set(qn('w:space'), '4')
    left.set(qn('w:color'), color)
    pbdr.append(left)


def page_number(par):
    run = par.add_run()
    f1 = OxmlElement('w:fldChar'); f1.set(qn('w:fldCharType'), 'begin')
    it = OxmlElement('w:instrText'); it.set(qn('xml:space'), 'preserve'); it.text = 'PAGE'
    f2 = OxmlElement('w:fldChar'); f2.set(qn('w:fldCharType'), 'end')
    run._r.append(f1); run._r.append(it); run._r.append(f2)
    set_run(run, 9, False, GREY)


def add_field(par, instr, placeholder='', size=8.5, color=None):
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


def columns(section, num):
    cols = section._sectPr.xpath('./w:cols')
    if cols:
        c = cols[0]
        c.set(qn('w:num'), str(num))
        c.set(qn('w:space'), '300')


def load_rows(book):
    """讀定稿。**保留定稿檔序**（＝原文順序），只依卷分組。

    2026-11-26 修：原本再依 (vol, chunk, raw_start) 排序，但定稿的 chunk
    欄有新舊兩種命名（`卷一上之一` 與 `01a_卷一上之一` 並存），字串排序會把
    同一卷的段落區塊搬來搬去，Word／PDF 內文順序因此錯亂（網站是依 raw_start
    排，所以網站正常）。定稿檔序本身就是 canonical（各卷 raw_start 單調遞增），
    卷內直接保持檔序即可。
    """
    p = os.path.join(B, '定稿', book + '.jsonl')
    rows = [json.loads(x) for x in io.open(p, encoding='utf-8') if x.strip()]
    groups = OrderedDict()
    for r in rows:
        groups.setdefault(r.get('vol') or '卷首', []).append(r)
    return [r for g in groups.values() for r in g]


def parts(row):
    segs = row.get('segments') or []
    if segs:
        out = [(s.get('label') or row.get('label') or '鈔文',
                wrap_cbeta_toc(s.get('display_source') or s.get('source') or ''),
                s.get('translation') or '') for s in segs]
        # 2026-12-03：資持記卷中 1,060 個 CBETA 段落列（key 11396 起，第14篇等
        # 12/1 併入）白話放在 row 層，segments 只帶 display_source、translation
        # 全空；網站（合編）顯示 row.translation。此處若不回退，Word／PDF 會整段
        # 漏掉白話（約 12.7 萬漢字）。只在「所有 segment 白話皆空、row 層有白話」
        # 時回退，且掛回第一個 segment，pair 數不變。
        row_tr = (row.get('translation') or '').strip()
        if row_tr and not any(t.strip() for _l, _s, t in out):
            lab, src, _old = out[0]
            out[0] = (lab, src, row.get('translation') or '')
        return out
    return [(row.get('label') or '鈔文',
             wrap_cbeta_toc(row.get('display_source') or row.get('source') or ''),
             row.get('translation') or '')]


LABEL_PREFIX_RE = re.compile(
    r'(?m)^【(?:%s)】[ \t]*' % '|'.join(re.escape(x) for x in LABELS))


def clean(s):
    """只去行首的段別重複標籤（如「【記文】在說明…」），保留白話內文對段別的行內指涉
    （如「下接【註文】與【律文】『波逸提』」），不再把內文中的【註文】一併刪掉。"""
    s = (s or '').strip()
    return LABEL_PREFIX_RE.sub('', s).strip()


def parts_all(rows):
    """取出 rows 內所有 (label, src, tr) 段（供欄寬估算用）。"""
    out = []
    for kind, obj in _iter_headings(rows):
        if kind != 'vol' and kind != 'chunk':
            out.extend(parts(obj))
    return out


def wrap_cbeta_toc(s):
    """CBETA 原檔的長目錄被壓成一行，排版層按條目還原分行（不改定稿 source）。

    只處理「含 ○篇第X 且條目很多」的目錄段；其餘段落原樣回傳。
    卷標（疏卷X）、篇標（○…篇第X）各成一行，條目每兩個一行（全形空格分隔），
    與 CBETA 網頁版呈現一致。只加換行並移除目錄條目收尾句讀，不改任何漢字，
    定稿 source 不變，故不破壞 canonical_guard 的 source == raw。
    """
    s = (s or '').strip()
    if '○' not in s or '篇第' not in s or s.count('、') < 20:
        return s
    s = re.sub(r'\*+\s*', '\n', s)
    lines = []
    for seg in s.split('\n'):
        seg = seg.strip()
        if not seg:
            continue
        # 以「疏卷第X：」「○…篇第X：」為分段標記，各自獨立成行
        for part in re.split(r'(疏卷第[一二三四五六]：|○[^：]*：)', seg):
            part = part.strip()
            if not part:
                continue
            if part.startswith('疏卷') or part.startswith('○'):
                lines.append(part.rstrip('：'))
                continue
            items = [x.strip() for x in part.split('、') if x.strip()]
            # 去掉尾項末尾的句讀「。」（卷標／篇標前的收尾），文字不增不減
            if items and items[-1].endswith('。'):
                items[-1] = items[-1][:-1]
            for i in range(0, len(items), 2):
                lines.append('\u3000'.join(items[i:i + 2]))
    return '\n'.join(lines)


def chunk_label(ch, vol=''):
    """去掉 chunk 的內部切片代碼前綴，並去掉與卷名重複的前綴。

    定稿 chunk 常把卷名再寫一次（如 vol=卷上、chunk=卷上之上；
    vol=卷一、chunk=01a_卷一上之一），目錄與正文標題一併去掉，
    只留「之上／之下」「上之一／下之二」「之一／之二」等卷內分卷名。
    """
    s = re.sub(r'^\d+[a-z]?_', '', (ch or '').strip())
    # 去掉開頭重複的卷名（卷一／卷上／卷中…），保留「卷首」本身
    if s != '卷首':
        s = re.sub(r'^卷[一二三四五六上中下](?=[之上下一二三四])', '', s)
    return s


def _clear_part(part):
    """清空 header/footer：只留第一個段落並刪掉所有內容。"""
    ps = part.paragraphs
    for extra in list(ps)[1:]:
        extra._element.getparent().remove(extra._element)
    p0 = part.paragraphs[0]
    for r in list(p0.runs):
        r._element.getparent().remove(r._element)
    for child in list(p0._element):
        if child.tag.endswith('}pPr'):
            continue
        p0._element.remove(child)


def setup_styles(doc, tight=False):
    """Normal 與 Heading 1／2 樣式：大綱層級供 PDF 書籤與動態頁眉使用。"""
    st = doc.styles['Normal']
    st.font.name = FONT
    st.element.rPr.rFonts.set(qn('w:eastAsia'), FONT)
    st.font.size = Pt(BODY_PT)
    st.paragraph_format.space_before = Pt(0)
    st.paragraph_format.space_after = Pt(0)
    st.paragraph_format.line_spacing = 1.0
    for name, size, color, sb, sa in (
            ('Heading 1', 16, VOL_COLOR, 6, 2),
            ('Heading 2', 11, CHUNK_COLOR, 3, 1)):
        try:
            hs = doc.styles[name]
        except KeyError:
            continue
        hs.font.name = FONT
        hs.element.rPr.rFonts.set(qn('w:eastAsia'), FONT)
        hs.font.size = Pt(size)
        hs.font.bold = True
        hs.font.color.rgb = color
        hs.paragraph_format.space_before = Pt(sb)
        hs.paragraph_format.space_after = Pt(sa)
        hs.paragraph_format.keep_with_next = True
        hs.paragraph_format.line_spacing = 1.0


def page_setup(doc):
    sec = doc.sections[0]
    sec.page_width = Cm(21.0); sec.page_height = Cm(29.7)
    sec.top_margin = Cm(1.5); sec.bottom_margin = Cm(1.4)
    sec.left_margin = Cm(1.5); sec.right_margin = Cm(1.5)


def _section_header(section, title, right_text, dynamic=False, placeholder=''):
    try:
        section.header.is_linked_to_previous = False
        section.footer.is_linked_to_previous = False
    except Exception:
        pass
    _clear_part(section.header)
    hp = section.header.paragraphs[0]
    hp.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    set_run(hp.add_run('%s　' % title), 8.5, False, GREY)
    if dynamic:
        add_field(hp, 'STYLEREF "Heading 2" \\* MERGEFORMAT', placeholder, 8.5, GREY)
    else:
        set_run(hp.add_run(right_text), 8.5, False, GREY)
    bottom_border(hp)
    _clear_part(section.footer)
    fp = section.footer.paragraphs[0]
    fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
    page_number(fp)


def header_footer(section, title, vol, cover=False, kind='body', placeholder=''):
    """kind: cover / fanli / toc / body"""
    if cover:
        try:
            section.header.is_linked_to_previous = False
            section.footer.is_linked_to_previous = False
        except Exception:
            pass
        _clear_part(section.header)
        _clear_part(section.footer)
        return
    if kind == 'fanli':
        _section_header(section, title, '凡　例')
    elif kind == 'toc':
        _section_header(section, title, '目　錄')
    else:
        _section_header(section, title, vol, dynamic=True, placeholder=placeholder)


def add_title(doc, title, series, vol='', author=None, subtitle=None, booklet=None,
              edition_label=None, mono=False, booklet_pad=2, ver_line=None):
    """首頁封面（與本冊目錄同頁）；booklet 為該書自 01 起之冊號。

    一般版與影印版共用此封面設計；mono=True 採黑白灰階配色（影印版），
    edition_label 可覆蓋版本行文字，booklet_pad 控制冊號位數。
    """
    _start = len(doc.paragraphs)
    if mono:
        c_main = RGBColor(0x1A, 0x1A, 0x1A)
        c_ed = RGBColor(0x33, 0x33, 0x33)
        c_num = RGBColor(0x22, 0x22, 0x22)
        c_vol = RGBColor(0x22, 0x22, 0x22)
        c_grey = RGBColor(0x44, 0x44, 0x44)
    else:
        c_main = RGBColor(0x3C, 0x2A, 0x1A)
        c_ed = RGBColor(0x8B, 0x5E, 0x3C)
        c_num = RGBColor(0x6B, 0x5B, 0x4A)
        c_vol = RGBColor(0x6B, 0x5B, 0x4A)
        c_grey = GREY
    p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(26)
    set_run(p.add_run(title), 22, True, c_main)
    p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(6)
    p.paragraph_format.space_after = Pt(6)
    set_run(p.add_run(edition_label or '白話對照本'), 15, True, c_ed)
    if booklet:
        p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_after = Pt(4)
        set_run(p.add_run('第 %0*d 冊' % (booklet_pad, booklet)), 13, True, c_num)
    if subtitle:
        p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_after = Pt(4)
        set_run(p.add_run(subtitle), 10.5, False, c_grey)
    if vol:
        p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_after = Pt(4)
        set_run(p.add_run(vol), 14, True, c_vol)
    p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    set_run(p.add_run(series + '　' + (author or '唐·道宣律師　撰／述')), 10, False, c_grey)
    if ver_line is not None:
        p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_before = Pt(6)
        set_run(p.add_run(ver_line), 9.5, False, c_grey)
    # 封面標題段落統一用倍數行距 1.0，避免繼承影印版 Normal 的固定 Pt(LINE_PT)
    # 而把 22pt 書名等大字壓扁／裁切；正文段落各自設固定行距，不受影響。
    for p in doc.paragraphs[_start:]:
        p.paragraph_format.line_spacing = 1.0


LABEL_DESC = {
    '疏文': '道宣律師疏文',
    '記文': '宋·元照律師記文',
    '鈔文': '道宣律師《四分律刪繁補闕行事鈔》',
    '律文': '《四分律》戒本原文',
    '註文': '底本夾註',
    '序文': '序、跋、題記等',
    '跋文': '跋文',
    '羯磨文': '《隨機羯磨》原文',
    '說明': '底本說明與編例',
}

FANLI_LINES = [
    '一、本書為白話對照本，原文依底本分卷分段，逐段以「原文／白話」對照編排。',
    '二、段別標籤：{labels}。各標籤以不同顏色標示，白話段落另加淡色左邊線以資區別。',
    '三、校勘體例：底本異體字、古字原則保留；底本明顯訛脫或異文，於白話以「（按：…）」說明，原文欄保留底本字形。',
    '四、注音體例：反切、直音保留原文；今讀一律以注音符號標示；梵語等外文轉寫保留拉丁字母。',
    '五、譯文體例：以現代語體翻譯；譯者補充說明一律置於「（按：…）」內，補充資料另標「補註：」。',
    '六、書名簡稱：首次或需要時用全稱，其後或用通行簡稱，如《薩婆多論》（《薩婆多毘尼毘婆沙》）、《多論》、《事鈔》（《行事鈔》）、《業疏》（《隨機羯磨疏》）、《戒疏》（《含注戒本疏》）、《濟緣記》、《行宗記》、《資持記》、《見》（《善見律毘婆沙》）、《母論》（《毘尼母論》）等。',
    '七、本電子版由定稿資料自動排版，Word 與 PDF 同源；封面、凡例、目錄、書籤與頁眉均為自動產生。',
]


def add_fanli(doc, title, labels, extra=None):
    """凡例頁：說明段別標籤、校勘、注音、譯文與書名簡稱體例。"""
    p = doc.add_paragraph(style='Heading 1')
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(6)
    p.paragraph_format.space_after = Pt(14)
    set_run(p.add_run('凡　例'), 18, True, VOL_COLOR)
    labs = '、'.join('【%s】%s' % (x, LABEL_DESC.get(x, '')) for x in labels)
    lines = list(FANLI_LINES)
    lines[1] = lines[1].format(labels=labs or '【疏文】【記文】')
    if extra:
        lines.insert(0, extra)
    nums = '一二三四五六七八九十'
    lines = [re.sub(r'^[一二三四五六七八九十]、', '%s、' % nums[i], ln)
             for i, ln in enumerate(lines)]
    for ln in lines:
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.LEFT
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(7)
        p.paragraph_format.line_spacing = 1.25
        p.paragraph_format.first_line_indent = Cm(0.0)
        set_run(p.add_run(ln), 12, False, TR_COLOR)


def add_toc(doc, entries, pages, two_col=False, mono=False, size=10.5, half=False):
    """本冊目錄：與封面同頁，緊湊列示本冊所含卷／篇，附頁碼。

    two_col=True 時採雙欄排布（不截斷、不顯示「等共 N 篇」）：
    先填滿左欄、放不下才溢到右欄，不是兩欄平分。mono=True 採黑白灰階。
    """
    c_title = RGBColor(0x1A, 0x1A, 0x1A) if mono else VOL_COLOR
    c_l1 = RGBColor(0x22, 0x22, 0x22) if mono else VOL_COLOR
    c_l2 = RGBColor(0x44, 0x44, 0x44) if mono else CHUNK_COLOR
    c_pg = RGBColor(0x44, 0x44, 0x44) if mono else GREY
    p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(12)
    p.paragraph_format.space_after = Pt(6)
    p.paragraph_format.line_spacing = 1.0
    set_run(p.add_run('本冊目錄'), 14, True, c_title)
    if not entries:
        return
    if two_col:
        # 單欄可容納的行數：A4 29.7cm − 上下邊界 2.6cm − 封面標題區約 7cm
        # ≈ 20cm；每列約 9.5pt＋1pt ≈ 0.37cm → 約 54 列，保守取 46 留換行餘量。
        # half=True：拆成左右兩半（尼鈔等短目錄），兩欄均分、字級加大。
        n = len(entries)
        left_cap = (n + 1) // 2 if half else 46
        left_n = min(n, left_cap)
        cols = [list(enumerate(entries[:left_n])),
                [(i + left_n, e) for i, e in enumerate(entries[left_n:])]]
        tbl = doc.add_table(rows=1, cols=2)
        tbl.autofit = False
        for ci, w in enumerate((8.7, 8.7)):
            tbl.columns[ci].width = Cm(w)
        row = tbl.rows[0]
        no_row_split(row)
        for ci, col in enumerate(cols):
            cell = row.cells[ci]
            cell.width = Cm(8.7)
            first = True
            for i, (text, level) in col:
                p = cell.paragraphs[0] if first else cell.add_paragraph()
                first = False
                pf = p.paragraph_format
                pf.space_before = Pt(0)
                pf.space_after = Pt(1)
                pf.line_spacing = 1.0
                pf.left_indent = Cm(0 if level == 1 else 0.3)
                pf.tab_stops.add_tab_stop(
                    Cm(8.4), WD_TAB_ALIGNMENT.RIGHT, WD_TAB_LEADER.DOTS)
                set_run(p.add_run(text), (size if level == 1 else size - 0.5),
                        level == 1, c_l1 if level == 1 else c_l2)
                pg = (pages or {}).get(i, '0')
                set_run(p.add_run('\t' + str(pg)), size - 0.5, False, c_pg)
        return
    for i, (text, level) in enumerate(entries):
        p = doc.add_paragraph()
        pf = p.paragraph_format
        pf.space_before = Pt(1)
        pf.space_after = Pt(1)
        pf.line_spacing = 1.0
        pf.left_indent = Cm(0 if level == 1 else 0.7)
        pf.tab_stops.add_tab_stop(Cm(17.5), WD_TAB_ALIGNMENT.RIGHT, WD_TAB_LEADER.DOTS)
        set_run(p.add_run(text), 11 if level == 1 else 10, level == 1,
                VOL_COLOR if level == 1 else CHUNK_COLOR)
        pg = (pages or {}).get(i, '0')
        set_run(p.add_run('\t' + str(pg)), 10, False, GREY)


def add_colophon(doc, title, series, author, layout):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.page_break_before = True
    p.paragraph_format.space_before = Pt(120)
    p.paragraph_format.space_after = Pt(10)
    set_run(p.add_run(title), 18, True, RGBColor(0x3C, 0x2A, 0x1A))
    lines = [
        '白話對照本',
        series,
        author,
        '底本：CBETA 電子佛典（詳見各卷卷首說明）',
        '排版：標楷體、A4、%s' % layout,
        '本版由定稿資料自動排版產生，Word 與 PDF 同源。',
    ]
    for ln in lines:
        p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(5)
        set_run(p.add_run(ln), 10.5, False, GREY)


def _heading_par(doc, text, level, first=False, page_break=False):
    p = doc.add_paragraph(style='Heading %d' % level)
    pf = p.paragraph_format
    pf.space_before = Pt(0 if (first and level == 1) else (6 if level == 1 else 3))
    pf.space_after = Pt(2 if level == 1 else 1)
    pf.line_spacing = 1.0
    pf.keep_with_next = True
    if page_break:
        pf.page_break_before = True
    if level == 1:
        set_run(p.add_run(text), 16, True, VOL_COLOR)
        bottom_border(p, 'B9AD95', '8')
    else:
        set_run(p.add_run(text), 11, True, CHUNK_COLOR)
    return p


def _cell_bottom_border(cell):
    """表格儲存格淡底線（段與段之間的分隔）。"""
    tcPr = cell._tc.get_or_add_tcPr()
    borders = OxmlElement('w:tcBorders')
    bottom = OxmlElement('w:bottom')
    bottom.set(qn('w:val'), 'single')
    bottom.set(qn('w:sz'), '4')
    bottom.set(qn('w:space'), '0')
    bottom.set(qn('w:color'), 'D9D0BE')
    borders.append(bottom)
    tcPr.append(borders)


def _cell_left_border(cell, color=TR_BORDER, sz='12'):
    tcPr = cell._tc.get_or_add_tcPr()
    borders = tcPr.find(qn('w:tcBorders'))
    if borders is None:
        borders = OxmlElement('w:tcBorders')
        tcPr.append(borders)
    left = OxmlElement('w:left')
    left.set(qn('w:val'), 'single')
    left.set(qn('w:sz'), sz)
    left.set(qn('w:space'), '0')
    left.set(qn('w:color'), color)
    borders.append(left)


def _cell_para(cell, first, gap=1):
    if first and cell.paragraphs:
        p = cell.paragraphs[0]
    else:
        p = cell.add_paragraph()
    # 2026-12-20：不要用 JUSTIFY。LibreOffice 轉 PDF 時會把段落最後一行
    # 也拉開字距（「荒 謬 ！ 〕」），改用靠左對齊，右緣自然不齊。
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(gap)
    p.paragraph_format.line_spacing = 1.0
    return p


def no_row_split(row):
    """避免 Word 表格列跨頁拆開（雙欄一列＝一對原文／白話）。"""
    trPr = row._tr.get_or_add_trPr()
    el = OxmlElement('w:cantSplit')
    trPr.append(el)


DIAGRAM_CHARS = '┬├└┘┐┌│─▲┼┴┤╭╮╰╯'


def _fit_pt(line, base=9.0, cap=54.0):
    """圖表行依全形寬度自動縮排字級，避免折行破壞對齊（下限 6pt）。"""
    w = 0.0
    for c in line:
        w += 1.0 if unicodedata.east_asian_width(c) in 'WF' else 0.5
    if w <= cap:
        return base
    return max(6.0, round(base * cap / w, 1))


def is_diagram(src, tr):
    """判斷是否為 ASCII 框圖段。

    2026-12-25 根源修正：舊判據「白話含 4 個以上框線字元」會把散文中的 ── 破折號、
    引述的「┐├」連接線誤判為框圖，致整列跨欄合併、失去雙欄對照線（如合編結界圖
    與卷上之一記文）。改為：原文須有框線結構，或白話須有 ≥2 行以框線字元起頭；
    並由 split_diagram_block() 將「原文散文＋白話重繪框圖」拆成對照列＋全寬圖列。
    """
    s = src or ''
    t = tr or ''
    if sum(1 for c in s if c in DIAGRAM_CHARS) >= 2:
        return True
    if '\n' in s and any(c in s for c in '┌┐└┘├┤┬┴┼'):
        return True
    t_lines = [ln.lstrip() for ln in t.split('\n') if ln.strip()]
    if sum(1 for ln in t_lines if ln and ln[0] in DIAGRAM_CHARS) >= 2:
        return True
    # 2026-12-25：白話中以全形「｜」分隔的整理表格（如業疏三宗戒體比較簡表），
    # 窄欄會把書名號與詞組腰斬，與框圖同採全寬獨立列。
    return sum(1 for ln in t_lines if ln.count('｜') >= 3) >= 2


def split_diagram_block(tr):
    """由白話譯文中抽出連續框圖／「｜」表格區塊（含緊邻圖題表題），回傳 (其餘散文, 框圖)。

    供雙欄渲染：原文為散文、白話附重繪框圖或整理表格時，先把散文留在新舊對照列，
    框圖／表格另以全寬獨立列呈現，避免整段原文被一併併入全寬而失去對照線。
    """
    lines = (tr or '').split('\n')
    idx = [i for i, ln in enumerate(lines)
           if ln.strip() and (ln.lstrip()[0] in DIAGRAM_CHARS or ln.count('｜') >= 3)]
    if len(idx) < 2:
        return tr or '', ''
    a, b = idx[0], idx[-1]
    found = False
    for j in range(a - 1, max(-1, a - 11), -1):
        s = lines[j].strip()
        if ('圖' in s or '表' in s) and ('【' in s or '示意' in s):
            a = j
            found = True
            break
    if not found:
        for _ in range(2):
            if a > 0:
                prev = lines[a - 1].strip()
                if prev and len(prev) <= 40 and prev[-1] not in '。；！？':
                    a -= 1
                else:
                    break
            else:
                break
    while b + 1 < len(lines) and not lines[b + 1].strip():
        b += 1
    prose = '\n'.join(lines[:a] + lines[b + 1:]).strip()
    diagram = '\n'.join(lines[a:b + 1]).strip()
    return prose, diagram


# ── 框圖／表格全寬渲染（一般版、合編、影印版三套共用）──────────
DIAG_FONT = 'NSimSun'   # LibreOffice 對應 SimSun：漢字與 ┌─┐│└┘ 等寬，縮排不歪
DIAG_CHUNK = 32         # 每全寬列最多行數，避免單列過高被 LibreOffice 無視 cantSplit 而跨頁撕裂

_OPEN_CLOSE = (('〔', '〕'), ('（', '）'), ('【', '】'), ('「', '」'))


def _bracket_delta(line):
    """回傳該行未配對的開括號數（負值表 closing 多於 opening）。"""
    d = 0
    for o, c in _OPEN_CLOSE:
        d += line.count(o) - line.count(c)
    return d


def diagram_chunks(lines, max_lines=DIAG_CHUNK):
    """依括號成對切分框圖行，絕不在 〔…〕／（…）／【…】 中間切開，也不讓懸空 │ 落單頁尾。"""
    chunks, cur, depth = [], [], 0
    def box(line):
        return sum(1 for c in line if c in '│├└┌┐┘┤─')
    for ln in lines:
        if not ln.strip():
            continue
        d = _bracket_delta(ln)
        if cur and len(cur) >= max_lines and depth <= 0 and d <= 0 \
           and not ln.lstrip().startswith(('〕', '）', '】', '」', '│', '├', '└', '┘', '┤')) \
           and box(cur[-1]) >= 0:
            chunks.append(cur)
            cur = []
        cur.append(ln)
        depth = max(0, depth + d)
    if cur:
        chunks.append(cur)
    return chunks


def coalesce_diagram_items(items, max_lines=4):
    """把 Continuous 的單行／短行框圖碎片合併成一個圖表項，只保留一次段別標籤。

    例如資持記「不可學止持九句」九行在定稿中分拆成 9 列（12904–12912），
    舊渲染器逐列觸發全寬圖表，致左欄重複 9 次【記文】且圖被散段切碎。
    items 元素為 (label, src, tr) 或 (label, src, tr, note)；回傳同形列表。
    """
    out = []
    buf = None
    def unpack(it):
        """相容 (lab, src, tr)、(lab, src, tr, note) 與 (kind, lab, src, tr, note)。"""
        if len(it) == 5:
            return it[1], it[2] or '', it[3] or ''
        return it[0], it[1] or '', it[2] or ''

    def repack(it, lab, src, tr):
        if len(it) == 5:
            return (it[0], lab, src, tr, '')
        if len(it) == 4:
            return (lab, src, tr, '')
        return (lab, src, tr)

    def is_frag(it):
        lab, src, tr = unpack(it)
        if not is_diagram(src, tr):
            return False
        if sum(1 for c in src if c in DIAGRAM_CHARS) < 2:
            return False
        slines = [x for x in src.split('\n') if x.strip()]
        note = it[4] if len(it) == 5 else (it[3] if len(it) == 4 else '')
        return 1 <= len(slines) <= max_lines and not (note or '').strip()

    def flush():
        nonlocal buf
        if buf is not None:
            if len(buf['items']) == 1:
                out.append(buf['items'][0])
            else:
                lab = buf['lab']
                src = '\n'.join(x for it in buf['items'] for x in (unpack(it)[1] or '').split('\n') if x.strip())
                tr = '\n'.join(x for it in buf['items'] for x in (unpack(it)[2] or '').split('\n') if x.strip())
                out.append(repack(buf['items'][0], lab, src, tr))
        buf = None

    for it in items:
        if is_frag(it):
            lab = unpack(it)[0]
            if buf is not None and buf['lab'] == lab:
                buf['items'].append(it)
            else:
                flush()
                buf = {'lab': lab, 'items': [it]}
        else:
            flush()
            out.append(it)
    flush()
    return out


def emit_diagram_full(tbl, label, src, tr, total_cm=None, src_color=None,
                      tr_color=None, label_color=None, border_fn=None, label_pt=None):
    """全寬圖表列：整塊統一字級＋等寬字型＋括號安全分塊＋每列不跨頁拆行。

    一般版、合編、影印版三套共用，徹底根治框線歪斜、碎裂與括號中間跨頁切斷。
    """
    s_lines = [x for x in (src or '').split('\n') if x.strip()]
    t_lines = [x for x in (tr or '').split('\n') if x.strip()]
    if not s_lines and not t_lines and not label:
        return
    sz = min([_fit_pt(x) for x in s_lines + t_lines] or [9.0])
    lpt = LABEL_PT if label_pt is None else label_pt
    col_src = SRC_COLOR if src_color is None else src_color
    col_tr = TR_COLOR if tr_color is None else tr_color
    col_lab = LABEL_COLORS.get(label, col_src) if label_color is None else label_color
    bfn = _cell_bottom_border if border_fn is None else border_fn
    width = Cm(COL_TOTAL_CM if total_cm is None else total_cm)

    def full_row(lbl, lines, is_tr=False):
        if not lines and not lbl:
            return
        row = tbl.add_row()
        no_row_split(row)
        cell = row.cells[0].merge(row.cells[1])
        cell.width = width
        first = True
        if lbl:
            lp = _cell_para(cell, first, gap=0)
            first = False
            lp.paragraph_format.line_spacing = Pt(sz + 2)
            set_run(lp.add_run('【%s】' % lbl), lpt, True, col_lab)
        for line in lines:
            p = _cell_para(cell, first, gap=0)
            first = False
            if is_tr:
                p.paragraph_format.left_indent = Cm(0.3)
            p.paragraph_format.line_spacing = Pt(sz + 2)
            add_text(p, line, sz, False, col_tr if is_tr else col_src, font=DIAG_FONT)
        bfn(cell)

    for ci, chunk in enumerate(diagram_chunks(s_lines)):
        full_row(label if ci == 0 else '', chunk, False)
    for chunk in diagram_chunks(t_lines):
        full_row('', chunk, True)


# ── 並排欄寬自動平衡（Word／PDF 靜態版，與網站同源）──────────
# 與網站 ui.js 共用「整頁一條固定中線」原則：以字數估算左右欄高度，
# 排除樹狀圖（跨欄全寬）、按語乘 0.77 權重、每個額外換行加 8 字寬，
# 直式 A4 Clamp 36%~42%（與建議一致）。
COL_AUTO_MIN = 36
COL_AUTO_MAX = 42
COL_TOTAL_CM = 18.0
_NOTE_RE = re.compile(r'(?:（按：[^）]*）|（校按：[^）]*）|\[校按[：:][^\]]*\]'
                      r'|（[^）]*按[^）]*：[^）]*）|（原[註注][^）]*）|〔[^〕]*〕)')


def _equiv_width(s, note_weight=0.77, break_cost=8.0):
    """估算一段文字的「等效字寬」：全角 1、半角 0.5；按語降權；額外換行加 8 字寬。"""
    s = s or ''
    total = 0.0
    pos = 0
    for m in _NOTE_RE.finditer(s):
        total += sum(1.0 if unicodedata.east_asian_width(c) in 'WF' else 0.5
                     for c in s[pos:m.start()])
        total += note_weight * sum(
            1.0 if unicodedata.east_asian_width(c) in 'WF' else 0.5
            for c in m.group())
        pos = m.end()
    total += sum(1.0 if unicodedata.east_asian_width(c) in 'WF' else 0.5
                 for c in s[pos:])
    # 每個額外換行（段內 \n，若為空行也計）加 8 字寬，模擬換行造成的高度損耗
    total += break_cost * s.count('\n')
    return total


def auto_col_ratio(pairs, lo=COL_AUTO_MIN, hi=COL_AUTO_MAX):
    """pairs: [(src, tr), …] → 左欄百分比（整數，clamp lo~hi）。

    與網站 ui.js:computeAutoLeftPct 同源：p = ΣL / (ΣL + ΣR)，
    排除 is_diagram（跨欄全寬不參與左右欄平衡）；合格段不足回退 38。
    """
    sum_l = sum_r = 0.0
    for src, tr in pairs:
        s, t = src or '', tr or ''
        if is_diagram(s, t):
            continue
        sum_l += _equiv_width(s)
        sum_r += _equiv_width(t)
    if sum_l + sum_r <= 0:
        return 38
    p = 100.0 * sum_l / (sum_l + sum_r)
    return max(lo, min(hi, int(round(p))))


def auto_col_cm(pairs, total_cm=COL_TOTAL_CM, lo=COL_AUTO_MIN, hi=COL_AUTO_MAX):
    """回傳 (左欄 cm, 右欄 cm)，供三套 Word/PDF 生成器共用。"""
    p = auto_col_ratio(pairs, lo, hi)
    left = round(total_cm * p / 100.0, 2)
    return left, round(total_cm - left, 2)


def collect_entries(rows):
    """與正文標題同步：各卷（Heading 1）、各分卷（Heading 2）。"""
    entries = []
    seen_vol = None
    seen_chunk = None
    for r in rows:
        v = r.get('vol') or '卷首'
        if v != seen_vol:
            entries.append((v, 1))
            seen_vol = v
            seen_chunk = None
        ch = chunk_label(r.get('chunk') or '', v)
        if not ch:
            continue
        if ch != seen_chunk:
            entries.append((ch, 2))
            seen_chunk = ch
    return entries


def _iter_headings(rows):
    """產生 ('vol', v) / ('chunk', ch) / ('row', r) 序列。"""
    last_vol = last_chunk = None
    for r in rows:
        v = r.get('vol') or '卷首'
        ch = chunk_label(r.get('chunk') or '', v)
        if v != last_vol:
            yield ('vol', v)
            last_vol = v
            last_chunk = None
        if ch and ch != last_chunk:
            yield ('chunk', ch)
            last_chunk = ch
        yield ('row', r)


def _build_pairs_two_col(doc, rows):
    """雙欄版：左原文、右白話，逐段一列（和網站「並排」一致）。"""
    # 整卷一條固定中線：先以字數估算本卷左右欄平衡比例（Clamp 36~42%）
    _pairs = [(clean(src), clean(tr)) for _lab, src, tr in parts_all(rows)]
    LW, RW = auto_col_cm(_pairs)
    tbl = None
    first_vol = True
    first_chunk = True
    pending = []
    def flush_pending():
        if not pending:
            return
        for lab, src, tr in coalesce_diagram_items(pending):
            if not src and not tr:
                continue
            if is_diagram(src, tr):
                if sum(1 for c in src if c in DIAGRAM_CHARS) < 2:
                    prose, diagram = split_diagram_block(tr)
                    if diagram:
                        emit_pair(lab, src, prose)
                        emit_full('', '', diagram)
                        continue
                emit_full(lab, src, tr)
                continue
            emit_pair(lab, src, tr)
        pending.clear()

    for kind, obj in _iter_headings(rows):
        if kind == 'vol':
            flush_pending(); tbl = None
            _heading_par(doc, obj, 1, first=first_vol, page_break=(not first_vol))
            first_vol = False
            first_chunk = True
            continue
        if kind == 'chunk':
            flush_pending(); tbl = None
            _heading_par(doc, obj, 2, page_break=(not first_chunk))
            first_chunk = False
            continue
        r = obj
        if tbl is None:
            tbl = doc.add_table(rows=0, cols=2)
            tbl.autofit = False
            for i, w in enumerate((LW, RW)):  # 自動平衡（與網站同源字數計算）
                tbl.columns[i].width = Cm(w)
        def emit_full(lab, src, tr):
            emit_diagram_full(tbl, lab, src, tr)

        def emit_pair(lab, src, tr):
            row = tbl.add_row()
            no_row_split(row)
            left, right = row.cells[0], row.cells[1]
            left.width = Cm(LW); right.width = Cm(RW)
            first_l = first_r = True
            if src:
                for si2, sp in enumerate(src.split('\n')):
                    p = _cell_para(left, first_l)
                    first_l = False
                    if si2 == 0:
                        set_run(p.add_run('【%s】' % lab), LABEL_PT, True,
                                LABEL_COLORS.get(lab, SRC_COLOR))
                    add_text(p, sp, BODY_PT, False, SRC_COLOR)
            if tr:
                for tp in tr.split('\n'):
                    p2 = _cell_para(right, first_r)
                    p2.paragraph_format.left_indent = Cm(0.1)
                    first_r = False
                    add_text(p2, tp, TR_PT, False, TR_COLOR)
                _cell_left_border(right)
            _cell_bottom_border(left)
            _cell_bottom_border(right)

        # 2026-12-20：改為「每個 segment 一列」；
        # 2026-12-25：原文為散文、白話附重繪框圖時，拆為對照列＋全寬圖列；
        # 2026-12-27：連續框圖碎片先合併，避免重複段別標籤與圖表被切碎。
        for lab, src, tr in parts(r):
            pending.append((lab, clean(src), clean(tr)))
    flush_pending()


BOOK_AUTHORS = {
    'xingshichao': '唐·道宣律師　撰',
    'jieshu': '原著：唐·道宣律師（《含注戒本疏》）／述記：宋·元照律師（《行宗記》）',
    'yeshu': '原著：唐·道宣律師（《隨機羯磨疏》）／述記：宋·元照律師（《濟緣記》）',
    'nicao': '唐·道宣律師　撰',
    'yichao': '唐·道宣律師　撰',
    'zhichi': '原著：唐·道宣律師（《行事鈔》）／述記：宋·元照律師（《資持記》）',
    'beilan': '民國·弘一法師　編輯',
}

# 封面副題：說明實際合排內容，避免讀者誤以為只是單一書。
BOOK_SUBTITLES = {
    'yeshu': '《隨機羯磨》原文＋道宣《業疏》＋元照《濟緣記》三書合排對照',
    'jieshu': '《含注戒本疏》＋元照《行宗記》合排對照',
}


def _labels_in(rows):
    labs = []
    for r in rows:
        for lab, _s, _t in parts(r):
            if lab and lab not in labs:
                labs.append(lab)
    return labs


def _build_doc(book, title, series, vol, rows, two, pages, tight=False, booklet=None):
    set_layout_fonts(two)
    doc = Document()
    setup_styles(doc, tight=tight)
    page_setup(doc)
    subtitle = BOOK_SUBTITLES.get(book)
    if book == 'jieshu' and vol == '卷首':
        subtitle = '附錄：《四分律比丘含注戒本序》　唐·太一山沙門釋道宣述（底本《卍續藏》X39n0714-E，參校《大正藏》T40n1806）'
    # 首頁＝封面＋本冊目錄（同一頁，重新設計）
    # 2026-12-24：封面移除「定稿 commit／產生時間」等開發建置資訊，便於正式印行／結緣流通。
    add_title(doc, title, series, vol, BOOK_AUTHORS.get(book), subtitle, booklet=booklet,
              ver_line=None)
    entries = collect_entries(rows)
    add_toc(doc, entries, pages)
    # 正文
    doc.add_section(WD_SECTION.NEW_PAGE)
    if two:
        _build_pairs_two_col(doc, rows)
    else:
        first_vol = True
        first_chunk = True
        for kind, obj in _iter_headings(rows):
            if kind == 'vol':
                _heading_par(doc, obj, 1, first=first_vol, page_break=(not first_vol))
                first_vol = False
                first_chunk = True
                continue
            if kind == 'chunk':
                _heading_par(doc, obj, 2, page_break=(not first_chunk))
                first_chunk = False
                continue
            r = obj
            for lab, src, tr in parts(r):
                src = clean(src); tr = clean(tr)
                if not src and not tr:
                    continue
                src_lines = [x for x in (src or '').split('\n') if x.strip()]
                diag = is_diagram(src, tr)
                dsz = min([_fit_pt(x) for x in src_lines] or [9.0]) if diag else BODY_PT
                for si2, sp in enumerate(src_lines):
                    p = doc.add_paragraph()
                    # 2026-12-20：改用靠左，避免 LibreOffice PDF 拉伸最後一行
                    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
                    p.paragraph_format.space_before = Pt(1 if si2 == 0 else 0)
                    p.paragraph_format.space_after = Pt(3 if si2 == len(src_lines) - 1 else 0)
                    p.paragraph_format.line_spacing = Pt(dsz + 2) if diag else 1.0
                    if si2 == 0:
                        set_run(p.add_run('【%s】' % lab), LABEL_PT, True,
                                LABEL_COLORS.get(lab, SRC_COLOR))
                    add_text(p, sp, dsz, False, SRC_COLOR,
                             font=DIAG_FONT if diag else None)
                if tr:
                    tr_lines = tr.split('\n')
                    for ti2, tp in enumerate(tr_lines):
                        p2 = doc.add_paragraph()
                        p2.alignment = WD_ALIGN_PARAGRAPH.LEFT
                        p2.paragraph_format.left_indent = Cm(0.35)
                        p2.paragraph_format.space_before = Pt(0)
                        p2.paragraph_format.space_after = Pt(3 if ti2 == len(tr_lines) - 1 else 0)
                        p2.paragraph_format.line_spacing = 1.0
                        left_border(p2)
                        add_text(p2, tp, TR_PT, False, TR_COLOR)
    layout = '雙欄' if two else '單欄'
    add_colophon(doc, title, series, BOOK_AUTHORS.get(book) or '唐·道宣律師　撰', layout)
    return doc, entries


def _setup_doc_headers(doc, title, vol, placeholder):
    for si, section in enumerate(doc.sections):
        if si == 0:
            header_footer(section, title, vol, cover=True)  # 封面＋本冊目錄同頁、無頁眉頁尾
        else:
            header_footer(section, title, vol, kind='body', placeholder=placeholder)


def _convert_pdf(docx_path, out_pdf, timeout=1800):
    prof = 'file:///C:/Temp/lo_kaiti_' + uuid.uuid4().hex[:8]
    tmpdir = os.path.join(os.environ.get('TEMP', r'C:\Temp'),
                          'lo_pdf_' + uuid.uuid4().hex[:8])
    os.makedirs(tmpdir, exist_ok=True)
    cmd = [SOFFICE, '--headless', '--norestore', '-env:UserInstallation=' + prof,
           '--convert-to', 'pdf', '--outdir', tmpdir, docx_path]
    try:
        subprocess.run(cmd, capture_output=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        shutil.rmtree(tmpdir, ignore_errors=True)
        return False
    src = os.path.join(tmpdir, os.path.splitext(os.path.basename(docx_path))[0] + '.pdf')
    moved = False
    if os.path.exists(src):
        try:
            shutil.move(src, out_pdf)
            moved = True
        except Exception:
            moved = False
    shutil.rmtree(tmpdir, ignore_errors=True)
    return moved


def _outline_pages(pdf_path):
    from pypdf import PdfReader
    r = PdfReader(pdf_path)
    items = []

    def walk(o):
        for it in o:
            if isinstance(it, list):
                walk(it)
            else:
                try:
                    items.append((it.title, r.get_destination_page_number(it) + 1))
                except Exception:
                    pass
    walk(r.outline)
    return items, len(r.pages)


def _norm_title(s):
    return re.sub(r'\s+', '', s or '')


def _map_pages(outline, entries, offset=0):
    """以書籤比對目錄條目，回傳印刷頁碼；offset 供正文重算頁碼的版面補差。

    一般版封面計入頁碼（正文第 2 頁＝印刷頁 2），offset=0；
    影印版正文 w:pgNumType start=1 重算（正文第 2 頁＝印刷頁 1），offset=-1。
    """
    res = {}
    oi = 0
    for ei, (text, _lvl) in enumerate(entries):
        nt = _norm_title(text)
        for j in range(oi, len(outline)):
            if _norm_title(outline[j][0]) == nt:
                res[ei] = outline[j][1] + offset
                oi = j + 1
                break
    return res


def build_volume(book, title, series, vol, rows, two, do_pdf=True, booklet=None):
    layout = '雙欄' if two else '單欄'
    ddir, pdir = OUT[layout]
    os.makedirs(ddir, exist_ok=True); os.makedirs(pdir, exist_ok=True)
    safe_vol = vol.replace('/', '_').replace('\\', '_')
    # 冊號放書名與卷之間，讓每本各自從 01 起，且保留 _<卷>_白話對照本 供下游解析
    base = '%s_第%02d冊_%s_白話對照本_%s' % (title, booklet or 0, safe_vol, layout)
    docx = os.path.join(ddir, base + '.docx')
    pdf = os.path.join(pdir, base + '.pdf')
    entries0 = collect_entries(rows)
    placeholder = entries0[0][0] if entries0 else vol

    if not do_pdf:
        doc, entries = _build_doc(book, title, series, vol, rows, two, {},
                                  tight=False, booklet=booklet)
        _setup_doc_headers(doc, title, vol, placeholder)
        doc.save(docx)
        return docx, None, 'docx-only'

    tmpdir = os.path.join(os.environ.get('TEMP', r'C:\Temp'),
                          'lo_kt_' + uuid.uuid4().hex[:8])
    os.makedirs(tmpdir, exist_ok=True)
    tight = False
    pages = {}
    for attempt in range(3):
        # pass 1：佔位目錄 → 轉 PDF → 讀書籤頁碼
        doc1, entries = _build_doc(book, title, series, vol, rows, two, {},
                                   tight=tight, booklet=booklet)
        _setup_doc_headers(doc1, title, vol, placeholder)
        p1docx = os.path.join(tmpdir, 'p1.docx')
        p1pdf = os.path.join(tmpdir, 'p1.pdf')
        doc1.save(p1docx)
        if not _convert_pdf(p1docx, p1pdf):
            shutil.rmtree(tmpdir, ignore_errors=True)
            return docx, None, 'pdf-fail'
        outline, _n = _outline_pages(p1pdf)
        pages = _map_pages(outline, entries)
        # 末頁寡行偵測（版權頁固定最後一頁，倒數第二頁為正文末頁）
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
    # pass 2：回填頁碼（最多再修正一次，確保目錄頁碼穩定）
    for fix in range(2):
        doc2, entries = _build_doc(book, title, series, vol, rows, two, pages,
                                   tight=tight, booklet=booklet)
        _setup_doc_headers(doc2, title, vol, placeholder)
        doc2.save(docx)
        if not _convert_pdf(docx, pdf):
            shutil.rmtree(tmpdir, ignore_errors=True)
            return docx, None, 'pdf-fail'
        outline2, _n = _outline_pages(pdf)
        pages2 = _map_pages(outline2, entries)
        if pages2 == pages:
            break
        pages = pages2
    shutil.rmtree(tmpdir, ignore_errors=True)
    return docx, pdf, 'ok'


def main():
    from canonical_guard import validate_all
    if not validate_all():
        raise SystemExit('定稿守門失敗，拒絕產生 Word/PDF')

    ap = argparse.ArgumentParser()
    ap.add_argument('--book', default='')
    ap.add_argument('--vol', default='', help='只重建指定卷（如 卷上）')
    ap.add_argument('--layout', choices=('single', 'double'), default='')
    ap.add_argument('--no-pdf', action='store_true')
    a = ap.parse_args()
    from build_download_page import volkey
    tasks = []
    for book, title, series in BOOKS:
        if a.book and a.book not in (book, title):
            continue
        rows = load_rows(book)
        vols = OrderedDict()
        for r in rows:
            vols.setdefault(r.get('vol') or '卷首', []).append(r)
        # 每本各自從第 01 冊起，依卷序（卷首→上中下／一二三）編號
        ordered = sorted(vols.items(), key=lambda kv: volkey(kv[0]))
        for no, (vol, rs) in enumerate(ordered, 1):
            if a.vol and vol != a.vol:
                continue
            for two in (False, True):
                if a.layout == 'single' and two: continue
                if a.layout == 'double' and not two: continue
                tasks.append((book, title, series, vol, rs, two, no))
    # 加速：PDF 轉換為 CPU／IO 密集且彼此獨立，分「單欄／雙欄」兩批並行，
    # 同批內字級全域量固定（無競態），每次轉換仍用獨立 LO profile 不互撞。
    workers = max(1, min(6, int(os.environ.get('PDF_WORKERS', '4'))))
    for two in (False, True):
        grp = [t for t in tasks if t[5] == two]
        if not grp:
            continue
        set_layout_fonts(two)

        def _one(t):
            book, title, series, vol, rs, _two, no = t
            print('build', book, vol, '第%02d冊' % no, '雙欄' if _two else '單欄', flush=True)
            docx, pdf, st = build_volume(book, title, series, vol, rs, _two,
                                         not a.no_pdf, booklet=no)
            print('->', docx, pdf or 'PDF FAIL', st, flush=True)
            return st

        with ThreadPoolExecutor(max_workers=workers) as ex:
            for st in ex.map(_one, grp):
                if st == 'pdf-fail':
                    raise SystemExit('PDF 轉換失敗，中止')


if __name__ == '__main__':
    main()
