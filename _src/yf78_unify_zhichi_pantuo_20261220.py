# -*- coding: utf-8 -*-
"""yf78：資持記殘留「七盤陀」統一為「七槃陀」（與行事鈔一致）。"""
import io
import json
import os

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(B, '定稿', 'zhichi.jsonl')
rows = [json.loads(x) for x in io.open(P, encoding='utf-8') if x.strip()]
n = 0

for r in rows:
    for f in ('source', 'display_source', 'translation'):
        v = r.get(f) or ''
        if '七盤陀' in v:
            r[f] = v.replace('七盤陀', '七槃陀')
            n += 1
    for s in (r.get('segments') or []):
        for f in ('source', 'display_source', 'translation'):
            v = s.get(f) or ''
            if '七盤陀' in v:
                s[f] = v.replace('七盤陀', '七槃陀')
                n += 1

with io.open(P, 'w', encoding='utf-8') as f:
    for r in rows:
        f.write(json.dumps(r, ensure_ascii=False) + '\n')

print('七盤陀→七槃陀：%d 欄位；共 %d 列' % (n, len(rows)))
