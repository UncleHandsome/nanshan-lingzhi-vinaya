# -*- coding: utf-8 -*-
"""用 r24 更新第08篇最終 units（前段 J0801–J0807＋尾段 J0808–J0817→S2609）。"""
import io
import json
import os
import re
import sys
from collections import OrderedDict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mk_yeshu_hebian_materials as H

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
R24 = os.path.join(B, '材料', '24_業疏第08篇前段_J對S重對位材料', 'r24.txt')
D = os.path.join(B, '材料', '03_業疏羯磨文/合編重編材料', '最終units', '08_第08篇_units.json')
jm = H.parse_jm()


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
                    vals.append(v)
                start = None
    out = []
    for v in vals:
        for o in (v if isinstance(v, list) else [v]):
            if isinstance(o, dict) and o.get('scope'):
                out.append(o)
    return out


def main():
    old = json.load(io.open(D, encoding='utf-8'))
    old_units = old.get('units') or []
    tail = [u for u in old_units if 'J0808' in (u.get('jm') or [])]
    r24 = [o for o in parse_vals(R24) if '第08篇' in (o.get('scope') or '')][0]
    segs = {}
    parts = {}
    for code, txt in (r24.get('segs') or {}).items():
        if '-' in code:
            base, suf = code.rsplit('-', 1)
            parts.setdefault(base, []).append((int(suf), txt))
        else:
            segs[code] = [txt]
    for base, arr in parts.items():
        segs[base] = [t for _, t in sorted(arr)]
    name, paras = jm[7]
    cl = [p for p in paras if len(H.han(p)) >= 4]
    jt = {'J08%02d' % (i + 1): p for i, p in enumerate(cl)}
    for base, arr in segs.items():
        if re.sub(r'\s', '', ''.join(arr)) != re.sub(r'\s', '', jt[base]):
            raise SystemExit('r24 segs 串接不符：%s' % base)
    units = list(r24.get('units') or []) + tail
    def pos(u):
        shu = u.get('shu') or []
        return min(int(re.match(r'S(\d+)', s).group(1)) for s in shu) if shu else 9999
    units.sort(key=pos)
    data = OrderedDict(scope='第08篇 諸分衣法', book='業疏',
                       source='r24 前段（J0801–J0807）＋r20 尾段（J0808–J0817→S2609）',
                       segs=segs, units=units)
    io.open(D, 'w', encoding='utf-8', newline='\n').write(
        json.dumps(data, ensure_ascii=False, indent=1) + '\n')
    # 驗證
    S = [s for u in units for s in (u.get('shu') or [])]
    J = [x for u in units for x in (u.get('jm') or [])]
    nums = [int(s[1:]) for s in S]
    print('units', len(units), 'S缺', [n for n in range(2582, 2610) if n not in set(nums)],
          'S重複', len(S) - len(set(S)))
    print('J未用', sorted(set('J08%02d' % i for i in range(1, 18)) -
                         set(x.rsplit('-', 1)[0] for x in J)))
    print('segs', {k: len(v) for k, v in segs.items()})


if __name__ == '__main__':
    main()
