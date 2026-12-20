# -*- coding: utf-8 -*-
"""yf80：列印行事鈔卷下 REVIEW 待判列的完整內容與相鄰列（只讀）。"""
import io
import json
import os
import re

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(B, '定稿', 'xingshichao.jsonl')
rows = [json.loads(x) for x in io.open(P, encoding='utf-8') if x.strip()]
idx = {r['key']: i for i, r in enumerate(rows)}

FULL_KEYS = [
    '2147', '1451', '1297', '1082', '1142', '1179', '1190',
    '1321', '1415', '1433', 'GAP66-19', 'GAP66-20',
]
CTX_KEYS = [
    '1048', '1054', '1112', '1133', '1135', '1185', '1214', '1215',
    '1227', '1228', '1264', '1283', '1068', '1071', '1103', '1106',
    'GAP64', 'GAP65-6', 'GAP65-10', 'GAP68', 'GAP74-1', 'GAP75',
    'GAP77-15', 'GAP90-26', 'GAP96', 'GAP73-3',
]

FIELDS = ('source', 'display_source', 'translation')


def show(r, fields=FIELDS, limit=None):
    print('=' * 100)
    print('KEY   %s | vol=%s chunk=%s raw=%s-%s' % (
        r['key'], r.get('vol'), r.get('chunk'), r.get('raw_start'), r.get('raw_end')))
    for f in fields:
        v = r.get(f) or ''
        if limit and len(v) > limit:
            v = v[:limit] + '…[TRUNCATED %d]' % (len(r.get(f) or '') - limit)
        print('--- %s (%d chars) ---' % (f, len(r.get(f) or '')))
        print(v)
    for j, s in enumerate(r.get('segments') or []):
        print('--- segment %d ---' % j)
        for f in fields:
            v = s.get(f) or ''
            if limit and len(v) > limit:
                v = v[:limit] + '…[TRUNCATED]'
            print('  [%s] %s' % (f, v.replace('\n', '⏎')))


print('全書 %d 列；卷下 %d 列' % (len(rows), sum(1 for r in rows if r.get('vol') == '卷下')))
print('\n########## 完整列 ##########')
for k in FULL_KEYS:
    if k not in idx:
        print('MISSING KEY', k)
        continue
    show(rows[idx[k]], limit=6000)

print('\n########## 相鄰列上下文 ##########')
for k in FULL_KEYS + CTX_KEYS:
    if k not in idx:
        print('MISSING KEY', k)
        continue
    i = idx[k]
    print('\n>>> %s 前後：' % k)
    for j in range(max(0, i - 1), min(len(rows), i + 2)):
        r = rows[j]
        mark = '***' if j == i else '   '
        print('%s %s | %s | %s' % (
            mark, r['key'], r.get('chunk'),
            (r.get('display_source') or '').replace('\n', '⏎')[:180]))

print('\n########## 指定模式全書命中 ##########')
PATTERNS = [
    ('GAP佔位', r'GAP[-\d]*'),
    ('AI前言', r'以下為逐條反覆校核'),
    ('內部條號', r'第\s*\d+\s*條'),
    ('鈔文白話標籤', r'【鈔文（白話）】'),
    ('鈔文後句號', r'【鈔文】。'),
    ('袼膊重複', r'袼膊（袼膊）'),
    ('孤立右括號', r'(?m)^\s*〕\s*$'),
    ('拼音無聲調', r'音\s*[a-z]+\s*[）)]'),
    ('差音', r'ㄔㄞˋ|chài'),
    ('十八法', r'十八法|第十四至第十八法'),
    ('六作法失', r'六作法失不之義'),
]
for name, pat in PATTERNS:
    rx = re.compile(pat)
    hits = []
    for r in rows:
        for f in FIELDS:
            text = r.get(f) or ''
            for m in rx.finditer(text):
                a = max(0, m.start() - 40)
                b = min(len(text), m.end() + 40)
                hits.append((r['key'], f, text[a:b].replace('\n', '⏎')))
    print('\n--- %s: %d ---' % (name, len(hits)))
    for k, f, c in hits[:40]:
        print('  %s [%s] %s' % (k, f, c))
