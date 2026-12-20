# -*- coding: utf-8 -*-
"""yf97：卷首附錄序文 _REVIEW_new_53~55 逐項審計（只讀）。"""
import io
import json
import os
import re

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(B, '定稿', 'jieshu.jsonl')
rows = [json.loads(x) for x in io.open(P, encoding='utf-8') if x.strip()]
js = [r for r in rows if r['key'].startswith('JE-G01')]
FIELDS = ('source', 'display_source', 'translation')


def field_text(r, f):
    parts = [r.get(f) or '']
    parts.extend(s.get(f) or '' for s in (r.get('segments') or []))
    return '\n'.join(parts)


def ctx(text, m, width=36):
    a = max(0, m.start() - width)
    b = min(len(text), m.end() + width)
    return text[a:b].replace('\n', '⏎')


print('JE-G01 列數 %d' % len(js))
GROUPS = [
    ('錯字-成本', r'成本前面'),
    ('錯字-度寅', r'度寅'),
    ('錯字-棲惶', r'棲惶'),
    ('錯字-秘', r'示秘'),
    ('標籤', r'【疏文】'),
    ('標題', r'附錄：《四分律比丘含注戒本序》'),
    ('法術', r'法術'),
    ('召集大眾', r'召集大眾'),
    ('由致', r'由致'),
    ('白氎布', r'白氎布'),
    ('金杖分折', r'金杖分折'),
    ('各立部結', r'各立部結'),
    ('成務蒙然句', r'所成之事相與行持實務皆蒙昧不明'),
    ('誣濫', r'誣濫'),
    ('遮止與開許', r'遮止與開許'),
    ('私自', r'從未敢私自'),
    ('十二年一紀', r'十二年為一紀'),
    ('五嶽四瀆', r'五嶽四瀆'),
    ('興廢取捨', r'興廢取捨'),
    ('依情理會通', r'依情理會通'),
    ('生而知之', r'生而知之'),
    ('經文唯一卷', r'《含注戒本》的經文雖只是一卷'),
    ('三種持律', r'具備三種持律的功行'),
    ('普遍開列', r'普遍開列明白'),
    ('反問-寧開', r'寧開決正之心。'),
    ('反問-何俟', r'何俟繁辭。'),
    ('反問-豈直', r'亦將兼濟有緣，故'),
    ('標點-辨相句號', r'失於辨相。'),
    ('異體-甞', r'何甞'),
    ('異體-麤', r'麤知'),
    ('異體-輙', r'故輙'),
    ('底本出處', r'底本依 CBETA《卍續藏》X39n0714-E'),
    ('工程資訊', r'commit d65ce2b|標楷體 14pt'),
]
for name, pat in GROUPS:
    rx = re.compile(pat)
    hits = []
    for r in js:
        for f in FIELDS:
            text = field_text(r, f)
            for m in rx.finditer(text):
                hits.append((r['key'], f, ctx(text, m)))
    print('%-18s %3d' % (name, len(hits)))
    for key, f, c in hits[:2]:
        print('    %s [%s] %s' % (key, f, c))
