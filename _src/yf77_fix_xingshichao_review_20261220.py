# -*- coding: utf-8 -*-
"""yf77：行事鈔卷上 _REVIEW_new_42~44 源頭修正。"""
import io
import json
import os
import re
from collections import Counter

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(B, '定稿', 'xingshichao.jsonl')
rows = [json.loads(x) for x in io.open(P, encoding='utf-8') if x.strip()]
before = len(rows)

# ---------- 1. 刪除來源檔名外洩的重複篇題列 ----------
FNAME = re.compile(r'^\d+\s+\S+篇（[上中下][一二三四]）$')
drop = [r['key'] for r in rows if FNAME.match((r.get('source') or '').strip())]
rows = [r for r in rows if r['key'] not in set(drop)]
print('刪除來源檔名重複篇題列 %d：%s' % (len(drop), ','.join(drop)))
idx = {r['key']: r for r in rows}

# ---------- 2. 通用替換（行事鈔 source 不受底本座標保護，故一并改） ----------
def apply_text(r, old, new, fields=('source', 'display_source', 'translation')):
    n = 0
    for f in fields:
        v = r.get(f) or ''
        if old in v:
            r[f] = v.replace(old, new)
            n += 1
    for s in (r.get('segments') or []):
        for f in fields:
            v = s.get(f) or ''
            if old in v:
                s[f] = v.replace(old, new)
                n += 1
    return n

changed = Counter()
FIXES = [
    ('362', '彌搏', '彌博', '彌搏→彌博'),
    ('362', '（「搏」通「博」，廣大之意）', '（「博」，廣大之意）', '彌博註'),
    ('39', '沙彌尼三位女眾', '沙彌尼三類女眾', '三類女眾'),
    ('298', '七盤陀', '七槃陀', '七盤陀統一'),
    ('70', '建立起嚴整周密的綱紀法則；',
     '建立起嚴整周密的綱紀法則（按：《大正藏》原作「網致」，古記多作「綱致」，譯文從義。）；',
     '網致按語'),
    ('72', '全都詳細載錄在智首大師的《大疏》之中',
     '全都詳載於智首大師的《大疏》之中', '載錄→詳載於'),
    ('446', '（「成辨」之「辨」通「辦」）', '（原文作「成辨」，「辨」通「辦」。）', '成辨註'),
    ('287', '所以在此大略畫出圖樣來說明，後面再依照這張圖來示範如何唱相，讓初學者能夠消除迷惑。',
     '所以在此大略畫出圖樣來說明，後面再依照這張圖來示範如何唱相，讓初學者能夠消除迷惑。（原書此處附有〈結界圖〉，本對照本未附圖；讀者請依下列三重界標與唱相文字對照。）',
     '結界圖缺圖註'),
    (None, '標宗顯德篇第一〔初出宗體，後引文成德。〕\n標宗顯德篇第一〔初出宗體，後引文成德。〕',
     '標宗顯德篇第一〔初出宗體，後引文成德。〕', '重複小注'),
]
for key, old, new, name in FIXES:
    if key is None:
        for r in rows:
            changed[name] += apply_text(r, old, new)
    else:
        r = idx.get(key)
        if not r:
            print('MISSING %s (%s)' % (key, name))
            continue
        n = apply_text(r, old, new)
        changed[name] += n
        if n == 0:
            print('NO-HIT %s (%s)' % (key, name))

# ---------- 3. 補卷上卷終題記（附於卷上末列，避免破壞 raw 單調） ----------
r = idx.get('532')
if r:
    src_suffix = '\n四分律刪繁補闕行事鈔卷上四終'
    tr_suffix = '\n\n《四分律刪繁補闕行事鈔》卷上之四終。'
    if '卷上四終' not in (r.get('source') or ''):
        r['source'] = (r.get('source') or '') + src_suffix
        r['display_source'] = (r.get('display_source') or '') + src_suffix
        r['translation'] = (r.get('translation') or '') + tr_suffix
        segs = r.get('segments') or []
        if segs:
            segs[-1]['source'] = (segs[-1].get('source') or '') + src_suffix
            segs[-1]['display_source'] = (segs[-1].get('display_source') or '') + src_suffix
            segs[-1]['translation'] = (segs[-1].get('translation') or '') + tr_suffix
        changed['卷終題記'] += 1
else:
    print('MISSING 532 (卷終題記)')

with io.open(P, 'w', encoding='utf-8') as f:
    for r in rows:
        f.write(json.dumps(r, ensure_ascii=False) + '\n')

print('共 %d 列（原 %d）' % (len(rows), before))
print('修正統計：', dict(changed))
