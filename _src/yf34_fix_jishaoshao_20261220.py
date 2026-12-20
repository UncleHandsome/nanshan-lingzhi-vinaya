# -*- coding: utf-8 -*-
"""yf34：把合編源頭「季少」統一改為「年少」，並清掉連帶的冗餘校注。"""
import io, json, os, shutil
B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
p = os.path.join(B, '定稿', 'xingshichao.jsonl')
bk = os.path.join(B, '定稿', '_舊_xingshichao_before_yf34_20261220.jsonl')
if not os.path.exists(bk): shutil.copy2(p, bk)
rows = [json.loads(x) for x in io.open(p, encoding='utf-8') if x.strip()]
n = 0
for r in rows:
    for f in ('source', 'display_source', 'translation'):
        if '季少' in (r.get(f) or ''):
            r[f] = r[f].replace('季少', '年少'); n += 1
    for s in (r.get('segments') or []):
        for f in ('source', 'display_source', 'translation'):
            if '季少' in (s.get(f) or ''):
                s[f] = s[f].replace('季少', '年少'); n += 1
    t = r.get('translation') or ''
    t2 = t.replace('稱作「年少」（原文作「年少」）', '稱作「年少」')
    t2 = t2.replace('依然稱他為「年少」（年少）', '依然稱他為「年少」')
    if t2 != t:
        r['translation'] = t2; n += 1
        for s in (r.get('segments') or []):
            st = s.get('translation') or ''
            s['translation'] = st.replace('稱作「年少」（原文作「年少」）', '稱作「年少」').replace('依然稱他為「年少」（年少）', '依然稱他為「年少」')
with io.open(p, 'w', encoding='utf-8', newline='\n') as f:
    for r in rows: f.write(json.dumps(r, ensure_ascii=False) + '\n')
print('yf34 done', n)
