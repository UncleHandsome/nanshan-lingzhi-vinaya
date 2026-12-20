# -*- coding: utf-8 -*-
"""yf54：jieshu 卷首目次區標籤語義統一（REVIEW batch_40 第二節）。

現況：卷首的底本說明、凡例、目錄、條目、No.714-A~E 全被標為「疏文」，
語義不符（疏文＝道宣《戒本疏》正文）。統一：
  - 書名／底本說明（0000~0002）→「說明」
  - 序文（No.714-A~E、凡例、目錄、條目、略條目）→「序文」
只改 label（列與 segments），不碰 source/translation/raw/chunk。

執行：python -X utf8 _src/yf54_fix_jieshu_labels_20261220.py
"""
import io, json, os, re

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(B, '定稿', 'jieshu.jsonl')
rows = [json.loads(x) for x in io.open(P, encoding='utf-8') if x.strip()]

# 說明類：書名、底本說明、系列說明
SHUOMING = {'00_卷首_0000', '00_卷首_0001', '00_卷首_0002'}

def want_label(r):
    k = r['key']
    if k in SHUOMING:
        return '說明'
    # No.714-E 序文正文（JE-G01-1~8）
    if re.match(r'^JE-G01-\d+$', k):
        return '序文'
    m = re.match(r'^00_卷首_(\d+)$', k)
    if not m:
        return None
    n = int(m.group(1))
    # 序文/凡例/目錄/條目/略條目/No.714-A~E：0003~0051
    if 3 <= n <= 51:
        return '序文'
    return None

n = 0
for r in rows:
    wl = want_label(r)
    if wl and r.get('label') != wl:
        r['label'] = wl
        for s in (r.get('segments') or []):
            s['label'] = wl
        n += 1
        print('  %s: 疏文 → %s' % (r['key'], wl))

with io.open(P, 'w', encoding='utf-8') as f:
    for r in rows:
        f.write(json.dumps(r, ensure_ascii=False) + '\n')
print('標籤統一 %d 列' % n)
