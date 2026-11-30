# -*- coding: utf-8 -*-
"""套用 s1.txt（卷首 2／2、第03篇）的句級重編結果。

- 鈔文：`定稿/xingshichao.jsonl` 的 `segments` 改成 s1 的 `segs`
  （原文 `o`、白話 `t`；`t` 空就留空），整筆 `display_source`／`translation` 重組。
- 對位：`pairs_v2_index.json` 的 `units`：
  卷首（2／2）接在原「卷首」units 之後；第03篇新增 key。
  `chao2ji`／`ji2chao` 由 units 重建（key 級，向後相容）。
- 記文 P<n> → zhichi 新 row key = 6000+n。
"""
import collections
import io
import json
import os
import shutil

B = '.'
S1 = os.path.join(B, '材料', '01_行事鈔資持記_句級重編', 's1.txt')
XS = os.path.join(B, '定稿', 'xingshichao.jsonl')
ZC = os.path.join(B, '定稿', 'zhichi.jsonl')
PAIRS = os.path.join(B, '對位結果_20261125', 'pairs_v2_index.json')
PAIRS = os.path.join(B, '定稿', '對位結果_20261125', 'pairs_v2_index.json')
NEW_KEY0 = 6000
# s1 scope → units 的 scope key（卷首 2／2 併入既有「卷首」）
SCOPES = [
    ('卷首（2／2：鈔48–94、P54–P145）', '卷首', True),
    ('第03篇 足數眾相篇', '第03篇', False),
]


def load_objs(p):
    dec = json.JSONDecoder()
    txt = io.open(p, encoding='utf-8').read().lstrip('\ufeff')
    i, out = 0, []
    while i < len(txt):
        while i < len(txt) and txt[i] in ' \t\r\n':
            i += 1
        if i >= len(txt):
            break
        o, j = dec.raw_decode(txt, i)
        out.append(o)
        i = j
    return out


def load(p):
    return [json.loads(l) for l in io.open(p, encoding='utf-8') if l.strip()]


def split_code(code):
    base, sep, seg = str(code).rpartition('-')
    if not sep or not seg.isdigit():
        raise SystemExit('chao 代號異常：%s' % code)
    return base, int(seg)


def main():
    objs = load_objs(S1)
    by_scope = {o['scope']: o for o in objs}
    for want, _k, _a in SCOPES:
        if want not in by_scope:
            # 容忍 scope 名稱結尾差異
            cand = [s for s in by_scope if s.startswith(want[:8])]
            if not cand:
                raise SystemExit('s1 找不到 scope：%s（有：%s）' % (want, list(by_scope)))
            by_scope[want] = by_scope.pop(cand[0])

    xs_rows = load(XS)
    xs = {str(r['key']): r for r in xs_rows}
    zc = {str(r['key']): r for r in load(ZC)}
    idx = json.load(io.open(PAIRS, encoding='utf-8'))
    old_units = idx.get('units') or {}

    # 備份
    for src, dst in [
        (XS, os.path.join(B, '定稿', '_舊_xingshichao_before_s1apply_20261130.jsonl')),
        (PAIRS, os.path.join(B, '定稿', '對位結果_20261125',
                             'pairs_v2_index_before_s1apply_20261130.json')),
    ]:
        if not os.path.isfile(dst):
            shutil.copyfile(src, dst)
            print('backup', dst)

    # ── 1) segs 寫回 segments ──────────────────────────────────────────
    new_seg_count = {}
    for want, scope_key, append in SCOPES:
        o = by_scope[want]
        for k, arr in o['segs'].items():
            r = xs.get(str(k))
            if not r:
                raise SystemExit('找不到鈔文 row：%s（%s）' % (k, want))
            out = []
            for s in arr:
                src = (s.get('o') or '').strip()
                tr = (s.get('t') or '').strip()
                if not src:
                    raise SystemExit('鈔文 %s 有空原文段' % k)
                out.append(dict(label='鈔文', source=src, translation=tr,
                                display_source=src))
            r['segments'] = out
            r['display_source'] = ''.join(s['display_source'] for s in out)
            r['translation'] = ''.join(s['translation'] for s in out)
            new_seg_count[str(k)] = len(out)

    # ── 2) units ──────────────────────────────────────────────────────
    def build_units(o, scope_key):
        out = []
        for u in o.get('units') or []:
            chao = [str(c) for c in (u.get('chao') or [])]
            ji = [NEW_KEY0 + int(str(p).lstrip('P')) for p in (u.get('ji') or [])]
            for c in chao:
                base, seg = split_code(c)
                n = new_seg_count.get(base, 0)
                if not 1 <= seg <= n:
                    raise SystemExit('%s：鈔段超出範圍 %s（%d 段）' % (scope_key, c, n))
            for j in ji:
                if str(j) not in zc:
                    raise SystemExit('%s：記文 row 不存在 %s' % (scope_key, j))
            out.append(dict(chao=chao, ji=ji,
                            note=(u.get('note') or '')))
        return out

    units = dict(old_units)
    for want, scope_key, append in SCOPES:
        o = by_scope[want]
        built = build_units(o, scope_key)
        if append:
            units[scope_key] = list(units.get(scope_key) or []) + built
        else:
            units[scope_key] = built
        segs_n = sum(new_seg_count.get(split_code(c)[0], 0) for c in
                     [c for u in built for c in u['chao']])
        print('%s → %s：units %d（累計 %d）' % (want, scope_key, len(built), len(units[scope_key])))

    # 驗證：每個被引用鈔 key 的每一段正好一次；每個記文 row 正好一次（同 scope）
    for want, scope_key, _a in SCOPES:
        built = units[scope_key] if not _a else units[scope_key][-len(by_scope[want]['units']):]
        codes = [c for u in built for c in u['chao']]
        js = [j for u in built for j in u['ji']]
        cnt = collections.Counter(codes)
        dup = [c for c, n in cnt.items() if n != 1]
        if dup:
            raise SystemExit('%s 鈔段重複：%s' % (scope_key, dup[:5]))
        bases = {split_code(c)[0] for c in codes}
        for b in bases:
            n = new_seg_count[b]
            miss = [s for s in range(1, n + 1) if b + '-' + str(s) not in cnt]
            if miss:
                raise SystemExit('%s 鈔文 %s 有段未被引用：%s' % (scope_key, b, miss))
        jc = collections.Counter(js)
        jdup = [j for j, n in jc.items() if n != 1]
        if jdup:
            raise SystemExit('%s 記文重複：%s' % (scope_key, jdup[:5]))

    # ── 3) chao2ji／ji2chao 重建 ────────────────────────────────────────
    c2j, j2c = idx['chao2ji'], idx['ji2chao']
    covered, all_j = set(), set()
    for scope_key, ulist in units.items():
        for u in ulist:
            covered |= {split_code(c)[0] for c in u['chao']}
            all_j |= {str(j) for j in u['ji']}
    for b in covered:
        c2j.pop(b, None)
    for j in all_j:
        j2c.pop(j, None)
    for b, lst in list(c2j.items()):
        c2j[b] = [x for x in lst if str(x) not in all_j]
    tmp = {}
    for scope_key, ulist in units.items():
        for u in ulist:
            bases = sorted({split_code(c)[0] for c in u['chao']})
            jis = [str(j) for j in u['ji']]
            if not bases or not jis:
                continue
            for b in bases:
                tmp.setdefault(b, [])
                for j in jis:
                    if j not in tmp[b]:
                        tmp[b].append(j)
            for j in jis:
                if j not in j2c:
                    j2c[j] = sorted(bases)
    for b, jl in tmp.items():
        c2j.setdefault(b, [])
        for j in jl:
            if j not in c2j[b]:
                c2j[b].append(j)
    idx['units'] = units

    io.open(XS, 'w', encoding='utf-8', newline='\n').write(
        '\n'.join(json.dumps(r, ensure_ascii=False) for r in xs_rows) + '\n')
    io.open(PAIRS, 'w', encoding='utf-8', newline='\n').write(
        json.dumps(idx, ensure_ascii=False) + '\n')
    tot = sum(len(v) for v in units.values())
    print('套用完成：鈔 rows %d、units 總數 %d、covered chao keys %d、ji keys %d'
          % (len(xs_rows), tot, len(covered), len(all_j)))


if __name__ == '__main__':
    main()
