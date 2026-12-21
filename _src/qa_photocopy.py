# -*- coding: utf-8 -*-
"""影印版 QA：頁數上限、封面、黑白、裝訂邊、段落不漏。

執行：python -X utf8 _src/qa_photocopy.py
"""
import io
import json
import os
import re
from collections import OrderedDict

import pymupdf

import export_kaiti_books as EK
import export_hebian_books as EH
from export_photocopy_books import (B, OUT_DIR, PDF_DIR, DOCX_DIR, BOOKS,
                                    MAX_PAGES, SHORT)

IDX = os.path.join(OUT_DIR, 'index.json')
errors = []


def check(cond, msg):
    if not cond:
        errors.append(msg)


def main():
    if not os.path.exists(IDX):
        raise SystemExit('缺少影印版 index.json，請先執行 export_photocopy_books.py')
    idx = json.load(io.open(IDX, encoding='utf-8'))
    items = idx['items']
    # 各書合法的段別標籤（產生器只會補這些）
    labels_of = {}
    for book, title, _series in BOOKS:
        labs = set()
        if book == 'hebian':
            for vol in EH.VOLS:
                for it in EH.load_vol(vol):
                    if it[0] == 'p':
                        labs.add(it[1])
        else:
            for r in EK.load_rows(book):
                for lab, src, _tr in EK.parts(r):
                    if (src or '').strip():
                        labs.add(lab)
        labels_of[title] = labs
    check(len(items) > 0, '影印版冊數為 0')
    check(max([it['pages'] for it in items] or [0]) <= MAX_PAGES, '有冊別超過 300 頁')

    by_title = OrderedDict()
    for it in items:
        base = it['base']
        pdf = os.path.join(PDF_DIR, base + '.pdf')
        docx = os.path.join(DOCX_DIR, base + '.docx')
        check(os.path.exists(pdf), '缺 PDF：' + pdf)
        check(os.path.exists(docx), '缺 DOCX：' + docx)
        if not os.path.exists(pdf):
            continue
        doc = pymupdf.open(pdf)
        n = len(doc)
        check(n == it['pages'], '頁數與索引不符：%s %d/%d' % (base, n, it['pages']))
        check(n <= MAX_PAGES, '超過 300 頁：%s %d' % (base, n))
        # 封面
        t1 = doc[0].get_text()
        check('黑白影印版' in t1 and '影印版第' in t1, '首頁非封面：' + base)
        # 黑白：所有文字 span 的 RGB 三通道相等
        colored = 0
        for pi in range(min(n, 6)):
            for blk in doc[pi].get_text('dict')['blocks']:
                for line in blk.get('lines', []):
                    for sp in line['spans']:
                        c = sp['color']
                        r, g, b = (c >> 16) & 255, (c >> 8) & 255, c & 255
                        if not (r == g == b):
                            colored += 1
        check(colored == 0, '發現彩色文字：%s (%d)' % (base, colored))
        # 裝訂邊：封面為實體第 1 頁，正文從邏輯第 1 頁（實體第 2 頁）起算，
        # 故實體偶頁＝邏輯奇頁（左側裝訂邊較寬），實體奇頁＝邏輯偶頁（右側較寬）。
        xs = []
        for pi in range(1, min(n, 8)):
            blocks = [b for b in doc[pi].get_text('blocks') if b[4].strip()]
            if blocks:
                xs.append((pi + 1, min(b[0] for b in blocks)))
        inner = [x for p, x in xs if p % 2 == 0]   # 邏輯奇頁，左邊距寬
        outer = [x for p, x in xs if p % 2 == 1]   # 邏輯偶頁，左邊距窄
        if inner and outer:
            check(min(inner) - max(outer) > 12,
                  '裝訂邊未生效：%s 內側 %s 外側 %s' % (base, inner, outer))
        # 統計【標籤】數（每個原文段落一颗）
        title = next((t for _b, t, _s in BOOKS if base.startswith(t + '_影印版_')), None)
        if title:
            by_title.setdefault(title, 0)
            # 只數產生器補的行首【段的標籤】；原文中偶有嵌入的【凡例】等不計。
            # 合法標籤集合由來源取得，避免把原文內的括注當成段落。
            labs = labels_of.get(title, set())
            for page in doc:
                for line in page.get_text().splitlines():
                    s = line.strip()
                    if s.startswith('【'):
                        m = re.match(r'【([^】]+)】', s)
                        if m and m.group(1) in labs:
                            by_title[title] += 1
        doc.close()

    # 段落不漏：PDF 中【數＝來源段落數（標籤由產生器统一補上）
    for book, title, _series in BOOKS:
        if book == 'hebian':
            src_n = 0
            for vol in EH.VOLS:
                src_n += sum(1 for it in EH.load_vol(vol)
                             if it[0] == 'p' and (it[2] or '').strip())
        else:
            src_n = 0
            for r in EK.load_rows(book):
                src_n += sum(1 for lab, src, tr in EK.parts(r)
                             if (src or '').strip())
        pdf_n = by_title.get(title, 0)
        check(pdf_n == src_n, '%s 段落數不符：PDF %d／來源 %d' % (title, pdf_n, src_n))

    if errors:
        print('影印版 QA 失敗：%d 項' % len(errors))
        for e in errors[:30]:
            print(' -', e)
        raise SystemExit(1)
    print('影印版 QA：%d 冊，最多 %d 頁，黑白／裝訂邊／段落數 ALL OK'
          % (len(items), max([it['pages'] for it in items] or [0])))


if __name__ == '__main__':
    main()
