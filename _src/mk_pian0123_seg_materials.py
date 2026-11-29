# -*- coding: utf-8 -*-
"""卷首～篇3：鈔白話切段＋記文重編材料（用舊版切分當段界）。"""
import io
import json
import os
import re

B = '.'
OUT = os.path.join(B, '行事鈔資持記_切段重編材料_卷首_第03篇_20261130')
XS = os.path.join(B, '定稿', 'xingshichao.jsonl')
CB = os.path.join(B, '定稿', 'zhichi_cbeta.jsonl')
TR01 = os.path.join(B, '行事鈔資持記_翻譯材料_卷首_第03篇_20261129',
                    'xz01_卷首篇1_合併定稿候選.jsonl')
XZ = os.path.join(B, '行事鈔資持記_翻譯材料_卷首_第03篇_20261129', 'xz233.txt')
PROMPT = '''## 提示詞（把本檔整份交給 AI，照下面做）

任務有兩步：

一、切段：下面每筆鈔文都附「新白話全文」與「舊切段（原文）」。請把新白話
    依舊切段的數目與文意邊界切成同段數，每段白話對應一個舊切段；不得增刪
    或改寫義理，只調整切分點。
二、編記文：把「二、記文」的每個 CBETA 段落（P）編到它所解釋的鈔段之後
    （可多段）；卷首序文、釋篇名者放在該篇第一筆鈔文前。以文意為準，
    P 段不可切、不可併、不可漏。

只輸出一個 JSON（勿加 code fence）：
{"scope":"...","chao":[{"key":"114","segs":["白話段1","白話段2"],"ji":["P207","P208"]}],
 "ji_head":["P146"],"ji_orphan":[]}
- chao[i].segs 數＝該鈔文舊切段數。
- chao[i].ji＝接在這筆鈔文後的記文 P 編號。
- 每段 P 都要出現一次（ji 或 ji_head 或 ji_orphan）。
'''
SCOPES = [
    ('卷首', list(range(1, 95)), list(range(1, 146))),
    ('第01篇', list(range(95, 111)) + ['GAP01-%d' % i for i in range(1, 20)],
     list(range(146, 205))),
    ('第02篇', list(range(111, 138)) + ['GAP02'], list(range(205, 261))),
    ('第03篇', list(range(138, 180)), list(range(261, 322))),
]


def load(p):
    return [json.loads(l) for l in io.open(p, encoding='utf-8') if l.strip()]


def main():
    xs = {str(r['key']): r for r in load(XS)}
    cb = {str(u['key']): u for u in load(CB)}
    tr = {}
    for r in load(TR01):
        k = str(r['key'])
        tr[k if k.startswith('P') or k.startswith('鈔') else k] = r['translation']
    # xz233（鈔111-179 / P205-321）補齊
    t = io.open(XZ, encoding='utf-8').read()
    for m in re.finditer(r'^## (\S+)\s*$\n\n(.*?)(?=\n\n## |\Z)', t, re.M | re.S):
        k = m.group(1).strip()
        body = re.sub(r'^\*\*補註\*\*[\s\S]*$', '', m.group(2), flags=re.M)
        body = re.sub(r'^\s*【(?:鈔文|記文)】\s*', '', body).strip()
        tr.setdefault(k, body)
    if not os.path.isdir(OUT):
        os.makedirs(OUT)
    readme = ['# 卷首～篇3 鈔白話切段＋記文重編材料', '']
    for scope, ck, jk in SCOPES:
        lines = ['# %s 鈔白話切段＋記文重編材料' % scope, '', PROMPT, '---', '',
                 '## 一、鈔文（新白話，待切段）', '']
        n_seg = 0
        for k in ck:
            key = str(k)
            r = xs.get(key)
            if not r:
                continue
            segs = [s.get('source') or '' for s in (r.get('segments') or [])]
            segs = [s for s in segs if s.strip()] or [r.get('source') or '']
            n_seg += len(segs)
            lines += ['### 鈔%s（舊切 %d 段）' % (key, len(segs)), '']
            for i, s in enumerate(segs, 1):
                lines += ['（舊段%d原文）%s' % (i, s.strip()), '']
            lines += ['新白話全文：' + (tr.get('鈔' + key) or '（缺）'), '']
        lines += ['## 二、記文（CBETA 段落，待重編）', '']
        for k in jk:
            u = cb.get(str(k))
            if not u:
                continue
            lines += ['### P%s' % k, '', '【記文】' + (u.get('source') or '').strip(), '',
                      '新白話：' + (tr.get('P' + str(k)) or '（缺）'), '']
        txt = '\n'.join(lines).rstrip() + '\n'
        fn = '%s_切段重編材料.md' % scope
        io.open(os.path.join(OUT, fn), 'w', encoding='utf-8', newline='\n').write(txt)
        readme += ['- %s：鈔 %d 筆（舊切共 %d 段）、記 %d 段 → `%s`（%dKB）'
                   % (scope, len(ck), n_seg, len(jk), fn, len(txt) // 1024), '']
        print(scope, len(ck), n_seg, len(jk), len(txt) // 1024, 'KB')
    io.open(os.path.join(OUT, 'README.md'), 'w', encoding='utf-8',
            newline='\n').write('\n'.join(readme))


if __name__ == '__main__':
    main()
