# -*- coding: utf-8 -*-
"""檢查前幾輪 REVIEW 明確 deferred 的補註項在現行定稿的狀態。"""
import io, json, os
B = r'C:\Users\lionc\OneDrive\桌面\XW\三大部'
TARGETS = [
    ('jieshu', '02d_卷一上之二_0015'),
    ('jieshu', '01a_卷一之一_0017'),
    ('jieshu', '03a_卷一之三_0027'),
    ('jieshu', '03a_卷一之三_0036'),
    ('yeshu', '10a_卷二之四_0027'),
    ('yeshu', None),  # 18a_..._0030 handled below
    ('yeshu', None),  # 18b_..._0069 handled below
    ('yeshu', '09c_卷二下之二_0020'),
]
SUFFIX = [('yeshu', '18a_', '_0030'), ('yeshu', '18b_', '_0069')]

for book, key in TARGETS:
    if key is None:
        continue
    p = os.path.join(B, '定稿', book + '.jsonl')
    rows = [json.loads(x) for x in io.open(p, encoding='utf-8') if x.strip()]
    r = next((x for x in rows if x.get('key') == key), None)
    if not r:
        print('NOT FOUND', book, key)
        continue
    print('\n===== %s %s =====' % (book, key))
    print('TRANS:', (r.get('translation') or '')[:1500])
    for i, s in enumerate(r.get('segments') or []):
        t = s.get('translation') or ''
        if t:
            print('SEG%d:' % i, t[:900])

for book, pre, suf in SUFFIX:
    p = os.path.join(B, '定稿', book + '.jsonl')
    rows = [json.loads(x) for x in io.open(p, encoding='utf-8') if x.strip()]
    hits = [r for r in rows if (r.get('key') or '').startswith(pre) and (r.get('key') or '').endswith(suf)]
    for r in hits:
        print('\n===== %s %s =====' % (book, r['key']))
        print('TRANS:', (r.get('translation') or '')[:1500])

# 全域檢查幾個字面
for book, pat in [('jieshu', '鷲巢村'), ('zhichi', '2014 年'), ('zhichi', '世樺國際'), ('zhichi', '弘一律師題科')]:
    p = os.path.join(B, '定稿', book + '.jsonl')
    rows = [json.loads(x) for x in io.open(p, encoding='utf-8') if x.strip()]
    found = []
    for r in rows:
        blob = ' '.join([r.get('source') or '', r.get('display_source') or '', r.get('translation') or ''] +
                        [s.get('display_source') or '' for s in (r.get('segments') or [])] +
                        [s.get('translation') or '' for s in (r.get('segments') or [])])
        if pat in blob:
            found.append(r.get('key'))
    print('\nGLOBAL %s %s: %s' % (book, pat, found[:10]))
