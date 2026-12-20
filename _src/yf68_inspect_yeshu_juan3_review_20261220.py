# -*- coding: utf-8 -*-
"""yf68：列印業疏卷三 REVIEW 待判列的原文／譯文上下文（只讀）。"""
import io
import json
import os

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(B, '定稿', 'yeshu.jsonl')
rows = [json.loads(x) for x in io.open(P, encoding='utf-8') if x.strip()]
idx = {r['key']: r for r in rows}

KEYS = [
    '15b_卷三之四_0003', '21a_卷四之四_0016',
    '12b_卷三之一_0022-g163404', '12a_卷三之一_0027-g156763',
    '14a_卷三之三_0041-g184414', '14b_卷三之三_0045-g190563',
    '16a_卷三之五_0023-g215783', '12a_卷三之一_0020',
    '15a_卷三之四_0040', '17a_卷三之六_0000', '17b_卷三之六_0084',
    '17b_卷三之六_0096', '17b_卷三之六_0092', '17b_卷三之六_0095',
    '14b_卷三之三_0026', '16a_卷三之五_0016-6', '16a_卷三之五_0015',
    '16a_卷三之五_0000', '12b_卷三之一_0029', '17b_卷三之六_0016',
]

print('=== 指定列完整欄位 ===')
for key in KEYS:
    r = idx.get(key)
    if not r:
        print('\n### MISSING %s' % key)
        continue
    print('\n### %s | vol=%s chunk=%s label=%s raw=%s-%s' % (
        key, r.get('vol'), r.get('chunk'), r.get('label'), r.get('raw_start'), r.get('raw_end')))
    for f in ('source', 'display_source', 'translation'):
        v = r.get(f) or ''
        print('[%s] %s' % (f, v[:1800].replace('\n', '⏎') + ('…' if len(v) > 1800 else '')))
    for i, s in enumerate(r.get('segments') or []):
        print('[seg%d %s]' % (i, s.get('label')))
        for f in ('source', 'display_source', 'translation'):
            v = s.get(f) or ''
            print('  %s: %s' % (f, v[:700].replace('\n', '⏎') + ('…' if len(v) > 700 else '')))

TERMS = [
    '答文是約束', '上午七至九點的辰時', '她就不再是比丘', '成為比丘',
    '成比丘尼', '成比丘法', '水不溷月', '戒為無上菩提本', '小機昧己',
    '本宗的宗旨', '設定期限', '離衣為二',
]
print('\n=== 指定片語命中 ===')
for term in TERMS:
    hits = []
    for r in rows:
        for f in ('display_source', 'translation'):
            v = r.get(f) or ''
            if term in v:
                p = v.index(term)
                hits.append((r['key'], f, v[max(0, p - 90):p + len(term) + 160].replace('\n', '⏎')))
    print('\n[%s] %d' % (term, len(hits)))
    for key, f, c in hits[:8]:
        print('  %s [%s] %s' % (key, f, c))
