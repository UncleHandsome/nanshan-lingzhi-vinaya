# -*- coding: utf-8 -*-
"""yf73：業疏卷四 REVIEW 待判列上下文（只讀）。"""
import io
import json
import os

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(B, '定稿', 'yeshu.jsonl')
rows = [json.loads(x) for x in io.open(P, encoding='utf-8') if x.strip()]

TERMS = [
    '諸眾安居法篇第六', '諸眾自恣法篇第七', '懺六聚法篇第九',
    '釋安居篇', '各受戒法篇', '目錄',
    '《薩婆多論》〔《薩婆多論》〕', '《薩婆多論》（《薩婆多論》）',
    '已前略明緣集', '曾以貞觀九年春', '右道宣比丘以唐貞觀中',
]
for term in TERMS:
    hits = []
    for r in rows:
        for f in ('display_source', 'translation'):
            v = r.get(f) or ''
            p = v.find(term)
            if p >= 0:
                hits.append((r['key'], r.get('label'), r.get('vol'), f,
                             v[max(0, p - 80):p + len(term) + 120].replace('\n', '⏎')))
    print('\n[%s] %d' % (term, len(hits)))
    for key, label, vol, f, c in hits[:8]:
        print('  %s | %s | %s | [%s] %s' % (key, label, vol, f, c))

print('\n=== 指定 key 完整欄位 ===')
KEYS = [
    '20a_卷四之三_0003-g278646',
    '20a_卷四之三_0023-g280751',
    '20b_卷四之三_0015-g287732',
    '18b_卷四之一_0002-g256631',
    '18b_卷四之一_0049-g261833',
    '22b_卷四之五_0080-1', '22b_卷四之五_0080-7', '22b_卷四之五_0080-8',
    '22b_卷四之五_0079', '22b_卷四之五_0080-49', '22b_卷四之五_0080-58',
]
idx = {r['key']: r for r in rows}
for key in KEYS:
    r = idx.get(key)
    if not r:
        print('\n### MISSING %s' % key)
        continue
    print('\n### %s | vol=%s chunk=%s label=%s raw=%s-%s' % (
        key, r.get('vol'), r.get('chunk'), r.get('label'), r.get('raw_start'), r.get('raw_end')))
    for f in ('source', 'display_source', 'translation'):
        v = r.get(f) or ''
        print('[%s] %s' % (f, v[:900].replace('\n', '⏎') + ('…' if len(v) > 900 else '')))
