# -*- coding: utf-8 -*-
"""yf39：尼鈔卷中三輪 REVIEW 源頭修正（只改定稿，不產生交付物）。

現行定稿已修好绝大多数錯誤；本輪只處理仍存在的結構、書名、用字與白話誤譯。
"""
import io, json, os, shutil
B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ALL = [
    ('南山五大部之四', '南山五大部之五'),
    ('○第十七篇：受日', '第十七篇：受日。'),
    ('第三項是受日的作法。', '第三門是受日的作法。'),
    ('毗尼母論', '毘尼母論'),
]
TR = [
    ('佛告訴阿難：「從今以後，諸比丘不得以『卿』『僕』相稱（今本訛作『諸比丘稱卿僕射』，據經文當作『不得卿僕相向』），對戒臘長的稱『尊』，對戒臘幼的稱『賢』，彼此相待應如同兄弟。從今以後，不得稱呼父母所取的名字。」',
     '佛告訴阿難：「從今以後，諸比丘不得以『卿』『僕』相稱，對戒臘長的稱『尊』，對戒臘幼的稱『賢』，彼此相待應如同兄弟。從今以後，不得稱呼父母所取的名字。」（今本訛作『諸比丘稱卿僕射』，據經文當作『不得卿僕相向』。）'),
    ('而長期受人傭使（如妾婢之類），犯偷蘭遮',
     '而長期替男女雙方往來傳話作媒使（恐二人將來私合），犯偷蘭遮'),
    ('《遺教法律》（《遺教法律經》）',
     '《遺教法律》（底本無「經」字，《釋氏六帖》引作《遺教經》）'),
]
for book in ('nicao', 'xingshichao', 'zhichi'):
    p = os.path.join(B, '定稿', book + '.jsonl')
    bk = os.path.join(B, '定稿', '_舊_%s_before_yf39_20261220.jsonl' % book)
    if not os.path.exists(bk): shutil.copy2(p, bk)
    rows = [json.loads(x) for x in io.open(p, encoding='utf-8') if x.strip()]
    n = 0
    for r in rows:
        for f in ('source', 'display_source', 'translation'):
            v = r.get(f) or ''
            for old, new in ALL:
                if old in v: r[f] = v.replace(old, new); n += 1; v = r[f]
        for s in (r.get('segments') or []):
            for f in ('source', 'display_source', 'translation'):
                v = s.get(f) or ''
                for old, new in ALL:
                    if old in v: s[f] = v.replace(old, new); n += 1; v = s[f]
        t = r.get('translation') or ''
        for old, new in TR:
            if old in t: r['translation'] = t.replace(old, new); n += 1; t = r['translation']
        for s in (r.get('segments') or []):
            st = s.get('translation') or ''
            for old, new in TR:
                if old in st: s['translation'] = st.replace(old, new); n += 1; st = s['translation']
    with io.open(p, 'w', encoding='utf-8', newline='\n') as f:
        for r in rows: f.write(json.dumps(r, ensure_ascii=False) + '\n')
    print(book, n)
print('yf39 done')
