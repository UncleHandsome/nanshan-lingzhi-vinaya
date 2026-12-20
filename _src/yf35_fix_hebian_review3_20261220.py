# -*- coding: utf-8 -*-
"""yf35：合編卷上之四三輪 REVIEW 源頭修正（只改定稿，不產生交付物）。

多數原文錯字現行定稿已修正；本輪只處理仍存在的白話矛盾、內部條號、
用字統一、半形括號，以及封面作者產生邏輯。
"""
import io, json, os, shutil

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BOOKS = ('xingshichao', 'zhichi')

TR_REPL = [
    ('雙膝著地（互跪）', '右膝著地（互跪）'),
    ('雙膝跪起（互跪）', '右膝跪起（互跪）'),
    ('前文第45條', '前文'),
    ('後文第49條', '後文'),
    ('揵度', '犍度'),
    ('人數足三、四人時依小眾法可懺的中品偷蘭遮',
     '須對三人小眾（連同犯者合計四人）依小眾法可懺的中品偷蘭遮'),
    ('從七月十六日之後受得的長衣', '從七月十六日起受得的長衣'),
    ('並一併說明各項附帶雜相', '並說明各項附帶雜相'),
    ('五種勝利', '五種利益'),
    ('誰諸長老同意', '誰諸長老忍'),
    ('當時佛陀住在舍衛國，有許多在拘薩羅國異處安居的比丘',
     '當時佛陀住在拘薩羅國的舍衛城（舍衛國），有許多在該國其他地方安居的比丘'),
    ('（如五條作十隔之例）縫製妥當',
     '（如五條作十隔之例；按：次頁《資持記》指出七條實應作二十一隔）縫製妥當'),
    ('以及計算僧數用的「舍羅（竹木籌）」等物品（如洗腳器、燈火等）',
     '以及計算僧數用的「舍羅（竹木籌）」等物品（律中並提及洗腳器、燈火等）'),
]

def edit(p, books=BOOKS):
    bk = os.path.join(B, '定稿', '_舊_%s_before_yf35_20261220.jsonl' % p)
    if not os.path.exists(bk): shutil.copy2(os.path.join(B,'定稿',p+'.jsonl'), bk)
    path = os.path.join(B, '定稿', p + '.jsonl')
    rows = [json.loads(x) for x in io.open(path, encoding='utf-8') if x.strip()]
    ntr = nsrc = 0
    for r in rows:
        for old, new in TR_REPL:
            t = r.get('translation') or ''
            if old in t:
                r['translation'] = t.replace(old, new); ntr += 1
            for s in (r.get('segments') or []):
                st = s.get('translation') or ''
                if old in st:
                    s['translation'] = st.replace(old, new); ntr += 1
        # 半形括號 → 全形（只改原文層，漢字座標不變）
        for f in ('source', 'display_source'):
            v = r.get(f) or ''
            if '(' in v or ')' in v:
                r[f] = v.replace('(', '（').replace(')', '）'); nsrc += 1
        for s in (r.get('segments') or []):
            for f in ('source', 'display_source'):
                v = s.get(f) or ''
                if '(' in v or ')' in v:
                    s[f] = v.replace('(', '（').replace(')', '）'); nsrc += 1
    with io.open(path, 'w', encoding='utf-8', newline='\n') as f:
        for r in rows: f.write(json.dumps(r, ensure_ascii=False) + '\n')
    print('%s: 譯文 %d 處、括號 %d 欄' % (p, ntr, nsrc))

for b in BOOKS: edit(b)

# 封面作者：合編應列道宣與元照
ep = os.path.join(B, '_src', 'export_kaiti_books.py')
s = io.open(ep, encoding='utf-8').read()
s = s.replace("def add_title(doc, title, series, vol=''):",
              "def add_title(doc, title, series, vol='', author=None):")
s = s.replace("set_run(p.add_run(series + '　唐·道宣律師　撰／述'), 10.5, False, GREY)",
              "set_run(p.add_run(series + '　' + (author or '唐·道宣律師　撰／述')), 10.5, False, GREY)")
io.open(ep, 'w', encoding='utf-8', newline='\n').write(s)

hp = os.path.join(B, '_src', 'export_hebian_books.py')
s = io.open(hp, encoding='utf-8').read()
s = s.replace("EK.add_title(doc, TITLE, SERIES, label)",
              "EK.add_title(doc, TITLE, SERIES, label, '唐·道宣律師　撰／宋·元照律師　述')")
io.open(hp, 'w', encoding='utf-8', newline='\n').write(s)
print('yf35 done')
