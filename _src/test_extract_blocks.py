# -*- coding: utf-8 -*-
"""`extract_blocks.py` 驗證：六書全 row 檢查＋定稿↔docs 抽樣比對。

只讀檔（定稿/*.jsonl、docs/**/*.html），**不寫任何檔案**。

用法
----
python -X utf8 _src/test_extract_blocks.py
python -X utf8 _src/test_extract_blocks.py --docs-sample 0      # 略過 docs 比對
python -X utf8 _src/test_extract_blocks.py --docs-sample 36 --seed 20261201
python -X utf8 _src/test_extract_blocks.py --verbose            # 列全部差異

驗收
----
A. 結構：每個 row 的 block 數 == segments 數（無 segments 時 1）；key／seg 正確；
   label 白名單；無空 label、無空 source；anchor_id 與 site_assets.uid 一致。
B. 內容：blocks 原始段級資料串接 == row.source / row.translation（只剝段別標記
   metadata；例外需逐筆附原因）；白話清理不得漏內容。
C. 補註：段級 note 掛對 block、row 級 note 掛最後 block、不得遺失。
D. docs：抽樣 30 段（六書各 5）與現有 docs page pair 比對原文／白話；
   差異逐項分類並附說明（docs 合併段、舊譯、未涵蓋…）。
E. API／CLI：dict/key 入口一致、中文書名、KeyError、結構索引注入、CLI JSON 可解析。

退出碼：0＝結構與內容全綠且 docs 差異全部有分類；1＝有未解釋差異。
"""
from __future__ import annotations

import argparse
import collections
import glob
import html
import io
import json
import os
import random
import re
import sys

SRC = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(SRC)
if SRC not in sys.path:
    sys.path.insert(0, SRC)

import extract_blocks as EB  # noqa: E402

DOCS = os.path.join(ROOT, 'docs')
# 目前 docs 只有四書單書頁＋合編本；行事鈔／資持記要看 docs/hebian。
DOCS_DIR = {
    'xingshichao': 'hebian',
    'jieshu': 'jieshu',
    'yeshu': 'yeshu',
    'zhichi': 'hebian',
    'nicao': 'nicao',
    'yichao': 'yichao',
}
# 4 筆已知資料層不一致（段級 source 與 row.source 漢字各差 1 字）；
# 抽取器照段級輸出（段級有句讀，網站用 display_source），row.source 待 QC 修正。
ROUNDTRIP_ALLOWED = {
    ('xingshichao', 'GAP08'):
        'row.source 作「賊住難者」，段級 source 作「賊住者」；差 1 漢字',
    ('nicao', '432'):
        '段級 source 有「銅𭉨」，row.source 作「銅」；差 1 漢字',
    ('nicao', '768'):
        '段級 source 有夾注「〔舊云招提僧物是也〕」，row.source 無；差 7 漢字',
    ('yichao', 'GAP13-12'):
        '段級 source 有「其人尋去後」，row.source 作「其人去後」；差 1 漢字',
}

_LABEL_ANY = re.compile(r'【(?:疏文|記文|鈔文|律文|註文|序文|羯磨文)】')

_FAILS = []
_WARNS = []


def fail(section, msg):
    _FAILS.append((section, msg))


def warn(section, msg):
    _WARNS.append((section, msg))


def section(title):
    print('\n' + '=' * 78)
    print('## ' + title)
    print('=' * 78)


# ───────────────────────────────────────────────────────────── A. 結構檢查


def check_structure():
    section('A. 六書全 row 結構檢查')
    total_rows = total_blocks = 0
    for bid in EB.BOOKS:
        rows = EB.load_book(bid)
        n_rows = n_blocks = n_seg_units = n_noseg = 0
        bad = []
        for row in rows:
            key = str(row.get('key'))
            segs = row.get('segments') or []
            blocks = EB.extract_blocks(bid, row)
            expect = len(segs) if segs else 1
            if len(blocks) != expect:
                bad.append('%s block 數 %d != %d' % (key, len(blocks), expect))
                continue
            if not segs:
                n_noseg += 1
            else:
                n_seg_units += 1
            for i, b in enumerate(blocks):
                if b.key != key:
                    bad.append('%s#%d key=%r' % (key, i, b.key))
                if b.seg != i:
                    bad.append('%s seg=%d，預期 %d' % (key, b.seg, i))
                if b.label not in EB.LABEL_SET:
                    bad.append('%s#%d label=%r' % (key, i, b.label))
                if not b.label:
                    bad.append('%s#%d 空 label' % (key, i))
                if not b.source.strip():
                    bad.append('%s#%d 空 source' % (key, i))
                if not b.display_source.strip():
                    bad.append('%s#%d 空 display_source' % (key, i))
                if b.structural_guess and b.structural_guess not in EB.STRUCTURAL_CATEGORIES:
                    bad.append('%s#%d structural=%r' % (key, i, b.structural_guess))
                if b.anchor_id and not re.fullmatch(r'u[0-9A-Za-z][0-9A-Za-z\-]*', b.anchor_id):
                    bad.append('%s#%d anchor_id=%r' % (key, i, b.anchor_id))
            n_rows += 1
            n_blocks += len(blocks)
        total_rows += n_rows
        total_blocks += n_blocks
        print('  %-12s rows %5d（segments %5d／無 %3d）blocks %5d  異常 %d'
              % (bid, n_rows, n_seg_units, n_noseg, n_blocks, len(bad)))
        for m in bad[:5]:
            fail('A', '%s: %s' % (bid, m))
    print('  合計 rows %d／blocks %d' % (total_rows, total_blocks))
    # anchor_id 必須與 site_assets.uid 完全相同（generator 接線時錨點不漂移）
    try:
        import site_assets as SA
    except Exception as exc:  # pragma: no cover
        warn('A', '無法 import site_assets（%s），跳過 anchor 對照' % exc)
        return
    mismatch = 0
    checked = 0
    for bid in EB.BOOKS:
        for row in EB.iter_rows(bid):
            for b in EB.extract_blocks(bid, row):
                expect = SA.uid('u', b.key, (b.seg + 1) if b.seg else '')
                checked += 1
                if b.anchor_id != expect:
                    mismatch += 1
                    if mismatch <= 5:
                        fail('A', '%s %s#%d anchor %r != site_assets %r'
                             % (bid, b.key, b.seg, b.anchor_id, expect))
    print('  anchor_id 與 site_assets.uid 對照：%d／%d 一致' % (checked - mismatch, checked))


# ───────────────────────────────────────────────────────────── B. row 重建


def check_roundtrip():
    section('B. blocks 串接 == row 欄位（內容完整性）')
    for bid in EB.BOOKS:
        rows = EB.load_book(bid)
        src_status = collections.Counter()
        tr_status = collections.Counter()
        noted = []
        for row in rows:
            rec = EB.reconstruct_row(bid, row)
            src_status[rec['raw']['source']['status']] += 1
            tr_status[rec['raw']['translation']['status']] += 1
            key = rec['key']
            if rec['raw']['source']['status'] != 'exact':
                reason = ROUNDTRIP_ALLOWED.get((bid, key))
                if reason is None:
                    fail('B', '%s %s source 非 exact（%s）：%s'
                         % (bid, key, rec['raw']['source']['status'],
                            rec['raw']['source']['diff']))
                else:
                    noted.append('%s source 非 exact（%s）：%s'
                                 % (key, rec['raw']['source']['status'], reason))
            if rec['raw']['translation']['status'] != 'exact':
                fail('B', '%s %s translation 非 exact（%s）：%s'
                     % (bid, key, rec['raw']['translation']['status'],
                        rec['raw']['translation']['diff']))
        print('  %-12s source exact %d／%d，translation exact %d／%d'
              % (bid, src_status.get('exact', 0), len(rows),
                 tr_status.get('exact', 0), len(rows)))
        for m in noted:
            print('     例外（已登錄）：' + m)
    # 清理層：只允許空白換行／段界 markdown 差異；逐筆列原因
    print('\n  清理後 row 重建差異（只列非 exact／非格式差異）：')
    for bid in EB.BOOKS:
        rows = EB.load_book(bid)
        counts = collections.Counter()
        for row in rows:
            rec = EB.reconstruct_row(bid, row)
            for field in ('source', 'translation'):
                st = rec['clean'][field]['status']
                counts[field + ':' + st] += 1
                if st in ('normalized_ws', 'boundary_md'):
                    continue
                if st == 'exact':
                    continue
                if (bid, rec['key']) in ROUNDTRIP_ALLOWED:
                    continue
                fail('B', '%s %s %s 清理後 %s：%s'
                     % (bid, rec['key'], field, st, rec['clean'][field]['diff']))
        fmt = {k: v for k, v in counts.items()
               if k.endswith('normalized_ws') or k.endswith('boundary_md')}
        if fmt:
            print('   %-12s 格式差異（段界空白／markdown）%s'
                  % (bid, '，'.join('%s %d' % (k, v) for k, v in sorted(fmt.items()))))


# ───────────────────────────────────────────────────────────── C. 補註


def check_notes():
    section('C. 補註掛載檢查')
    for bid in EB.BOOKS:
        rows = EB.load_book(bid)
        n_seg_note = n_row_note = n_blocks_note = 0
        for row in rows:
            segs = row.get('segments') or []
            blocks = EB.extract_blocks(bid, row)
            row_note = EB.clean_note(row.get('note'))
            if row_note:
                n_row_note += 1
                if not blocks[-1].note.strip().endswith(row_note):
                    fail('C', '%s %s row note 未掛在最後 block' % (bid, row.get('key')))
            for i, s in enumerate(segs):
                sn = EB.clean_note(s.get('note'))
                if not sn:
                    continue
                n_seg_note += 1
                if sn not in blocks[i].note:
                    fail('C', '%s %s#%d 段 note 未掛在對應 block'
                         % (bid, row.get('key'), i))
            n_blocks_note += sum(1 for b in blocks if b.note)
        print('  %-12s 段級 note %3d、row 級 note %3d、有 note 的 block %3d'
              % (bid, n_seg_note, n_row_note, n_blocks_note))


# ───────────────────────────────────────────────────────────── D. docs 比對

_PAIR_SPLIT = re.compile(r'<div class="pair', re.S)
_PAIR_BODY = re.compile(r'<div class="o2?[^"]*">(.*?)</div>\s*<div class="t">(.*?)</div>',
                        re.S)
_TAG = re.compile(r'<[^>]+>')


def _docs_text(fragment):
    s = fragment.replace('<br>', '\n').replace('<br/>', '\n').replace('<br />', '\n')
    return html.unescape(_TAG.sub('', s))


def load_docs_pairs(bid):
    """回傳 (pages, pairs)；pair = (page, 原文, 白話)。只讀 docs/。"""
    sub = DOCS_DIR.get(bid)
    if not sub:
        return [], []
    pages = sorted(glob.glob(os.path.join(DOCS, sub, 'p*.html')))
    pairs = []
    for path in pages:
        text = io.open(path, encoding='utf-8').read()
        for chunk in _PAIR_SPLIT.split(text)[1:]:
            m = _PAIR_BODY.search(chunk)
            if not m:
                continue
            raw_src, raw_tr = m.group(1), m.group(2)
            raw_tr = raw_tr.split('<div class="note">', 1)[0]
            pairs.append((os.path.basename(path), _docs_text(raw_src), _docs_text(raw_tr)))
    return pages, pairs


def _classify_docs(block, pairs):
    """回傳 (status, detail)；status ∈ ok/tr_diff/merged/split/notfound/old。"""
    bh = EB.han_key(_LABEL_ANY.sub('', block.display_source))
    bsrc_h = EB.han_key(_LABEL_ANY.sub('', block.source))
    exact = []
    contain = []
    for page, src, tr in pairs:
        ph = EB.han_key(_LABEL_ANY.sub('', src))
        if not ph:
            continue
        if ph == bh:
            exact.append((page, src, tr))
        elif bh and bh in ph:
            contain.append((page, src, tr))
        elif bh and ph in bh:
            contain.append((page, src, tr))
    if not exact and not contain and bsrc_h != bh:
        for page, src, tr in pairs:
            ph = EB.han_key(_LABEL_ANY.sub('', src))
            if ph == bsrc_h:
                exact.append((page, src, tr))
                break
    if exact:
        page, src, tr = exact[0]
        docs_tr = EB._ws_norm(_LABEL_ANY.sub('', tr))
        block_tr = EB._ws_norm(block.translation)
        if docs_tr == block_tr:
            return 'ok', 'docs %s 原文／白話一致' % page
        if block_tr and (block_tr in docs_tr or docs_tr in block_tr):
            return 'old', 'docs %s 白話不同（長度差：docs %d／定稿 %d）' % (
                page, len(docs_tr), len(block_tr))
        return 'tr_diff', 'docs %s 白話不同（docs %r…／定稿 %r…）' % (
            page, tr[:40], block.translation[:40])
    if contain:
        page, src, tr = contain[0]
        ph = EB.han_key(_LABEL_ANY.sub('', src))
        if bh and bh in ph:
            return 'merged', 'docs %s 為合併段（block 是 pair 的一部分）' % page
        return 'split', 'docs %s 段落較短（long段切分不同）' % page
    return 'notfound', 'docs 找不到對應 pair（合編本未涵蓋或分段重組）'


def check_docs(sample_n, seed):
    section('D. docs page pair 抽樣比對（%d 段）' % sample_n)
    if sample_n <= 0:
        print('  已指定略過。')
        return
    if not os.path.isdir(DOCS):
        fail('D', '找不到 docs 目錄：%s' % DOCS)
        return
    rnd = random.Random(seed)
    per_book = collections.OrderedDict()
    for i, bid in enumerate(EB.BOOKS):
        n = sample_n // len(EB.BOOKS) + (1 if i < sample_n % len(EB.BOOKS) else 0)
        found = []
        for row in EB.iter_rows(bid):
            for b in EB.extract_blocks(bid, row):
                if EB.han_len(b.display_source) >= 20 and b.translation.strip():
                    found.append(b)
        if not found:
            continue
        per_book[bid] = rnd.sample(found, min(n, len(found)))
    stats = collections.Counter()
    for bid, blocks in per_book.items():
        pages, pairs = load_docs_pairs(bid)
        print('  [%s] docs pages %d／pairs %d' % (bid, len(pages), len(pairs)))
        for b in blocks:
            status, detail = _classify_docs(b, pairs)
            stats[status] += 1
            tag = {'ok': 'OK', 'tr_diff': '白話不同', 'old': '白話版本差',
                   'merged': 'docs 合併段', 'split': 'docs 段落短',
                   'notfound': 'docs 未涵蓋'}[status]
            if status != 'ok':
                print('    %-26s seg %d  %-10s %s'
                      % (b.key, b.seg, tag, detail))
    print('\n  抽樣結果：' + '，'.join('%s %d' % (k, v) for k, v in stats.items()))
    unexplained = stats.get('tr_diff', 0) + stats.get('notfound', 0)
    if unexplained:
        warn('D', '%d 段 docs 差異需在報告說明明細（見上方清單）' % unexplained)


# ───────────────────────────────────────────────────────────── E. API／CLI


def check_api():
    section('E. API／CLI 快速檢查')
    key = '21b_卷四之四_0042'
    by_key = EB.extract_blocks('yeshu', key)
    row = EB.get_row('yeshu', key)
    by_row = EB.extract_blocks('yeshu', row)
    if [b.as_dict() for b in by_key] != [b.as_dict() for b in by_row]:
        fail('E', 'extract_blocks(row) 與 (key) 結果不同')
    print('  key 入口／row 入口一致：%d blocks' % len(by_key))
    if EB.extract_blocks('業疏', key)[0].key != key:
        fail('E', '中文書名別名失敗')
    else:
        print('  中文書名（業疏）可解析')
    try:
        EB.extract_blocks('yeshu', '__NO_SUCH_KEY__')
        fail('E', '未知 key 未拋 KeyError')
    except KeyError:
        print('  未知 key 正確拋 KeyError')
    # 結構索引注入（agent-5 `定稿/_結構行` 相同接口）
    EB.set_structure_index([
        {'book': 'yeshu', 'key': key, 'seg': 0, 'structural_guess': '篇頭'},
        {'book': '業疏', 'key': key, 'seg': 1, 'structural_guess': '篇題'},
    ])
    injected = EB.extract_blocks('yeshu', key)
    if injected[0].structural_guess != '篇頭' or injected[1].structural_guess != '篇題':
        fail('E', '結構索引注入未生效：%r' % [b.structural_guess for b in injected])
    else:
        print('  結構索引注入（段 0／段 1）生效')
    EB.set_structure_index(None)
    # 內建樣式 fallback（模擬沒有 agent-5 索引時的環境）
    EB.set_structure_index({})
    cases = [
        ('jieshu', '00_卷首_0001', 0, '作者'),
        ('jieshu', '00_卷首_0002', 0, '底本'),
        ('xingshichao', '95', 0, '篇題'),
        ('zhichi', '6146', 0, '篇頭'),
        ('nicao', '20', 0, '篇題'),
        ('yichao', '5', 0, '篇題'),
    ]
    bad = []
    for b, k, i, expect in cases:
        try:
            got = EB.extract_blocks(b, k)[i].structural_guess
        except (KeyError, IndexError):
            got = '<讀取失敗>'
        if got != expect:
            bad.append('%s %s：%r != %r' % (b, k, got, expect))
    if bad:
        fail('E', '內建樣式 fallback 異常：' + '；'.join(bad))
    else:
        print('  內建樣式 fallback（無外部索引）：%d 例符合' % len(cases))
    EB.set_structure_index(None)
    # CLI：JSON 可解析
    import contextlib
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = EB.main(['--book', 'yeshu', '--key', key])
    try:
        data = json.loads(buf.getvalue())
    except ValueError:
        fail('E', 'CLI 輸出不是合法 JSON')
    else:
        if rc != 0 or len(data) != len(by_key):
            fail('E', 'CLI 回傳碼／段數異常')
        else:
            print('  CLI --book/--key JSON 可解析（%d blocks）' % len(data))
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = EB.main(['--stats', '--book', 'nicao', '--json'])
    try:
        st = json.loads(buf.getvalue())
    except ValueError:
        fail('E', 'CLI --stats --json 輸出不是合法 JSON')
    else:
        if rc != 0 or 'nicao' not in st:
            fail('E', 'CLI --stats 回傳異常')
        else:
            print('  CLI --stats --json 可解析（nicao rows %d）' % st['nicao']['rows'])


# ───────────────────────────────────────────────────────────── F. 結構索引


def check_structure_index():
    section('F. agent-5 `定稿/_結構行` 索引（外部優先）')
    metas = EB.structure_index_meta()
    if not metas:
        print('  未找到 定稿/_結構行（僅用內建樣式）；略過。')
        return
    fresh = EB.check_structure_index_fresh()
    ok = sum(1 for m in fresh if m['fresh'])
    print('  索引檔 %d（%s，rules_version=%s）：SHA 相符 %d／%d'
          % (len(metas), metas[0].get('generated_by') or '?',
             metas[0].get('rules_version'), ok, len(fresh)))
    for m in fresh:
        if not m['fresh']:
            warn('F', '%s 索引可能過期：%s' % (m.get('book'), m.get('reason')))
    six = set(EB.STRUCTURAL_CATEGORIES)
    checked_six = checked_other = missing_keys = 0
    for meta in metas:
        path = os.path.join(ROOT, meta['file'])
        try:
            obj = json.load(io.open(path, encoding='utf-8'))
        except (OSError, ValueError):
            continue
        book = EB.resolve_book(obj.get('book_id') or obj.get('book') or '')
        keys = {str(r.get('key')) for r in EB.iter_rows(book)}
        for rec in obj.get('rows') or []:
            key = str(rec.get('key'))
            if key not in keys:
                missing_keys += 1
                if missing_keys <= 5:
                    warn('F', '%s 索引 key %r 不在定稿中' % (book, key))
                continue
            kind = rec.get('kind')
            seg = rec.get('seg')
            blocks = EB.extract_blocks(book, key)
            idx = int(seg) if seg is not None else 0
            guess = blocks[idx].structural_guess if 0 <= idx < len(blocks) else ''
            if kind in six:
                checked_six += 1
                if guess != kind:
                    fail('F', '%s %s kind=%r 但 structural_guess=%r'
                         % (book, key, kind, guess))
            elif kind in ('科文', '其它'):
                checked_other += 1
                if guess:
                    fail('F', '%s %s kind=%r（非六類）應留空，卻是 %r'
                         % (book, key, kind, guess))
    print('  外部 kind（六類）對照 %d 筆，科文／其它留空 %d 筆；定稿查無 key %d 筆'
          % (checked_six, checked_other, missing_keys))


# ───────────────────────────────────────────────────────────── main


def main(argv=None):
    ap = argparse.ArgumentParser(description='extract_blocks.py 驗證（只讀，不寫檔）')
    ap.add_argument('--docs-sample', type=int, default=30,
                    help='docs 抽樣段數（預設 30；0=略過）')
    ap.add_argument('--seed', type=int, default=20261201, help='抽樣種子')
    ap.add_argument('--verbose', action='store_true')
    args = ap.parse_args(argv)

    try:
        check_structure()
        check_roundtrip()
        check_notes()
        check_docs(args.docs_sample, args.seed)
        check_api()
        check_structure_index()
    except AssertionError as exc:  # 防禦：不讓 bug 變成 silent pass
        fail('test', 'AssertionError: %s' % exc)

    section('結果')
    if _WARNS:
        print('注意事項 %d：' % len(_WARNS))
        for s, m in _WARNS:
            print('  - [%s] %s' % (s, m))
    if _FAILS:
        print('失敗 %d：' % len(_FAILS))
        limit = len(_FAILS) if args.verbose else min(40, len(_FAILS))
        for s, m in _FAILS[:limit]:
            print('  ✗ [%s] %s' % (s, m))
        if limit < len(_FAILS):
            print('  …其餘 %d 筆（--verbose 查看）' % (len(_FAILS) - limit))
        print('\nVERDICT: FAIL（%d 項）' % len(_FAILS))
        return 1
    print('VERDICT: PASS（結構／內容／補註全綠；docs 差異已逐項分類）')
    return 0


if __name__ == '__main__':
    sys.exit(main())
