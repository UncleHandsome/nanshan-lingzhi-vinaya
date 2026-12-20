# -*- coding: utf-8 -*-
"""yf62：分類業疏 g 列與 chunk 錯位。"""
import io, json, os, re
from collections import Counter

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(B, '定稿', 'yeshu.jsonl')
rows = [json.loads(x) for x in io.open(P, encoding='utf-8') if x.strip()]

RX = re.compile(r'卷([一二三四])(之[一二三四五六])?')
KEYRX = re.compile(r'^\d+[a-z]?_卷([一二三四])(之[一二三四五六])?')

def infer(src):
    m = RX.search(src or '')
    if not m:
        return None, None
    return '卷' + m.group(1), ('卷' + m.group(1) + m.group(2)) if m.group(2) else None

print('=== g 列分類 ===')
g = [r for r in rows if '-g' in r['key']]
print('全部 g 列', len(g))
for r in g:
    v, ch = infer(r.get('source') or '')
    print('%-30s raw=%7d  key卷=%s  keychunk=%s  infer=%s/%s  cur=%s/%s  %s' % (
        r['key'], r['raw_start'],
        (KEYRX.match(r['key']).group(1) if KEYRX.match(r['key']) else '-'),
        (KEYRX.match(r['key']).group(2) if KEYRX.match(r['key']) else '-'),
        v or '-', ch or '-', r.get('vol'), r.get('chunk'),
        (r.get('source') or '')[:70].replace('\n', ' ')))

print('\n=== chunk 與 key 小卷不符（非 g）===')
n = 0
for r in rows:
    if '-g' in r['key']:
        continue
    m = KEYRX.match(r['key'])
    if not m:
        continue
    want = '卷' + m.group(1) + (m.group(2) or '')
    if r.get('chunk') != want:
        print(r['key'], '| want', want, '| cur', r.get('chunk'), '| vol', r.get('vol'))
        n += 1
print('共', n)

print('\n=== 小卷 chunk 分布 ===')
print(Counter(r.get('chunk') for r in rows))
