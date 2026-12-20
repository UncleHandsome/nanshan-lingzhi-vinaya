# -*- coding: utf-8 -*-
"""yf95：守門攔出的戒疏其他卷內部段落 ID 一併清除（只改顯示／譯文）。"""
import io
import json
import os

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(B, '定稿', 'jieshu.jsonl')
rows = [json.loads(x) for x in io.open(P, encoding='utf-8') if x.strip()]
idx = {r['key']: i for i, r in enumerate(rows)}
SAFE = ('display_source', 'translation')
changes = []


def apply_key(key, old, new):
    n = 0
    r = rows[idx[key]]
    for f in SAFE:
        v = r.get(f) or ''
        if old in v:
            r[f] = v.replace(old, new)
            n += 1
    for s in (r.get('segments') or []):
        for f in SAFE:
            v = s.get(f) or ''
            if old in v:
                s[f] = v.replace(old, new)
                n += 1
    return n


for key, old, new in [
    ('04c_卷一下之二_0014', '下文（04c_0018起）展開辯難與破斥之後', '下文展開辯難與破斥之後'),
    ('11b_卷三上之二_0052', '併入下一段（0053）', '併入下一段'),
    ('15a_卷三下之三_0051', '（即前文 0045「僧以下鉢白二與」', '（即前文「僧以下鉢白二與」'),
    ('15d_卷三下之三_0063', '前面（第 0047 條）列舉', '前面列舉'),
    ('15d_卷三下之三_0076', '上文 0072「若許僧」', '上文「若許僧」'),
]:
    n = apply_key(key, old, new)
    changes.append('%s %d 處' % (key, n))

with io.open(P, 'w', encoding='utf-8', newline='\n') as f:
    for r in rows:
        f.write(json.dumps(r, ensure_ascii=False, sort_keys=False) + '\n')

print('戒疏其他卷內部 ID 清除完成')
for c in changes:
    print('  -', c)
