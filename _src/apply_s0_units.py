# -*- coding: utf-8 -*-
"""套用 s0.txt 的句級重編結果：segs 寫回定稿、段級／句級對位寫回 pairs_v2_index。

資料流
------
1. `定稿/xingshichao.jsonl`
   三份 `*_句級_結果.json` 的 `segs`（AI 依記文文意切好的原文段＋白話段）寫回該筆
   鈔文：`segments` = [{label:鈔文, source:段原文, translation:段白話,
   display_source:段原文}]，整筆 `translation` = 各段白話串接。
2. `定稿/對位結果_20261125/pairs_v2_index.json`
   a. `chao2ji`／`ji2chao`：只重建到「鈔文 key ↔ 記文 row key」層級（向後相容；
      其他材料／檢查程式仍讀這兩個欄位）。
   b. `units`（2026-11-30 新增，合編交錯渲染用）：
      `{"卷首": [...], "第01篇": [...], "第02篇": [...]}`，每 unit 為
      `{"chao": ["114-1", "114-2"], "ji": [6207, 6208]}`：
        * `chao` 代號＝`鈔<key>-<段號>`（段號 1 起；GAP key 如 `GAP01-1-1`）；
        * `ji` 已轉成 `定稿/zhichi.jsonl` 的新 row key（P<n> → `6000+n`）；
        * 篇頭 unit 為 `{"chao": [], "ji": [6146]}`；
        * site_hebian2.py 對有 units 的篇章依此順序交錯渲染：
          先該 unit 的每個鈔段（原文＋白話），再該 unit 的每個記文段。

備份（若不存在才建立；本腳本可重跑，索引輸出相同）
--------------------------------------------------
  * 定稿/_舊_xingshichao_before_s0apply_20261130.jsonl
  * 定稿/對位結果_20261125/pairs_v2_index_before_s0apply_20261130.jsonl
  * 定稿/對位結果_20261125/pairs_v2_index_before_units_20261130.json
"""
import collections
import io
import json
import os
import shutil

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D = os.path.join(B, '材料', '01_行事鈔資持記_句級重編')
XS = os.path.join(B, '定稿', 'xingshichao.jsonl')
ZC = os.path.join(B, '定稿', 'zhichi.jsonl')
PAIRS = os.path.join(B, '定稿', '對位結果_20261125', 'pairs_v2_index.json')
NEW_KEY0 = 6000  # zhichi 新 row key：P<n> → 6000+n

RESULT_SCOPES = [
    ('卷首_句級_結果.json', '卷首'),
    ('第01篇_句級_結果.json', '第01篇'),
    ('第02篇_句級_結果.json', '第02篇'),
]


def load(p):
    return [json.loads(l) for l in io.open(p, encoding='utf-8') if l.strip()]


def backup(p, q):
    if not os.path.isfile(q):
        shutil.copyfile(p, q)
        print('backup', os.path.relpath(q, B))


def split_chao_code(code):
    """`鈔<key>-<段號>` → (base key, 段號 1 起)；GAP key 保留 `GAP01-1` 這種 base。"""
    base, sep, seg = str(code).rpartition('-')
    if not sep or not seg.isdigit():
        raise SystemExit('chao 代號格式異常：%s' % code)
    return base, int(seg)


def build_units(results, xs, zc):
    """三份結果 → {"卷首": [...], ...}；同時檢查每個鈔段、每個 P 都正好出現一次。"""
    units = {}
    seen_chao, seen_ji = set(), set()
    for fname, scope in RESULT_SCOPES:
        res = results[fname]
        out = []
        codes, jis = [], []
        for u in res.get('units') or []:
            chao = [str(c) for c in (u.get('chao') or [])]
            ji = [NEW_KEY0 + int(str(p)[1:]) for p in (u.get('ji') or [])]
            for c in chao:
                base, seg = split_chao_code(c)
                row = xs.get(base)
                if row is None:
                    raise SystemExit('%s：鈔文 key 不存在 %s' % (scope, c))
                n = len(row.get('segments') or [])
                if not 1 <= seg <= n:
                    raise SystemExit('%s：鈔段編號超出範圍 %s（%d 段）'
                                     % (scope, c, n))
            for j in ji:
                if str(j) not in zc:
                    raise SystemExit('%s：記文 row 不存在 %s' % (scope, j))
            codes += chao
            jis += ji
            out.append(dict(chao=chao, ji=ji))
        # 同 scope 內：每個被引用的鈔文 key 的每一段都要正好出現一次；
        # 每個記文 row 也要正好出現一次（不重不漏）。
        cnt = collections.Counter(codes)
        for c, n in cnt.items():
            if n != 1:
                raise SystemExit('%s：鈔段重複 %s ×%d' % (scope, c, n))
        jcnt = collections.Counter(jis)
        for j, n in jcnt.items():
            if n != 1:
                raise SystemExit('%s：記文重複 %d ×%d' % (scope, j, n))
        for base in {split_chao_code(c)[0] for c in codes}:
            nseg = len(xs[base].get('segments') or [])
            miss = [s for s in range(1, nseg + 1)
                    if base + '-' + str(s) not in cnt]
            if miss:
                raise SystemExit('%s：鈔文 %s 有段未被 units 引用 %s'
                                 % (scope, base, miss))
        if seen_chao & set(codes):
            raise SystemExit('scopes 之間鈔段重複')
        if seen_ji & set(jis):
            raise SystemExit('scopes 之間記文重複')
        seen_chao |= set(codes)
        seen_ji |= set(jis)
        units[scope] = out
        print('%s：%d units、%d 鈔段、%d 記文段'
              % (scope, len(out), len(codes), len(jis)))
    return units


def main():
    results = {f: json.load(io.open(os.path.join(D, f), encoding='utf-8'))
               for f, _scope in RESULT_SCOPES}
    xs_rows = load(XS)
    xs = {str(r['key']): r for r in xs_rows}
    zc = {str(r['key']): r for r in load(ZC)}

    backup(XS, os.path.join(B, '定稿',
                            '_舊_xingshichao_before_s0apply_20261130.jsonl'))
    backup(PAIRS, os.path.join(B, '定稿', '對位結果_20261125',
                               'pairs_v2_index_before_s0apply_20261130.jsonl'))
    backup(PAIRS, os.path.join(B, '定稿', '對位結果_20261125',
                               'pairs_v2_index_before_units_20261130.json'))

    # ── 1) segs 寫回 segments ──────────────────────────────────────────
    nk = 0
    for fname, _scope in RESULT_SCOPES:
        for k, segs in (results[fname].get('segs') or {}).items():
            r = xs.get(str(k))
            if not r:
                raise SystemExit('找不到鈔文 row：%s' % k)
            out = []
            for s in segs:
                o = (s.get('o') or '').strip()
                t = (s.get('t') or '').strip()
                if not o:
                    raise SystemExit('鈔文 %s 有空原文段' % k)
                out.append(dict(label='鈔文', source=o, translation=t,
                                display_source=o))
            r['segments'] = out
            r['translation'] = ''.join(s['translation'] for s in out)
            nk += 1
    io.open(XS, 'w', encoding='utf-8', newline='\n').write(
        '\n'.join(json.dumps(r, ensure_ascii=False) for r in xs_rows) + '\n')
    print('segs 寫回鈔文 segments：%d 筆' % nk)

    # ── 2) 對位：chao2ji／ji2chao（key 層級）＋ units（句級交錯）────────
    idx = json.load(io.open(PAIRS, encoding='utf-8'))
    c2j, j2c = idx['chao2ji'], idx['ji2chao']
    units = build_units(results, xs, zc)
    all_units = [u for u in units.values() for u in u]

    covered, all_j = set(), set()
    for u in all_units:
        covered |= {split_chao_code(c)[0] for c in u['chao']}
        all_j |= {str(j) for j in u['ji']}
    # 清掉舊對位
    for b in covered:
        c2j.pop(b, None)
    for j in all_j:
        j2c.pop(j, None)
    for b, lst in list(c2j.items()):
        c2j[b] = [x for x in lst if str(x) not in all_j]
    # 重建 key 層級（向後相容；其他程式仍讀 chao2ji／ji2chao）
    tmp = {}
    for u in all_units:
        bases = sorted({split_chao_code(c)[0] for c in u['chao']})
        jis = [str(j) for j in u['ji']]
        if not bases or not jis:
            continue
        for b in bases:
            tmp.setdefault(b, [])
            for j in jis:
                if j not in tmp[b]:
                    tmp[b].append(j)
        for j in jis:
            j2c[j] = sorted(set(j2c.get(j, []) + bases))
    for b, jl in tmp.items():
        c2j.setdefault(b, [])
        for j in jl:
            if j not in c2j[b]:
                c2j[b].append(j)
    idx['units'] = units
    io.open(PAIRS, 'w', encoding='utf-8', newline='\n').write(
        json.dumps(idx, ensure_ascii=False) + '\n')
    print('對位：covered chao keys %d、ji keys %d、c2j 有記文 %d；units %d'
          % (len(covered), len(all_j),
             sum(1 for b in covered if c2j.get(b)), len(all_units)))
    # 3) 檢查 zhichi 新 row 都在
    miss = [j for j in all_j if j not in zc]
    print('缺 zhichi row:', len(miss), miss[:5])


if __name__ == '__main__':
    main()
