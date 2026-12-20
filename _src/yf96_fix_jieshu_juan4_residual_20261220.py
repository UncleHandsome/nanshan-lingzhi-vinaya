# -*- coding: utf-8 -*-
"""yf96：戒疏卷四修正後審計殘留（星號收尾、短列白話標籤與重複原文）。"""
import io
import json
import os

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(B, '定稿', 'jieshu.jsonl')
rows = [json.loads(x) for x in io.open(P, encoding='utf-8') if x.strip()]
idx = {r['key']: i for i, r in enumerate(rows)}
SAFE = ('display_source', 'translation')
changes = []


def apply_key(key, pairs):
    n = 0
    r = rows[idx[key]]
    for f in SAFE:
        v = r.get(f) or ''
        for old, new in pairs:
            if old in v:
                v = v.replace(old, new)
                n += 1
        r[f] = v
    for s in (r.get('segments') or []):
        v = s.get('translation') or ''
        for old, new in pairs:
            if old in v:
                v = v.replace(old, new)
                n += 1
        s['translation'] = v
    return n


n = apply_key('21b_卷四下之三_0053', [('〕*', '）')])
changes.append('21b_0053 星號按語收尾 %d 處' % n)

n = apply_key('18b_卷四上之三_0059', [
    ('論犯三緣：一、是四藥；二、輒自取；三、食咽犯。\n白話： ', ''),
    ('白話： ', ''),
])
changes.append('18b_0059 重複原文／白話標籤 %d 處' % n)

n = apply_key('18b_卷四上之三_0062', [
    ('若比丘，不受。\n白話： ', ''),
    ('白話： ', ''),
])
changes.append('18b_0062 重複原文／白話標籤 %d 處' % n)

n = apply_key('18b_卷四上之三_0066', [
    ('著口中。\n白話： ', ''),
    ('白話： ', ''),
])
changes.append('18b_0066 重複原文／白話標籤 %d 處' % n)

n = apply_key('18c_卷四上之三_0007', [
    ('四十、索美食戒。\n白話： ', ''),
    ('白話： ', ''),
])
changes.append('18c_0007 重複原文／白話標籤 %d 處' % n)

with io.open(P, 'w', encoding='utf-8', newline='\n') as f:
    for r in rows:
        f.write(json.dumps(r, ensure_ascii=False, sort_keys=False) + '\n')

print('戒疏卷四殘留修正完成')
for c in changes:
    print('  -', c)
