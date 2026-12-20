# -*- coding: utf-8 -*-
"""yf71：業疏卷三 REVIEW 體例統一（毗→毘、恒→恆、dàng→ㄉㄤˋ）。"""
import io
import json
import os
from collections import Counter

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(B, '定稿', 'yeshu.jsonl')
rows = [json.loads(x) for x in io.open(P, encoding='utf-8') if x.strip()]


def apply_text(r, old, new, fields=('display_source', 'translation')):
    n = 0
    for f in fields:
        v = r.get(f) or ''
        if old in v:
            r[f] = v.replace(old, new)
            n += 1
    for s in (r.get('segments') or []):
        for f in fields:
            v = s.get(f) or ''
            if old in v:
                s[f] = v.replace(old, new)
                n += 1
    return n


changed = Counter()
for r in rows:
    changed['毗→毘'] += apply_text(r, '毗', '毘')
    changed['恒→恆'] += apply_text(r, '恒', '恆')

idx = {r['key']: r for r in rows}
r = idx.get('17b_卷三之六_0002')
if r:
    changed['dàng→ㄉㄤˋ'] += apply_text(r, 'dàng', 'ㄉㄤˋ', ('translation',))
else:
    print('MISSING 17b_卷三之六_0002')

with io.open(P, 'w', encoding='utf-8') as f:
    for r in rows:
        f.write(json.dumps(r, ensure_ascii=False) + '\n')

print('共 %d 列' % len(rows))
print('修正統計：', dict(changed))
