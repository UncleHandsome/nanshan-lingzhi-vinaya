# -*- coding: utf-8 -*-
"""yf70：業疏卷三剩餘體例建議上下文（只讀）。"""
import io
import json
import os

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(B, '定稿', 'yeshu.jsonl')
rows = [json.loads(x) for x in io.open(P, encoding='utf-8') if x.strip()]
TERMS = ['非有想非非想', '非有非無（想）處', 'dàng', 'ㄉㄤˋ', '毗奈耶', '毘尼母經', '毗曇', '毘曇', '原註', '注文']
for term in TERMS:
    hits = []
    for r in rows:
        for f in ('display_source', 'translation'):
            v = r.get(f) or ''
            p = v.find(term)
            if p >= 0:
                hits.append((r['key'], r.get('vol'), f, v[max(0, p - 80):p + len(term) + 120].replace('\n', '⏎')))
    print('\n[%s] %d' % (term, len(hits)))
    for key, vol, f, c in hits[:6]:
        print('  %s %s [%s] %s' % (key, vol, f, c))
