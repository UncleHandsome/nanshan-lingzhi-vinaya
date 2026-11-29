# -*- coding: utf-8 -*-
"""把 資持記 定稿重組回 CBETA 大正藏 `<p>` 段落（一段＝一個單位）。

輸入：定稿/zhichi.jsonl（row 是「鈔文對位」單位，可能跨 CBETA 段落）
     定稿/資持記_CBETA段落對照_20261129.json（CBETA 段落 → TXT 漢字流位置）
     定稿/對位結果_20261125/pairs_v2_index.json（舊 row → 鈔文 key）

輸出：定稿/zhichi_cbeta.jsonl（新 key 1..N，一段一單位）
     定稿/資持記_CBETA重組對照_20261129.json（新舊 key／片段對照）
     資持記_白話切分材料_20261129/CBETA重組報告_20261129.md

規則：
* 單位範圍 = (前一段落結尾, 本段落結尾]，缺口文字歸後一段（篇題 head、卷題等）。
* row 內若跨段落，於段落結尾切開；已套用 segments 的 row 直接沿用 segment 白話；
  未套用且跨段者 → 單位標 pending（白話待 AI 切分材料回覆），不機械切白話。
* 每單位記錄 chao（遺傳自片段）與 old_keys 對照。
用法：
  python -X utf8 _src/rebuild_zhichi_cbeta.py            # dry-run（只報告）
  python -X utf8 _src/rebuild_zhichi_cbeta.py --apply    # 寫出 zhichi_cbeta.jsonl
"""
import argparse
import bisect
import collections
import io
import json
import os
import re

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
Z = os.path.join(B, '定稿', 'zhichi.jsonl')
PARA = os.path.join(B, '定稿', '資持記_CBETA段落對照_20261129.json')
PAIRS = os.path.join(B, '定稿', '對位結果_20261125', 'pairs_v2_index.json')
OUT = os.path.join(B, '定稿', 'zhichi_cbeta.jsonl')
MAP = os.path.join(B, '定稿', '資持記_CBETA重組對照_20261129.json')
REPORT = os.path.join(B, '資持記_白話切分材料_20261129', 'CBETA重組報告_20261129.md')

HAN = re.compile(r'[\u4e00-\u9fff]')
LABEL_RE = re.compile(r'^\s*(?:【(?:疏文|記文|鈔文|律文|註文|序文)】\s*)+')


def han(s):
    return ''.join(HAN.findall(s or ''))


def strip_label(t):
    return LABEL_RE.sub('', (t or '').strip())


def source_slices(source):
    """回傳：han 數、以及每個 han 字元在 source 中的位置（含 start/end 切法用）。"""
    pos = []
    for i, ch in enumerate(source):
        if '\u4e00' <= ch <= '\u9fff':
            pos.append(i)
    return len(pos), pos


def cut_source(source, k1, k2):
    """取 source 第 k1..k2 個漢字（含其間標點）的字串。"""
    n, pos = source_slices(source)
    if k1 <= 0:
        s = 0
    else:
        s = pos[k1]
    if k2 >= n:
        e = len(source)
    else:
        e = pos[k2]
    return source[s:e]


def seg_ranges(row):
    """已套用 segments 的 row：回傳 [(k1,k2)] 相對漢字範圍。"""
    out = []
    acc = 0
    total = len(han(row.get('source')))
    for i, s in enumerate(row.get('segments') or []):
        n = len(han(s.get('source')))
        out.append((acc, acc + n, i, s))
        acc += n
    return out, acc == total


def auto_parts(row, cuts):
    """白話本來就有段落時，直接用既有段落切／併回 CBETA 段落。

    回傳 [(k1, k2, translation)] 或 None（需要 AI）。
    k1/k2 是相對 row 起始的漢字索引。
    """
    a, b = row['raw_start'], row['raw_end']
    tr = strip_label(row.get('translation'))
    tot = len(tr)
    if tot == 0:
        return None
    paras = [x for x in re.split(r'\n\s*\n', tr) if x.strip()]
    need = len(cuts) + 1
    if len(paras) < need:
        return None
    # 段落結尾位置（字元）
    brk = []
    acc = 0
    for i, p in enumerate(paras):
        acc += len(p)
        if i < len(paras) - 1:
            brk.append(acc)
    # 選擇 need-1 個段落結尾
    if len(paras) == need:
        # 段數正好：仍要檢查位置是否對得上（避免誤切）
        for j, c in enumerate(cuts):
            src_r = (c - a) / (b - a)
            if abs(brk[j] / tot - src_r) > 0.18:
                return None
        chosen = list(range(len(brk)))
    else:
        chosen = []
        prev = -1
        for c in cuts:
            src_r = (c - a) / (b - a)
            best, bi = 9, None
            for i, x in enumerate(brk):
                if i <= prev:
                    continue
                d = abs(x / tot - src_r)
                if d < best:
                    best, bi = d, i
            if bi is None or best > 0.18:
                return None
            chosen.append(bi)
            prev = bi
    # 依選定的結尾把段落分組
    groups = []
    last = 0
    for ci in chosen:
        groups.append(''.join(paras[last:ci + 1]))
        last = ci + 1
    groups.append(''.join(paras[last:]))
    # 對應原文片段
    parts = []
    prevk = 0
    for c in cuts + [b]:
        k = c - a
        parts.append((prevk, k))
        prevk = k
    if len(parts) != len(groups):
        return None
    # 安全檢查：只允許增刪空白（段落分隔），不得增刪任何文字
    if re.sub(r'\s+', '', tr) != re.sub(r'\s+', '', ''.join(groups)):
        return None
    return [(k1, k2, g) for (k1, k2), g in zip(parts, groups)]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--apply', action='store_true')
    args = ap.parse_args()

    rows = [json.loads(x) for x in io.open(Z, encoding='utf-8') if x.strip()]
    rows.sort(key=lambda r: (r.get('raw_start', 10 ** 9), int(r['key'])))
    ji2c = {str(k): [str(t) for t in v] for k, v in
            json.load(io.open(PAIRS, encoding='utf-8'))['ji2chao'].items()}
    paras = [p for p in json.load(io.open(PARA, encoding='utf-8')) if p['start'] >= 0]
    paras.sort(key=lambda p: p['start'])

    content_start = min(r['raw_start'] for r in rows)
    content_end = max(r['raw_end'] for r in rows)
    # 單位邊界：段落結尾
    bounds = sorted({p['end'] for p in paras})
    bounds = [b for b in bounds if content_start < b < content_end]
    unit_bounds = [content_start] + bounds + [content_end]

    # 每個 row 切成片段，片段掛到單位
    units = [dict(start=unit_bounds[i], end=unit_bounds[i + 1], frags=[]) for i in range(len(unit_bounds) - 1)]
    unit_start_list = [u['start'] for u in units]
    pending_rows = []
    for r in rows:
        a, b = r['raw_start'], r['raw_end']
        src = r.get('source') or ''
        nsrc = len(han(src))
        if nsrc != b - a:
            # 原文漢字數與 raw 區間不符（校勘段等）→ 整 row 當單一片段，不對齊
            fragments = [(a, b, src, strip_label(r.get('translation')), str(r['key']), None, True)]
        else:
            segs, ok = seg_ranges(r)
            if len(r.get('segments') or []) > 1 and ok:
                fragments = []
                for (k1, k2, si, s) in segs:
                    fragments.append((a + k1, a + k2, cut_source(src, k1, k2),
                                      strip_label(s.get('translation')),
                                      str(r['key']), list(s.get('chao') or []), False))
            else:
                # 未切：本 row 內部有無段落結尾？
                cuts = [x for x in bounds if a < x < b]
                if cuts:
                    auto = auto_parts(r, cuts)
                    if auto:
                        fragments = [(a + k1, a + k2, cut_source(src, k1, k2), trx,
                                      str(r['key']), None, False)
                                     for (k1, k2, trx) in auto]
                    else:
                        # 需要切、白話需 AI → pending
                        pending_rows.append(str(r['key']))
                        fragments = []
                        prev = a
                        for c in cuts + [b]:
                            k1, k2 = prev - a, c - a
                            fragments.append((a + k1, a + k2, cut_source(src, k1, k2),
                                              None, str(r['key']), None, True))
                            prev = c
                else:
                    fragments = [(a, b, src, strip_label(r.get('translation')),
                                  str(r['key']), None, False)]
        for (fa, fb, fsrc, ftr, fkey, fchao, pend) in fragments:
            if not fsrc.strip():
                continue
            ui = bisect.bisect_right(unit_start_list, fa) - 1
            if ui < 0 or ui >= len(units):
                continue
            ch = fchao if fchao is not None else ji2c.get(fkey, [])
            units[ui]['frags'].append(dict(old=fkey, start=fa, end=fb, src=fsrc,
                                           tr=ftr, chao=ch, pending=pend))

    units = [u for u in units if u['frags']]
    units.sort(key=lambda u: u['start'])

    # 組新 row
    new_rows = []
    mapping = []
    n_pending = 0
    n_conflict = 0
    for i, u in enumerate(units, 1):
        frags = sorted(u['frags'], key=lambda f: f['start'])
        src = ''.join(f['src'] for f in frags)
        chao = []
        for f in frags:
            for c in (f['chao'] or []):
                if c not in chao:
                    chao.append(c)
        pending = any(f['pending'] for f in frags) or any(f['tr'] is None for f in frags)
        if pending:
            n_pending += 1
            tr = ''
        else:
            tr = ''.join(f['tr'] for f in frags)
        if len(chao) > 1:
            n_conflict += 1
        vol = None
        chunk = None
        for r in rows:
            if r['raw_start'] <= u['start'] < r['raw_end'] or (u['start'] <= r['raw_start'] < u['end']):
                vol = r.get('vol')
                chunk = r.get('chunk')
                break
        new_rows.append(dict(
            book='資持記', book_id='zhichi', key=str(i), label='記文',
            source=src, translation=tr, revised=False,
            segments=[dict(label='記文', source=src, translation=tr)],
            raw_start=u['start'], raw_end=u['end'],
            vol=vol, chunk=chunk, loc_kind='cbeta_para',
            cbeta_pid=None, chao=chao, old_keys=[f['old'] for f in frags],
            pending_split=pending,
        ))
        mapping.append(dict(new_key=str(i), start=u['start'], end=u['end'],
                            old_keys=[f['old'] for f in frags],
                            chao=chao, pending=pending))

    print('units:', len(new_rows), 'pending:', n_pending, 'chao-conflict:', n_conflict,
          'rows needing split (pending source):', len(set(pending_rows)))
    print('sample:', [(r['key'], r['old_keys'], r['pending_split']) for r in new_rows[:5]])

    lines = ['# 資持記 定稿重組回歸 CBETA 段落（報告）', '',
             '- 舊定稿 row：%d' % len(rows),
             '- 重組後單位（一段一單位）：%d' % len(new_rows),
             '- 已有白話可直接回歸：%d' % (len(new_rows) - n_pending),
             '- 待切白話（需 AI 材料回覆）：%d' % n_pending,
             '- 鈔文對位衝突（多個不同 chao）：%d' % n_conflict,
             '', '## 待切材料（舊 row key）', '']
    lines.append('、'.join(sorted(set(pending_rows), key=int)))
    if not args.apply:
        print('\n'.join(lines))
        return
    with io.open(OUT, 'w', encoding='utf-8', newline='\n') as f:
        for r in new_rows:
            f.write(json.dumps(r, ensure_ascii=False) + '\n')
    io.open(MAP, 'w', encoding='utf-8', newline='\n').write(
        json.dumps(mapping, ensure_ascii=False, indent=0))
    io.open(REPORT, 'w', encoding='utf-8', newline='\n').write('\n'.join(lines) + '\n')
    print('WROTE', OUT)
    print('WROTE', MAP)
    print('WROTE', REPORT)


if __name__ == '__main__':
    main()
