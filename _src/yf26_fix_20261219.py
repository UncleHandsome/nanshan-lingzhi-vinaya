# -*- coding: utf-8 -*-
"""yf26：#28 待核按語定論化（本地原典核對）。"""
import io, json, os, shutil
B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
p = os.path.join(B, '定稿', 'jieshu.jsonl')
bk = os.path.join(B, '定稿', '_舊_jieshu_before_yf26_20261219.jsonl')
if not os.path.exists(bk):
    shutil.copy2(p, bk)
rows = [json.loads(x) for x in io.open(p, encoding='utf-8') if x.strip()]
OLD = '（《行事鈔》引文待核原藏）'
NEW = '（本地《四分律刪繁補闕行事鈔》兩處引《四分律》佉闍尼食均作「枝、葉、華、果、細末磨食」，未見「油食」；「油食」實見於《四分律含注戒本》此戒文）'
n = 0
for r in rows:
    if r['key'] != '18c_卷四上之三_0025':
        continue
    for s in r['segments']:
        if OLD in s.get('translation', ''):
            s['translation'] = s['translation'].replace(OLD, NEW)
            n += 1
    r['translation'] = ''.join(s.get('translation', '') for s in r['segments'])
assert n == 1, n
with io.open(p, 'w', encoding='utf-8', newline='\n') as f:
    for r in rows:
        f.write(json.dumps(r, ensure_ascii=False) + '\n')
print('yf26 done', n)
