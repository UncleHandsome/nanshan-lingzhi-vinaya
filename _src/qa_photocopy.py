# -*- coding: utf-8 -*-
"""影印版 QA：封面＋目錄與內文各自獨立 DOCX／PDF、內文上限 400、目錄附真實頁碼、右上角篇名頁眉、黑白、裝訂邊、段落不漏。

執行：python -X utf8 _src/qa_photocopy.py
"""
import io
import json
import os
import re
import zipfile
from collections import OrderedDict

import pymupdf

import export_kaiti_books as EK
import export_hebian_books as EH
from export_photocopy_books import (B, ROOT, INDEX, BOOKS, MAX_PAGES,
                                    EDITIONS, edition_dirs)

errors = []


def check(cond, msg):
    if not cond:
        errors.append(msg)


def main():
    if not os.path.exists(INDEX):
        raise SystemExit('缺少影印版 index.json，請先執行 export_photocopy_books.py')
    idx = json.load(io.open(INDEX, encoding='utf-8'))
    items = idx['items']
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
    check(max([it['pages'] for it in items] or [0]) <= MAX_PAGES,
          '有冊別超過 %d 頁' % MAX_PAGES)

    by_key = OrderedDict()   # (書, edition, layout) → 段落數
    per_book_no = {}         # (edition, layout, book) → [冊號…]
    for it in items:
        base = it['base']
        book = it.get('book', '')
        layout = it.get('layout', '單欄')
        prefix = it.get('edition', '影印版')
        two = (layout == '雙欄')
        docx_dir, pdf_dir = edition_dirs(prefix, two)
        pdf = os.path.join(pdf_dir, base + '.pdf')
        docx = os.path.join(docx_dir, base + '.docx')
        cbase = it.get('cover_base') or (base + '_封面')
        cpdf = os.path.join(pdf_dir, cbase + '.pdf')
        cdocx = os.path.join(docx_dir, cbase + '.docx')
        for p in (pdf, docx, cpdf, cdocx):
            check(os.path.exists(p), '缺檔案：' + p)
        per_book_no.setdefault((prefix, layout, book), []).append(it.get('no', 0))
        if not (os.path.exists(pdf) and os.path.exists(cpdf)):
            continue
        # 封面＋本冊目錄獨立一份單頁 PDF（與內文分開印製）
        cdoc = pymupdf.open(cpdf)
        check(len(cdoc) == 1, '封面非單頁：%s %d' % (cbase, len(cdoc)))
        t1 = cdoc[0].get_text()
        check('白話對照本' in t1 and '本冊目錄' in t1
              and '第 %03d 冊' % it.get('no', 0) in t1,
              '封面非封面＋本冊目錄：' + cbase)
        check('等共' not in t1 and '裝訂邊' not in t1 and '不超過' not in t1,
              '封面仍有截斷／廢話說明：' + cbase)
        check(re.search(r'\.{2,}\s*\d+', t1) is not None,
              '本冊目錄缺頁碼：' + cbase)
        cdoc.close()
        # 內文 PDF：第 1 頁即印刷頁 1，無封面／空白分節
        doc = pymupdf.open(pdf)
        n = len(doc)
        check(n == it['pages'], '頁數與索引不符：%s %d/%d' % (base, n, it['pages']))
        check(n <= MAX_PAGES, '超過 %d 頁：%s %d' % (MAX_PAGES, base, n))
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
        # 裝訂邊：內文第 1 頁即實體第 1 頁（奇頁＝右頁 recto，左側裝訂邊較寬），
        # 偶頁＝左頁 verso（左側裝訂邊較窄），奇偶性與邏輯頁一致。
        # 取正文左欄起點（排除頁眉 y<=60 與跨到右欄的單欄溢出頁），
        # 以中位數比較內／外側：偶發的縮排或跨欄全寬圖表列起點不應拉高外側而誤報。
        xs = []
        for pi in range(0, min(n, 12)):
            blocks = [b for b in doc[pi].get_text('blocks')
                      if b[4].strip() and b[1] > 60]
            left = [b[0] for b in blocks if b[0] < 120]
            if left:
                xs.append((pi + 1, min(left)))
        inner = [x for p, x in xs if p % 2 == 1]
        outer = [x for p, x in xs if p % 2 == 0]
        def med(a):
            s = sorted(a); m = len(s) // 2
            return s[m] if len(s) % 2 else (s[m - 1] + s[m]) / 2
        if inner and outer:
            check(med(inner) - med(outer) > 12,
                  '裝訂邊未生效：%s 內側 %s 外側 %s' % (base, inner, outer))
        # 右上角篇名頁眉（docx 內 STYLEREF 域）
        with zipfile.ZipFile(docx) as z:
            hdr = ''.join(z.read(x).decode('utf-8')
                          for x in z.namelist() if x.startswith('word/header'))
        check('STYLEREF' in hdr and 'Heading 2' in hdr,
              '頁眉缺少動態篇名：' + base)
        # 統計【標籤】數（每個原文段落一顆）
        title = next((t for b, t, _s in BOOKS if b == book), None)
        if title:
            key = (title, prefix, layout)
            by_key.setdefault(key, 0)
            labs = labels_of.get(title, set())
            for page in doc:
                # 段別標籤以 10pt 粗體印出，白話內文行內指涉（如「下接【註文】…」）
                # 為 12/13pt 本文，不能誤計為段落標籤；以首 span 字級判定。
                for blk in page.get_text('dict').get('blocks', []):
                    for ln in blk.get('lines', []):
                        spans = ln.get('spans') or []
                        if not spans:
                            continue
                        first = spans[0]
                        s = (first.get('text') or '').strip()
                        if not s.startswith('【') or first.get('size', 99) > 11:
                            continue
                        m = re.match(r'【([^】]+)】', s)
                        if m and m.group(1) in labs:
                            by_key[key] += 1
        doc.close()

    # 冊號：每本各自從 001 連續
    for (prefix, layout, book), nos in per_book_no.items():
        check(nos == list(range(1, len(nos) + 1)),
              '冊號不連續：%s %s %s %s' % (prefix, layout, book, nos))

    # 段落不漏：單欄／雙欄、每書各自都須與來源段落數一致。
    # 雙欄 add_two_col 經 EK.coalesce_diagram_items 合併連續框圖碎片（如資持記
    # 「不可學止持九句」9 列併為 1 個全寬圖項、只留 1 個【記文】），故期望值
    # 須經過同一變換，避免把刻意合併的標籤誤報為漏段。
    from export_photocopy_books import iter_segments
    for book, title, _series in BOOKS:
        if book == 'hebian':
            all_items = [it for vol in EH.VOLS for it in EH.load_vol(vol)
                         if it[0] == 'p']
            segs = list(iter_segments(all_items, True))
        else:
            segs = [(lab, EK.clean(src or ''), EK.clean(tr or ''), '')
                    for r in EK.load_rows(book)
                    for lab, src, tr in EK.parts(r)]
        src_n = sum(1 for lab, src, tr, note in segs
                    if (src or '').strip() and lab in labels_of.get(title, set()))
        for prefix, layout, two, _b, _t in EDITIONS:
            if two:
                expect = sum(1 for lab, src, tr, note in EK.coalesce_diagram_items(segs)
                             if (src or '').strip() and lab in labels_of.get(title, set()))
            else:
                expect = src_n
            pdf_n = by_key.get((title, prefix, layout), 0)
            check(pdf_n == expect,
                  '%s（%s %s）段落數不符：PDF %d／來源 %d'
                  % (title, prefix, layout, pdf_n, expect))

    if errors:
        print('影印版 QA 失敗：%d 項' % len(errors))
        for e in errors[:40]:
            print(' -', e)
        raise SystemExit(1)
    print('影印版 QA：%d 冊，最多 %d 頁，單欄／雙欄／黑白／裝訂邊／篇名頁眉／封面目錄／段落數 ALL OK'
          % (len(items), max([it['pages'] for it in items] or [0])))


if __name__ == '__main__':
    main()
