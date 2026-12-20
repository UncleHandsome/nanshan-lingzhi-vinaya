# -*- coding: utf-8 -*-
"""yf66：業疏卷二 _REVIEW_new_31~33 源頭修正。"""
import io, json, os
from collections import Counter

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(B, '定稿', 'yeshu.jsonl')
rows = [json.loads(x) for x in io.open(P, encoding='utf-8') if x.strip()]
before = len(rows)

# ---------- 1. 刪除重複抽出的 g 列與重複篇題列 ----------
DROP = {
    '08a_卷二之二_0014-g94381',   # 互結反解夾註重複
    '08b_卷二之二_0016-g102753',  # 古師三小夾註重複
    '10b_卷二之四_0020-g132637',  # 三十五句夾註重複
    '07a_卷二之一_0002-g81372',   # 諸界結解篇第二重複卷題
}
rows = [r for r in rows if r['key'] not in DROP]
print('刪除重複列 %d' % (before - len(rows)))
idx = {r['key']: r for r in rows}

# ---------- 2. 全域顯示層清理 ----------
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
for old, new, name in [
    ('【記文夾註】', '', '記文夾註前綴'),
    ('〔疏文〕', '', '疏文冗餘標'),
    ('〔記文〕', '', '記文冗餘標'),
    ('潘汁', '䊩', '䊩'),
    ('結淨廚淨地', '結淨廚', '淨廚贅詞'),
]:
    for r in rows:
        changed[name] += apply_text(r, old, new)

# ---------- 3. p.10–11 夾註重複塊 ----------
r = idx.get('07a_卷二之一_0019')
if r:
    note = '〔以界寬廣，於中安居，容可避難〕'
    changed['以界寬廣重複'] += apply_text(r, note, '')

# ---------- 4. p.4 剩餘篇題改標卷題 ----------
r = idx.get('07a_卷二之一_0003')
if r:
    r['label'] = '卷題'
    for s in (r.get('segments') or []):
        if s.get('label') == '疏文':
            s['label'] = '卷題'
    changed['篇題標籤'] += 1

# ---------- 5. p.127 疏記混科重切 ----------
r = idx.get('09a_卷二之三_0000')
if r:
    src = r.get('source') or ''
    parts = [x.strip() for x in src.split('\n') if x.strip()]
    if len(parts) == 3:
        s1, s2, s3 = parts
        t1 = '第三大段，結解食界。義文分為二：初是義，義中又分二：結、護。'
        t2 = '第三「攝食界」的分科中，先分別義文；其次在義文中又分「結」與「護」：結有六門，兼含上面的義文；護有五門，只是義理上的解說。'
        t3 = '就結淨中，以六意分門：一、制意辨名；二、列數定體；三、分自他；四、院有周缺；五、法有作不；六、解結差別。'
        r['segments'] = [
            {'label': '疏文', 'source': s1, 'display_source': s1, 'translation': t1},
            {'label': '記文', 'source': s2, 'display_source': s2, 'translation': t2},
            {'label': '疏文', 'source': s3, 'display_source': s3, 'translation': t3},
        ]
        r['display_source'] = '\n'.join((s1, s2, s3))
        r['translation'] = '\n\n'.join((t1, t2, t3))
        changed['p127疏記重切'] += 1

# ---------- 寫回 ----------
with io.open(P, 'w', encoding='utf-8') as f:
    for r in rows:
        f.write(json.dumps(r, ensure_ascii=False) + '\n')

print('共 %d 列（原 %d）' % (len(rows), before))
print('修正統計：', dict(changed))
