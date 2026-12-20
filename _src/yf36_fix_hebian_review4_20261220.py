# -*- coding: utf-8 -*-
"""yf36：合編本再三輪 REVIEW 源頭修正（只改定稿，不產生交付物）。

現行定稿已修好絕大多數原文錯字；本輪只處理仍存在的同字互釋、
內部條號、雙句號、音注與少數譯文用字。
"""
import io, json, os, shutil
B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPL = [
    ('。〕。', '。〕'),
    ('前面（第192條）', '前文'),
    ('「羆」字音同「碑」（今讀 pí）', '「羆」字古音同「碑」，今讀 pí'),
    ('（音義同「媲」pì）', '（音義同「配」，讀 pì）'),
    ('《毗尼止持會集》', '《毘尼止持會集》'),
    ('「大僧寬通、尼眾侷限」', '「大僧（結罪範圍）通攝廣大，尼眾（結罪條件）較為侷限」'),
    ('一鉢他半等於周斗一斗，換算為唐制就是三升三合多（約 3.33 升）',
     '一鉢他半等於周斗一斗，換算為唐制就是三升三合多（約唐制 3.33 升）'),
    ('剩下半鉢他等於周斗三升三合（實約 3.33 升）',
     '剩下半鉢他等於周斗三升三合（實約周制 3.33 升）'),
]
for book in ('xingshichao', 'zhichi'):
    p = os.path.join(B, '定稿', book + '.jsonl')
    bk = os.path.join(B, '定稿', '_舊_%s_before_yf36_20261220.jsonl' % book)
    if not os.path.exists(bk): shutil.copy2(p, bk)
    rows = [json.loads(x) for x in io.open(p, encoding='utf-8') if x.strip()]
    n = 0
    for r in rows:
        for old, new in REPL:
            t = r.get('translation') or ''
            if old in t:
                r['translation'] = t.replace(old, new); n += t.count(old)
            for s in (r.get('segments') or []):
                st = s.get('translation') or ''
                if old in st:
                    s['translation'] = st.replace(old, new); n += st.count(old)
    with io.open(p, 'w', encoding='utf-8', newline='\n') as f:
        for r in rows: f.write(json.dumps(r, ensure_ascii=False) + '\n')
    print(book, n)
print('yf36 done')
