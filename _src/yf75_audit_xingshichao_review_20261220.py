# -*- coding: utf-8 -*-
"""yf75：行事鈔卷上 _REVIEW_new_42~44 逐項審計（只讀）。"""
import io
import json
import os
import re
from collections import Counter

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(B, '定稿', 'xingshichao.jsonl')
rows = [json.loads(x) for x in io.open(P, encoding='utf-8') if x.strip()]
shang = [r for r in rows if (r.get('vol') or '') == '卷上']
FIELDS = ('source', 'display_source', 'translation')


def field_text(r, f):
    parts = [r.get(f) or '']
    parts.extend(s.get(f) or '' for s in (r.get('segments') or []))
    return '\n'.join(parts)


def ctx(text, m, width=28):
    a = max(0, m.start() - width)
    b = min(len(text), m.end() + width)
    return text[a:b].replace('\n', '⏎')


GROUPS = [
    ('字面-寶鬘', r'寶髮論|寶鬘論'),
    ('字面-彌博', r'彌摶|彌博'),
    ('字面-鬱鞞', r'鬱韓|鬱鞞'),
    ('字面-秦言', r'泰言|秦言'),
    ('結構-內部條號', r'第\s*\d+\s*條'),
    ('字面-釁戾', r'譽戾|釁戾'),
    ('字面-覈條緒', r'羈其條緒|覈其條緒'),
    ('字面-罹愆', r'脫羅愆失|脫罹愆失'),
    ('字面-愚叢', r'愚業|愚叢'),
    ('字面-猷言', r'輕侮獻言|輕侮猷言'),
    ('字面-鳥鼠', r'烏鼠|鳥鼠'),
    ('字面-己要期', r'以已要期|以己要期'),
    ('字面-羸', r'不贏|不羸|康羸|贏'),
    ('字面-犍稚', r'翻捷|翻犍|巨寒反'),
    ('字面-遂法', r'設施造逐法|施造遂法'),
    ('字面-詁訓', r'詀訓|詁訓'),
    ('字面-鬢', r'頭髮爪髮|頭鬢爪髮'),
    ('字面-䩛菤', r'馬鞅|馬䩛|篲橛|菤橛|箞橛'),
    ('字面-屐', r'捉展|捉屐'),
    ('標點-印瘢', r'印瘢痕?人破肉，已用|印瘢人，破肉已，用'),
    ('字面-菴羅', r'蒼羅樹|菴羅樹'),
    ('字面-畟方', r'界形晏方|界形畟方'),
    ('字面-憒鬧', r'憤鬧|憒鬧'),
    ('字面-楚罰', r'梵罰|楚罰'),
    ('字面-拙言', r'鄙抽言|鄙拙言'),
    ('字面-憍薩羅', r'僑薩羅|憍薩羅'),
    ('系統-昆', r'昆(?!蟲|明|侖)'),
    ('字面-盤陀', r'七盤陀|七槃陀'),
    ('字面-三位女眾', r'三位女眾|三類女眾|三眾'),
    ('字面-綱致', r'立其網致|立其綱致'),
    ('編碼-䩺', r'䩺'),
    ('結構-MD粗體', r'\*\*'),
    ('結構-全形星', r'＊'),
    ('結構-短橫條列', r'(?m)^\s*-\s'),
    ('結構-孤立右括號', r'(?m)^\s*）\s*$'),
    ('結構-重複小注', r'初出宗體，後引文成德'),
    ('結構-篇題檔名', r'\([上中下][一二三四]\)|（上[一二三四]）|（卷[上中下]之?[一二三四]?）'),
    ('結構-卷終題記', r'四分律刪繁補闕行事鈔卷上四終'),
    ('結構-結界圖', r'結界圖|圖略|大略畫出圖樣'),
    ('結構-布薩淨住', r'布薩，此云淨住'),
    ('結構-前安居', r'初四月十六日是前安居|最初的四月十六日這一天是「前安居」'),
    ('結構-卷首', r'(?m)^\s*卷首\s*$'),
    ('結構-載錄', r'詳載錄|詳載於'),
    ('結構-成辨', r'成辦.{0,30}通.{0,10}辨|原文作.{0,10}辨'),
]

print('xingshichao 總列 %d；卷上 %d' % (len(rows), len(shang)))
print('--- 卷上 chunk 分布 ---')
print(Counter((r.get('vol'), r.get('chunk')) for r in shang).most_common())

print('\n--- 命中統計（卷上；source/display_source/translation）---')
for name, pat in GROUPS:
    rx = re.compile(pat)
    hits = []
    for r in shang:
        for f in FIELDS:
            text = field_text(r, f)
            for m in rx.finditer(text):
                hits.append((r['key'], f, ctx(text, m)))
    print('%-24s %4d' % (name, len(hits)))
    for key, f, c in hits[:3]:
        print('    %s [%s] %s' % (key, f, c))

print('\n--- 全書結構命中（不受卷上限制）---')
for name in ('系統-昆', '字面-羸', '結構-MD粗體', '結構-全形星', '結構-短橫條列',
             '結構-孤立右括號', '結構-內部條號', '結構-篇題檔名'):
    pat = dict((n, p) for n, p in GROUPS)[name]
    rx = re.compile(pat)
    hits = []
    for r in rows:
        for f in FIELDS:
            text = field_text(r, f)
            for m in rx.finditer(text):
                hits.append((r['key'], r.get('vol'), f, ctx(text, m)))
    print('%-24s %4d' % (name, len(hits)))
    for key, vol, f, c in hits[:5]:
        print('    %s %s [%s] %s' % (key, vol, f, c))

print('\n--- 卷上之一～四 標記位置 ---')
rx = re.compile(r'卷上之[一二三四]')
for r in shang:
    for f in ('display_source', 'translation'):
        text = field_text(r, f)
        for m in rx.finditer(text):
            print('  %s %s raw=%s [%s] %s' % (
                r['key'], r.get('chunk'), r.get('raw_start'), f, ctx(text, m, 36)))
