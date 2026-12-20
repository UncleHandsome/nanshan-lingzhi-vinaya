# -*- coding: utf-8 -*-
"""yf93：戒疏卷四 REVIEW 候選列上下文（只讀）。"""
import io
import json
import os
import re

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(B, '定稿', 'jieshu.jsonl')
rows = [json.loads(x) for x in io.open(P, encoding='utf-8') if x.strip()]
j4 = [r for r in rows if (r.get('vol') or '') == '卷四']
idx = {r['key']: r for r in rows}

KEYS = [
    '16a_卷四上之一_0002', '16a_卷四上之一_0003', '16a_卷四上之一_0015',
    '16b_卷四上之一_0053', '16c_卷四上之一_0090',
    '19c_卷四下之一_0018', '19d_卷四下之一_0047',
    '20a_卷四下之二_0108', '20c_卷四下之二_0015', '20c_卷四下之二_0145',
    '21a_卷四下之三_0068', '21a_卷四下之三_0072',
    '21b_卷四下之三_0044', '21c_卷四下之三_0045',
]

PATS = [
    r'16a_卷四上之一_000[23]', r'16c_0087', r'\*tūla\*', r'\*（按：',
    r'組字式|\[[^\]]+\+[^\]]+\]', r'附有一張圖表|查閱前文所附的圖表',
    r'No\. 714-F', r'期同船者|其同船者', r'越比尼罪|越毗尼罪',
    r'並非不會招致', r'・白話翻譯：', r'(?m)^\s*白話：',
]


def show(key):
    r = idx.get(key)
    print('\n===', key, '===')
    if not r:
        print('  KEY NOT FOUND')
        return
    print('  label=%s chunk=%s vol=%s raw=%s-%s' % (
        r.get('label'), r.get('chunk'), r.get('vol'), r.get('raw_start'), r.get('raw_end')))
    for f in ('source', 'display_source', 'translation'):
        v = r.get(f) or ''
        print('  [%s] len=%d' % (f, len(v)))
        for p in PATS:
            m = re.search(p, v)
            if m:
                a = max(0, m.start() - 80)
                b = min(len(v), m.end() + 160)
                print('    %s -> %s' % (p, v[a:b].replace('\n', '⏎')))


for k in KEYS:
    show(k)

print('\n--- ・白話翻譯：分布 ---')
cnt = {}
for r in j4:
    n = (r.get('translation') or '').count('・白話翻譯：')
    segn = sum((s.get('translation') or '').count('・白話翻譯：') for s in (r.get('segments') or []))
    if n or segn:
        cnt[r['key']] = (n, segn)
print('列數 %d，總標籤 %d' % (len(cnt), sum(a + b for a, b in cnt.values())))
for k, (a, b) in list(cnt.items())[:60]:
    print('  %s row=%d seg=%d' % (k, a, b))

print('\n--- 疑似原文重複貼入譯文（源文前 24 字出現在譯文）---')
dup = []
for r in j4:
    src = re.sub(r'\s+', '', r.get('source') or '')
    tr = re.sub(r'\s+', '', r.get('translation') or '')
    if len(src) < 24:
        continue
    frag = src[:24]
    if frag in tr:
        dup.append((r['key'], len(src), len(tr)))
print('命中 %d 列' % len(dup))
for k, a, b in dup[:80]:
    print('  %s src=%d tr=%d' % (k, a, b))

print('\n--- 疑似標題重複（句末「戒。」連兩次）---')
for r in j4:
    v = (r.get('translation') or '') + '\n' + '\n'.join(s.get('translation') or '' for s in (r.get('segments') or []))
    for m in re.finditer(r'([、二三四五六七八九十\d]+、[^\n。]{2,20}戒。)\1', v):
        print('  %s %s' % (r['key'], m.group(1)))

print('\n--- 跋文區段 label 分布 ---')
for r in j4[-20:]:
    print('  %s label=%s text=%s' % (
        r['key'], r.get('label'), (r.get('display_source') or r.get('source') or '')[:70].replace('\n', '⏎')))
