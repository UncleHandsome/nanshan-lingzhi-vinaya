# -*- coding: utf-8 -*-
"""產生「網站離線版」ZIP：把目前 docs/ 原樣打包成可離線瀏覽的一包。

2026-12-20 根源改造：離線版不再是線上版的「二次加工副本」。
  nav.js／search.js 已改為優先讀 window.__NAV_DATA__（由 build_nav_data.py
  從 nav.json 產生 nav_data.js），fetch 只當 fallback；頁面模板也在 nav.js
  之前載入 nav_data.js。因此線上版本身就支援 file://，本腳本只需單純複製
  docs/，不再 patch JS、不再逐頁注入 script。兩版共用同一套產生器與內容，
  定稿更新後重建網站即同步，不會再有「離線版少功能」的問題。

輸出：打包下載_ZIP/南山律典網站離線版.zip（由 make_release.py 上傳為 offline-site.zip）

執行：python -X utf8 _src/make_offline_site.py
"""
import io
import os
import shutil
import zipfile

from retire_files import retire

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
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
- 七書（含行事鈔資持記句級合編、備覽略編、量處輕重儀）原文／白話對照頁面
- 左側章節目錄（nav_data.js 內嵌，與線上版同一份）
- 全文搜尋（索引已內嵌）
- 線上版閱讀工具：原文／白話開關、並排雙欄、字級調整、段別隱藏、
  書目切換、篇內目錄、複製段落連結、閱讀進度條
- 下載頁「按篇找」與篇頁「下載本篇」（連結指向 GitHub Releases，需連網）

說明
----
- 本包是線上網站的原樣快照，內容與線上版完全相同，未做任何二次加工。
  目錄資料已內嵌為 nav_data.js，因此 file:// 下也能讀取。
  各項閱讀設定會記在本機瀏覽器，與線上版共用同一組設定值。
- 「下載」頁的檔案連結指向 GitHub Releases，離線時無法下載，需連網後再點。
- 原文底本為 CBETA《大正藏》電子版；白話譯文以定稿為準。
"""


def main():
    if os.path.isdir(STAGE_ROOT):
        retire(STAGE_ROOT, 'offline_stage')
    stage = os.path.join(STAGE_ROOT, PKG)
    shutil.copytree(DOCS, stage)
    print('複製 docs/ →', stage, '（原樣，無二次加工）')

    # 使用說明（離線包額外附檔）
    io.open(os.path.join(stage, '使用說明.txt'), 'w', encoding='utf-8', newline='\n').write(README_TXT)

    # 打包
    os.makedirs(OUT_DIR, exist_ok=True)
    if os.path.exists(ZIP_PATH):
        retire(ZIP_PATH, 'offline_zip')
    with zipfile.ZipFile(ZIP_PATH, 'w', zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for dirpath, _, files in os.walk(stage):
            for fn in sorted(files):
                p = os.path.join(dirpath, fn)
                arc = os.path.join(PKG, os.path.relpath(p, stage)).replace('\\', '/')
                z.write(p, arc)
    sz = os.path.getsize(ZIP_PATH)
    print('已寫 %s（%.1f MB）' % (ZIP_PATH, sz / 1048576))

    # 驗證
    with zipfile.ZipFile(ZIP_PATH) as z:
        bad = z.testzip()
        names = z.namelist()
    need = [PKG + '/index.html', PKG + '/nav_data.js', PKG + '/使用說明.txt', PKG + '/hebian/p001.html']
    missing = [n for n in need if n not in names]
    print('ZIP 驗證：testzip=%s 檔案數=%d 缺件=%s' % (bad, len(names), missing or '無'))

    retire(STAGE_ROOT, 'offline_stage')
    print('暫存已移到退役區')


if __name__ == '__main__':
    main()
