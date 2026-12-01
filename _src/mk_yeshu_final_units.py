# -*- coding: utf-8 -*-
"""業疏羯磨 J↔S「最終 units」：
  1) rt2：修正 J0317（漏 5 字）、J0323（漏 2 句號）、J0401（鈎→鉤）、J0613 順序
     → 第02、03、04–06 篇最終 units
  2) 第01篇：r19（S1–540）＋r21（S541–724）合併，去重、補 J0113/J0151/J0154/J0155
  3) 第09篇：r20（S2610–2673）＋r18 後半（S2674–2752）合併
輸出：材料/03_業疏羯磨文/合編重編材料/最終units/*.json
"""
import io
import json
import os
import re
import sys
from collections import OrderedDict, defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mk_yeshu_hebian_materials as H

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D = os.path.join(B, '材料', '03_業疏羯磨文/合編重編材料')
OUT = os.path.join(D, '最終units')
RT = os.path.join(D, 'rt.txt')
RT2 = os.path.join(D, 'rt2.txt')
R18 = os.path.join(B, '材料', '18_業疏08尾-09-10_J對S重對位材料', 'r18.txt')
R19 = os.path.join(B, '材料', '19_業疏第01篇_J對S重對位材料', 'r19.txt')
R20 = os.path.join(B, '材料', '20_業疏08尾09_10_J對S修正材料', 'r20.txt')
R21 = os.path.join(B, '材料', '21_行事鈔資持記_第14篇_重編材料_50K', 'r21.txt')


def norm(s):
    return re.sub(r'\s', '', s or '')


def parse_vals(path):
    t = io.open(path, encoding='utf-8').read()
    vals = []
    depth = 0
    start = None
    instr = esc = False
    for i, ch in enumerate(t):
        if instr:
            if esc:
                esc = False
            elif ch == '\\':
                esc = True
            elif ch == '"':
                instr = False
            continue
        if ch == '"':
            instr = True
            continue
        if ch in '[{':
            if depth == 0:
                start = i
            depth += 1
        elif ch in ']}':
            depth -= 1
            if depth == 0 and start is not None:
                try:
                    v = json.loads(t[start:i + 1])
                except Exception:
                    v = None
                if v is not None:
                    for x in (v if isinstance(v, list) else [v]):
                        if isinstance(x, dict):
                            vals.append(x)
                start = None
    return vals


def jtexts():
    jm = H.parse_jm()
    out = {}
    for pi, (name, paras) in enumerate(jm, 1):
        cl = [p for p in paras if len(H.han(p)) >= 4]
        for j, p in enumerate(cl, 1):
            out['J%02d%02d' % (pi, j)] = p
    return out


def insert_at_norm(parts, pos, text):
    """在 parts 串接後的 norm 位置 pos 插入 text（保留 parts 結構）。"""
    remaining = pos
    for i, p in enumerate(parts):
        n = norm(p)
        if remaining <= len(n):
            # 找到 part 內 raw 位置：第 remaining 個非空白字元之前
            if remaining == 0:
                parts[i] = text + p
                return
            cnt = 0
            for j, ch in enumerate(p):
                if not ch.isspace():
                    cnt += 1
                    if cnt == remaining:
                        parts[i] = p[:j + 1] + text + p[j + 1:]
                        return
            parts[i] = p + text
            return
        remaining -= len(n)
    parts.append(text)




def rebuild_parts(parts, original):
    """用 parts 的 norm 邊界，從 original 重新切出 parts（保留段數）。"""
    import difflib
    cat = norm(''.join(parts))
    orig = norm(original)
    sm = difflib.SequenceMatcher(None, orig, cat)
    # 建立 cat norm pos -> orig norm pos
    m = [0] * (len(cat) + 1)
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == 'equal':
            for k in range(j2 - j1):
                m[j1 + k + 1] = i1 + k + 1
        elif tag == 'delete':      # orig 多：cat 游標停在 j1
            for k in range(i2 - i1 + 1):
                if j1 + k <= len(cat):
                    m[j1 + k] = i1 + min(k, i2 - i1)
        elif tag == 'insert':      # cat 多
            for k in range(j1, j2 + 1):
                m[k] = i1
        elif tag == 'replace':
            a, b = i2 - i1, j2 - j1
            for k in range(j2 - j1 + 1):
                m[j1 + k] = i1 + (k * a // b if b else 0)
    # 邊界
    bounds = []
    c = 0
    for p in parts:
        c += len(norm(p))
        bounds.append(m[min(c, len(cat))])
    # 依原始 norm 位置切 raw
    def raw_pos(target):
        n = 0
        if target == 0:
            return 0
        for idx, ch in enumerate(original):
            if not ch.isspace():
                n += 1
                if n == target:
                    return idx + 1
        return len(original)
    cuts = [0] + [raw_pos(b) for b in bounds[:-1]] + [len(original)]
    out = [original[cuts[i]:cuts[i + 1]].strip() for i in range(len(cuts) - 1)]
    return out


def fix_parts(base, parts, original):
    """回傳修正後 parts，並驗證 norm 串接 == norm 原文。"""
    cat = norm(''.join(parts))
    orig = norm(original)
    if cat == orig:
        return parts
    # 以 difflib 逐段修
    import difflib
    sm = difflib.SequenceMatcher(None, orig, cat)
    for tag, i1, i2, j1, j2 in reversed(sm.get_opcodes()):
        if tag == 'equal':
            continue
        if tag == 'replace':
            old, new = orig[i1:i2], cat[j1:j2]
            if len(old) == len(new):
                for a, b in zip(old, new):
                    if a != b:
                        for k, p in enumerate(parts):
                            if b in p:
                                parts[k] = p.replace(b, a, 1)
                                break
            elif new == '':
                insert_at_norm(parts, i1, old)
            elif old == '':
                # 刪除多餘字元
                for k, p in enumerate(parts):
                    if new in p:
                        parts[k] = p.replace(new, '', 1)
                        break
            else:
                insert_at_norm(parts, i1, old)
        elif tag == 'delete':       # orig 有、cat 無 → 插入
            insert_at_norm(parts, i1, orig[i1:i2])
        elif tag == 'insert':       # cat 多餘 → 刪除
            for k, p in enumerate(parts):
                if cat[j1:j2] in p:
                    parts[k] = p.replace(cat[j1:j2], '', 1)
                    break
    got = norm(''.join(parts))
    if got != orig:
        parts = rebuild_parts(parts, original)
        got = norm(''.join(parts))
    if got != orig:
        raise SystemExit('%s 修正後仍不符：len %d vs %d' % (base, len(got), len(orig)))
    return parts


def dedupe_units(units):
    """final units 去重：同 J 只留一次；多 J 的總標 unit 改 jm:[]。回傳 (units, notes)。"""
    notes = []
    # 先合併完全相同的 unit
    seen = set()
    uniq = []
    for u in units:
        key = (tuple(u.get('jm') or []), tuple(u.get('shu') or []))
        if key in seen:
            continue
        seen.add(key)
        uniq.append({'jm': list(u.get('jm') or []),
                     'shu': list(u.get('shu') or []),
                     'note': u.get('note') or ''})
    # 統計每個 J 出現的單 J unit
    single = defaultdict(list)
    for u in uniq:
        if len(u['jm']) == 1:
            single[u['jm'][0]].append(u)
    out = []
    for u in uniq:
        if len(u['jm']) > 1:
            # 多 J 的總標 unit：只剔除已有單 J unit 的 J；沒有單 J unit 的 J 留在原 unit
            keep = [j for j in u['jm'] if j not in single]
            if keep != u['jm']:
                u = dict(u, jm=keep,
                         note=(u['note'] + '（總標；已剔除另有單 J unit 者）').strip('；'))
        out.append(u)
    # 合併同一 J 的多個單 J unit（S 互補）
    final = []
    used = set()
    for u in out:
        if u['jm'] and len(u['jm']) == 1 and u['jm'][0] in used:
            continue
        if u['jm'] and len(u['jm']) == 1:
            j = u['jm'][0]
            groups = [x for x in out if x['jm'] == [j]]
            shu = []
            notes2 = []
            for g in groups:
                for s in g['shu']:
                    if s not in shu:
                        shu.append(s)
                if g['note']:
                    notes2.append(g['note'])
            u = dict(jm=[j], shu=shu, note='；'.join(dict.fromkeys(notes2)))
            used.add(j)
        final.append(u)
    # 最後保證每個 J 只出現一次（重複者留在原本 unit 的位置，其它 unit 改 jm:[]）
    seen = set()
    out2 = []
    for u in final:
        j = list(u.get('jm') or [])
        keep = [x for x in j if x not in seen]
        seen.update(keep)
        if keep != j:
            note = (u.get('note') or '')
            note = (note + '（重複 J 已移除，見前一 unit）').strip('；')
            u = dict(u, jm=keep, note=note)
        out2.append(u)
    return out2


def run():
    jt = jtexts()
    os.makedirs(OUT, exist_ok=True)
    report = []

    def save(name, scope, segs, units, extra=''):
        units = dedupe_units(units)
        def _pos(u):
            shu = u.get('shu') or []
            if shu:
                return (0, min(int(re.match(r'S(\d+)', x).group(1)) for x in shu))
            return (1, 0)
        units.sort(key=_pos)
        data = OrderedDict(scope=scope, book='業疏', source=extra,
                           segs=segs, units=units)
        path = os.path.join(OUT, name)
        io.open(path, 'w', encoding='utf-8', newline='\n').write(
            json.dumps(data, ensure_ascii=False, indent=1) + '\n')
        report.append((name, scope, len(units), len(segs), extra))
        print(name, 'units', len(units))

    # ---------------- rt2：第02、03、04-06篇 ----------------
    rt2 = parse_vals(RT2)
    by_scope = {}
    for o in rt2:
        nm = o.get('scope') or ''
        pi = None
        for p in (2, 3, 4, 5, 6):
            if '第%02d篇' % p in nm:
                pi = p
                break
        if pi is None:
            continue
        by_scope.setdefault('2-6' if pi >= 4 else str(pi), []).append(o)
    # 第02篇
    o = by_scope['2'][0]
    save('02_第02篇_units.json', o['scope'], o.get('segs') or {}, o.get('units') or [],
         'rt2')
    # 第03篇（修 J0317/J0323）
    o = by_scope['3'][0]
    segs = dict(o.get('segs') or {})
    units = [dict(u) for u in (o.get('units') or [])]
    segs['J0317'] = fix_parts('J0317', list(segs['J0317']), jt['J0317'])
    # 若有 r23 回覆，改用 r23 的重切結果
    r23p = os.path.join(B, '材料', '23_業疏羯磨剩餘材料', 'r23.txt')
    if os.path.isfile(r23p):
        for o23 in parse_vals(r23p):
            if o23.get('scope') == 'J0317' and (o23.get('segs') or {}).get('J0317'):
                segs['J0317'] = list(o23['segs']['J0317'])
    segs['J0323'] = fix_parts('J0323', list(segs['J0323']), jt['J0323'])
    save('03_第03篇_units.json', o['scope'], segs, units,
         'rt2；J0317 補「實。若實言」、J0323 補 2 句號')
    # 第04-06篇（修 J0401、J0613 順序）
    o = by_scope['2-6'][0]
    segs = dict(o.get('segs') or {})
    units = [dict(u) for u in (o.get('units') or [])]
    segs['J0401'] = fix_parts('J0401', list(segs['J0401']), jt['J0401'])
    idx613 = [i for i, u in enumerate(units) if 'J0613' in (u.get('jm') or [])]
    idx2547 = [i for i, u in enumerate(units)
               if not (u.get('jm') or []) and 'S2547' in (u.get('shu') or [])]
    if idx613 and idx2547 and idx2547[0] > idx613[0]:
        u613 = units.pop(idx613[0])
        idx = [i for i, u in enumerate(units)
               if not (u.get('jm') or []) and 'S2547' in (u.get('shu') or [])][0]
        units.insert(idx, u613)
    save('04-06_第04-06篇_units.json', o['scope'], segs, units,
         'rt2；J0401 鈎→鉤、J0613 unit 移至 S2547–2549 後')

    # ---------------- 第01篇：r19 + r21 ----------------
    p1 = [o for o in parse_vals(R19) + parse_vals(R21)
          if '第01篇' in (o.get('scope') or '')]
    units = []
    for o in p1:
        units += [dict(u) for u in (o.get('units') or [])]
    segs = {}
    # 補 4 個未被任何 unit 引用的 J（過文/疏略）
    used = {x.rsplit('-', 1)[0] for u in units for x in (u.get('jm') or [])}
    add = ['J0113', 'J0151', 'J0154', 'J0155']
    for code in add:
        if code not in used:
            note = {'J0113': '過文（已前略明緣集，已後辯緣成壞）；無獨立疏文，S0367 承其科起',
                    'J0151': '疏文略而不別釋（四者人法非乃至第七具三非）',
                    'J0154': '疏文略而不別釋（二法非）',
                    'J0155': '疏文略而不別釋（三事非）'}[code]
            units.append(dict(jm=[code], shu=[], note=note))
    save('01_第01篇_units.json', '第01篇 集法緣成篇第一', segs, units,
         'r19（S1–S540）＋r21（S541–S724）；去重、補 J0113/J0151/J0154/J0155')

    # ---------------- 第09篇：r20 + r18 後半 ----------------
    r20o = [o for o in parse_vals(R20) if '第09篇' in (o.get('scope') or '')]
    r18o = [o for o in parse_vals(R18) if '第09篇' in (o.get('scope') or '')]
    units = [dict(u) for u in (r20o[0].get('units') or [])] if r20o else []
    if r18o:
        for u in r18o[0].get('units') or []:
            shu = u.get('shu') or []
            if shu and min(int(re.match(r'S(\d+)', s).group(1)) for s in shu) >= 2674:
                units.append(dict(u))
    save('09_第09篇_units.json', '第09篇 懺六聚法',
         (r18o[0].get('segs') if r18o else {}) or {},
         units, 'r20（S2610–2673）＋r18 後半（S2674–2752）')

    # ---------------- 第07篇：r23 ----------------
    r23p = os.path.join(B, '材料', '23_業疏羯磨剩餘材料', 'r23.txt')
    r23 = parse_vals(r23p) if os.path.isfile(r23p) else []
    o7 = [o for o in r23 if '第07篇' in (o.get('scope') or '')]
    if o7:
        save('07_第07篇_units.json', '第07篇 諸眾自恣法',
             o7[0].get('segs') or {}, o7[0].get('units') or [], 'r23')

    # ---------------- 第08篇：舊 rt（J0801–J0817）＋ r20 08尾確認 ----------------
    o8 = [o for o in parse_vals(RT) if '第08篇' in (o.get('scope') or '')]
    r24p = os.path.join(B, '材料', '24_業疏第08篇前段_J對S重對位材料', 'r24.txt')
    r24 = [o for o in parse_vals(r24p) if '第08篇' in (o.get('scope') or '')] if os.path.isfile(r24p) else []
    if r24:
        o24 = r24[0]
        segs8 = {}
        parts8 = {}
        for code, txt in (o24.get('segs') or {}).items():
            if '-' in code:
                b, suf = code.rsplit('-', 1)
                parts8.setdefault(b, []).append((int(suf), txt))
            else:
                segs8[code] = [txt]
        for b, arr in parts8.items():
            segs8[b] = [t for _, t in sorted(arr)]
        units = [dict(u) for u in (o24.get('units') or [])]
        if o8:
            for u in o8[0].get('units') or []:
                if 'J0808' in (u.get('jm') or []):
                    units.append(dict(u))
        save('08_第08篇_units.json', '第08篇 諸分衣法', segs8, units,
             'r24 前段（J0801–J0807）＋r20 尾段（J0808–J0817→S2609）')
    elif o8:
        units = []
        for u in o8[0].get('units') or []:
            shu = u.get('shu') or []
            if not shu:
                continue
            nums = [int(re.match(r'S(\d+)', x).group(1)) for x in shu]
            if max(nums) <= 2609:
                units.append(dict(u))
        save('08_第08篇_units.json', '第08篇 諸分衣法',
             o8[0].get('segs') or {}, units, 'rt（舊）')

    # ---------------- 第10篇：r20 ----------------
    o10 = [o for o in parse_vals(R20) if '第10篇' in (o.get('scope') or '')]
    if o10:
        save('10_第10篇_units.json', '第10篇 雜法住持',
             o10[0].get('segs') or {}, o10[0].get('units') or [], 'r20')

    # README
    L = ['# 業疏羯磨 J↔S 最終 units', '',
         '| 檔 | scope | units | segs | 來源 |', '|:--|:--|--:|--:|:--|']
    for name, scope, nu, ns, src in report:
        L.append('| `%s` | %s | %d | %d | %s |' % (name, scope, nu, ns, src))
    L += ['', '第01–10篇 J↔S 最終 units 全部完成；第14篇跨檔配對另見 材料/22。']
    io.open(os.path.join(OUT, 'README.md'), 'w', encoding='utf-8',
            newline='\n').write('\n'.join(L) + '\n')


if __name__ == '__main__':
    run()
