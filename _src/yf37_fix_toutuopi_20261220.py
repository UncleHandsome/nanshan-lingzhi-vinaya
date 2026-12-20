# -*- coding: utf-8 -*-
"""yf37：頭陀篇 52 頁四輪 REVIEW 源頭修正（只改定稿，不產生交付物）。

現行定稿已修好絕大多數錯字；本輪只處理仍存在的結構標記、標點與異體統一。
"""
import io, json, os, shutil
B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ALL_REPL = [
    ('（《四分律行事鈔資持記》卷下之二終／《四分律行事鈔資持記》卷下之三／解釋〈頭陀篇〉）\n', ''),
    ('二以鞭打，僧祇人民', '二以鞭打僧祇人民'),
    ('不得強乞，應知，當得者立待', '不得強乞，應知當得者立待'),
    ('日未中前，若欲更食；開作餘食法已，食之；', '日未中前，若欲更食，開作餘食法已，食之；'),
    ('有虫壞', '有蟲壞'),
]
TR_REPL = [
    ('一揣食（節量食）', '一揣食（節量食；亦作「一摶食」）'),
]
for book in ('xingshichao', 'zhichi'):
    p = os.path.join(B, '定稿', book + '.jsonl')
    bk = os.path.join(B, '定稿', '_舊_%s_before_yf37_20261220.jsonl' % book)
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
    print(book, n)
print('yf37 done')
