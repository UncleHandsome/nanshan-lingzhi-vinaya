# -*- coding: utf-8 -*-
"""單一重建入口：定稿守門 →（可選）靜態網站 → 全部 PDF →（可選）打包 → QA →（可選）Release。

預設只重出全部 PDF（一般版六書＋合編、黑白影印版單／雙欄、影印版合訂），
不動 docs/ 靜態網站；要一併重建靜態網站時加 --site。

用法：
  python -X utf8 _src/build_all.py              # 只重出全部 PDF（一般版＋影印版）＋QA
  python -X utf8 _src/build_all.py --site-only  # 只重建靜態網站（含義鈔科判、驗證，不出 PDF）
  python -X utf8 _src/build_all.py --site       # 另重建靜態網站（含打包 ZIP、離線版、下載頁）
  python -X utf8 _src/build_all.py --release    # 完整重建（同 --site）並同步 GitHub Release（需 GH_TOKEN）
"""
import argparse
import glob
import io
import json
import os
import shutil
import subprocess
import sys
import time

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
S = os.path.join(B, '_src')
PY = sys.executable
PY314 = os.environ.get('PY314', sys.executable)  # Word/QA 步驟的解譯器；預設用當前 python，裝了 python-docx 的特定版本可用環境變數 PY314 指定


def run(name, cmd):
    print('\n=== %s ===' % name, flush=True)
    t = time.time()
    r = subprocess.run(cmd, cwd=B)
    if r.returncode != 0:
        raise SystemExit('%s 失敗（exit %d），流程中止' % (name, r.returncode))
    print('--- %s 完成（%.1fs）---' % (name, time.time() - t), flush=True)


def print_done(do_site, release, site_only=False):
    """完成摘要：列出本次產出與接下來可用的指令。"""
    print('\n' + '=' * 56)
    print('重建完成：%s' % ('只重建靜態網站（含義鈔科判）' if site_only else
                           ('完整（靜態網站＋全部 PDF＋打包）' if do_site else
                            '全部 PDF（一般版＋影印版＋合訂）')))
    print('=' * 56)
    try:
        gen = len(glob.glob(os.path.join(B, '白話對照本', '標楷_*_PDF', '*.pdf')))
        idx = json.load(io.open(os.path.join(B, '白話對照本', '影印版_index.json'),
                                encoding='utf-8'))
        items = idx.get('items', [])
        mx = max([it.get('pages', 0) for it in items] or [0])
        print('本次產出：')
        print('  一般版 PDF %d 份（白話對照本/標楷_單欄_PDF、標楷_雙欄_PDF）' % gen)
        print('  黑白影印版 %d 冊、最多 %d 頁（白話對照本/影印版_單欄_*、影印版_雙欄_*）'
              % (len(items), mx))
        print('  影印版合訂本 2 份（白話對照本/影印版_合訂）')
        if do_site:
            print('  靜態網站 docs/（含義鈔科判）、打包 ZIP、離線版與下載頁')
        elif site_only:
            print('  靜態網站 docs/（含義鈔／尼鈔／業疏／戒疏科判逐科嵌入與總表）；PDF／ZIP 未重出')
        else:
            print('  （docs/ 未動、打包 ZIP 未重打包）')
    except Exception:
        pass
    print('\n接下來還可以：')
    if site_only:
        print('  • 重出全部 PDF（一般版＋影印版）：')
        print('      python -X utf8 _src/build_all.py')
        print('  • 重建靜態網站並重打包 ZIP／離線版／下載頁：')
        print('      python -X utf8 _src/build_all.py --site')
    elif not do_site:
        print('  • 重建靜態網站（含打包 ZIP、離線版、下載頁）：')
        print('      python -X utf8 _src/build_all.py --site')
        print('  • 完整重建並同步 GitHub Release（需 GH_TOKEN）：')
        print('      python -X utf8 _src/build_all.py --release')
    elif not release:
        print('  • 同步 GitHub Release（需 GH_TOKEN；會再跑一次完整重建）：')
        print('      python -X utf8 _src/build_all.py --release')
    else:
        try:
            man = json.load(io.open(os.path.join(B, 'docs', 'download_manifest.json'),
                                    encoding='utf-8'))
            print('  • Release 已同步：%s' % man.get('release_url', ''))
        except Exception:
            pass
    print('  • 檢視本次變更，選擇性提交（不要 git add -A）：')
    print('      git status --short')
    print('  • 清理退役暫存（先看白名單清單，再加 --apply）：')
    print('      python -X utf8 _src/cleanup_workspace.py')
    print()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--site-only', action='store_true',
                    help='只重建靜態網站（含義鈔科判、搜尋索引與驗證），不出 PDF／ZIP')
    ap.add_argument('--site', action='store_true',
                    help='重建靜態網站（docs 頁面、搜尋索引、離線版、下載頁、ZIP 打包）；未加時只重出全部 PDF')
    ap.add_argument('--release', action='store_true',
                    help='完整重建（同 --site）並同步 GitHub Release 資產（需 GH_TOKEN）')
    a = ap.parse_args()
    do_site = a.site or a.release
    do_pdf = not a.site_only

    run('定稿守門', [PY, '-X', 'utf8', os.path.join(S, 'canonical_guard.py')])

    if do_site or a.site_only:
        # 靜態資源同步：_src/ 是源（site.css/nav.js/search.js/ui.js），docs/ 是副本。
        # 改源後必須同步，否則 validate 的 ASSETDIFF 會攔下（且離線版會用到舊副本）。
        for src, dst in (('site.css', 'style.css'), ('nav.js', 'nav.js'),
                         ('search.js', 'search.js'), ('ui.js', 'ui.js')):
            shutil.copyfile(os.path.join(S, src), os.path.join(B, 'docs', dst))
        print('靜態資源已同步 _src → docs')
        # 篇→卷映射：渲染器先匯出 key→(卷,篇)，再據此建立 pian_volume_map.json。
        # 必須在章節頁產生「之前」完成，篇頁的「下載本篇」按鈕才會讀到最新映射。
        for bk in ('jieshu', 'yeshu', 'nicao', 'yichao', 'beilan', 't1895'):
            run('渲染 %s（產生 key→篇映射）' % bk,
                [PY, '-X', 'utf8', os.path.join(S, 'render_canonical_cb.py'), '--book', bk, '--apply'])
        run('合編卷頁（定稿→docs/hebian）', [PY, '-X', 'utf8', os.path.join(S, 'site_hebian2.py')])
        # yf22 的 hebian 分支會走通用 site_chapters.py，會覆掉 site_hebian_chapters.py
        # 所做的「被卷切斷短段併回」；合編必須只交給自己的章節產生器。
        # yf22 內部會再跑一次渲染器（key→篇映射冪等，不怕重複）。
        run('網站重建（六書）', [PY, '-X', 'utf8', os.path.join(S, 'yf22_rebuild_20261219.py'),
                            'yeshu', 'jieshu', 'nicao', 'yichao', 'beilan', 't1895'])
        run('合編章節頁（含短段併回）', [PY, '-X', 'utf8', os.path.join(S, 'site_hebian_chapters.py')])
        # 篇→卷映射必須在 site_chapters／site_hebian_chapters 寫回 nav.json.chapters 之後執行：
        # 放在之前會讀到中斷重建留下的空 chapters，把映射與三鈔科判總表一起清空。
        run('篇→卷映射 JSON', [PY, '-X', 'utf8', os.path.join(S, 'build_pian_volume_map.py')])
        # 三鈔科判對位：定稿/<book>_kepan_align.json 是人工對位唯一權威，
        # 只由 apply_kepan_split_match.py 驗收寫回，build 一律直接讀取、
        # 不跑也不跳過任何 DP（DP 只寫 .dp.json 草稿，見 align_kepan.py／align_xia_dp.py）。
        for bk in ('nicao', 'yichao', 'xingshichao'):
            align = os.path.join(B, '定稿', bk + '_kepan_align.json')
            if not os.path.exists(align):
                sys.exit('缺少人工科判對位 %s：請先跑 DP 草稿→人工配對→apply_kepan_split_match.py 驗收寫回，'
                         '不可由 build 自動生成對位。' % os.path.relpath(align, B))
            print('%s 科判：直接讀取人工對位 %s（不跑 DP）'
                  % (bk, os.path.relpath(align, B)), flush=True)
        # 業疏／戒疏：底本 X0728／X0714 自帶排科錨點，正文落點由
        # extract_kepan_cbeta.py 抽取；科判樹層級取 X0727／X0713 嵌套樹，
        # 兩者由 map_kepan_tree.py 單調對齊（定稿 JSON 均已就緒，不跑對位演算法）
        for bk in ('yichao', 'nicao', 'yeshu', 'jieshu', 'xingshichao'):
            run('%s 科判嵌入正文與總表（極簡樹）' % bk,
                [PY, '-X', 'utf8', os.path.join(B, 'scripts', 'apply_kepan_tree.py'), '--book', bk])
        # 科判資料層守門：對位單調（以 pair id 重算 ord）、子科數、(第X) 節次、未錨定；
        # 任何新引入的錯都擋 build（既有遺留列列於 LEGACY_* 白名單，見腳本說明）。
        run('科判資料稽核', [PY, '-X', 'utf8', os.path.join(S, 'audit_kepan.py'), '--strict'])
        run('靜態首頁／搜尋／附錄／提示詞', [PY, '-X', 'utf8', os.path.join(S, 'render_static.py')])
        run('下載頁（資源版本同步）', [PY, '-X', 'utf8', os.path.join(S, 'build_download_page.py')])
        run('全站搜尋索引', [PY, '-X', 'utf8', os.path.join(S, 'build_search_index.py')])
        # 內嵌目錄資料：nav_data.js 由 nav.json 產生，供線上／離線共用同一份 JS 讀取。
        run('內嵌目錄資料 nav_data.js', [PY, '-X', 'utf8', os.path.join(S, 'build_nav_data.py')])
        run('網站驗證', [PY, '-X', 'utf8', os.path.join(S, 'validate_site.py')])
    if not do_site and not a.site_only:
        # 不重建網站：只刷新影印版分篇依據的 key→篇映射（map-only，不寫 docs 頁面）
        for bk in ('jieshu', 'yeshu', 'nicao', 'yichao', 'beilan', 't1895'):
            run('更新 %s key→篇映射（map-only）' % bk,
                [PY, '-X', 'utf8', os.path.join(S, 'render_canonical_cb.py'), '--book', bk, '--map-only'])

    if do_pdf:
        run('六書 Word/PDF', [PY314, '-X', 'utf8', os.path.join(S, 'export_kaiti_books.py')])
        run('合編 Word/PDF', [PY314, '-X', 'utf8', os.path.join(S, 'export_hebian_books.py')])
        run('黑白影印版 Word/PDF', [PY314, '-X', 'utf8', os.path.join(S, 'export_photocopy_books.py')])
        run('影印版合訂本', [PY314, '-X', 'utf8', os.path.join(S, 'export_combined_books.py')])
        run('黑白影印版 QA', [PY314, '-X', 'utf8', os.path.join(S, 'qa_photocopy.py')])

    if do_site:
        run('打包 ZIP', [PY, '-X', 'utf8', os.path.join(S, 'make_bundles.py')])
        # 下載頁必須在離線打包「之前」產生，否則離線包裡會帶到舊下載頁；
        # 離線檔大小又寫在 manifest 裡，故先同步大小→出下載頁→打包離線→再同步→再出下載頁。
        run('manifest 大小同步（第一輪）',
            [PY, '-X', 'utf8', os.path.join(S, 'yf30_sync_release_assets.py'), '--local-only'])
        run('下載頁（第一輪）', [PY, '-X', 'utf8', os.path.join(S, 'build_download_page.py')])
        run('離線 ZIP', [PY, '-X', 'utf8', os.path.join(S, 'make_offline_site.py')])
        run('離線單一 HTML', [PY, '-X', 'utf8', os.path.join(S, 'make_single_file_site.py')])
        run('manifest 大小同步（第二輪）',
            [PY, '-X', 'utf8', os.path.join(S, 'yf30_sync_release_assets.py'), '--local-only'])
        run('下載頁（第二輪）', [PY, '-X', 'utf8', os.path.join(S, 'build_download_page.py')])

    qa_cmd = [PY314, '-X', 'utf8', os.path.join(S, 'qa_all_outputs.py')]
    if not do_site:
        qa_cmd.append('--no-bundles')
    run('全量 QA', qa_cmd)

    if a.release:
        # 沿用既有 release tag（manifest 裡的 tag），只補新資產，不另開新版
        man0 = json.load(io.open(os.path.join(B, 'docs', 'download_manifest.json'),
                                 encoding='utf-8'))
        os.environ['REL_TAG'] = man0['tag']
        run('Release 清單更新', [PY, '-X', 'utf8', os.path.join(S, 'make_release.py')])
        run('Release 同步', [PY, '-X', 'utf8', os.path.join(S, 'yf30_sync_release_assets.py')])
        run('下載頁（最終）', [PY, '-X', 'utf8', os.path.join(S, 'build_download_page.py')])
        run('最終 QA', [PY314, '-X', 'utf8', os.path.join(S, 'qa_all_outputs.py')])
    print_done(do_site, a.release, a.site_only)


if __name__ == '__main__':
    main()
