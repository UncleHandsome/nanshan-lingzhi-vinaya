# -*- coding: utf-8 -*-
"""補產：卷首 鈔6、鈔7 的翻譯材料（xz01／xz0101 皆缺）。"""
import io
import json
import os

B = '.'
D = os.path.join(B, '行事鈔資持記_翻譯材料_卷首_第03篇_20261129')
XS = os.path.join(B, '定稿', 'xingshichao.jsonl')
rows = {str(r['key']): r for r in
        (json.loads(l) for l in io.open(XS, encoding='utf-8') if l.strip())}
PROMPT = '''## 提示詞

翻成白話文　沒把握的地方去查母本經律與南山宗疏記
'''
out = ['# 卷首 鈔6–鈔7 重翻材料（補漏）', '', PROMPT, '---', '']
for k in ('6', '7'):
    src = (rows[k].get('display_source') or rows[k].get('source') or '').strip()
    out += ['## 鈔%s' % k, '', '【鈔文】' + src, '']
p = os.path.join(D, 'xz01_補_鈔6-7_翻譯材料.txt')
io.open(p, 'w', encoding='utf-8', newline='\n').write('\n'.join(out).rstrip() + '\n')
print('wrote', p)

# 清掉不再需要的舊補審檔
for fn in ('xz01_補審_14.txt', 'xz01_補審_19.txt'):
    q = os.path.join(D, fn)
    if os.path.isfile(q):
        os.remove(q)
        print('removed', fn)
