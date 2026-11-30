# -*- coding: utf-8 -*-
"""修正 zhichi unit141（新版 key 6141）譯文尾端誤植的「P146＋P146 譯文」整塊。"""
import io
import json
import re

MARK = '\n\nP146\n\n'


def fix_list(path, keyfield, k):
    rows = [json.loads(l) for l in io.open(path, encoding='utf-8') if l.strip()]
    n = 0
    for r in rows:
        if str(r.get(keyfield)) != k:
            continue
        t = r.get('translation') or ''
        i = t.find(MARK)
        if i < 0:
            continue
        r['translation'] = t[:i].rstrip()
        for seg in (r.get('segments') or []):
            st = seg.get('translation') or ''
            j = st.find(MARK)
            if j >= 0:
                seg['translation'] = st[:j].rstrip()
        n += 1
    io.open(path, 'w', encoding='utf-8', newline='\n').write(
        '\n'.join(json.dumps(r, ensure_ascii=False) for r in rows) + '\n')
    return n


print('zhichi_cbeta unit141:', fix_list('定稿/zhichi_cbeta.jsonl', 'key', '141'))
print('zhichi row6141:', fix_list('定稿/zhichi.jsonl', 'key', '6141'))

# 全域掃描殘留（行首 P 編號標記）
pat = re.compile(r'(?m)^P\d+$')
for p in ('定稿/zhichi_cbeta.jsonl', '定稿/zhichi.jsonl', '定稿/xingshichao.jsonl'):
    hits = []
    for l in io.open(p, encoding='utf-8'):
        if not l.strip():
            continue
        r = json.loads(l)
        for f in ('translation', 'source', 'display_source'):
            if pat.search(r.get(f) or ''):
                hits.append((str(r.get('key')), f))
    print(p, '殘留行首P編號:', len(hits), hits[:10])
