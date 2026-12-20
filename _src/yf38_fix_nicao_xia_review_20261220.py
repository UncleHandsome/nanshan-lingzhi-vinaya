# -*- coding: utf-8 -*-
"""yf38：尼鈔卷下三輪 REVIEW 源頭修正（只改定稿，不產生交付物）。

現行定稿已修好绝大多数錯誤；本輪只處理仍存在的結構標記、錯字、引號與譯文。
"""
import io, json, os, shutil
B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ALL_REPL = [
    ('第三、一人法者。', ''),
    ('塗跣', '徒跣'),
    ('修齊', '修齋'),
    ('《增一》云：有設供者，手執香鑪而白時至，佛言：「香為佛使，故須之也。」',
     '《增一》云：「有設供者，手執香鑪而白時至，佛言：『香為佛使，故須之也。』」'),
]
TR_REPL = [
    ('蓄存使用人的頭髮', '蓄存、使用他人的頭髮'),
    ('編號724-B：跋《比丘尼鈔》後',
     '附錄：跋《比丘尼鈔》後（按：此後原典尚有貞觀十九年迴向偈及弘安辛巳年親緣比丘尼刻跋，此處從略。）'),
]
p = os.path.join(B, '定稿', 'nicao.jsonl')
bk = os.path.join(B, '定稿', '_舊_nicao_before_yf38_20261220.jsonl')
if not os.path.exists(bk): shutil.copy2(p, bk)
rows = [json.loads(x) for x in io.open(p, encoding='utf-8') if x.strip()]
n = 0
for r in rows:
    for f in ('source', 'display_source', 'translation'):
        v = r.get(f) or ''
        for old, new in ALL_REPL:
            if old in v: r[f] = v.replace(old, new); n += 1; v = r[f]
    for s in (r.get('segments') or []):
        for f in ('source', 'display_source', 'translation'):
            v = s.get(f) or ''
            for old, new in ALL_REPL:
                if old in v: s[f] = v.replace(old, new); n += 1; v = s[f]
    t = r.get('translation') or ''
    for old, new in TR_REPL:
        if old in t: r['translation'] = t.replace(old, new); n += 1; t = r['translation']
    for s in (r.get('segments') or []):
        st = s.get('translation') or ''
        for old, new in TR_REPL:
            if old in st: s['translation'] = st.replace(old, new); n += 1; st = s['translation']
with io.open(p, 'w', encoding='utf-8', newline='\n') as f:
    for r in rows: f.write(json.dumps(r, ensure_ascii=False) + '\n')
print('nicao', n)
print('yf38 done')
