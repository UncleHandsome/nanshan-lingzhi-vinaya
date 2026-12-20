# -*- coding: utf-8 -*-
"""單一重建入口：定稿 → 網站 → Word/PDF → 打包 → 離線版 → 清單 → QA →（可選）Release。

目的：不再逐案補檔。所有下游產出都由定稿重新產生；定稿守門、空卷檢查、
全量 QA 都內建在流程中，任何一步失敗即中止。

用法：
  python -X utf8 _src/build_all.py              # 本機完整重建，不上傳
  python -X utf8 _src/build_all.py --release     # 完整重建並同步 Release 資產
"""
import argparse
import os
import subprocess
import sys
import time

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
S = os.path.join(B, '_src')
PY = sys.executable
PY314 = os.environ.get('PY314', r'C:\Users\lionc\AppData\Local\Programs\Python\Python314\python.exe')


def run(name, cmd):
    print('\n=== %s ===' % name, flush=True)
    t = time.time()
    r = subprocess.run(cmd, cwd=B)
    if r.returncode != 0:
        raise SystemExit('%s 失敗（exit %d），流程中止' % (name, r.returncode))
    print('--- %s 完成（%.1fs）---' % (name, time.time() - t), flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--release', action='store_true', help='同步 GitHub Release 資產（需 GH_TOKEN）')
    a = ap.parse_args()

    run('定稿守門', [PY, '-X', 'utf8', os.path.join(S, 'canonical_guard.py')])
    run('合編卷頁（定稿→docs/hebian）', [PY, '-X', 'utf8', os.path.join(S, 'site_hebian2.py')])
    run('網站重建', [PY, '-X', 'utf8', os.path.join(S, 'yf22_rebuild_20261219.py')])
    run('網站驗證', [PY, '-X', 'utf8', os.path.join(S, 'validate_site.py')])
    run('六書 Word/PDF', [PY314, '-X', 'utf8', os.path.join(S, 'export_kaiti_books.py')])
    run('合編 Word/PDF', [PY314, '-X', 'utf8', os.path.join(S, 'export_hebian_books.py')])
    run('打包 ZIP', [PY, '-X', 'utf8', os.path.join(S, 'make_bundles.py')])
    run('離線 ZIP', [PY, '-X', 'utf8', os.path.join(S, 'make_offline_site.py')])
    run('離線單一 HTML', [PY, '-X', 'utf8', os.path.join(S, 'make_single_file_site.py')])
    run('manifest 大小同步', [PY, '-X', 'utf8', os.path.join(S, 'yf30_sync_release_assets.py'), '--local-only'])
    run('下載頁', [PY, '-X', 'utf8', os.path.join(S, 'build_download_page.py')])
    run('全量 QA', [PY314, '-X', 'utf8', os.path.join(S, 'qa_all_outputs.py')])
    if a.release:
        run('Release 同步', [PY, '-X', 'utf8', os.path.join(S, 'yf30_sync_release_assets.py')])
        run('下載頁（最終）', [PY, '-X', 'utf8', os.path.join(S, 'build_download_page.py')])
        run('最終 QA', [PY314, '-X', 'utf8', os.path.join(S, 'qa_all_outputs.py')])
    print('\n全部完成。', flush=True)


if __name__ == '__main__':
    main()
