# -*- coding: utf-8 -*-
"""定稿修改後：檢查 docs 是否過期、重建目標書、validate、比對 pair 數，失敗自動回滾。

用法：
  python -X utf8 _src/rebuild_after_edit.py --check            # 只檢查哪本書的 docs 過期
  python -X utf8 _src/rebuild_after_edit.py --check --book all
  python -X utf8 _src/rebuild_after_edit.py --book yeshu       # 重建業疏
  python -X utf8 _src/rebuild_after_edit.py --book hebian      # 重建行事鈔資持記合編
  python -X utf8 _src/rebuild_after_edit.py --book xingshichao # 改行事鈔定稿 → 自動重建合編
  python -X utf8 _src/rebuild_after_edit.py --book zhichi      # 改資持記定稿 → 自動重建合編
  python -X utf8 _src/rebuild_after_edit.py --book yeshu --allow-count-change

流程：備份 → 重建 → validate → 比對 pair 數 → 成功才保留；任何步驟失敗就回滾 docs/nav/search。
`jieshu`／`nicao`／`yichao` 仍在清單但「尚未支援」：這三書有人工切分，需人工確認流程後再開放。
"""
import argparse
import glob
import io
import json
import os
import re
import shutil
import subprocess
import sys
import time

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(B, '_src')
DOCS = os.path.join(B, 'docs')
NAV = os.path.join(DOCS, 'nav.json')
QX = os.path.join(B, '定稿', '對位結果_20261125', 'pairs_v2_index.json')

PY = [sys.executable, '-X', 'utf8']

# book → 需要看的定稿來源
SOURCES = {
    'xingshichao': ['定稿/xingshichao.jsonl'],
    'zhichi': ['定稿/zhichi.jsonl'],
    'yeshu': ['定稿/yeshu.jsonl'],
    'jieshu': ['定稿/jieshu.jsonl'],
    'nicao': ['定稿/nicao.jsonl'],
    'yichao': ['定稿/yichao.jsonl'],
    'hebian': ['定稿/xingshichao.jsonl', '定稿/zhichi.jsonl',
               '定稿/對位結果_20261125/pairs_v2_index.json'],
}
# 改這本書的定稿 → 要重建哪個網站書
PAGE_BOOK = {
    'xingshichao': 'hebian',
    'zhichi': 'hebian',
    'hebian': 'hebian',
    'yeshu': 'yeshu',
    'jieshu': 'jieshu',
    'nicao': 'nicao',
    'yichao': 'yichao',
}
UNSAFE = {'jieshu', 'nicao', 'yichao'}   # 有人工切分，暫不自動重建


def run(cmd, desc):
    print('\n▶', desc, flush=True)
    p = subprocess.run(cmd, cwd=B)
    if p.returncode != 0:
        raise RuntimeError('%s 失敗（rc=%d）' % (desc, p.returncode))


def nav_set_vols(book, vols):
    nav = json.load(io.open(NAV, encoding='utf-8'))
    for b in nav.get('books', []):
        if b.get('out') == book:
            b['vols'] = [{'v': v} for v in vols]
            break
    tmp = NAV + '.tmp'
    io.open(tmp, 'w', encoding='utf-8', newline='\n').write(
        json.dumps(nav, ensure_ascii=False, indent=1) + '\n')
    os.replace(tmp, NAV)


def rebuild_yeshu():
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        'rcb', os.path.join(SRC, 'render_canonical_cb.py'))
    RCB = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(RCB)
    vols = list(RCB.BOOKS['yeshu']['vols'])
    # 先清空舊章節頁，避免 split_by_section 把 pNNN.html 當成卷頁
    d = os.path.join(DOCS, 'yeshu')
    for f in os.listdir(d):
        fp = os.path.join(d, f)
        if os.path.isdir(fp):
            shutil.rmtree(fp)
        else:
            os.remove(fp)
    run(PY + [os.path.join(SRC, 'render_canonical_cb.py'),
              '--book', 'yeshu', '--apply'], '業疏：定稿 → 卷頁')
    nav_set_vols('yeshu', vols)
    run(PY + [os.path.join(SRC, 'split_by_section.py'), 'yeshu'], '業疏：卷頁 → 篇頁')
    run(PY + [os.path.join(SRC, 'site_chapters.py'), '--book', 'yeshu'], '業疏：篇頁 → 章節頁')
    run(PY + [os.path.join(SRC, 'build_search_index.py'), '--only', 'yeshu'], '業疏：搜尋索引')


def rebuild_hebian():
    run(PY + [os.path.join(SRC, 'site_hebian2.py')], '合編：定稿 → 卷頁')
    run(PY + [os.path.join(SRC, 'site_hebian_chapters.py')], '合編：卷頁 → 35 章節頁')
    run(PY + [os.path.join(SRC, 'build_search_index.py'), '--only', 'hebian'], '合編：搜尋索引')


REBUILD = {'yeshu': rebuild_yeshu, 'hebian': rebuild_hebian}


def pair_count(book):
    files = glob.glob(os.path.join(DOCS, book, '*.html'))
    return sum(io.open(f, encoding='utf-8').read().count('<div class="pair')
               for f in files)


def validate():
    p = subprocess.run(PY + [os.path.join(SRC, 'validate_site.py')],
                       cwd=B, capture_output=True, text=True)
    out = (p.stdout or '') + (p.stderr or '')
    m = re.search(r'pages (\d+).*?pairs (\d+).*?search (\d+).*?errors (\d+)', out)
    info = dict(rc=p.returncode,
                pages=int(m.group(1)) if m else None,
                pairs=int(m.group(2)) if m else None,
                search=int(m.group(3)) if m else None,
                errors=int(m.group(4)) if m else None)
    print('validate：rc=%d pages=%s pairs=%s search=%s errors=%s'
          % (info['rc'], info['pages'], info['pairs'], info['search'], info['errors']))
    if p.returncode != 0 or info['errors']:
        print(out[-2500:])
        raise RuntimeError('validate 未通過')
    return info


def backup(book):
    ts = time.strftime('%Y%m%d_%H%M%S')
    d = os.path.join(B, '_備份_rebuild_%s_%s' % (book, ts))
    os.makedirs(d, exist_ok=True)
    for p in (os.path.join(DOCS, book), NAV,
              os.path.join(DOCS, 'search', book + '.js'),
              os.path.join(DOCS, 'search', 'manifest.js')):
        if not os.path.exists(p):
            continue
        tgt = os.path.join(d, os.path.relpath(p, DOCS).replace(os.sep, '__'))
        if os.path.isdir(p):
            shutil.copytree(p, tgt)
        else:
            shutil.copy2(p, tgt)
    print('備份 →', d)
    return d


def restore(book, d):
    for name in os.listdir(d):
        rel = name.replace('__', os.sep)
        src = os.path.join(d, name)
        tgt = os.path.join(DOCS, rel)
        if os.path.isdir(src):
            if os.path.isdir(tgt):
                shutil.rmtree(tgt)
            shutil.copytree(src, tgt)
        else:
            shutil.copy2(src, tgt)
    print('已回滾', book)


def is_stale(book):
    """docs 是否比定稿舊。"""
    page = PAGE_BOOK.get(book, book)
    srcs = [os.path.join(B, p) for p in SOURCES.get(book, [])]
    srcs = [p for p in srcs if os.path.exists(p)]
    htmls = glob.glob(os.path.join(DOCS, page, '*.html'))
    if not srcs or not htmls:
        return None
    newest_src = max(os.path.getmtime(p) for p in srcs)
    newest_doc = max(os.path.getmtime(p) for p in htmls)
    return newest_src > newest_doc + 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--book', action='append',
                    choices=sorted(SOURCES) + ['all'])
    ap.add_argument('--check', action='store_true', help='只檢查 docs 是否過期')
    ap.add_argument('--allow-count-change', action='store_true',
                    help='允許 pair 數變動（否則變動即回滾）')
    ap.add_argument('--keep-backup', action='store_true', help='成功後保留備份')
    args = ap.parse_args()

    books = args.book or ['all']
    if 'all' in books:
        books = list(SOURCES)

    if args.check:
        print('%-12s %-8s %s' % ('book', 'status', '重建目標'))
        for b in books:
            st = is_stale(b)
            print('%-12s %-8s %s' % (b, {True: 'STALE', False: 'OK', None: '?'}[st],
                                     PAGE_BOOK.get(b, b)))
        return 0

    for b in books:
        if b in UNSAFE:
            print('SKIP %-12s（尚未支援自動重建：有人工切分）' % b)
            continue
        page = PAGE_BOOK[b]
        if page in UNSAFE:
            print('SKIP %-12s（重建目標 %s 尚未支援）' % (b, page))
            continue
        print('=== 重建 %s（%s）===' % (b, page))
        pre = pair_count(page)
        print('重建前 %s pairs=%d' % (page, pre))
        d = backup(page)
        try:
            REBUILD[page]()
            info = validate()
            post = pair_count(page)
            print('重建後 %s pairs=%d' % (page, post))
            if post != pre and not args.allow_count_change:
                raise RuntimeError(
                    'pair 數變動 %d → %d（如為預期，更新 validate 期望值後加 '
                    '--allow-count-change 重跑）' % (pre, post))
            print('✅ %s 重建完成：pages=%s pairs=%s search=%s'
                  % (page, info['pages'], info['pairs'], info['search']))
            if not args.keep_backup:
                shutil.rmtree(d)
        except Exception as e:
            print('❌', e)
            restore(page, d)
            print('（備份保留：%s）' % d)
            return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
