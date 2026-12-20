# -*- coding: utf-8 -*-
"""yf105：抽取前面各輪 REVIEW 的「建議／可補／宜統一／體例」項，供逐條核對。"""
import glob
import io
import os
import re

B = r'C:\Users\lionc\OneDrive\桌面\XW\三大部'
OUT = os.path.join(B, '_src', 'yf105_suggestions_out.txt')
PAT = re.compile(r'建議|可加|宜加|可補|可註|可略|可統一|凡例|封面|頁尾|頁首|目錄|排版|按語|可保留|可見|亦可|不妨|宜|應當|建議|待|尚未|仍未|但|不過')

files = sorted(glob.glob(os.path.join(B, '_src', '_REVIEW_batch_*.txt')) +
               glob.glob(os.path.join(B, '_src', '_REVIEW_new_*.txt')) +
               glob.glob(os.path.join(B, '_src', '_REVIEW_hebian*.txt')) +
               glob.glob(os.path.join(B, '_src', '_REVIEW_zhichi*.txt')))

lines = []
for f in files:
    name = os.path.basename(f)
    with io.open(f, encoding='utf-8', errors='replace') as fh:
        for i, raw in enumerate(fh, 1):
            s = raw.strip()
            if not s:
                continue
            if PAT.search(s):
                lines.append('%s:%d\t%s' % (name, i, s[:600]))

with io.open(OUT, 'w', encoding='utf-8') as fh:
    fh.write('\n'.join(lines) + '\n')
print('寫出 %s，共 %d 行' % (OUT, len(lines)))
