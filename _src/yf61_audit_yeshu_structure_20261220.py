# -*- coding: utf-8 -*-
"""yf61：業疏卷一 PDF 結構性 REVIEW 命中（含 segments）。"""
import io, json, os, re

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(B, '定稿', 'yeshu.jsonl')
rows = [json.loads(x) for x in io.open(P, encoding='utf-8') if x.strip()]

def vals(r):
    out = []
    for f in ('source', 'display_source', 'translation'):
        out.append((f, r.get(f) or ''))
    for i, s in enumerate(r.get('segments') or []):
        for f in ('source', 'display_source', 'translation'):
            out.append(('seg%d.%s' % (i, f), s.get(f) or ''))
    return out

def show(title, pat, limit=30, vol=None, keyre=None):
    print('\n=== %s ===' % title)
    n = 0
    rx = re.compile(pat)
    for r in rows:
        if vol and r.get('vol') != vol:
            continue
        if keyre and not re.match(keyre, r['key']):
            continue
        for f, v in vals(r):
            if rx.search(v):
                print('%s [%s|%s|%s] %s: %s' % (r['key'], r.get('vol'), r.get('chunk'), r.get('label'), f, v[:180].replace('\n', ' / ')))
                n += 1
                if n >= limit:
                    return
    print('共', n)

show('卷一列中出現卷二三四小卷標', r'卷[二三四]之[一二三四五六]', 60, vol='卷一')
show('卷一列中出現卷一之N小卷標', r'卷一之[一二三四五六]', 60, vol='卷一')
show('雙重羯磨文標籤', r'【羯磨文】\s*【羯磨文】', 60)
show('重複記文摘錄', r'昔記謖解|昔云與受說三者非|昔約所發無作解者非也|合有人事處為四句|昔云使眾同知屬有心領者非', 60)
show('重複一者法是', r'一者法是', 60)
show('重複篇題', r'諸戒受法篇第三。|諸眾安居法篇第六。|懺六聚法篇第九。', 60)
show('孤立序小標', r'(^|\n)\s*序\s*(\n|$)', 60, vol='卷一')
show('條目小標', r'(^|\n)\s*條目\s*(\n|$)', 60, vol='卷一')
show('釋疏序小標', r'釋疏序', 60, vol='卷一')
show('前文占位', r'前文所述|【疏文】前文', 60, vol='卷一')
show('半形括號', r'\(', 20, vol='卷一', keyre=r'.*羯磨')
show('星號殘留', r'。\*', 60, vol='卷一')
show('底本重出工作紀錄', r'底本重出', 60, vol='卷一')

print('\n=== 卷一 g 列統計 ===')
g = [r for r in rows if r.get('vol') == '卷一' and '-g' in r['key']]
print('卷一 g 列', len(g))
from collections import Counter
print('chunk 分布', Counter(r.get('chunk') for r in g))
print('label 分布', Counter(r.get('label') for r in g))
print('前 20 個 key', [r['key'] for r in g[:20]])
print('後 20 個 key', [r['key'] for r in g[-20:]])
