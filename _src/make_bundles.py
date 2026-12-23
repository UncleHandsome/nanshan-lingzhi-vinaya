# -*- coding: utf-8 -*-
"""把六書＋合編的一般版與黑白影印版 Word／PDF 打包成 ZIP，供下載頁「打包下載」。

輸出到 `打包下載_ZIP/`：
  白話對照本_全部.zip        一般版全部 DOCX＋PDF
  白話對照本_<書>.zip        一般版各書（單＋雙欄）
  影印版_全部.zip            影印版（小 1pt 單欄／雙欄）全部 DOCX＋PDF
  影印版_<書>.zip            影印版各書（戒疏／業疏／尼鈔／義鈔／合編本）
南山律典網站離線版.zip 由 make_offline_site.py 產出，不在此處退役。
"""
import glob
import os
import zipfile

from retire_files import retire

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(B, '打包下載_ZIP')
DIRS = [
    ('白話對照本/標楷_單欄_DOCX', '單欄'),
    ('白話對照本/標楷_單欄_PDF', '單欄'),
    ('白話對照本/標楷_雙欄_DOCX', '雙欄'),
    ('白話對照本/標楷_雙欄_PDF', '雙欄'),
]
# 行事鈔／資持記單本已停止出書，只保留合編
BOOKS = [
    ('戒疏', '四分律含注戒本疏行宗記'),
    ('業疏', '四分律刪補隨機羯磨疏'),
    ('尼鈔', '四分比丘尼鈔'),
    ('義鈔', '四分律拾毗尼義鈔'),
    ('備覽', '南山律在家備覽略編'),
    ('合編本', '四分律行事鈔資持記合編'),
]
PHOTO_DIRS = ['白話對照本/影印版_%s_%s' % (lay, kind)
              for lay in ('單欄', '雙欄')
              for kind in ('PDF', 'DOCX')]


def book_of(fn):
    if '合編' in fn:
        return '合編本'
    for short, full in BOOKS[:-1]:
        if full in fn:
            return short
    for k in ('行事鈔', '戒疏', '業疏', '尼鈔', '義鈔', '資持記'):
        if k in fn:
            return k
    return '其他'


def collect():
    items = []
    for d, layout in DIRS:
        for p in sorted(glob.glob(os.path.join(B, d, '*'))):
            if os.path.isfile(p) and p.lower().endswith(('.docx', '.pdf')):
                items.append((p, layout))
    return items


def collect_photo():
    items = []
    for d in PHOTO_DIRS:
        for p in sorted(glob.glob(os.path.join(B, d, '*'))):
            if os.path.isfile(p) and p.lower().endswith(('.docx', '.pdf')):
                items.append((p, '影印版'))
    return items


def write_zip(name, items):
    os.makedirs(OUT, exist_ok=True)
    fp = os.path.join(OUT, name)
    with zipfile.ZipFile(fp, 'w', compression=zipfile.ZIP_STORED) as zf:
        for p, _layout in items:
            zf.write(p, arcname=os.path.basename(p))
    print('%-28s %3d 檔  %6.1f MB' % (name, len(items), os.path.getsize(fp) / 1048576))
    return fp


def main():
    os.makedirs(OUT, exist_ok=True)
    for f in glob.glob(os.path.join(OUT, '*.zip')):
        if os.path.basename(f) == '南山律典網站離線版.zip':
            continue
        retire(f, 'bundles')
    items = collect()
    print('來源檔案', len(items))
    write_zip('白話對照本_全部.zip', items)
    for short, _full in BOOKS:
        sub = [(p, l) for p, l in items if book_of(os.path.basename(p)) == short]
        if sub:
            write_zip('白話對照本_%s.zip' % short, sub)
    # 黑白影印版：全部一包＋各書一包
    photo = collect_photo()
    if photo:
        write_zip('影印版_全部.zip', photo)
        for short, _full in BOOKS:
            # 影印版不出行事鈔／資持記單本（只出合編）
            if short in ('行事鈔', '資持記'):
                continue
            sub = [(p, l) for p, l in photo if book_of(os.path.basename(p)) == short]
            if sub:
                write_zip('影印版_%s.zip' % short, sub)
    tot = sum(os.path.getsize(p) for p in glob.glob(os.path.join(OUT, '*.zip')))
    print('全部 ZIP %d 個，合計 %.1f MB' % (len(glob.glob(os.path.join(OUT, '*.zip'))), tot / 1048576))


if __name__ == '__main__':
    main()
