# -*- coding: utf-8 -*-
"""yf81：行事鈔卷下 REVIEW 細項覆核（只讀）。"""
import io
import json
import os
import re
from itertools import groupby

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(B, '定稿', 'xingshichao.jsonl')
rows = [json.loads(x) for x in io.open(P, encoding='utf-8') if x.strip()]
idx = {r['key']: i for i, r in enumerate(rows)}
xia = [r for r in rows if r.get('vol') == '卷下']

FIELDS = ('source', 'display_source', 'translation')


def field_text(r, f):
    parts = [r.get(f) or '']
    parts.extend(s.get(f) or '' for s in (r.get('segments') or []))
    return '\n'.join(parts)


def show(r, limit=5000):
    print('=' * 90)
    print('KEY %s | %s | %s | raw %s-%s' % (
        r['key'], r.get('vol'), r.get('chunk'), r.get('raw_start'), r.get('raw_end')))
    for f in FIELDS:
        v = r.get(f) or ''
        if limit and len(v) > limit:
            v = v[:limit] + '…[TRUNC]'
        print('--- %s ---' % f)
        print(v)


print('########## 卷下 chunk 連續區段 ##########')
run_no = 0
for key, grp in groupby(xia, key=lambda r: r.get('chunk')):
    g = list(grp)
    run_no += 1
    print('%2d  %-8s %4d 列  %s ~ %s  raw %s-%s' % (
        run_no, key, len(g), g[0]['key'], g[-1]['key'], g[0].get('raw_start'), g[-1].get('raw_end')))

print('\n########## 特定列 ##########')
for k in ['1296', '1297', '1298', '1321', '1322', '1054', '1133', 'GAP75', '1214', 'GAP64', '1228', '661']:
    if k in idx:
        show(rows[idx[k]])
    else:
        print('MISSING', k)

print('\n########## 沙彌別行篇標題 ##########')
for r in rows:
    for f in FIELDS:
        t = field_text(r, f)
        if '沙彌別行' in t:
            a = max(0, t.find('沙彌別行') - 80)
            b = min(len(t), t.find('沙彌別行') + 120)
            print('  %s [%s] %s' % (r['key'], f, t[a:b].replace('\n', '⏎')))

print('\n########## 【鈔文原註】 全部命中（卷下） ##########')
rx = re.compile(r'（【鈔文原註】(.*?)）', re.S)
for r in xia:
    for f in FIELDS:
        t = field_text(r, f)
        for m in rx.finditer(t):
            print('  %s [%s] （【鈔文原註】%s）' % (r['key'], f, m.group(1).replace('\n', '⏎')))

print('\n########## 拉丁拼音標音（卷下 translation） ##########')
rx = re.compile(r'.{0,30}音\s*[a-zA-Z][a-zA-Zˋˊ̄̌]*(?:\s|）|\)|，|。|；|：|〕|】).{0,30}')
for r in xia:
    t = field_text(r, 'translation')
    for m in rx.finditer(t):
        print('  %s %s' % (r['key'], m.group(0).replace('\n', '⏎')))

print('\n########## 其他體例詞搜尋（全書） ##########')
for pat in [r'下卷之三', r'下卷第四部分', r'見《行事鈔》卷下一', r'第十七篇\s*二衣總別篇', r'叱革反', r'袼膊', r'六味定者', r'差病']:
    rx = re.compile(pat)
    print('\n-- %s --' % pat)
    n = 0
    for r in rows:
        for f in FIELDS:
            t = field_text(r, f)
            for m in rx.finditer(t):
                a = max(0, m.start() - 50)
                b = min(len(t), m.end() + 90)
                print('  %s [%s] %s' % (r['key'], f, t[a:b].replace('\n', '⏎')))
                n += 1
                if n >= 20:
                    break
            if n >= 20:
                break
        if n >= 20:
            break
