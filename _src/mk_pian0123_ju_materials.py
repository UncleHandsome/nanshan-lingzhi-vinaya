# -*- coding: utf-8 -*-
"""卷首～篇3 句級對位材料：以「鈔N-M」每一段為單位，把 CBETA 記文段落配上去。"""
import io
import json
import os

B = '.'
OUT = os.path.join(B, '行事鈔資持記_句級對位材料_卷首_第03篇_20261130')
XS = os.path.join(B, '定稿', 'xingshichao.jsonl')
CB = os.path.join(B, '定稿', 'zhichi_cbeta.jsonl')
PROMPT = '''## 提示詞（把本檔整份交給 AI，照下面做）

請把《資持記》記文（CBETA 段落 P）對到它所解釋的《行事鈔》鈔段：
本檔鈔文已按原書切段，每段代號如 `鈔114-1`、`鈔114-2`。

規則：
1. 鈔段照原書順序（鈔號、段號遞增），記文照 P 編號遞增，都不得回頭。
2. 每段記文放在它所解釋的鈔段之後；同時解釋多段鈔文時，填最後一段。
3. 一段 P 不可切、不可併；可以多段鈔對一段記，也可以一段鈔對多段記。
4. 篇首「釋○篇」記文放第一筆鈔段之前（填 ji_head）。
5. 每個鈔段與每個 P 段都必須正好出現一次。

只輸出 JSON（勿加 code fence）：
{"scope":"...","units":[{"chao":["114-1","114-2"],"ji":["P207","P208"]}],
 "ji_head":["P205"]}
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
    if not os.path.isdir(OUT):
        os.makedirs(OUT)
    readme = ['# 卷首～篇3 句級對位材料（鈔N-M × 記文 P）', '']
    for scope, ck, jk in SCOPES:
        lines = ['# %s 句級對位材料（鈔段 × CBETA 記文）' % scope, '', PROMPT, '---', '',
                 '## 一、鈔文（已切段，`鈔N-M`）', '']
        nseg = 0
        for k in ck:
            r = xs.get(str(k))
            if not r:
                continue
            segs = [s for s in (r.get('segments') or []) if (s.get('source') or '').strip()]
            if not segs:
                segs = [dict(source=r.get('source') or '',
                             translation=r.get('translation') or '')]
            for si, s in enumerate(segs, 1):
                nseg += 1
                lines += ['### 鈔%s-%d' % (k, si), '',
                          '【鈔文】' + (s.get('source') or '').strip(), '',
                          '白話：' + (s.get('translation') or '').strip(), '']
        lines += ['## 二、記文（CBETA 段落，待配對）', '']
        for k in jk:
            u = cb.get(str(k))
            if u:
                lines += ['### P%s' % k, '', '【記文】' + (u.get('source') or '').strip(), '']
        txt = '\n'.join(lines).rstrip() + '\n'
        fn = '%s_句級對位材料.md' % scope
        io.open(os.path.join(OUT, fn), 'w', encoding='utf-8', newline='\n').write(txt)
        readme += ['- %s：鈔段 %d、記文 %d → `%s`（%dKB）'
                   % (scope, nseg, len(jk), fn, len(txt) // 1024), '']
        print(scope, 'segs', nseg, 'P', len(jk), len(txt) // 1024, 'KB')
    io.open(os.path.join(OUT, 'README.md'), 'w', encoding='utf-8',
            newline='\n').write('\n'.join(readme))


if __name__ == '__main__':
    main()
