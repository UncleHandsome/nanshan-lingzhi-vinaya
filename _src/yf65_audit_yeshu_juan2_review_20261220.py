# -*- coding: utf-8 -*-
"""yf65：盤點 _REVIEW_new_31~33（業疏卷二）對現行定稿的命中。"""
import io, json, os, re
from collections import Counter

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(B, '定稿', 'yeshu.jsonl')
rows = [json.loads(x) for x in io.open(P, encoding='utf-8') if x.strip()]

def vals(r):
    out = [('display_source', r.get('display_source') or ''),
           ('translation', r.get('translation') or '')]
    for i, s in enumerate(r.get('segments') or []):
        out.append(('seg%d.dsp' % i, s.get('display_source') or ''))
        out.append(('seg%d.tr' % i, s.get('translation') or ''))
    return out

STRUCT = [
    ('雙重羯磨文', r'【羯磨文】\s*【羯磨文】'),
    ('疏文冗余', r'【疏文】\s*〔疏文〕|〔疏文〕'),
    ('記文冗余', r'【記文】\s*〔記文〕|〔記文〕'),
    ('記文夾註雙標', r'【記文】\s*【記文夾註】|【記文夾註】'),
    ('以界寬廣重複', r'以界寬廣，於中安居'),
    ('互結反解重複', r'此上二種但明互結|此上二種，但明互結'),
    ('古師三小重複', r'講者但云古師三小立相濫矣'),
    ('三十五句重複', r'已上三十五句每句一種|已上三十五句，每句一種'),
    ('p127混科', r'第三、攝食界分科中|就結淨中，六意分門'),
    ('篇題重複', r'諸界結解篇第二[\s\S]{0,200}諸界結解篇第二'),
]

WORDS = [
    '昆尼母', '拓迦羅', '播汁', '潘汁', '狂駿', '馬噉', '鮑', '召字以為唱',
    '正作譌', '偶角', '四偶', '婁蟻', '渺入', '脩廷', '惹林', '齊齊之訓',
    '塞裙', '刪闇夜', '己前', '己後', '誠耳識', '今後來者', '不定潤狹',
    '銜綫', '綫，謂馬韁', '姪', '結淨廚淨地', '蒙欺罔', '佛陀所制的戒法明顯了',
]

print('=== 業疏卷二 REVIEW 命中（列數 %d）===' % len(rows))
for name, pat in STRUCT:
    hits = []
    rx = re.compile(pat)
    for r in rows:
        for f, v in vals(r):
            if rx.search(v):
                hits.append((r['key'], f, v[:150].replace('\n', ' / ')))
                break
    print('%-14s : %d 列' % (name, len(hits)))
    for h in hits[:5]:
        print('   %s [%s] %s' % h)

for pat in WORDS:
    hits = []
    for r in rows:
        for f, v in vals(r):
            if pat in v:
                a = max(0, v.index(pat) - 35); b = min(len(v), v.index(pat) + len(pat) + 45)
                hits.append((r['key'], f, v[a:b].replace('\n', ' / ')))
                break
    print('%-18s : %d 列' % (pat, len(hits)))
    for h in hits[:4]:
        print('   %s [%s] …%s…' % h)

print('\n=== 卷二之五 chunk 列 ===')
g5 = [r for r in rows if r.get('chunk') == '卷二之五']
print('共', len(g5))
for r in g5[:8]:
    print(r['key'], '|', r.get('vol'), '|', r.get('label'), '|', (r.get('display_source') or '')[:80].replace('\n', ' / '))

print('\n=== 篇題相關列 ===')
for r in rows:
    if '諸界結解篇第二' in (r.get('display_source') or '') or '諸戒受法篇第三' in (r.get('display_source') or ''):
        print(r['key'], '|', r.get('chunk'), '|', r.get('label'), '|', (r.get('display_source') or '')[:140].replace('\n', ' / '))
