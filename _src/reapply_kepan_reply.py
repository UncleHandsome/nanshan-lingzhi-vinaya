# -*- coding: utf-8 -*-
"""把科判配對回覆中「尚未套用」的代號補套回 定稿/<book>_kepan_align.json（不動 jsonl）。

背景：apply_kepan_split_match.py 以整份回覆為單位驗收，若先前只套用了部分代號，
其餘代號的 stem/ord/off 仍是舊 DP 值（warn=no-hint、anchored=False），
build 時就會把科判嵌錯段落（如把「二列釋」插進〈此篇大門有…〉句中）。

本工具不改動定稿內文，只依 manifest 的 (row_key, seg_idx) 在「現行已拆段的定稿」中
重新定位，並以現行頁面的 pair 序列重算 ord（與 build 的 ord 同義）：

  HEAD      → 目標 = pair.html_id（原段首），off = 0
  片語      → 目標 = row_key 中 source 以該片語起首的現行子段，off = 0
  NO_SPLIT  → 目標 = 含該片語的現行子段，off = display_source 內的字元偏移（段內嵌科）

用法：
  python -X utf8 _src/reapply_kepan_reply.py --book nicao \
      --reply _回覆_尼鈔義鈔_20270101/nicao/niyi_nicao.txt \
      --manifest _回覆_尼鈔義鈔_20270101/manifest_nicao_subset.json          # dry-run
  ... 同指令加 --apply                                                       # 寫回 align
"""
import argparse
import collections
import datetime
import hashlib
import io
import json
import os
import re
import shutil
import sys

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import apply_kepan_split_match as AK  # noqa: E402

LINE_RE = re.compile(r'^(\S+)\s*\|\s*P(\d+)\s*\|\s*([^|]+?)\s*\|\s*(.+?)\s*$')
PAIR_ID_RE = re.compile(r'<div class="pair[^"]*" id="([^"]+)"')


def sha1(s):
    return hashlib.sha1((s or '').encode('utf-8')).hexdigest()


def parse_reply(path):
    out = {}
    with io.open(path, encoding='utf-8') as f:
        for ln, raw in enumerate(f, 1):
            s = raw.strip()
            if not s or s.startswith('#') or s.startswith('```'):
                continue
            m = LINE_RE.match(s)
            if not m:
                continue
            aid, ord_s, src_ph, tr_ph = m.groups()
            out[aid] = {'line': ln, 'ord': int(ord_s), 'src': src_ph.strip(), 'tr': tr_ph.strip()}
    return out


def segs_of(row):
    ss = row.get('segments')
    if ss:
        return ss
    return [{'source': row.get('source', ''),
             'display_source': row.get('display_source') or row.get('source', ''),
             'translation': row.get('translation', '')}]


def pair_id(key, si):
    """與 render_canonical_cb.make_id 同義：第 0 段 u<key>、第 si 段 u<key>-<si+1>。"""
    return 'u%s' % key if si == 0 else 'u%s-%d' % (key, si + 1)


def page_pair_ids(stem):
    p = os.path.join(B, 'docs', args.book, stem + '.html')
    t = io.open(p, encoding='utf-8').read()
    return PAIR_ID_RE.findall(t)


def locate_segment(row, phrase):
    """在現行子段中唯一定位片語；回傳 (seg_idx, src_off, kind)。"""
    key = str(row['key'])
    segs = segs_of(row)
    hits = []
    for i, s in enumerate(segs):
        src = s.get('source', '')
        dsp = s.get('display_source') or src
        pos = src.find(phrase)
        if pos < 0:
            pos = dsp.find(phrase)
        if pos >= 0:
            hits.append((i, pos, 'exact'))
            continue
        hs, hp = AK.han_only(src), AK.han_only(phrase)
        if len(hp) >= 2 and hs.startswith(hp):
            hits.append((i, 0, 'han-head'))
    if len(hits) == 1:
        return hits[0]
    return None


def resolve_pair_id(pair, row):
    """把 manifest 的「產材料時段」換算成現行定稿的 pair id。

    manifest 的 html_id 是產材料時的段號（u<key>-N，N 依當時切段而定）；之後只要同一列
    前面有段被拆開，後面所有段號就會位移（例如義鈔 GAP12-13 的「此中墮籌分者」由 -4 變 -6）。
    改用 src_sha1 對現行子段：先找完全相同者；找不到表示該段後來被拆成數段，就把連續子段
    的 source 拼接起來比對 sha1（切段不增刪字，拼接必等於原段），落在範圍起點即原段位置。
    回傳 (pair_id, 起始子段索引 0-based) 或 (None, None)。
    """
    key = str(row['key'])
    segs = segs_of(row)
    srcs = [s.get('source', '') for s in segs]
    h = pair.get('src_sha1')
    if h:
        for i, s in enumerate(srcs):
            if sha1(s) == h:
                return pair_id(key, i), i
        n = len(srcs)
        for i in range(n):
            acc = ''
            for j in range(i, n):
                acc += srcs[j]
                if sha1(acc) == h:
                    return pair_id(key, i), i
    return None, None


def main():
    global args
    ap = argparse.ArgumentParser()
    ap.add_argument('--book', required=True, choices=('yichao', 'nicao', 'xingshichao'))
    ap.add_argument('--reply', required=True)
    ap.add_argument('--manifest', required=True)
    ap.add_argument('--apply', action='store_true')
    args = ap.parse_args()

    rep = parse_reply(args.reply)
    mf = json.load(io.open(args.manifest, encoding='utf-8'))
    if mf.get('book') != args.book:
        sys.exit('ERROR: manifest book=%s 與 --book=%s 不符' % (mf.get('book'), args.book))
    aid2batch = {}
    for b in mf['batches']:
        for a in b['aids']:
            aid2batch[a] = b

    jsonl_path = os.path.join(B, '定稿', args.book + '.jsonl')
    align_path = os.path.join(B, '定稿', args.book + '_kepan_align.json')
    rows = [json.loads(l) for l in io.open(jsonl_path, encoding='utf-8') if l.strip()]
    by_key = {str(r['key']): r for r in rows}
    align = json.load(io.open(align_path, encoding='utf-8'))
    # 先把 align 的 ord 依穩定 pair id 校正（頁面重切段後舊 ord 會漂移，不校正會把新位置算錯）
    import site_kepan as SK
    ydir = os.path.join(B, 'docs', SK.BOOKS[args.book].get('dir', args.book))
    _drift, _miss = SK.normalize_row_ord(ydir, align)
    if _drift:
        print('  [ord] 依 pair id 校正 %d 列' % _drift)
    if _miss:
        print('  [ord] %d 列對位 id 不在頁面：%s' % (len(_miss), ', '.join(_miss[:6])), file=sys.stderr)

    ids_cache = {}
    def ids_of(stem):
        if stem not in ids_cache:
            ids_cache[stem] = page_pair_ids(stem)
        return ids_cache[stem]

    stats = collections.Counter()
    changes, errs = [], []
    for ar in align:
        aid = ar['_aid']
        if ar.get('anchored') or aid not in rep:
            continue
        rp = rep[aid]
        b = aid2batch.get(aid)
        if b is None:
            errs.append('%s 不在 manifest 任何批次' % aid)
            continue
        pair = {p['ord']: p for p in b['pairs']}.get(rp['ord'])
        if pair is None:
            errs.append('%s P%04d 不在 %s 的 pairs' % (aid, rp['ord'], b['file']))
            continue
        row = by_key.get(pair['row_key'])
        if row is None:
            errs.append('%s 找不到定稿 key=%s' % (aid, pair['row_key']))
            continue
        stem = b['stem']
        ids = ids_of(stem)
        key = str(row['key'])
        new_id, new_off, kind = None, 0, ''
        if rp['src'].upper() == 'HEAD':
            # 段首落點以 manifest 產材料時的段為準，換算成現行 pair id（不可直接用 html_id，會因重切段位移）
            new_id, _seg0 = resolve_pair_id(pair, row)
            if new_id is None:
                errs.append('%s 無法以 src_sha1 還原 manifest 段（row_key=%s）'
                            % (aid, pair['row_key']))
                continue
            new_off, kind = 0, 'HEAD'
        elif rp['tr'].upper() == 'NO_SPLIT':
            hit = locate_segment(row, rp['src'])
            if hit is None:
                errs.append('%s NO_SPLIT 片語無法唯一定位：%s' % (aid, rp['src']))
                continue
            si, pos, how = hit
            seg = segs_of(row)[si]
            d_off = AK.map_source_to_display_offset(seg.get('source', ''),
                                                    seg.get('display_source') or seg.get('source', ''), pos)
            if d_off is None:
                errs.append('%s display_source 對位失敗（seg=%d pos=%d）' % (aid, si, pos))
                continue
            new_id, new_off, kind = pair_id(key, si), d_off, 'NO_SPLIT'
        else:
            hit = locate_segment(row, rp['src'])
            if hit is None:
                errs.append('%s 片語無法唯一定位：%s' % (aid, rp['src']))
                continue
            si, pos, how = hit
            if pos != 0:
                # 片語不在子段首：退回段內嵌科（off = display 偏移）
                seg = segs_of(row)[si]
                d_off = AK.map_source_to_display_offset(seg.get('source', ''),
                                                        seg.get('display_source') or seg.get('source', ''), pos)
                if d_off is None:
                    errs.append('%s 片語不在段首且 display 對位失敗' % aid)
                    continue
                new_id, new_off, kind = pair_id(key, si), d_off, 'PHRASE-INLINE'
            else:
                new_id, new_off, kind = pair_id(key, si), 0, 'PHRASE'
        if new_id not in ids:
            errs.append('%s 目標 id=%s 不在 %s 頁面 pair 序列（可能已被併段／改 id）' % (aid, new_id, stem))
            continue
        new_ord = ids.index(new_id)
        changes.append((ar, stem, new_ord, new_off, new_id, kind, pair))
        stats[kind] += 1

    print('=== %s 補套回覆：待套 %d 筆；可定位 %d；errors=%d ==='
          % (args.book, sum(1 for a in align if not a.get('anchored') and a['_aid'] in rep),
             len(changes), len(errs)))
    for k, v in stats.items():
        print('  %s: %d' % (k, v))
    moved = sum(1 for c in changes
                if (c[0]['stem'], c[0]['ord'], c[0].get('off', 0), c[0].get('id'))
                != (c[1], c[2], c[3], c[4]))
    print('  位置有變動：%d 筆' % moved)
    for e in errs[:20]:
        print('  ERROR:', e, file=sys.stderr)
    if errs:
        sys.exit(1)

    # 單調檢查（同 stem、同 block 依 align 檔序）：套用後不得比套用前多出倒退。
    # 以 (stem, block) 為鍵，與 audit_kepan.py 的不變量一致：不同科分之間 ord 本來就會跳號，
    # 用全頁單一序列會把跨 block 的正常跳號誤判成倒退。
    # HEAD 類回覆只有段號沒有片語，段號若與前後科序矛盾（模型按舊段號作答）就不可盲套，
    # 一律退回原 DP 位置，避免把科判搬到更前面。
    def violations(rows_):
        prev = {}
        bad = set()
        for ar in rows_:
            if '/' not in ar['path']:
                continue
            cur = (ar['ord'], ar.get('off', 0))
            k = (ar['stem'], ar.get('block', ''))
            pv = prev.get(k)
            if pv is not None and cur < pv[0]:
                bad.add((pv[1], ar['_aid']))
            prev[k] = (cur, ar['_aid'])
        return bad

    bad_before = violations(align)
    change_by_aid = {c[0]['_aid']: c for c in changes}
    new_align = [dict(a) for a in align]
    by_aid = {a['_aid']: a for a in new_align}
    for ar, stem, new_ord, new_off, new_id, kind, pair in changes:
        t = by_aid[ar['_aid']]
        t['stem'], t['ord'], t['off'], t['id'] = stem, new_ord, new_off, new_id
        t['warn'] = 'manual-nosplit' if kind.startswith('NO_SPLIT') else 'manual'
        t['anchored'] = True
    reverted = set()
    while True:
        bad_now = violations(new_align)
        new_bad = bad_now - bad_before
        touched = sorted({a for pr in new_bad for a in pr
                          if a in change_by_aid and a not in reverted})
        if not touched:
            break
        for aid in touched:
            ar, stem, new_ord, new_off, new_id, kind, pair = change_by_aid[aid]
            t = by_aid[aid]
            t['stem'], t['ord'], t['off'], t['id'] = ar['stem'], ar['ord'], ar.get('off', 0), ar.get('id')
            t['warn'], t['anchored'] = ar.get('warn'), ar.get('anchored')
            reverted.add(aid)
    bad_after = violations(new_align)
    print('  單調檢查：套用前 %d 筆倒退 → 套用後 %d 筆（新引入 %d 筆）'
          % (len(bad_before), len(bad_after), len(bad_after - bad_before)))
    print('  因與前後科序矛盾而退回原位置：%d 筆' % len(reverted))
    for aid in sorted(reverted)[:12]:
        print('    revert:', aid, change_by_aid[aid][0]['t'], '->', change_by_aid[aid][4])
    for pr in sorted(bad_after - bad_before)[:8]:
        print('    殘餘倒退: %s -> %s' % pr)
    moved_list = []
    for c in changes:
        ar, stem, new_ord, new_off, new_id, kind, pair = c
        if ar['_aid'] in reverted:
            continue
        if (ar['stem'], ar['ord'], ar.get('off', 0), ar.get('id')) != (stem, new_ord, new_off, new_id):
            moved_list.append((ar['_aid'], ar['t'], '%s#%d+%d' % (ar['stem'], ar['ord'], ar.get('off', 0)),
                               '%s#%d+%d' % (stem, new_ord, new_off), kind))
    for m in moved_list:
        print('    move: %s %s  %s -> %s (%s)' % m)
    if not args.apply:
        print('dry-run 完成；加 --apply 寫回 %s' % os.path.relpath(align_path, B))
        return
    if bad_after - bad_before:
        sys.exit('ERROR: 套用後仍有新增的單調倒退，請人工複核後再寫回')
    ts = datetime.datetime.now().strftime('%Y%m%d_%H%M%S')
    bak = os.path.join(B, '科判補套備份_%s_%s' % (args.book, ts))
    os.makedirs(bak, exist_ok=True)
    shutil.copy2(align_path, os.path.join(bak, args.book + '_kepan_align.json'))
    tmp = align_path + '.tmp'
    with io.open(tmp, 'w', encoding='utf-8', newline='\n') as f:
        f.write(json.dumps(new_align, ensure_ascii=False, indent=1) + '\n')
    os.replace(tmp, align_path)
    print('已寫回 %s（備份於 %s）' % (os.path.relpath(align_path, B), os.path.relpath(bak, B)))


if __name__ == '__main__':
    main()
