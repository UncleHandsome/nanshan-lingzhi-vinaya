# -*- coding: utf-8 -*-
"""產生「網站離線版」ZIP：把目前 docs/ 完整打包成可離線瀏覽的一包。

離線修正（只改暫存複本，不動 docs/ 原檔）：
  nav.js / search.js 原本用 fetch 讀 nav.json，在 file:// 下會被瀏覽器阻擋。
  本腳本把 nav.json 內嵌成 nav_data.js（window.__NAV_DATA__），
  並在暫存複本中改成優先用內嵌資料；搜尋索引本來就是 <script> 載入，可直接離線用。

輸出：打包下載_ZIP/南山律典網站離線版.zip（由 make_release.py 上傳為 offline-site.zip）

執行：python -X utf8 _src/make_offline_site.py
"""
import io
import os
import re
import shutil
import zipfile

B = r'C:\Users\lionc\OneDrive\桌面\XW\三大部'
DOCS = os.path.join(B, 'docs')
OUT_DIR = os.path.join(B, '打包下載_ZIP')
ZIP_PATH = os.path.join(OUT_DIR, '南山律典網站離線版.zip')
STAGE_ROOT = os.path.join(OUT_DIR, '_offline_stage')
PKG = '南山律典網站離線版'          # ZIP 內的根目錄名
MSG = '南山律典・南山律典網站離線版'

README_TXT = """南山律典網站離線版
==================

使用方式
--------
1. 解壓縮本 ZIP。
2. 用瀏覽器直接開啟「南山律典網站離線版」資料夾裡的 index.html 即可瀏覽。
   不需要網路，也不需要架站伺服器。

已離線可用
----------
- 六書與合編本（行事鈔資持記句級合編）原文／白話對照頁面
- 左側章節目錄（資料已內嵌）
- 全文搜尋（索引已內嵌）
- 線上版閱讀工具：原文／白話開關、並排雙欄、字級調整、段別隱藏、
  書目切換、篇內目錄、複製段落連結、閱讀進度條

說明
----
- 本包內容與線上網站相同，僅目錄資料改為內嵌，以支援離線開啟。
  各項閱讀設定會記在本機瀏覽器，與線上版共用同一組設定值。
- 「下載」頁的檔案連結指向 GitHub Releases，離線時無法下載，需連網後再點。
- 原文底本為 CBETA《大正藏》電子版；白話譯文以定稿為準。
"""

NAV_PATCHES = [
    ("fetch(root + 'nav.json?v=' + version, { cache: 'no-cache' })",
     "(window.__NAV_DATA__ ? Promise.resolve({ ok: true, status: 200, "
     "json: function () { return Promise.resolve(window.__NAV_DATA__); } }) : "
     "fetch(root + 'nav.json?v=' + version, { cache: 'no-cache' }))"),
    ("fetch('nav.json?v=' + navVersion, { cache: 'no-cache' })",
     "(window.__NAV_DATA__ ? Promise.resolve({ ok: true, status: 200, "
     "json: function () { return Promise.resolve(window.__NAV_DATA__); } }) : "
     "fetch('nav.json?v=' + navVersion, { cache: 'no-cache' }))"),
]


def patch_js(path):
    t = io.open(path, encoding='utf-8').read()
    hit = False
    for old, new in NAV_PATCHES:
        if old in t:
            t = t.replace(old, new)
            hit = True
    if hit:
        io.open(path, 'w', encoding='utf-8', newline='\n').write(t)
    return hit


def main():
    if os.path.isdir(STAGE_ROOT):
        shutil.rmtree(STAGE_ROOT)
    stage = os.path.join(STAGE_ROOT, PKG)
    shutil.copytree(DOCS, stage)
    print('複製 docs/ →', stage)

    # 1) 內嵌目錄資料
    nav_json = io.open(os.path.join(stage, 'nav.json'), encoding='utf-8').read().strip()
    io.open(os.path.join(stage, 'nav_data.js'), 'w', encoding='utf-8', newline='\n').write(
        'window.__NAV_DATA__=' + nav_json + ';\n')
    print('已內嵌 nav.json → nav_data.js（%d 字）' % len(nav_json))

    # 2) 修正暫存複本的 fetch
    patched_js = 0
    for fn in ('nav.js', 'search.js'):
        if patch_js(os.path.join(stage, fn)):
            patched_js += 1
    print('已修正 fetch 的 JS：%d 支' % patched_js)

    # 3) 每頁在 nav.js 之前先載入 nav_data.js（依頁面深度算相對路徑）
    nav_tag = re.compile(r'(<script[^>]*\bsrc="[^"]*nav\.js[^"]*"[^>]*>)')
    n_html = n_inj = 0
    for dirpath, _, files in os.walk(stage):
        for fn in files:
            if not fn.endswith('.html'):
                continue
            p = os.path.join(dirpath, fn)
            rel = os.path.relpath(p, stage)
            depth = len(pathlib_parts(rel)) - 1
            prefix = '../' * depth
            t = io.open(p, encoding='utf-8').read()
            if not nav_tag.search(t):
                continue
            n_html += 1
            t2, n = nav_tag.subn(
                '<script src="%snav_data.js"></script>\\1' % prefix, t, count=1)
            if n:
                io.open(p, 'w', encoding='utf-8', newline='').write(t2)
                n_inj += 1
    print('注入 nav_data.js：%d/%d 頁' % (n_inj, n_html))

    # 4) 使用說明
    io.open(os.path.join(stage, '使用說明.txt'), 'w', encoding='utf-8', newline='\n').write(README_TXT)

    # 5) 打包
    os.makedirs(OUT_DIR, exist_ok=True)
    if os.path.exists(ZIP_PATH):
        os.remove(ZIP_PATH)
    with zipfile.ZipFile(ZIP_PATH, 'w', zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for dirpath, _, files in os.walk(stage):
            for fn in sorted(files):
                p = os.path.join(dirpath, fn)
                arc = os.path.join(PKG, os.path.relpath(p, stage)).replace('\\', '/')
                z.write(p, arc)
    sz = os.path.getsize(ZIP_PATH)
    print('已寫 %s（%.1f MB）' % (ZIP_PATH, sz / 1048576))

    # 6) 驗證
    with zipfile.ZipFile(ZIP_PATH) as z:
        bad = z.testzip()
        names = z.namelist()
    need = [PKG + '/index.html', PKG + '/nav_data.js', PKG + '/使用說明.txt', PKG + '/hebian/p001.html']
    missing = [n for n in need if n not in names]
    print('ZIP 驗證：testzip=%s 檔案數=%d 缺件=%s' % (bad, len(names), missing or '無'))

    shutil.rmtree(STAGE_ROOT)
    print('暫存已清除')


def pathlib_parts(rel):
    return [x for x in rel.replace('\\', '/').split('/') if x]


if __name__ == '__main__':
    main()
