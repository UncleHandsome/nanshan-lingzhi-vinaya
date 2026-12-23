# -*- coding: utf-8 -*-
"""一鍵套用：各篇txt 審閱回覆 → 定稿 → 刪檔 → 重建網站 → 驗收。

流程（全部沿用既有標準步驟，勿再手寫一次性腳本）：
  1. dry-run 套用檢查（errors 非 0 即中止，不動任何檔）
  2. --apply：寫回定稿（自動備份 定稿/_舊_<book>_before_<tag>_<date>.jsonl）
  3. rawsync：把改過的 source 同步回底本 `TXT_句讀校定/<book>.txt`
     （`sync_dinggao_raw.py`；資持記無可靠底本，自動略過；失敗只警告不中止）
  4. trim：刪除已回覆的 各篇txt 檔（部分回覆者精簡保留；自動備份）
  5. rebuild + validate：重建網站並全站驗收（失敗會自動回滾 docs）

用法：
  # 只檢查（預設）
  python -X utf8 _src/apply_reply_all.py --reply 各篇txt_合併_20261203/xf5.txt

  # 全套執行
  python -X utf8 _src/apply_reply_all.py --reply 各篇txt_合併_20261203/xf5.txt --apply

  # 其他書（範例：戒疏）
  python -X utf8 _src/apply_reply_all.py --reply 各篇txt_合併_20261203/jj4.txt --book jieshu --apply

選項：
  --book hebian|yeshu|jieshu|nicao|yichao|xingshichao|zhichi|beilan
  --tag 批次代號（預設取回覆檔名）
  --skip-rawsync / --skip-trim / --skip-rebuild / --skip-validate
  --out 報告目錄（預設 _apply_log/<tag>_<時間>）
"""
import argparse
import importlib.util
import io
import os
import subprocess
import sys
import time

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(B, '_src')
OUTDIR = os.path.join(B, '_apply_log')
TXT_MAP = {
    'hebian': ('合編', os.path.join(B, '各篇txt_合併_20261203', '合編')),
    'yeshu': ('業疏', os.path.join(B, '各篇txt_合併_20261203', '業疏')),
    'jieshu': ('戒疏', os.path.join(B, '各篇txt_合併_20261203', '戒疏')),
    'nicao': ('尼鈔', os.path.join(B, '各篇txt_合併_20261203', '尼鈔')),
    'yichao': ('義鈔', os.path.join(B, '各篇txt_合併_20261203', '義鈔')),
}
# 有可靠底本（TXT_句讀校定）的書：回覆套用後要把 source 同步回底本。
# 資持記無可靠底本（定稿 raw 與 TXT_句讀校定 不同制），不在此列。
SYNC_BOOKS = ('xingshichao', 'jieshu', 'yeshu', 'nicao', 'yichao')


def _load(name):
    path = os.path.join(SRC, name + '.py')
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _run_step(cmd, log_path, step):
    """執行子程序並把輸出寫入 log，回傳 (ok, tail)。"""
    env = dict(os.environ)
    env['PYTHONIOENCODING'] = 'utf-8'
    t0 = time.time()
    with io.open(log_path, 'w', encoding='utf-8') as f:
        f.write('$ ' + ' '.join(cmd) + '\n')
        f.flush()
        p = subprocess.run(cmd, cwd=B, env=env, stdout=f, stderr=subprocess.STDOUT)
    dt = time.time() - t0
    tail = ''
    try:
        lines = io.open(log_path, encoding='utf-8').read().splitlines()
        tail = '\n'.join(lines[-6:])
    except Exception:
        pass
    ok = (p.returncode == 0)
    print('  %s  %s（%.1fs，log: %s）'
          % ('OK ' if ok else 'FAIL', step, dt, os.path.relpath(log_path, B)))
    if tail:
        for ln in tail.splitlines():
            print('      |', ln)
    return ok, tail


def main(argv=None):
    ap = argparse.ArgumentParser(description='一鍵套用各篇txt回覆：定稿→刪檔→重建→驗收')
    ap.add_argument('--reply', required=True)
    ap.add_argument('--book', default='hebian')
    ap.add_argument('--tag', default=None)
    ap.add_argument('--out', default=None)
    ap.add_argument('--apply', action='store_true', help='實際執行（預設只 dry-run 檢查）')
    ap.add_argument('--skip-rawsync', action='store_true',
                    help='跳過底本同步（source → TXT_句讀校定）')
    ap.add_argument('--skip-trim', action='store_true')
    ap.add_argument('--skip-rebuild', action='store_true')
    ap.add_argument('--skip-validate', action='store_true')
    args = ap.parse_args(argv)

    tag = args.tag or os.path.splitext(os.path.basename(args.reply))[0]
    out_dir = args.out or os.path.join(
        OUTDIR, '%s_%s' % (tag, time.strftime('%Y%m%d_%H%M%S')))
    os.makedirs(out_dir, exist_ok=True)
    print('=== 套用 %s（book=%s，tag=%s）===' % (args.reply, args.book, tag))
    print('報告目錄：%s' % os.path.relpath(out_dir, B))

    agr = _load('apply_gepian_reply')
    if args.book not in agr.BOOKSETS:
        ap.error('未知 --book：%s' % args.book)

    # 1) dry-run
    print('\n[1/5] dry-run 檢查回覆…')
    t0 = time.time()
    res = agr.run(os.path.abspath(args.reply), books=agr.BOOKSETS[args.book],
                  apply=False, tag=tag, out_dir=out_dir)
    print('  dry-run 完成（%.1fs）：可套用 %d row；errors=%d；warnings=%d'
          % (time.time() - t0, res.get('touched', 0),
             len(res.get('errors') or []), len(res.get('warnings') or [])))
    if res.get('errors'):
        print('  ⛔ dry-run 有 errors，中止（未動任何檔）')
        return 1
    if not args.apply:
        print('\n（未加 --apply，僅 dry-run；報告：%s）' % res.get('report_path'))
        return 0

    # 2) apply
    print('\n[2/5] 套用寫回定稿…')
    t0 = time.time()
    res = agr.run(os.path.abspath(args.reply), books=agr.BOOKSETS[args.book],
                  apply=True, tag=tag, out_dir=out_dir)
    if not res.get('ok') or res.get('errors'):
        print('  ⛔ 套用失敗/稽核未過，中止')
        return 1
    print('  已寫回 %d row（%.1fs）' % (res.get('touched', 0), time.time() - t0))

    # 3) 底本同步（source → TXT_句讀校定；資持記無可靠底本）
    sync_books = [b for b in agr.BOOKSETS[args.book] if b in SYNC_BOOKS]
    if args.skip_rawsync or not sync_books:
        print('\n[3/5] 跳過底本同步（%s）'
              % ('--skip-rawsync' if args.skip_rawsync else '本批書目無可靠底本'))
    else:
        for b in sync_books:
            print('\n[3/5] 底本同步：%s → TXT_句讀校定/%s.txt…' % (b, b))
            ok, _ = _run_step(
                [sys.executable, '-X', 'utf8', os.path.join(SRC, 'sync_dinggao_raw.py'),
                 '--book', b, '--apply'],
                os.path.join(out_dir, 'rawsync_%s.log' % b), 'rawsync')
            if not ok:
                print('  ⚠ 底本同步未完成（不中止；定稿已寫回，可稍後單獨處理）')

    # 4) trim txt
    if not args.skip_trim and args.book in TXT_MAP:
        label, tdir = TXT_MAP[args.book]
        if os.path.isdir(tdir) and [f for f in os.listdir(tdir) if f.endswith('.txt')]:
            print('\n[4/5] 刪除已回覆的 %s txt…' % label)
            tg = _load('trim_gepian_txt')
            try:
                r = tg.run(os.path.abspath(args.reply), txt_dir=tdir, label=label,
                           book=args.book, tag=tag, apply=True)
                print('  剩 %d 檔（刪 %d、精簡 %d）'
                      % (r['kept'], r['full'], r['partial']))
            except Exception as e:
                print('  ⛔ trim 失敗：%s' % e)
                return 1
        else:
            print('\n[4/5] 跳過 trim（%s txt 目錄不存在或無檔）' % label)

    # 5) rebuild + validate
    if not args.skip_rebuild:
        print('\n[5/5] 重建網站並驗收…')
        ok, _ = _run_step(
            [sys.executable, '-X', 'utf8', os.path.join(SRC, 'rebuild_after_edit.py'),
             '--book', 'hebian' if args.book == 'hebian' else args.book,
             '--allow-count-change', '--keep-backup'],
            os.path.join(out_dir, 'rebuild.log'), 'rebuild')
        if not ok:
            print('  ⛔ 重建/驗收失敗（rebuild_after_edit 失敗時已自動回滾 docs）')
            return 1
        if not args.skip_validate:
            ok, _ = _run_step(
                [sys.executable, '-X', 'utf8', os.path.join(SRC, 'validate_site.py')],
                os.path.join(out_dir, 'validate.log'), 'validate')
            if not ok:
                print('  ⛔ 全站驗收失敗')
                return 1

    print('\n✅ 全部完成：%s' % os.path.relpath(out_dir, B))
    print('   定稿備份：定稿/_舊_*_before_%s_*.jsonl' % tag)
    print('   下一步（需要時）：Word/PDF 重出 → make_bundles.py → make_release.py → build_download_page.py')
    return 0


if __name__ == '__main__':
    sys.exit(main())
