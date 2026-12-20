# -*- coding: utf-8 -*-
"""yf76：行事鈔卷上 REVIEW 待判列上下文（只讀）。"""
import io
import json
import os
import re

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(B, '定稿', 'xingshichao.jsonl')
rows = [json.loads(x) for x in io.open(P, encoding='utf-8') if x.strip()]
idx = {r['key']: r for r in rows}

KEYS = ['39', '70', '96', '111', '287', '444', '446', '473']
print('=== 指定列 ===')
for key in KEYS:
    r = idx.get(key)
    if not r:
        print('\n### MISSING %s' % key)
        continue
    print('\n### %s | vol=%s chunk=%s label=%s raw=%s-%s' % (
        key, r.get('vol'), r.get('chunk'), r.get('label'), r.get('raw_start'), r.get('raw_end')))
    for f in ('source', 'display_source', 'translation'):
        v = r.get(f) or ''
        print('[%s] %s' % (f, v[:1300].replace('\n', '⏎') + ('…' if len(v) > 1300 else '')))

print('\n=== 篇題檔名列（全書）===')
rx = re.compile(r'\d+\s+\S{2,12}篇（[上中下][一二三四]）')
for r in rows:
    for f in ('source', 'display_source', 'translation'):
        v = r.get(f) or ''
        if rx.search(v):
            print('  %s %s [%s] %s' % (r['key'], r.get('vol'), f, v[:140].replace('\n', '⏎')))

print('\n=== 片語命中 ===')
TERMS = ['彌', '七盤陀', '三位女眾', '立其網致', '結界圖', '布薩，此云淨住',
         '載錄', '成辦', '泰言']
for term in TERMS:
    hits = []
    for r in rows:
        for f in ('source', 'display_source', 'translation'):
            v = r.get(f) or ''
            p = v.find(term)
            if p >= 0:
                hits.append((r['key'], r.get('vol'), f, v[max(0, p - 70):p + len(term) + 130].replace('\n', '⏎')))
    print('\n[%s] %d' % (term, len(hits)))
    for key, vol, f, c in hits[:6]:
        print('  %s %s [%s] %s' % (key, vol, f, c))

print('\n=== 卷上末尾 5 列／卷中開頭 3 列 ===')
shang = [r for r in rows if r.get('vol') == '卷上']
for r in shang[-5:]:
    print('  %s | %s | %s | raw=%s-%s | %s' % (
        r['key'], r.get('chunk'), r.get('label'), r.get('raw_start'), r.get('raw_end'),
        (r.get('source') or '')[:70].replace('\n', '⏎')))
for r in [x for x in rows if x.get('vol') == '卷中'][:3]:
    print('  %s | %s | %s | raw=%s-%s | %s' % (
        r['key'], r.get('chunk'), r.get('label'), r.get('raw_start'), r.get('raw_end'),
        (r.get('source') or '')[:70].replace('\n', '⏎')))
