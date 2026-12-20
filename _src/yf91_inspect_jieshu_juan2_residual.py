# -*- coding: utf-8 -*-
"""yf91：戒疏卷二 REVIEW 修正後逐項覆核（只讀）。"""
import io
import json
import os
import re

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(B, '定稿', 'jieshu.jsonl')
rows = [json.loads(x) for x in io.open(P, encoding='utf-8') if x.strip()]
idx = {r['key']: r for r in rows}

CHECKS = [
    ('05a_卷二上之一_0004', [r'頒', r'頌']),
    ('05d_卷二上之一_0041', [r'頒', r'頌']),
    ('07a_卷二上之三_0024', [r'栓', r'橛', r'槶', r'椿', r'樁', r'巨月反']),
    ('07b_卷二上之三_0002', [r'勃豔反', r'敕豔反', r'勑豔反', r'覘']),
    ('07b_卷二上之三_0025', [r'伇', r'役']),
    ('06b_卷二上之二_0038', [r'杭', r'杌']),
    ('08a_卷二下之一_0006', [r'劍輪遠身', r'劍輪繞身', r'劍輪遶身']),
    ('07b_卷二上之三_0034', [r'梅陀羅', r'旃陀羅']),
    ('07b_卷二上之三_0027', [r'《鈔記》', r'《行事鈔》與《資持記》']),
    ('05a_卷二上之一_0053', [r'互向說', r'對方向自己說麁語', r'對方自己向自己說麁語']),
    ('05a_卷二上之一_0001', [r'大宋餘杭沙門', r'疏文', r'序文']),
]


def ctx(text, pat, width=60):
    rx = re.compile(pat)
    out = []
    for m in rx.finditer(text):
        a = max(0, m.start() - width)
        b = min(len(text), m.end() + width)
        out.append(text[a:b].replace('\n', '⏎'))
    return out


for key, pats in CHECKS:
    r = idx.get(key)
    print('\n===', key, '===')
    if not r:
        print('  KEY NOT FOUND')
        continue
    print('  label:', r.get('label'), '| chunk:', r.get('chunk'))
    for f in ('source', 'display_source', 'translation'):
        text = r.get(f) or ''
        for p in pats:
            c = ctx(text, p)
            if c:
                print('  [%s] %s -> %s' % (f, p, ' || '.join(c[:3])))
