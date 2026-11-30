# -*- coding: utf-8 -*-
"""修補：fixx 第二部（#20–39 補夾注）在整批套用時被 row 重組吃掉的部分。

逐條檢查 `新文字` 是否已在第12篇 row／段內；沒有就再做一次 old→new，
並在有 `修改後【白話】` 時把該段白話換成新白話。
"""
import io
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import apply_fix_12_7 as A

xs = A.load(A.XS)
zc = A.load(A.ZC)
chao, ji = A.p12_rows()
xs_map = {str(r['key']): r for r in xs}
zc_map = {str(r['key']): r for r in zc}
targets = [r for k, r in xs_map.items() if k in chao] + \
          [r for k, r in zc_map.items() if k in ji]

fixes = A.parse_fixx()
changed = 0
missing = []
for item in fixes:
    if item[0] != 'part2':
        continue
    _kind, num, old_lab, old, new_lab, new = item
    if new_lab == '白話':
        continue
    present = any(new in (r.get(f) or '')
                  for r in targets for f in ('translation', 'source', 'display_source')) or \
        any(new in (s.get(f) or '')
            for r in targets for s in (r.get('segments') or [])
            for f in ('translation', 'source', 'display_source'))
    if present:
        continue
    hit = False
    for r in targets:
        if A._replace_in_row(r, old, new):
            hit = True
    if hit:
        changed += 1
    else:
        missing.append((num, old, new))

# 有「修改後【白話】」的條目：對應鈔文新字已存在 → 該段白話換成新白話
for item in fixes:
    if item[0] != 'part2':
        continue
    _kind, num, old_lab, old, new_lab, new = item
    if new_lab != '白話':
        continue
    # 找同編號的鈔文新字
    poke = None
    for it2 in fixes:
        if it2[0] == 'part2' and it2[1] == num and it2[4] != '白話':
            poke = it2[5]
            break
    if not poke:
        continue
    for r in targets:
        for seg in r.get('segments') or []:
            if poke in (seg.get('source') or '') or poke in (seg.get('display_source') or ''):
                seg['translation'] = new
                changed += 1
    for r in targets:
        if poke in (r.get('source') or '') or poke in (r.get('display_source') or ''):
            r['translation'] = new

# 重組 changed rows 的 row-level 欄位
for r in targets:
    r['translation'] = ''.join((s.get('translation') or '') for s in (r.get('segments') or []))
    if r.get('segments'):
        r['source'] = ''.join((s.get('source') or '') for s in r['segments'])
        r['display_source'] = ''.join((s.get('display_source') or '') for s in r['segments'])

print('補套用', changed, '未找到', len(missing))
for m in missing[:10]:
    print('  缺', m[0], m[1][:30], '→', m[2][:30])
A.dump(xs, A.XS)
A.dump(zc, A.ZC)
