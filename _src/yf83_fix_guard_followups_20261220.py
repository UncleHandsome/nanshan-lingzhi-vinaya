# -*- coding: utf-8 -*-
"""yf83：守門新增規則後暴露的殘留（行事鈔卷中 GAP52、資持記 [校勘]）一次修淨。"""
import io
import json
import os
import re

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P_X = os.path.join(B, '定稿', 'xingshichao.jsonl')
P_Z = os.path.join(B, '定稿', 'zhichi.jsonl')


def load(p):
    return [json.loads(x) for x in io.open(p, encoding='utf-8') if x.strip()]


def save(p, rows):
    with io.open(p, 'w', encoding='utf-8', newline='\n') as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False, sort_keys=False) + '\n')


def move_bracket(r, prev_i, next_i, prev_tail):
    segs = r.get('segments') or []
    n = 0
    old = prev_tail + '\n\n〕'
    if old in (r.get('translation') or ''):
        r['translation'] = r['translation'].replace(old, prev_tail + '〕')
        n += 1
    s = segs[prev_i]
    v = (s.get('translation') or '').rstrip()
    if not v.endswith('〕'):
        s['translation'] = v + '〕'
        n += 1
    s = segs[next_i]
    v2, k = re.subn(r'^\s*〕\s*', '', s.get('translation') or '', count=1)
    if k:
        s['translation'] = v2
        n += k
    return n


# 行事鈔卷中 GAP52：兩處 〕 被拆到下一 segment 行首
rows = load(P_X)
idx = {r['key']: i for i, r in enumerate(rows)}
r = rows[idx['GAP52']]
n = move_bracket(r, 4, 5, '所以在饑饉匱乏時開許這樣受食而不算犯戒。')
n += move_bracket(r, 9, 10, '但另外那三位原本受別請的比丘卻構成犯別眾食罪。')
save(P_X, rows)
print('xingshichao GAP52 孤立右括號回併 %d 處' % n)

# 資持記：[校勘] 統一為全形〔校勘〕
rows = load(P_Z)
n = 0
for r in rows:
    for f in ('source', 'display_source', 'translation'):
        v = r.get(f) or ''
        if '[校勘]' in v:
            r[f] = v.replace('[校勘]', '〔校勘〕')
            n += 1
    for s in (r.get('segments') or []):
        for f in ('source', 'display_source', 'translation'):
            v = s.get(f) or ''
            if '[校勘]' in v:
                s[f] = v.replace('[校勘]', '〔校勘〕')
                n += 1
save(P_Z, rows)
print('zhichi [校勘] 改全形 %d 處' % n)
