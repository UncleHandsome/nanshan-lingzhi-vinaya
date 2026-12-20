# -*- coding: utf-8 -*-
"""yf31：修正《四分律含注戒本疏行宗記》(jieshu) 的卷別 vol 欄位。

問題：
- 卷首資料（raw < 4860）被標成 vol=卷一，只有 8 列 JE-G01 沒標 vol 才落進「卷首」，
  所以 Word/PDF 的卷首檔只剩一點點。
- yf19/yf20 補漏列沿用 key 前綴 00_卷首_0001-g<raw>，但 vol 複製成卷一；
  其實這些列分布在卷一～四，被錯放進卷一。

修正：只改 vol 欄位，不改 source / translation / segments / raw_start / raw_end。
卷界以底本 raw 座標判定（卷題所在位置）：
  卷首 <4860；卷一 4860–95428；卷二 95429–196643；卷三 196644–304669；卷四 ≥304670。
"""
import io
import json
import os
import re
import shutil

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(B, '定稿', 'jieshu.jsonl')
BK = os.path.join(B, '定稿', '_舊_jieshu_before_yf31_20261220.jsonl')
BOUNDS = [4860, 95429, 196644, 304670]
VOLS = ['卷首', '卷一', '卷二', '卷三', '卷四']
HAN = re.compile(r'[\u4e00-\u9fff]')
han = lambda s: ''.join(HAN.findall(s or ''))


def vol_of(raw_start):
    for i, b in enumerate(BOUNDS):
        if raw_start < b:
            return VOLS[i]
    return '卷四'


if not os.path.exists(BK):
    shutil.copy2(P, BK)
rows = [json.loads(x) for x in io.open(P, encoding='utf-8') if x.strip()]
before = [r.get('vol') or '' for r in rows]
changed = []
for r in rows:
    want = vol_of(r['raw_start'])
    if (r.get('vol') or '') != want:
        changed.append((r['key'], r['raw_start'], r.get('vol') or '', want))
        r['vol'] = want

# 驗證：原文、譯文、座標、順序完全不變
old = [json.loads(x) for x in io.open(BK, encoding='utf-8') if x.strip()]
assert len(old) == len(rows)
for a, b in zip(old, rows):
    for k in ('key', 'source', 'translation', 'raw_start', 'raw_end', 'chunk', 'label'):
        assert a.get(k) == b.get(k), (a['key'], k)
    assert han(a['source']) == han(b['source'])
base = han(io.open(os.path.join(B, 'TXT_句讀校定', 'jieshu.txt'), encoding='utf-8').read())
for r in rows:
    assert han(r['source']) == base[r['raw_start']:r['raw_end']], r['key']
for i in range(1, len(rows)):
    assert rows[i]['raw_start'] >= rows[i - 1]['raw_end'], rows[i]['key']

with io.open(P, 'w', encoding='utf-8', newline='\n') as f:
    for r in rows:
        f.write(json.dumps(r, ensure_ascii=False) + '\n')

from collections import Counter
print('changed', len(changed), Counter((a, b) for _, _, a, b in changed))
print('vol counts', Counter(r['vol'] for r in rows))
print('jieshu ok', len(rows))
