# -*- coding: utf-8 -*-
"""尼鈔・義鈔合訂本產生器（從源頭組裝，不手改最終 PDF）。

結構（使用者指定）：
    合訂封面 → 每冊（原封面 → 空白頁 → 其餘正文）
- 合訂封面由 Word 產生，與影印版共用黑白標楷體、版本資訊行（EK.add_title／version_line）。
- 各冊取自現行影印版正式 PDF：`<base>_封面.pdf`（封面＋本冊目錄，單頁）與
  `<base>.pdf`（內文）；原封面後插一張同尺寸空白頁，讓正文自新的一頁起（雙面裝訂分冊扉頁慣例）。
- 產出放獨立目錄 白話對照本/影印版_合訂/，不寫入 影印版_index.json、不影響既有 26 冊 QA。

執行：python -X utf8 _src/export_combined_books.py
"""
import os
import sys
import tempfile
import uuid

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Cm, Pt
from pypdf import PdfReader, PdfWriter, PageObject

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import export_kaiti_books as EK
import export_photocopy_books as PB

B = EK.B
ROOT = os.path.join(B, '白話對照本')
OUT = os.path.join(ROOT, '影印版_合訂')

# 合訂 assembly：(版面中文, two, 原文pt, 白話pt, [ (書 slug, 全名, 影印版 PDF 路徑) … ])
MEMBERS = [
    ('nicao',  '四分比丘尼鈔',     '四分比丘尼鈔'),
    ('yichao', '四分律拾毗尼義鈔', '四分律拾毗尼義鈔'),
]
COMBINED_NAME = '四分比丘尼鈔・四分律拾毗尼義鈔'
COVER_SERIES = '南山五大部之四・之五'
COVER_AUTHOR = '唐·道宣律師　撰／述'


def make_combined_cover_docx(two, body_pt, tr_pt):
    """產生合訂封面 DOCX：與影印版共用 add_title／版本資訊行，黑白單頁 A4。"""
    doc = Document()
    PB.setup_document(doc)
    sec = doc.sections[0]
    sec.top_margin = Cm(1.3); sec.bottom_margin = Cm(1.3)
    sec.left_margin = Cm(1.5); sec.right_margin = Cm(1.5)
    edition = '白話對照本・黑白影印（%s）・合訂本' % ('雙欄' if two else '單欄')
    EK.add_title(
        doc, COMBINED_NAME, COVER_SERIES, vol='', author=COVER_AUTHOR,
        subtitle='尼鈔・義鈔合訂本', booklet=None, edition_label=edition,
        mono=True, booklet_pad=3,
        ver_line=EK.version_line(two, body_pt, tr_pt, mono=True),
    )
    # 收錄兩部與分冊說明（與封面同灰階、置中留白，不印裝訂废話）
    c_grey = EK.RGBColor(0x44, 0x44, 0x44)
    p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(40)
    PB.set_run(p.add_run('收　錄'), 13, True, EK.RGBColor(0x22, 0x22, 0x22))
    for slug, full, _fn in MEMBERS:
        p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_before = Pt(8)
        PB.set_run(p.add_run('《%s》　全一冊' % full), 11.5, False, c_grey)
    return doc


def find_member_pdfs(prefix, layout, fn):
    _dx, pdf_dir = PB.edition_dirs(prefix, layout == '雙欄')
    base = '%s_%s_第001冊_%s_卷首' % (fn, layout, prefix)
    cover = os.path.join(pdf_dir, base + '_封面.pdf')
    body = os.path.join(pdf_dir, base + '.pdf')
    for p in (cover, body):
        if not os.path.exists(p):
            raise RuntimeError('找不到合訂來源：' + p)
    return cover, body


def build_combined(two):
    prefix = '影印版'
    layout = '雙欄' if two else '單欄'
    body_pt, tr_pt = 13, 13
    PB.set_layout_fonts(body_pt, tr_pt)

    os.makedirs(OUT, exist_ok=True)
    tmp = tempfile.mkdtemp(prefix='combined_' + uuid.uuid4().hex[:8])
    cover_docx = os.path.join(OUT, '合訂封面_%s.docx' % layout)
    cover_pdf = os.path.join(tmp, 'cover.pdf')
    doc = make_combined_cover_docx(two, body_pt, tr_pt)
    doc.save(cover_docx)
    if not PB.convert_pdf(cover_docx, cover_pdf):
        raise RuntimeError('合訂封面 PDF 轉換失敗')

    writer = PdfWriter()

    def blank(box):
        writer.add_page(PageObject.create_blank_page(
            width=float(box.width), height=float(box.height)))

    # 1) 合訂封面
    cover_reader = PdfReader(cover_pdf)
    assert len(cover_reader.pages) == 1, '合訂封面須為單頁'
    writer.add_page(cover_reader.pages[0])
    box = cover_reader.pages[0].mediabox

    # 2) 每冊：原封面 → 空白頁 → 其餘正文（原樣影印合訂，內文不重生）
    # 奇偶：第 1 頁合訂封面不算，第 2 頁起算奇偶；每冊原封面須落奇數面（右頁，物理偶數頁）。
    # 尼鈔正文 209 頁為奇數，交接後義鈔原封面會落到偶數面，故在尼鈔正文後補一頁空白。
    summary = []
    for _slug, _full, fn in MEMBERS:
        cover_src, body_src = find_member_pdfs(prefix, layout, fn)
        cr = PdfReader(cover_src)
        br = PdfReader(body_src)
        assert len(cr.pages) == 1, '來源封面非單頁：' + cover_src
        n = len(br.pages)
        assert n >= 1, '來源內文頁數異常：' + body_src
        box = cr.pages[0].mediabox
        pad = 0
        if (len(writer.pages) + 1) % 2 == 1:   # 下一頁將落物理奇數頁（偶數面）→ 補空白推到右頁
            blank(box); pad = 1
        writer.add_page(cr.pages[0])           # 原封面（含本冊目錄，右頁）
        blank(box)                             # 空白頁
        for p in br.pages:                     # 內文（原樣複製，不重生）
            writer.add_page(p)
        summary.append('%s 交接補白%d＋%d 頁（封面 1＋內文 %d）' % (fn, pad, 2 + n, n))

    out_pdf = os.path.join(OUT, '%s_%s_合訂本.pdf' % (COMBINED_NAME, layout))
    with open(out_pdf, 'wb') as f:
        writer.write(f)
    total = len(PdfReader(out_pdf).pages)
    print('%s：%d 頁（合訂封面 1 ＋ %s）' % (os.path.basename(out_pdf), total, '；'.join(summary)),
          flush=True)
    return out_pdf, total


def main():
    for two in (False, True):
        build_combined(two)


if __name__ == '__main__':
    main()
