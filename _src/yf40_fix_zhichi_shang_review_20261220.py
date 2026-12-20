# -*- coding: utf-8 -*-
"""yf40：資持記卷上四輪 REVIEW 源頭修正（只改定稿與產生器，不產生交付物）。"""
import io, json, os, shutil
B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

ALL = [
    ('三業遷善', '三業逐善'),
    ('（本編已逕校改為「遷」；《大正藏》原刻作異體字「𨖼」，即「遷」字；一本作「運善」，勤行善業）',
     '（底本「遷」係「逐」之異體誤轉，今依《資持記》原典校正為「逐善」；一本作「運善」，勤行善業）'),
    ('第156條', '下文「三寶境界緣」一節'),
    ('（今傳《資持記》訛作「周六千餘山」，見下方校注）',
     '（今傳《資持記》訛作「周六千餘山」）'),
    ('（元照按：）', '（元照按：'),
    ('這點請治律的學者再去深入尋究箇中原因。',
     '這點請治律的學者再去深入尋究箇中原因。）'),
    ('十四日布薩（按每半月十四日布薩、每月二十八日計算所餘的日數）',
     '十四日布薩（依《資持記》「四布薩法」：以十四日布薩為基準，一年六大月、六小月，十五日布薩多出之日共十八日，累積至二十八日折算為一月，用以添補未滿二十之數）'),
]
# 義鈔卷首排序：尼鈔之五、義鈔之四
YC = [('南山五大部之五', '南山五大部之四')]

def edit(book, repl):
    p = os.path.join(B, '定稿', book + '.jsonl')
    bk = os.path.join(B, '定稿', '_舊_%s_before_yf40_20261220.jsonl' % book)
    if not os.path.exists(bk): shutil.copy2(p, bk)
    rows = [json.loads(x) for x in io.open(p, encoding='utf-8') if x.strip()]
    n = 0
    for r in rows:
        for f in ('source', 'display_source', 'translation'):
            v = r.get(f) or ''
            for old, new in repl:
                if old in v: r[f] = v.replace(old, new); n += 1; v = r[f]
        for s in (r.get('segments') or []):
            for f in ('source', 'display_source', 'translation'):
                v = s.get(f) or ''
                for old, new in repl:
                    if old in v: s[f] = v.replace(old, new); n += 1; v = s[f]
    with io.open(p, 'w', encoding='utf-8', newline='\n') as f:
        for r in rows: f.write(json.dumps(r, ensure_ascii=False) + '\n')
    print(book, n)

edit('zhichi', ALL)
edit('yichao', YC)

# 產生器：尼鈔之五、義鈔之四；資持記封面列明兩位作者
ep = os.path.join(B, '_src', 'export_kaiti_books.py')
s = io.open(ep, encoding='utf-8').read()
s = s.replace("('nicao', '四分比丘尼鈔', '南山五大部之四')", "('nicao', '四分比丘尼鈔', '南山五大部之五')")
s = s.replace("('yichao', '四分律拾毗尼義鈔', '南山五大部之五')", "('yichao', '四分律拾毗尼義鈔', '南山五大部之四')")
s = s.replace("def build_volume(book, title, series, vol, rows, two, do_pdf=True):",
              "BOOK_AUTHORS = {'zhichi': '原著：唐·道宣律師（《行事鈔》）／撰記：宋·元照律師（《資持記》）'}\n\n\ndef build_volume(book, title, series, vol, rows, two, do_pdf=True):")
s = s.replace("    add_title(doc, title, series, vol)\n",
              "    add_title(doc, title, series, vol, BOOK_AUTHORS.get(book))\n")
io.open(ep, 'w', encoding='utf-8', newline='\n').write(s)
print('yf40 done')
