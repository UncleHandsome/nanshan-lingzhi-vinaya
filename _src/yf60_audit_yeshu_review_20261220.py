# -*- coding: utf-8 -*-
"""yf60：盤點 _REVIEW_new_28~30 對業疏定稿的現存命中。"""
import io, json, os
from collections import Counter

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(B, '定稿', 'yeshu.jsonl')
rows = [json.loads(x) for x in io.open(P, encoding='utf-8') if x.strip()]

PATTERNS = {
    '垃(竝)': ['垃'],
    '昆尼(毘尼)': ['昆尼'],
    '紗(玅)': ['紗'],
    '誡→誠': ['教誠', '誠勸', '誠昧教', '誠輕率', '誠無亂者'],
    '昧→味': ['艸味', '冥味', '無味', '味於即機', '想無味'],
    '闇(闍)': ['跋闇', '闇尼'],
    '扐(剏)': ['扐'],
    '泝(㳂)': ['泝濫'],
    '稀(稊)': ['稀稗', '稀，音啼', '稀，音'],
    '往(住)': ['不問往止'],
    '逃(迍)': ['逃卦'],
    '日(曰)': ['曲禮日'],
    '半尸迦': ['半尸迦'],
    '鳥板反': ['鳥板反'],
    '入品(八品)': ['出入品'],
    '不丟(不去)': ['不丟'],
    '就事是中': ['就事是中'],
    '金票(金粟)': ['金票'],
    '委胃(委冒)': ['委胃'],
    '列命中(列名中)': ['列命中'],
    '座營(座菅)': ['座營'],
    '第冊(第41冊)': ['第冊'],
    '雙羯磨標籤': ['【羯磨文】【羯磨文】'],
    '孤立星號': ['。*'],
    '工作紀錄': ['底本重出'],
    '重複篇題': ['集法緣成篇第一。集法緣成篇第一。'],
    '條目小標': ['條目'],
    '釋疏序小標': ['釋疏序'],
    '前文占位': ['前文所述', '【疏文】前文'],
    '解決好幾次': ['已解決好幾次'],
}

def hits(rows, needle, fields=('display_source', 'translation', 'source')):
    out = []
    for r in rows:
        for f in fields:
            v = r.get(f) or ''
            n = v.count(needle)
            if n:
                out.append((r['key'], f, n, r.get('vol'), r.get('chunk')))
    return out

print('=== 業疏 REVIEW 命中期===', len(rows))
for name, needles in PATTERNS.items():
    allhits = []
    seen = set()
    for nd in needles:
        for h in hits(rows, nd):
            if h[0] not in seen:
                allhits.append((nd,) + h)
                seen.add(h[0])
    if not allhits:
        print('%-16s : 0' % name)
        continue
    cnt = sum(x[3] for x in allhits)
    print('%-16s : %d 列 / %d 次' % (name, len(allhits), cnt))
    for x in allhits[:5]:
        print('   %s %s [%s|%s] %s' % (x[0], x[1], x[4], x[5], x[2]))

print('\n=== 卷與 chunk 分布（末尾 40 列）===')
for r in rows[-40:]:
    print(r['key'], '|', r.get('vol'), '|', r.get('chunk'), '|', (r.get('label') or ''))

print('\n=== chunk 與 key 卷別不符 ===')
import re
m = re.compile(r'^\d+[a-z]?_卷([一二三四])')
n = 0
for r in rows:
    mm = m.match(r['key'])
    if not mm:
        continue
    kv = '卷' + mm.group(1)
    cv = r.get('chunk') or ''
    if kv not in cv:
        print(r['key'], '| key卷=', kv, '| chunk=', cv, '| vol=', r.get('vol'))
        n += 1
        if n >= 60:
            break
print('共', n)

print('\n=== 出现卷二~四 chunk 的列 ===')
for r in rows:
    cv = r.get('chunk') or ''
    if re.search(r'卷[二三四]', cv):
        print(r['key'], '|', r.get('vol'), '|', cv)
