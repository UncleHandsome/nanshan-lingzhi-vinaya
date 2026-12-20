# -*- coding: utf-8 -*-
"""yf89：戒疏卷二 REVIEW 待判列上下文（只讀）。"""
import io
import json
import os
import re

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(B, '定稿', 'jieshu.jsonl')
rows = [json.loads(x) for x in io.open(P, encoding='utf-8') if x.strip()]
j2 = [r for r in rows if (r.get('vol') or '') == '卷二']
FIELDS = ('source', 'display_source', 'translation')


def field_text(r, f):
    parts = [r.get(f) or '']
    parts.extend(s.get(f) or '' for s in (r.get('segments') or []))
    return '\n'.join(parts)


print('########## 特定列摘要 ##########')
KEYS = [
    '06c_卷二上之二_0028b', '09a_卷二下之二_0023', '09b_卷二下之二_0048',
    '05d_卷二上之一_0026', '07b_卷二上之三_0016',
    '08a_卷二下之一_0012', '08a_卷二下之一_0013', '08a_卷二下之一_0014',
    '05a_卷二上之一_0001', '05a_卷二上之一_0004', '05a_卷二上之一_0011',
    '05a_卷二上之一_0053', '05c_卷二上之一_0007', '07a_卷二上之三_0024',
    '07b_卷二上之三_0002', '06b_卷二上之二_0025', '08a_卷二下之一_0023',
]
for k in KEYS:
    r = next((x for x in rows if x['key'] == k), None)
    if not r:
        print('MISSING', k)
        continue
    print('=' * 90)
    print('KEY %s | vol=%s chunk=%s raw=%s-%s label=%s' % (
        k, r.get('vol'), r.get('chunk'), r.get('raw_start'), r.get('raw_end'), r.get('label')))
    for f in FIELDS:
        v = r.get(f) or ''
        print('--- %s (%d) ---' % (f, len(v)))
        print(v[:3500] + ('…[TRUNC]' if len(v) > 3500 else ''))
    for i, s in enumerate(r.get('segments') or []):
        print('--- seg%d [%s] labels=%s ---' % (i, s.get('label'), s.get('label')))
        for f in FIELDS:
            v = s.get(f) or ''
            print('  [%s] %s%s' % (f, v[:1800].replace('\n', '⏎'), '…[TRUNC]' if len(v) > 1800 else ''))

print('\n########## 指定模式全書命中 ##########')
PATTERNS = [
    ('內部0040', r'0040'),
    ('內部0027', r'0027|見0027節'),
    ('內部09b0091', r'09b_0091'),
    ('槶', r'槶'),
    ('頌字音誤', r'「頌」字音誤'),
    ('汰名作汰', r'「汰」名作「汰」'),
    ('梅陀羅', r'梅陀羅'),
    ('擴即擯', r'「擴」即「擯」'),
    ('後亼', r'後亼'),
    ('劍輪遠身', r'劍輪遠身'),
    ('作圖示之', r'作圖示之'),
    ('疏文前綴', r'(?m)^\s*疏文：'),
    ('記文前綴', r'(?m)^\s*記文：'),
    ('※按', r'（※按：'),
    ('查證說明', r'〔查證說明〕：'),
]
for name, pat in PATTERNS:
    rx = re.compile(pat)
    hits = []
    for r in rows:
        for f in FIELDS:
            text = field_text(r, f)
            for m in rx.finditer(text):
                a = max(0, m.start() - 45)
                b = min(len(text), m.end() + 70)
                hits.append((r['key'], r.get('vol'), f, text[a:b].replace('\n', '⏎')))
    print('\n--- %s: %d ---' % (name, len(hits)))
    for k, v, f, c in hits[:25]:
        print('  %s [%s][%s] %s' % (k, v, f, c))
