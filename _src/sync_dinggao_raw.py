# -*- coding: utf-8 -*-
"""定稿 source → 底本（TXT_句讀校定）同步回寫（v2：四書通用）。

用途
====
各批審閱回覆改了 `定稿/<book>.jsonl` 的 source（改錯字、補夾註、斷句調整等），
但底本（`TXT_句讀校定/<book>.txt`）沒有同步，`check_final_merge --final`
第 1 項 source == raw 因而失敗。本腳本把底本回寫成與定稿 source 一致。

處理分類
========
1. **OK**：source == raw 切片，不動。
2. **patch**：同段文字有差異（錯字／標點／夾註插入）→ 以 difflib 在 raw 原文字元區段
   （含列尾標點）套用差異；夾註等插入文字一併寫入。
3. **insert_extra / del_extra**：舊切片是 source 的子字串（或反之）→ 同 patch，插/刪差異。
4. **trim**：舊切片以 source 開頭但長很多（如尼鈔 267）→ 只把座標縮到 source 長度，
   底本不動（多出的原典文字成為未對位段，不刪底本）。
5. **relocate**：source 全文完整出現在 raw 另一位置（如行事鈔 533）→ 只改座標。
6. **reposition**：與鄰列重疊、起點偏前（如戒疏 16b_0017／21c_0044）→ 在 ±40 字內
   找最佳起點後 patch；不得與前後列重疊。
7. **group**：多列共用同一 raw 區間（如 557-1～557-5、義鈔 GAP13-14-*）：
   - 串接 source == 切片 → 只重新分配連續子區間；
   - 相似度 >= 0.9 → 整塊 patch 成串接 source 後分配子區間；
   - 切片只是串接 source 的一小段（來源文字大量不在底本）→ 標 unresolved，不硬套。
8. **unresolved**：無法安全對應者（如業疏卷四之四、之五 86 列疏文來源文字不在底本）
   → 不動，列入報告；需 `--allow-unresolved` 才可繼續寫入其他列。

- 可重跑：已同步後再跑為 no-op。
- 備份：`TXT_句讀校定/_備份_<book>_before_rawsync_<date>.txt`
- 報告：`_src/REPORT_底本同步_<書>_<date>.md`
- 定稿只改 `raw_start` / `raw_end` 兩欄。

用法
====
    python -X utf8 _src/sync_dinggao_raw.py --book xingshichao            # dry-run
    python -X utf8 _src/sync_dinggao_raw.py --book xingshichao --apply
    python -X utf8 _src/sync_dinggao_raw.py --book all --apply            # 有底本的五書
    # 資持記無可靠底本（定稿 raw 與 TXT_句讀校定 不同制），不支援。
"""
import argparse
import datetime
import difflib
import io
import json
import os
import re
import subprocess
import sys

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HAN = re.compile(r'[\u4e00-\u9fff]')
BOOK_INFO = {
    'xingshichao': '行事鈔',
    'jieshu': '戒疏',
    'yeshu': '業疏',
    'nicao': '尼鈔',
    'yichao': '義鈔',
}
ALL_BOOKS = ['xingshichao', 'jieshu', 'yeshu', 'nicao', 'yichao']
# 某些書的底本不使用段別標記；定稿 source 若夾帶這些標記，不寫入底本（列 unresolved）。
MARKER_EXCLUDE = {
    'nicao': ('【鈔文】', '【原文】', '【白話】', '【疏文】', '【記文】'),
}


def han(s):
    return ''.join(HAN.findall(s or ''))


def natkey(k):
    return [int(x) if x.isdigit() else x for x in re.split(r'(\d+)', k)]


def load_rows(path):
    with io.open(path, encoding='utf-8') as f:
        return [json.loads(x) for x in f if x.strip()]


def read_disk(path):
    with io.open(path, 'rb') as f:
        return f.read().decode('utf-8')


def h2c_map(text):
    return [i for i, c in enumerate(text) if HAN.match(c)]


def row_key(r):
    return str(r.get('key'))


def clean_source(book, r):
    """底本不使用段別標記的書：比對／回寫時先移除【鈔文】等顯示標記。

    標記只存在於定稿 source／display_source，不屬於底本；移除後其餘文字
    （含校訂補入）仍可安全 patch，不必整列判 unresolved。
    """
    s = r.get('source') or ''
    for t in MARKER_EXCLUDE.get(book, ()):
        s = s.replace(t, '')
    return s


def span(r):
    """讀取 raw 座標；0 是合法起點，不可用 `or -1`（會把 0 誤判成 -1）。"""
    out = []
    for f in ('raw_start', 'raw_end'):
        v = r.get(f)
        out.append(int(v) if v not in (None, '') else -1)
    return out[0], out[1]


def pre_pairs(rows):
    """目前即存在的重疊列組（OK 列之間的既有重疊；不改動，只記錄）。"""
    pairs = set()
    by_vol = {}
    for r in rows:
        a, b = span(r)
        if a < 0 or b <= a:
            continue
        by_vol.setdefault(r.get('vol') or '', []).append((a, b, row_key(r)))
    for vol, rs in by_vol.items():
        rs.sort()
        for x, y in zip(rs, rs[1:]):
            if y[0] < x[1]:
                pairs.add(frozenset((x[2], y[2])))
    return pairs


def _expand_ce(disk, ce):
    """patch 區段吸收列尾同列標點（到下一個漢字或換行為止）。"""
    while ce < len(disk) and disk[ce] not in '\r\n' and not HAN.match(disk[ce]):
        ce += 1
    return ce


def _diff_region(disk, cs, ce, S, crlf):
    """把 disk[cs:ce) 以 source 文字 S 為準，回傳新的區段文字（difflib opcode 等級）。"""
    R = disk[cs:ce]
    sm = difflib.SequenceMatcher(None, R, S, autojunk=False)
    pieces = []
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == 'equal':
            pieces.append(R[i1:i2])
        elif tag in ('replace', 'insert'):
            pieces.append(S[j1:j2])
    region = ''.join(pieces)
    if crlf:
        region = region.replace('\r\n', '\n').replace('\n', '\r\n')
    return region


def plan_book(book, rows, disk):
    raw_h = han(disk)
    h2c = h2c_map(disk)
    crlf = '\r\n' in disk
    if len(h2c) != len(raw_h):
        raise SystemExit('ERROR: 漢字座標表長度不符')
    by = {row_key(r): r for r in rows}
    for r in rows:
        a, b = span(r)
        if a < 0 or b <= a or b > len(raw_h):
            return dict(book=book, fatal='row %s raw 座標無效 (%s,%s)' % (row_key(r), a, b))

    # 依 raw_start 排序（併列群組以自然 key 排序）
    spanmap = {}
    for r in rows:
        spanmap.setdefault((int(r['raw_start']), int(r['raw_end'])), []).append(r)

    status = {}     # key -> dict(kind, target=(p,L), patch=region_info|None, group=...)
    groups = []
    for (a, e), rs in spanmap.items():
        if len(rs) == 1:
            continue
        ok = all(han(r['source']) == raw_h[a:e] for r in rs)
        if ok:
            for r in rs:
                status[row_key(r)] = dict(kind='ok-pre', target=(a, e - a))
            continue
        rs = sorted(rs, key=lambda r: natkey(row_key(r)))
        concat = ''.join(han(r['source']) for r in rs)
        sl = raw_h[a:e]
        lens = [len(han(r['source'])) for r in rs]
        g = dict(a=a, e=e, keys=[row_key(r) for r in rs], lens=lens,
                 concat=concat, slice=sl)
        if concat == sl:
            g['kind'] = 'group_equal'
            g['patch_region'] = None
        elif sl and difflib.SequenceMatcher(None, concat, sl).ratio() >= 0.9:
            g['kind'] = 'group_patch'
            cs, ce = h2c[a], _expand_ce(disk, h2c[e - 1] + 1)
            g['patch_region'] = (cs, ce, _diff_region(disk, cs, ce, concat, crlf))
            if han(g['patch_region'][2]) != concat:
                g['kind'] = 'group_unresolved'
                g['patch_region'] = None
        else:
            g['kind'] = 'group_unresolved'
            g['patch_region'] = None
        groups.append(g)
        for r, ln in zip(rs, lens):
            status[row_key(r)] = dict(kind=g['kind'] if g['kind'] != 'group_unresolved'
                                      else 'unresolved', group=g, target=None)
    gkeys = {k for g in groups for k in g['keys']}

    # 單列
    singles = []
    for r in rows:
        k = row_key(r)
        if k in gkeys:
            continue
        a, e = int(r['raw_start']), int(r['raw_end'])
        src = han(clean_source(book, r))
        sl = raw_h[a:e]
        if src == sl:
            status[k] = dict(kind='ok', target=(a, e - a))
            continue
        # trim：切片以 source 開頭、而且長很多
        if sl.startswith(src) and (e - a) > len(src) + 8:
            status[k] = dict(kind='trim', target=(a, len(src)))
            singles.append((r, 'trim'))
            continue
        # relocate：source 完整出現在 raw 另一位置（長度 >= 12 才可信）
        p = raw_h.find(src) if len(src) >= 12 else -1
        if p >= 0 and p != a and not any(
                p < int(r2['raw_end']) and p + len(src) > int(r2['raw_start'])
                for r2 in rows if row_key(r2) != k):
            status[k] = dict(kind='relocate', target=(p, len(src)))
            singles.append((r, 'relocate'))
            continue
        status[k] = dict(kind='patch', target=(a, len(src)))
        singles.append((r, 'patch'))

    # reposition：處理與前一列（OK）重疊的 patch 列
    ordered = sorted(rows, key=lambda r: (int(r['raw_start']), natkey(row_key(r))))
    pos = {row_key(r): i for i, r in enumerate(ordered)}
    for r, kind in singles:
        if kind != 'patch':
            continue
        k = row_key(r)
        a = int(r['raw_start'])
        src = han(r['source'])
        prev_ok = None
        for j in range(pos[k] - 1, -1, -1):
            pr = ordered[j]
            pk = row_key(pr)
            if status[pk]['kind'] in ('ok', 'ok-pre'):
                prev_ok = (int(pr['raw_start']), int(pr['raw_end']))
                break
        if not prev_ok or prev_ok[1] <= a:
            continue
        # 有重疊：在 ±40 字內找最佳起點
        best = None
        prev_end, next_start = prev_ok[1], None
        for j in range(pos[k] + 1, len(ordered)):
            nr = ordered[j]
            nk = row_key(nr)
            if status[nk]['kind'] in ('ok', 'ok-pre'):
                next_start = int(nr['raw_start'])
                break
        lim_hi = a + 60
        if next_start is not None:
            lim_hi = min(lim_hi, next_start + 60)
        for p in range(max(0, a - 40), min(len(raw_h) - len(src), lim_hi) + 1):
            if p < prev_end:
                continue
            if next_start is not None and p + len(src) > next_start + 60:
                continue
            win = raw_h[p:p + len(src) + 20]
            if not win:
                continue
            ratio = difflib.SequenceMatcher(None, src, win).ratio()
            if best is None or ratio > best[0]:
                best = (ratio, p)
        if best and best[0] >= 0.7:
            status[k] = dict(kind='patch', target=(best[1], len(src)),
                             repositioned=True,
                             old_span=((next_start - best[1]) if next_start else (e - a)))
            print('  重定位 %-22s %d → %d（ratio %.3f）' % (k, a, best[1], best[0]))

    return dict(book=book, disk=disk, raw_h=raw_h, h2c=h2c, crlf=crlf,
                rows=rows, by=by, status=status, groups=groups,
                pre_pairs=pre_pairs(rows))


def build_plan(plan):
    raw_h = plan['raw_h']
    disk = plan['disk']
    h2c = plan['h2c']
    crlf = plan['crlf']
    status = plan['status']
    rows = plan['rows']

    # 檢查必要參數
    for r in rows:
        k = row_key(r)
        st = status[k]
        if st['kind'] == 'unresolved':
            continue
        if 'target' not in st:
            st['target'] = None

    # 群組 target
    for g in plan['groups']:
        if g['kind'] == 'group_unresolved':
            continue
        pos = g['a']
        for k, ln in zip(g['keys'], g['lens']):
            status[k]['target'] = (pos, ln)
            status[k]['group'] = g
            pos += ln

    # 單列 target（patch/relocate/trim/ok 已設；reposition 已設）
    patches = []   # dict(kind, hs, he, text, keys, delta, cs, ce, del_han, ins_han)
    big_ins = []

    def _patch_stats(R, region):
        sm = difflib.SequenceMatcher(None, R, region, autojunk=False)
        del_han = sum(len(han(R[i1:i2])) for tag, i1, i2, j1, j2 in sm.get_opcodes()
                      if tag in ('delete', 'replace'))
        ins_han = sum(len(han(region[j1:j2])) for tag, i1, i2, j1, j2 in sm.get_opcodes()
                      if tag in ('insert', 'replace'))
        return del_han, ins_han

    for r in rows:
        k = row_key(r)
        st = status[k]
        if st['kind'] in ('ok', 'ok-pre', 'unresolved', 'relocate', 'trim'):
            continue
        p, L = st['target']
        if k not in {kk for g in plan['groups'] for kk in g['keys']}:
            # 單列 patch
            if st.get('repositioned'):
                oldL = st['old_span']
                if oldL is None or oldL <= 0:
                    st['kind'] = 'unresolved'
                    continue
                cs = h2c[p]
                ce = h2c[p + oldL - 1] + 1 if p + oldL - 1 < len(h2c) else len(disk)
            else:
                oldL = int(r['raw_end']) - int(r['raw_start'])
                cs = h2c[p]
                ce = h2c[p + oldL - 1] + 1
            ce = _expand_ce(disk, ce)
            S = clean_source(plan['book'], r)
            region = _diff_region(disk, cs, ce, S, crlf)
            new_han = han(region)
            if new_han != han(S):
                # 重新定位列用 alignment 取用長度可能不合，退回 unresolved
                st['kind'] = 'unresolved'
                continue
            R = disk[cs:ce]
            del_han, ins_han = _patch_stats(R, region)
            # 安全護欄：不可大幅刪除底本既有文字、不可把不相干文字硬換
            ratio = difflib.SequenceMatcher(None, han(S), han(R)).ratio() \
                if (han(S) and han(R)) else 0
            src_h, sl_h = han(S), han(R)
            rel = (src_h in sl_h) or (sl_h in src_h)
            if del_han > 30 or (ratio < 0.2 and not rel):
                st['kind'] = 'unresolved'
                st['reason'] = 'deletion %d / ratio %.2f' % (del_han, ratio)
                continue
            if ins_han > 300:
                big_ins.append(k)
            delta = len(new_han) - oldL
            patches.append(dict(kind='row', keys=[k], cs=cs, ce=ce, text=region,
                                hs=p, he=p + oldL, delta=delta,
                                old_han_len=oldL, new_han_len=len(new_han),
                                del_han=del_han, ins_han=ins_han))
    # 群組 patch
    for g in plan['groups']:
        if g['kind'] != 'group_patch' or not g.get('patch_region'):
            continue
        cs, ce, region = g['patch_region']
        new_han = han(region)
        R = disk[cs:ce]
        del_han, ins_han = _patch_stats(R, region)
        if del_han > 30:
            g['kind'] = 'group_unresolved'
            for k in g['keys']:
                status[k]['kind'] = 'unresolved'
                status[k]['reason'] = 'group deletion %d' % del_han
            continue
        delta = len(new_han) - (g['e'] - g['a'])
        patches.append(dict(kind='group', keys=g['keys'], cs=cs, ce=ce, text=region,
                            hs=g['a'], he=g['e'], delta=delta,
                            old_han_len=g['e'] - g['a'], new_han_len=len(new_han),
                            del_han=del_han, ins_han=ins_han))
    patches.sort(key=lambda x: x['cs'])
    for x, y in zip(patches, patches[1:]):
        if x['ce'] > y['cs']:
            return dict(ok=False, fatal='patch 區段重疊 %s / %s' % (x['keys'][0], y['keys'][0]),
                        plan=plan, patches=patches)

    # target 區間（舊座標；新座標的重疊檢查在 apply 後另做）
    intervals = []
    for r in rows:
        k = row_key(r)
        st = status[k]
        if st['kind'] == 'unresolved':
            p, L = int(r['raw_start']), int(r['raw_end']) - int(r['raw_start'])
        else:
            p, L = st['target']
        intervals.append((p, p + L, k))
    return dict(ok=True, plan=plan, patches=patches, intervals=intervals,
                big_ins=big_ins)


def _overlap_pairs(rows):
    pairs = {}
    by_vol = {}
    for r in rows:
        by_vol.setdefault(r.get('vol') or '', []).append(
            (int(r['raw_start']), int(r['raw_end']), row_key(r)))
    for vol, rs in by_vol.items():
        rs.sort()
        for x, y in zip(rs, rs[1:]):
            if y[0] < x[1] and x[2] != y[2]:
                pairs[frozenset((x[2], y[2]))] = (x, y)
    return pairs


def apply_plan(plan, built):
    disk = plan['disk']
    h2c = plan['h2c']
    status = plan['status']
    patches = built['patches']

    out = disk
    for p in sorted(patches, key=lambda x: -x['cs']):
        out = out[:p['cs']] + p['text'] + out[p['ce']:]
    new_raw_h = han(out)
    # 位移
    def shift(x):
        return sum(p['delta'] for p in patches if p['he'] <= x)
    new_rows = []
    bad = []
    for r in plan['rows']:
        k = row_key(r)
        st = status[k]
        rr = dict(r)
        if st['kind'] == 'unresolved':
            p, L = int(r['raw_start']), int(r['raw_end']) - int(r['raw_start'])
        else:
            p, L = st['target']
        np_ = p + shift(p)
        rr['raw_start'], rr['raw_end'] = np_, np_ + L
        new_rows.append(rr)
        if st['kind'] != 'unresolved':
            if new_raw_h[np_:np_ + L] != han(clean_source(plan['book'], r)):
                bad.append(k)
    # 檢查未修補區段不變
    prev_ce = 0
    for p in sorted(patches, key=lambda x: x['cs']):
        if p['cs'] < prev_ce:
            return dict(ok=False, fatal='patch overlap', rows=new_rows, raw=out)
        prev_ce = p['ce']
    return dict(ok=True, rows=new_rows, raw=out, raw_h=new_raw_h, bad=bad)


def run_book(book, apply=False, allow_unresolved=False, quiet=False):
    today = datetime.date.today().strftime('%Y%m%d')
    tag = BOOK_INFO.get(book, book)
    jl = os.path.join(B, '定稿', book + '.jsonl')
    txt = os.path.join(B, 'TXT_句讀校定', book + '.txt')
    bak = os.path.join(B, 'TXT_句讀校定', '_備份_%s_before_rawsync_%s.txt' % (book, today))
    rec = os.path.join(B, '_src', 'REPORT_底本同步_%s_%s.md' % (tag, today))

    rows = load_rows(jl)
    disk = read_disk(txt)
    plan = plan_book(book, rows, disk)
    if plan.get('fatal'):
        print('== %s：%s' % (tag, plan['fatal']))
        return dict(book=book, ok=False, fatal=plan['fatal'])
    status = plan['status']
    n_mismatch = sum(1 for r in rows
                     if status[row_key(r)]['kind'] not in ('ok', 'ok-pre'))
    kinds = {}
    for r in rows:
        st = status[row_key(r)]
        kinds[st['kind']] = kinds.get(st['kind'], 0) + 1
    print('== 底本同步：%s（%s）：rows %d、mismatch %d'
          % (tag, book, len(rows), n_mismatch))
    print('   分類：%s' % kinds)
    if n_mismatch == 0:
        print('   已同步：所有 row source == raw 切片，無需動作（no-op）。')
        return dict(book=book, ok=True, noop=True, kinds=kinds)
    built = build_plan(plan)
    if not built.get('ok'):
        print('   ⛔ %s' % built['fatal'])
        return dict(book=book, ok=False, fatal=built['fatal'])
    kinds = {}
    for r in rows:
        st = status[row_key(r)]
        kinds[st['kind']] = kinds.get(st['kind'], 0) + 1
    ap = apply_plan(plan, built)
    # 未修補列
    unresolved = [row_key(r) for r in rows if status[row_key(r)]['kind'] == 'unresolved']
    un_reason = {row_key(r): status[row_key(r)].get('reason', '')
                 for r in rows if status[row_key(r)]['kind'] == 'unresolved'}
    # trim 列
    trimmed = [row_key(r) for r in rows if status[row_key(r)]['kind'] == 'trim']
    # 重新定位列
    repo = [row_key(r) for r in rows if status[row_key(r)].get('repositioned')]
    print('   分類（安全護欄後）：%s' % kinds)
    print('   patch %d 段（%s）、relocate %d、trim %d、reposition %d、unresolved %d%s'
          % (len(built['patches']),
             {k: sum(1 for p in built['patches'] if p['kind'] == k) for k in ('row', 'group')},
             kinds.get('relocate', 0), kinds.get('trim', 0), len(repo), len(unresolved),
             ('（大插入 %d 段）' % len(built.get('big_ins') or []))
             if built.get('big_ins') else ''))
    if ap.get('bad'):
        print('   ⛔ 套用後仍有 %d 列不通過：%s' % (len(ap['bad']), ap['bad'][:10]))
        return dict(book=book, ok=False, fatal='post-check', bad=ap['bad'])
    ov_after = _overlap_pairs(ap['rows'])
    new_ov = {p: v for p, v in ov_after.items() if p not in plan['pre_pairs']}
    if new_ov:
        sample = list(new_ov.values())[:5]
        print('   ⛔ 產生 %d 組新重疊：%s' % (len(new_ov), sample))
        return dict(book=book, ok=False, fatal='overlaps')
    if unresolved and not allow_unresolved:
        print('   ⛔ 有 %d 列 unresolved；需 --allow-unresolved 才能部分寫入' % len(unresolved))
        return dict(book=book, ok=False, unresolved=unresolved)
    if not apply:
        print('   [DRY-RUN] 未寫入；加 --apply 才會寫入。')
        return dict(book=book, ok=True, dry=True, kinds=kinds,
                    unresolved=unresolved, patches=len(built['patches']),
                    trimmed=trimmed, repo=repo)
    # ---- apply ----
    if os.path.exists(bak):
        print('   ⛔ 備份已存在（避免覆蓋）：%s' % bak)
        return dict(book=book, ok=False, fatal='backup exists')
    with io.open(bak, 'wb') as f:
        f.write(disk.encode('utf-8'))
    with io.open(txt, 'wb') as f:
        f.write(ap['raw'].encode('utf-8'))
    for old, new in zip(rows, ap['rows']):
        for f in old:
            if f in ('raw_start', 'raw_end'):
                continue
            if old[f] != new[f]:
                return dict(book=book, ok=False, fatal='欄位被改 %s' % f)
    out = '\n'.join(json.dumps(r, ensure_ascii=False) for r in ap['rows']) + '\n'
    with io.open(jl, 'w', encoding='utf-8', newline='\n') as f:
        f.write(out)
    moved = sum(1 for a, b in zip(rows, ap['rows'])
                if a['raw_start'] != b['raw_start'] or a['raw_end'] != b['raw_end'])
    print('   已寫底本（%d 字元）與定稿（raw 座標位移 %d 列）；備份 %s'
          % (len(ap['raw']), moved, os.path.relpath(bak, B)))
    # 驗收
    rc, out2, nums, item1 = run_check(tag)
    print('   check_final_merge --book %s --final 第 1 項：%s' % (tag, nums))
    # 報告
    L = ['# 底本同步：%s（%s）' % (tag, today), '',
         '- 底本：`%s`（%d 字元、%d 漢字、%s）'
         % (os.path.relpath(txt, B), len(disk), len(plan['raw_h']),
            'CRLF' if plan['crlf'] else 'LF'),
         '- 定稿：`%s`（**只改** `raw_start`／`raw_end`）' % os.path.relpath(jl, B),
         '- 腳本：`_src/sync_dinggao_raw.py`（可重跑；已同步時 no-op）',
         '- 備份：`%s`' % os.path.relpath(bak, B),
         '- 分類：`%s`' % kinds,
         '- 實作：patch %d、relocate %d、trim %d、reposition %d、unresolved %d'
         % (len(built['patches']), kinds.get('relocate', 0), kinds.get('trim', 0),
            len(repo), len(unresolved)),
         '- `check_final_merge --book %s --final` 第 1 項：%s' % (tag, item1 or ''),
         '']
    if trimmed:
        L += ['## trim 列（底本不動，座標縮短）', ''] + ['- `%s`' % k for k in trimmed] + ['']
    if repo:
        L += ['## reposition 列（重疊修正）', ''] + ['- `%s`' % k for k in repo] + ['']
    if unresolved:
        L += ['## unresolved（無法安全對應，未處理；定稿 source 需人工核對）', '']
        for k in unresolved:
            L.append('- `%s`%s' % (k, ('（%s）' % un_reason[k]) if un_reason.get(k) else ''))
        L.append('')
    if built.get('big_ins'):
        L += ['## 大插入 patch（Δ>300 漢字，建議抽查）', '']
        L += ['- `%s`' % k for k in built['big_ins']] + ['']
    L += ['## patch 明細', '',
          '| # | 種類 | 起始漢字 | 舊長 | 新長 | Δ | 刪除 | 插入 |',
          '|--:|:--|--:|--:|--:|--:|--:|--:|']
    for i, p in enumerate(sorted(built['patches'], key=lambda x: x['hs']), 1):
        L.append('| %d | %s | %d | %d | %d | %+d | %d | %d |'
                 % (i, p['kind'], p['hs'], p['old_han_len'], p['new_han_len'], p['delta'],
                    p.get('del_han', 0), p.get('ins_han', 0)))
    L += ['', '## 重跑', '', '```powershell',
          'python -X utf8 _src/sync_dinggao_raw.py --book %s' % book,
          'python -X utf8 _src/sync_dinggao_raw.py --book %s --apply' % book, '```', '',
          '已同步後重跑為 no-op。']
    with io.open(rec, 'w', encoding='utf-8', newline='\n') as f:
        f.write('\n'.join(L) + '\n')
    print('   已寫報告：%s' % os.path.relpath(rec, B))
    return dict(book=book, ok=True, applied=True, kinds=kinds,
                unresolved=unresolved, patches=len(built['patches']), nums=nums)


def run_check(book_cn):
    cmd = [sys.executable, '-X', 'utf8', os.path.join(B, '_src', 'check_final_merge.py'),
           '--book', book_cn, '--final']
    env = dict(os.environ)
    env['PYTHONIOENCODING'] = 'utf-8'
    pr = subprocess.run(cmd, cwd=B, env=env, capture_output=True)
    out = pr.stdout.decode('utf-8', 'replace')
    item1 = None
    for ln in out.splitlines():
        if re.match(r'^\|\s*1\s*\|', ln):
            item1 = ln.strip()
    nums = None
    if item1:
        m = re.search(r'(\d+)\s*[／/]\s*(\d+)', item1)
        if m:
            nums = (int(m.group(1)), int(m.group(2)))
    return pr.returncode, out, nums, item1


def main(argv=None):
    ap = argparse.ArgumentParser(description='定稿 source → 底本同步回寫')
    ap.add_argument('--book', default='xingshichao',
                    help='xingshichao|jieshu|yeshu|nicao|yichao|all（all＝有底本五書）')
    ap.add_argument('--apply', action='store_true')
    ap.add_argument('--allow-unresolved', action='store_true',
                    help='有 unresolved 列時仍寫入其他列')
    args = ap.parse_args(argv)
    books = ALL_BOOKS if args.book == 'all' else [args.book]
    results = []
    for b in books:
        if b not in BOOK_INFO:
            print('不支援 --book %s（資持記無可靠底本）' % b)
            return 1
        results.append(run_book(b, apply=args.apply,
                                allow_unresolved=args.allow_unresolved))
    print()
    print('== 彙總 ==')
    for r in results:
        print(' %-12s ok=%s %s' % (r.get('book'), r.get('ok'),
                                   ('unresolved %d' % len(r['unresolved']))
                                   if r.get('unresolved') else
                                   ('patches %d' % r['patches']) if r.get('patches') else ''))
    return 0 if all(r.get('ok') for r in results) else 1


if __name__ == '__main__':
    sys.exit(main())
