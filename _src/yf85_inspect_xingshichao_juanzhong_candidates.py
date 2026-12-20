# -*- coding: utf-8 -*-
"""yf85：行事鈔卷中 REVIEW 待判列完整上下文（只讀）。"""
import io
import json
import os
import re

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(B, '定稿', 'xingshichao.jsonl')
rows = [json.loads(x) for x in io.open(P, encoding='utf-8') if x.strip()]
idx = {r['key']: i for i, r in enumerate(rows)}
zhong = [r for r in rows if (r.get('vol') or '') == '卷中']
FIELDS = ('source', 'display_source', 'translation')


def field_text(r, f):
    parts = [r.get(f) or '']
    parts.extend(s.get(f) or '' for s in (r.get('segments') or []))
    return '\n'.join(parts)


def show(r, limit=7000):
    print('=' * 100)
    print('KEY %s | %s | %s | raw %s-%s' % (
        r['key'], r.get('vol'), r.get('chunk'), r.get('raw_start'), r.get('raw_end')))
    for f in FIELDS:
        v = r.get(f) or ''
        if limit and len(v) > limit:
            v = v[:limit] + '…[TRUNC]'
        print('--- %s ---' % f)
        print(v)
    for i, s in enumerate(r.get('segments') or []):
        print('--- segment %d [%s] ---' % (i, s.get('label')))
        for f in FIELDS:
            v = s.get(f) or ''
            if limit and len(v) > limit:
                v = v[:limit] + '…[TRUNC]'
            print('  [%s] %s' % (f, v.replace('\n', '⏎')))


print('########## 完整列 ##########')
for k in ['563', '564', '612', 'GAP28', '594', 'GAP35', '756', '951',
          'GAP50-17', '781', '560', '546', 'GAP45-4', 'GAP62-3',
          '622', '723', '596', 'GAP24-1']:
    if k in idx:
        show(rows[idx[k]])
    else:
        print('MISSING', k)

print('\n########## 指定模式命中 ##########')
PATTERNS = [
    ('昆罪', r'昆(?!蟲|明|侖)'),
    ('竭磨', r'竭磨'),
    (' problematic 已', r'已(?:在上房|已有想|為已|固執已見|已長衣|屬已定|非已物|已身|已故衣|已乞|已為他|已物|欲作非法|所作非|床及已|大於已)'),
    ('法闇/佉闇', r'法闇尼|佉闇尼'),
    ('六種相狀', r'六種相狀'),
    ('眾網', r'眾網|僧網'),
    ('死屍偷蘭遮', r'死[屍尸]|口中頸中行淫'),
    ('二名不並譯', r'同時並列出現|不同時並列出現'),
    ('搩磔', r'搩手|磔手'),
    ('恆恒', r'恆|恒'),
    ('浣澣', r'浣|澣'),
    ('淫婬', r'淫|婬'),
]
for name, pat in PATTERNS:
    rx = re.compile(pat)
    hits = []
    for r in zhong:
        for f in FIELDS:
            text = field_text(r, f)
            for m in rx.finditer(text):
                a = max(0, m.start() - 36)
                b = min(len(text), m.end() + 36)
                hits.append((r['key'], f, text[a:b].replace('\n', '⏎')))
    print('\n--- %s: %d ---' % (name, len(hits)))
    for k, f, c in hits[:25]:
        print('  %s [%s] %s' % (k, f, c))
