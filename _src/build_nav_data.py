# -*- coding: utf-8 -*-
"""由 docs/nav.json 產生 docs/nav_data.js（內嵌目錄資料）。

目的：線上版與離線版共用同一份 nav.js／search.js。兩邊都先讀
window.__NAV_DATA__，讀不到才 fetch('nav.json')；離線 file:// 下 fetch 會被
瀏覽器擋，改由此檔提供資料。如此離線版打包器不必再 patch JS、不必逐頁注入
script，離線版就是線上版的原樣快照。

nav.json 約 10 KB，內嵌成本極低。nav.json 更新後重跑本腳本即同步。
"""
import glob
import io
import os
import re
import sys

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(B, '_src'))
import site_assets as SA  # noqa: E402

DOCS = os.path.join(B, 'docs')
VER = SA.ASSET_VERSION


def ensure_page_refs():
    """為所有引用 nav.js 但卻缺 nav_data.js 的頁面補上引用（冪等）。

    site_assets.page() 產生的頁面已自動帶 nav_data.js；但少數靜態頁
    （index/search/appendix/prompt）由其他產生器或手維護，走到這裡統一補，
    確保離線版每一頁都能讀到內嵌目錄，不需逐頁手改 HTML。
    """
    nav_tag = re.compile(r'(<script\b[^>]*\bsrc="[^"]*\bnav\.js[^"]*"[^>]*>)')
    fixed = 0
    for p in glob.glob(os.path.join(DOCS, '**', '*.html'), recursive=True):
        t = io.open(p, encoding='utf-8').read()
        m = nav_tag.search(t)
        if not m or 'nav_data.js' in t:
            continue
        # nav_data.js 必須在 nav.js 之前、且不加 defer
        prefix = ''
        src = m.group(1)
        sm = re.search(r'src="([^"]*?)(?:nav\.js)[^"]*"', src)
        if sm:
            d = os.path.dirname(os.path.relpath(p, DOCS))
            depth = 0 if d in ('', '.') else len(d.split(os.sep))
            prefix = '../' * depth
        t2 = t[:m.start()] + '<script src="%snav_data.js?v=%s"></script>' % (prefix, VER) \
            + t[m.start():]
        io.open(p, 'w', encoding='utf-8', newline='\n').write(t2)
        fixed += 1
    print('補上 nav_data.js 引用：%d 頁' % fixed)


def main():
    import json
    src = os.path.join(DOCS, 'nav.json')
    dst = os.path.join(DOCS, 'nav_data.js')
    data = json.load(io.open(src, encoding='utf-8'))
    # 全站簡稱單一資料源：補齊／校正每書 short，讓 nav.js 不必另維護一份對照表
    changed = False
    for b in data.get('books', []):
        want = SA.BOOK_SHORTS.get(b.get('out'), '')
        if want and b.get('short') != want:
            b['short'] = want
            changed = True
    if changed:
        nav = json.dumps(data, ensure_ascii=False, indent=1) + '\n'
        io.open(src, 'w', encoding='utf-8', newline='\n').write(nav)
        print('nav.json 已同步全站簡稱')
    else:
        nav = io.open(src, encoding='utf-8').read().strip()
    io.open(dst, 'w', encoding='utf-8', newline='\n').write(
        'window.__NAV_DATA__=' + nav + ';\n')
    print('已產生 nav_data.js（%d 字）← nav.json' % len(nav))
    ensure_page_refs()


if __name__ == '__main__':
    main()
