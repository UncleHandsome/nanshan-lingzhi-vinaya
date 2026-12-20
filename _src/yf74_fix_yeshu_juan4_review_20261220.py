# -*- coding: utf-8 -*-
"""yf74：業疏卷四 _REVIEW_new_38~41 源頭修正。"""
import io
import json
import os
import re
from collections import Counter

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(B, '定稿', 'yeshu.jsonl')
rows = [json.loads(x) for x in io.open(P, encoding='utf-8') if x.strip()]
before = len(rows)

# ---------- 1. 刪除重複列、誤標列與卷尾誤倒的《隨機羯磨》全文 ----------
DROP_EXACT = {
    '18b_卷四之一_0002-g256631',   # 受前受後夾註重複
    '18b_卷四之一_0049-g261833',   # 尼師壇夾註重複
    '20a_卷四之三_0023-g280751',   # 閏四月夾註重複
    '20b_卷四之三_0015-g287732',   # 二界可解夾註重複
    '21a_卷四之四_0048',           # 自恣篇第七重複卷題，誤標序文
}
TAIL_PREFIX = '22b_卷四之五_0080-'


def is_tail_appendix(key):
    m = re.match(r'^22b_卷四之五_0080-(\d+)$', key)
    return bool(m and int(m.group(1)) >= 8)


drop = set(r['key'] for r in rows if r['key'] in DROP_EXACT or is_tail_appendix(r['key']))
rows = [r for r in rows if r['key'] not in drop]
print('刪除列 %d（精確 %d＋卷尾附錄 %d）' % (
    len(drop), sum(1 for k in drop if k in DROP_EXACT),
    sum(1 for k in drop if is_tail_appendix(k))))
idx = {r['key']: r for r in rows}

# ---------- 2. 顯示層／譯文通用替換 ----------
def apply_text(r, old, new, fields=('display_source', 'translation')):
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
    (None, '《薩婆多論》〔《薩婆多論》〕說：', '《薩婆多論》說：', '重複書名括注-1', ('translation',)),
    (None, '《薩婆多論》（《薩婆多論》）說：', '《薩婆多論》說：', '重複書名括注-2', ('translation',)),
    ('22b_卷四之五_0080-1',
     '於沁州〔底本誤作「泌部」，係「沁部」之訛〕所屬綿上縣鸞巢村',
     '於沁州〔底本誤作「泌部」，係「沁部」之訛；沁部即沁州部〕所屬綿上縣鸞巢村',
     '沁部即沁州部', ('translation',)),
    ('18b_卷四之一_0069',
     '下一科中，于闐就是高昌，鄰近中國，與月支等地都只是蕃邦罷了。「有信當寄」',
     '下一科中，元照說「于闐就是高昌，鄰近中國，與月支等地都只是蕃邦罷了」（按：于闐在今和田、高昌在今吐魯番，非同一地；此處疑為元照地名混淆）。「有信當寄」',
     '于闐高昌按語', ('translation',)),
    ('18a_卷四之一_0034',
     '榮祿既然無法施予，用什麼來表彰他的德行呢？',
     '榮祿既然無法施予，用什麼來表彰他的德行呢？（按：底本「榮祿匪傾」，《梁高僧傳》卷九作「榮祿匪及」，《太平廣記》作「榮祿匪頒」，疑「傾」為「及／頒」之訛。）',
     '榮祿匪傾按語', ('translation',)),
    ('21b_卷四之四_0049',
     '【羯磨文】五時僧得施法', '【羯磨文】五、時僧得施法', '五時僧得施法', ('display_source',)),
    ('21b_卷四之四_0050',
     '【羯磨文】六非時僧得施法', '【羯磨文】六、非時僧得施法', '六非時僧得施法', ('display_source',)),
]
for key, old, new, name, fields in FIXES:
    if key is None:
        for r in rows:
            changed[name] += apply_text(r, old, new, fields)
    else:
        r = idx.get(key)
        if not r:
            print('MISSING %s (%s)' % (key, name))
            continue
        n = apply_text(r, old, new, fields)
        changed[name] += n
        if n == 0:
            print('NO-HIT %s (%s)' % (key, name))

# ---------- 寫回 ----------
with io.open(P, 'w', encoding='utf-8') as f:
    for r in rows:
        f.write(json.dumps(r, ensure_ascii=False) + '\n')

print('共 %d 列（原 %d）' % (len(rows), before))
print('修正統計：', dict(changed))
