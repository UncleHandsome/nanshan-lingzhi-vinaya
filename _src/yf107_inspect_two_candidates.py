# -*- coding: utf-8 -*-
import io, json, os
B = r'C:\Users\lionc\OneDrive\桌面\XW\三大部'
for book, key in [('xingshichao', '532'), ('yeshu', '14a_卷三之三_0054')]:
    p = os.path.join(B, '定稿', book + '.jsonl')
    rows = [json.loads(x) for x in io.open(p, encoding='utf-8') if x.strip()]
    r = next(x for x in rows if x['key'] == key)
    print('\n===== %s %s =====' % (book, key))
    for f in ('source', 'display_source', 'translation'):
        print(f.upper() + ':', (r.get(f) or '')[:1600])
    for i, s in enumerate(r.get('segments') or []):
        for f in ('display_source', 'translation'):
            print('SEG%d %s:' % (i, f), (s.get(f) or '')[:900])
