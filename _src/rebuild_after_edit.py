# -*- coding: utf-8 -*-
"""定稿修改後：檢查 docs 是否過期、重建目標書、validate、比對 pair 數，失敗自動回滾。

用法：
  python -X utf8 _src/rebuild_after_edit.py --check            # 只檢查哪本書的 docs 過期
  python -X utf8 _src/rebuild_after_edit.py --check --book all
  python -X utf8 _src/rebuild_after_edit.py --dry-run --book yeshu   # 只印計畫，不寫檔
  python -X utf8 _src/rebuild_after_edit.py --dry-run --book hebian
  python -X utf8 _src/rebuild_after_edit.py --book all --dry-run
  python -X utf8 _src/rebuild_after_edit.py --book yeshu       # 重建業疏
  python -X utf8 _src/rebuild_after_edit.py --book hebian      # 重建行事鈔資持記合編
  python -X utf8 _src/rebuild_after_edit.py --book xingshichao # 改行事鈔定稿 → 自動重建合編
  python -X utf8 _src/rebuild_after_edit.py --book zhichi      # 改資持記定稿 → 自動重建合編
  python -X utf8 _src/rebuild_after_edit.py --book yeshu --allow-count-change

流程：備份 → 重建 → validate → 比對 pair 數 → git status 列表 → 成功才保留；
任何步驟失敗就回滾 docs/nav/search、重跑 validate 確認「已恢復到原狀態」、保留備份並回傳非 0。
`jieshu`／`nicao`／`yichao` 標為 UNSAFE（有人工切分）：--check 判 UNSUPPORTED，
--book all 自動跳過，需人工重建並確認。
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

# 容忍 1 秒：Windows／OneDrive 的 mtime 只到秒，剛寫完的檔案可能同秒。
TOLERANCE = 1.0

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
UNSAFE_REASON = '有人工切分頁，不支援自動重建（需人工重建並確認）'
UNSAFE_NOTE = 'UNSAFE：' + UNSAFE_REASON

# ── dry-run 顯示用的計畫（只供列印；實際指令在 rebuild_yeshu／rebuild_hebian，
#    兩者順序必須一致，改指令時請同步這兩處）────────────────────────────
PLANS = {
    'yeshu': [
        '清空 docs/yeshu/ 舊頁面（備份完成後；只重建目標頁）',
        'python -X utf8 _src/render_canonical_cb.py --book yeshu --apply'
        '　（業疏：定稿 → 卷頁）',
        "更新 docs/nav.json：yeshu.vols ← render_canonical_cb.BOOKS['yeshu']['vols']"
        '（卷一～卷四）',
        'python -X utf8 _src/split_by_section.py yeshu　（業疏：卷頁 → 篇頁）',
        'python -X utf8 _src/site_chapters.py --book yeshu　（業疏：篇頁 → 章節頁）',
        'python -X utf8 _src/build_search_index.py --only yeshu　（業疏：搜尋索引）',
    ],
    'hebian': [
        'python -X utf8 _src/site_hebian2.py'
        '　（合編：定稿 → 卷頁；同時更新 nav.json 與 hebian 搜尋索引）',
        'python -X utf8 _src/site_hebian_chapters.py'
        '　（合編：卷頁 → 章節頁；移除單書頁 xingshichao／zhichi）',
        'python -X utf8 _src/build_search_index.py --only hebian　（合編：搜尋索引）',
    ],
}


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
                       cwd=B, capture_output=True, text=True, encoding='utf-8',
                       errors='replace')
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


# ── 檢查／計畫用的小工具（只讀）────────────────────────────────────

def rel_path(p):
    return os.path.relpath(p, B).replace(os.sep, '/')


def fmt_mtime(ts):
    return time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(ts))


def backup_pattern(page):
    return '_備份_rebuild_%s_<YYYYmmdd_HHMMSS>' % page


def backup_items(page):
    return ['docs/%s/（整個目錄）' % page, 'docs/nav.json',
            'docs/search/%s.js' % page, 'docs/search/manifest.js']


def assess(book):
    """只讀：整理定稿來源與 docs 的 mtime，判定 STALE／OK／NO-SOURCE／NO-DOCS。"""
    page = PAGE_BOOK.get(book, book)
    sources = []
    for r in SOURCES.get(book, []):
        p = os.path.join(B, r)
        exists = os.path.exists(p)
        sources.append(dict(rel=r, path=p, exists=exists,
                            mtime=os.path.getmtime(p) if exists else None))
    present = [s for s in sources if s['exists']]
    htmls = sorted(glob.glob(os.path.join(DOCS, page, '**', '*.html'),
                             recursive=True))
    res = dict(book=book, page=page, sources=sources, present=present,
               htmls=htmls, src=None, doc=None, delta=None, fresh=None)
    if present:
        res['src'] = max(present, key=lambda s: s['mtime'])
    if htmls:
        doc_path = max(htmls, key=os.path.getmtime)
        res['doc'] = dict(path=doc_path, mtime=os.path.getmtime(doc_path))
    if not present:
        res['fresh'] = 'NO-SOURCE'
    elif not htmls:
        res['fresh'] = 'NO-DOCS'
    else:
        res['delta'] = res['doc']['mtime'] - res['src']['mtime']   # docs - 定稿
        res['fresh'] = ('STALE' if res['src']['mtime'] >
                        res['doc']['mtime'] + TOLERANCE else 'OK')
    return res


def print_assess(a):
    for s in a['sources']:
        if s['exists']:
            print('   來源 ✓ %s　%s' % (s['rel'], fmt_mtime(s['mtime'])))
        else:
            print('   來源 ✗ %s　（不存在）' % s['rel'])
    if a['src']:
        print('   來源最新：%s（%s）'
              % (fmt_mtime(a['src']['mtime']), a['src']['rel']))
    else:
        print('   來源最新：（無）')
    if a['doc']:
        print('   docs 最新：%s（%s）'
              % (fmt_mtime(a['doc']['mtime']), rel_path(a['doc']['path'])))
    else:
        print('   docs 最新：（docs/%s 沒有 html）' % a['page'])
    if a['fresh'] in ('OK', 'STALE'):
        print('   新舊：%s（docs - 定稿 = %+.1f 秒，容忍 %g 秒）'
              % (a['fresh'], a['delta'], TOLERANCE))
    else:
        print('   新舊：%s' % a['fresh'])


def check_books(books):
    """--check：只讀，逐書列出來源／docs mtime 與判定。"""
    print('══ docs 過期檢查（只讀；不會寫入任何檔案）══')
    print('檢查時間：%s' % time.strftime('%Y-%m-%d %H:%M:%S'))
    tally = {'STALE': 0, 'OK': 0, 'UNSUPPORTED': 0,
             'NO-SOURCE': 0, 'NO-DOCS': 0}
    stale, unsupported = [], []
    for b in books:
        a = assess(b)
        print('\n■ %s → 網站頁 %s%s'
              % (b, a['page'], '　[UNSAFE]' if b in UNSAFE else ''))
        print_assess(a)
        if b in UNSAFE:
            status = 'UNSUPPORTED'
            extra = '（注意：目前定稿比 docs 新，需人工重建）' if a['fresh'] == 'STALE' else ''
            print('   判定：UNSUPPORTED　[UNSAFE] %s%s' % (UNSAFE_REASON, extra))
            unsupported.append(b)
        else:
            status = a['fresh']
            if status == 'STALE':
                print('   判定：STALE　→ 需重建：'
                      'python -X utf8 _src/rebuild_after_edit.py --book %s' % b)
                stale.append(b)
            elif status == 'OK':
                print('   判定：OK（docs 不舊於定稿）')
            else:
                print('   判定：%s（無法判定，請確認來源檔／docs 頁面是否存在）'
                      % status)
        tally[status] += 1
    print('\n── 檢查彙總 ──')
    print('　'.join('%s %d' % (k, tally[k]) for k in tally))
    if stale:
        print('需重建：%s' % '、'.join(stale))
        print('　單書：python -X utf8 _src/rebuild_after_edit.py --book <book>')
        print('　全部：python -X utf8 _src/rebuild_after_edit.py --book all')
    if unsupported:
        print('不支援自動重建（UNSAFE，需人工）：%s' % '、'.join(unsupported))
    print('（--check 只報告、rc=0；不會寫入任何檔案）')
    return 0


def print_plan_one(book, page, allow_count_change=False):
    a = assess(book)
    print('\n=== [DRY-RUN] 重建 %s（網站頁 %s）===' % (book, page))
    print_assess(a)
    pre = pair_count(page)
    print('   目前 docs/%s pairs=%d' % (page, pre))
    print('   備份位置：%s（執行時以當下時戳建立；'
          '成功且未加 --keep-backup 會刪除）' % backup_pattern(page))
    print('   備份內容：%s' % '、'.join(backup_items(page)))
    print('   執行步驟（順序固定，與已驗證流程相同）：')
    for i, st in enumerate(PLANS[page], 1):
        print('     %d. %s' % (i, st))
    print('   驗證計畫：')
    print('     1) python -X utf8 _src/validate_site.py（全站）；'
          'rc=0 且 errors=0 才通過')
    print('     2) pair 數比對：重建前 %d → 重建後應相同%s'
          % (pre, '（已允許變動：--allow-count-change）'
             if allow_count_change else '（變動即回滾）'))
    print('     3) git status --short -- docs/%s（只讀；列出本次重建更動的檔案）'
          % page)
    print('   回滾計畫：任一指令 rc≠0／validate 失敗／pair 數異常 → '
          '還原備份（docs/%s、docs/nav.json、docs/search 索引）→ '
          '重跑 validate → 確認「已恢復到原狀態」→ 保留備份並列印路徑 → '
          '回傳非 0' % page)


def plan_books(books, allow_count_change=False):
    """--dry-run：只印步驟、備份位置、驗證計畫；不執行、不建立備份、不寫檔。"""
    print('[DRY-RUN] 不會執行任何指令、不會建立備份、不會寫入任何檔案'
          '（只讀取 mtime 與 HTML 計算目前 pair 數）。')
    built = {}
    planned, skipped = [], []
    for b in books:
        page = PAGE_BOOK.get(b, b)
        if b in UNSAFE:
            skipped.append((b, UNSAFE_NOTE))
            continue
        if page in UNSAFE:
            skipped.append((b, '重建目標 %s 為 UNSAFE' % page))
            continue
        if page in built:
            skipped.append((b, '網站頁 %s 已由 %s 規劃重建（同頁只建一次）'
                            % (page, built[page])))
            continue
        built[page] = b
        planned.append(b)
        print_plan_one(b, page, allow_count_change)
    print('\n── DRY-RUN 彙總 ──')
    print('將重建 %d 本：%s'
          % (len(planned), '、'.join(planned) if planned else '（無）'))
    if skipped:
        print('將跳過 %d 本：' % len(skipped))
        for b, why in skipped:
            print('   - %s：%s' % (b, why))
    print('失敗 0（dry-run 未執行；實際失敗時會回滾並回傳非 0）')
    print('（未建立備份目錄、未執行 validate、未執行 git status）')
    return 0


# ── 實際重建的成功／失敗處理 ──────────────────────────────────────

def git_status(paths):
    """只讀：git status --short -- <paths>；失敗回 None。"""
    try:
        p = subprocess.run(['git', 'status', '--short', '--'] + paths,
                           cwd=B, capture_output=True, text=True,
                           encoding='utf-8', errors='replace')
    except OSError:
        return None
    if p.returncode != 0:
        return None
    return p.stdout


def print_git_changes(page):
    print('\n▶ git status --short -- docs/%s（只讀；列出本次更動的檔案）' % page)
    out = git_status(['docs/' + page])
    if out is None:
        print('  （無法執行 git status，略過）')
    elif not out.strip():
        print('  （無變更：重建結果與 git 追蹤內容一致）')
    else:
        print(out.rstrip())
    extras = ['docs/nav.json', 'docs/search/%s.js' % page,
              'docs/search/manifest.js']
    print('▶ 補充：git status --short -- docs/nav.json '
          'docs/search/%s.js docs/search/manifest.js（只讀）' % page)
    out2 = git_status(extras)
    if out2 is None:
        print('  （無法執行 git status，略過）')
    elif not out2.strip():
        print('  （無變更）')
    else:
        print(out2.rstrip())


def rollback(page, d):
    """回滾後重跑 validate，記錄是否已恢復到原狀態。"""
    print('\n↩ 回滾：還原備份 %s' % d)
    restore(page, d)
    print('\n▶ 回滾後重跑 validate（只讀）')
    try:
        info = validate()
    except Exception as e:
        print('⚠ 回滾後 validate 未通過：%s' % e)
        print('  docs 可能未完全恢復，請人工確認備份：%s' % d)
        return False
    print('✅ 已恢復到原狀態：validate rc=0 pages=%s pairs=%s search=%s errors=0'
          % (info['pages'], info['pairs'], info['search']))
    print('\n▶ git status --short -- docs/%s（只讀；'
          '若重建前 docs 本就乾淨，此行應為無變更）' % page)
    out = git_status(['docs/' + page])
    if out is None:
        print('  （無法執行 git status，略過）')
    elif not out.strip():
        print('  （無變更；與重建前一致）')
    else:
        print(out.rstrip())
    return True


def build_one(book, page, args):
    print('\n=== 重建 %s（網站頁 %s）===' % (book, page))
    a = assess(book)
    missing = [s['rel'] for s in a['sources'] if not s['exists']]
    if missing:
        msg = '定稿來源不存在：%s（未開始重建，無需備份）' % '、'.join(missing)
        print('❌ %s' % msg)
        return 'FAIL', msg
    if page not in REBUILD:
        msg = '不支援重建頁面 %s' % page
        print('SKIP %s：%s' % (book, msg))
        return 'SKIP', msg
    pre = pair_count(page)
    print('重建前 %s pairs=%d' % (page, pre))
    try:
        d = backup(page)
    except Exception as e:
        print('❌ 備份失敗：%s' % e)
        return 'FAIL', '備份失敗：%s' % e
    try:
        REBUILD[page]()
        info = validate()
        post = pair_count(page)
        print('重建後 %s pairs=%d' % (page, post))
        if post != pre and not args.allow_count_change:
            raise RuntimeError(
                'pair 數變動 %d → %d（如為預期，更新 validate 期望值後加 '
                '--allow-count-change 重跑）' % (pre, post))
        print('✅ %s 重建完成：pages=%s pairs=%s search=%s errors=%s'
              % (page, info['pages'], info['pairs'], info['search'],
                 info['errors']))
        print_git_changes(page)
        if not args.keep_backup:
            shutil.rmtree(d)
            print('備份已刪除（--keep-backup 可保留）：%s' % d)
        else:
            print('備份保留（--keep-backup）：%s' % d)
        return 'OK', 'pages=%s pairs=%s search=%s' % (
            info['pages'], info['pairs'], info['search'])
    except Exception as e:
        print('❌', e)
        restored = rollback(page, d)
        print('（備份保留：%s）' % d)
        msg = '失敗：%s；備份保留：%s' % (e, rel_path(d))
        if not restored:
            msg += '；⚠ 回滾後 validate 未通過，需人工處理'
        return 'FAIL', msg


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--book', action='append',
                    choices=sorted(SOURCES) + ['all'],
                    help='要處理的書；可重複指定；all＝全部（UNSAFE 會跳過）')
    ap.add_argument('--check', action='store_true',
                    help='只檢查 docs 是否過期（只讀）')
    ap.add_argument('--dry-run', action='store_true',
                    help='只印重建步驟、備份位置、驗證計畫；不寫任何檔案')
    ap.add_argument('--allow-count-change', action='store_true',
                    help='允許 pair 數變動（否則變動即回滾）')
    ap.add_argument('--keep-backup', action='store_true', help='成功後保留備份')
    args = ap.parse_args()

    books = args.book or ['all']
    if 'all' in books:
        books = list(SOURCES)

    if args.check:
        if args.dry_run:
            print('（同時指定 --check 與 --dry-run：只做 --check）')
        return check_books(books)
    if args.dry_run:
        return plan_books(books, args.allow_count_change)

    results = []
    attempted = {}     # page -> (book, status)：同一次執行同一頁只重建一次
    for b in books:
        page = PAGE_BOOK.get(b, b)
        if b in UNSAFE:
            print('\nSKIP %s：%s' % (b, UNSAFE_NOTE))
            results.append((b, 'SKIP', UNSAFE_NOTE))
            continue
        if page in UNSAFE:
            msg = '重建目標 %s 為 UNSAFE' % page
            print('\nSKIP %s：%s' % (b, msg))
            results.append((b, 'SKIP', msg))
            continue
        if page in attempted:
            prev_book, prev_status = attempted[page]
            if prev_status == 'OK':
                why = ('網站頁 %s 已由 %s 重建成功，同頁只建一次'
                       % (page, prev_book))
            else:
                why = ('網站頁 %s 已由 %s 嘗試且失敗，同一次執行不重複重建'
                       % (page, prev_book))
            print('\nSKIP %s：%s' % (b, why))
            results.append((b, 'SKIP', why))
            continue
        attempted[page] = (b, None)
        status, msg = build_one(b, page, args)
        attempted[page] = (b, status)
        results.append((b, status, msg))

    print('\n── 執行彙總 ──')
    for b, st, msg in results:
        print(' %-4s %-12s %s' % (st, b, msg))
    n_ok = sum(1 for r in results if r[1] == 'OK')
    n_skip = sum(1 for r in results if r[1] == 'SKIP')
    n_fail = sum(1 for r in results if r[1] == 'FAIL')
    print('成功 %d、跳過 %d、失敗 %d' % (n_ok, n_skip, n_fail))
    if n_fail:
        print('❌ 有失敗：docs 已回滾並重跑 validate，備份路徑見上方訊息；回傳非 0')
    return 0 if n_fail == 0 else 1


if __name__ == '__main__':
    sys.exit(main())
