# -*- coding: utf-8 -*-
"""yf84：行事鈔卷中 _REVIEW_new_48~49 逐項審計（只讀）。"""
import io
import json
import os
import re
from collections import Counter
from itertools import groupby

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(B, '定稿', 'xingshichao.jsonl')
rows = [json.loads(x) for x in io.open(P, encoding='utf-8') if x.strip()]
zhong = [r for r in rows if (r.get('vol') or '') == '卷中']
FIELDS = ('source', 'display_source', 'translation')


def field_text(r, f):
    parts = [r.get(f) or '']
    parts.extend(s.get(f) or '' for s in (r.get('segments') or []))
    return '\n'.join(parts)


def ctx(text, m, width=30):
    a = max(0, m.start() - width)
    b = min(len(text), m.end() + width)
    return text[a:b].replace('\n', '⏎')


print('xingshichao 總列 %d；卷中 %d' % (len(rows), len(zhong)))
print('--- 卷中 chunk 連續區段 ---')
for key, grp in groupby(zhong, key=lambda r: r.get('chunk')):
    g = list(grp)
    print('  %-10s %4d 列  %s ~ %s  raw %s-%s' % (
        key, len(g), g[0]['key'], g[-1]['key'], g[0].get('raw_start'), g[-1].get('raw_end')))

GROUPS = [
    ('結構-粗體', r'\*\*'),
    ('結構-斜體梵語', r'\*[A-Za-zāīūṃḥśṣṇṭḍṛ]+(\*[A-Za-zāīūṃḥśṣṇṭḍṛ]+)*\*'),
    ('結構-星號條列', r'(?m)^\s*\*\s'),
    ('結構-短橫條列', r'(?m)^\s*-\s'),
    ('結構-孤立右括號', r'(?m)^\s*〕\s*$'),
    ('結構-GAP', r'GAP[-\d]*'),
    ('結構-AI前言', r'以下為逐條反覆校核|以下為逐條核校'),
    ('結構-內部條號', r'第\s*\d+\s*條|第\s*\d+\s*則'),
    ('結構-來源檔名篇題', r'(?m)^\d+\s+\S+篇（中[一二三四]'),
    ('結構-鈔文後句號', r'【鈔文】。'),
    ('結構-標題中鈔文', r'【鈔文】\s*\d+\s'),
    ('漏譯-第二解', r'隨有佛法處用何等錢|第二解'),
    ('重複-此篇來意', r'此篇來意[^\n]{0,80}今為諸篇|此篇來意[^\n]{0,80}指式軌定'),
    ('重複-乃至下篇', r'乃至下篇，同犯吉羅'),
    ('重複-師心冥犯', r'師心冥犯大罪'),
    ('重複-乘高履危', r'乘高履危之類'),
    ('重複-私度衣鉢', r'今官不許私度'),
    ('字面-僧綱', r'僧綱|僧網'),
    ('字面-羊違反', r'羊違反|羊達反|羊逆反'),
    ('字面-叉摘', r'叉摘却牙目淨|又摘却牙目淨'),
    ('字面-穀殼', r'殼／殼|穀通'),
    ('字面-鉤衣鍋', r'鉤衣鍋|鉤衣\[金\*刮\]|𮢏'),
    ('字面-鏢穳', r'鏢穳|𥎞|音同「鑽」'),
    ('字面-秉行', r'乘行|秉行'),
    ('字面-所想異', r'所心異|所想異'),
    ('字面-大數', r'大數|萬萬為億|千萬為億'),
    ('字面-二十一億', r'二十一億四十千歲|十四億四十千歲'),
    ('字面-五十億', r'五十億六十千歲|五十七億六十千歲'),
    ('字面-淫婬', r'淫|婬'),
    ('字面-注註', r'原注|原註|夾注|夾註|小注|校註|校注'),
    ('字面-學悔', r'學悔沙彌|學悔比丘'),
    ('字面-二名不並', r'二名不並|同時並列出現'),
    ('字面-像似寶物', r'像似寶物|似寶物'),
    ('字面-巢狀括號', r'（《善見律》說像麻子（芝麻粒）那麼大）'),
    ('字面-洋銅', r'洋銅器|洋銅'),
    ('系統-毘昆', r'昆(?!蟲|明|侖)|毘'),
    ('系統-竭羯', r'竭磨|羯磨'),
    ('系統-己已', r'已(?:在上房|已有想|為已|固執已見|已長衣|屬已定|非已物|已身|已故衣|已乞|已為他|已物|欲作非法|所作非|床及已|大於已)|己'),
    ('字面-佉闍尼', r'法闇尼|佉闇尼|佉闍尼'),
    ('字面-麁毳', r'麁裝|毳裝'),
    ('字面-徒徙', r'徒著餘處|徙著餘處'),
    ('字面-鍵鎔', r'鍵鎔|鍵\[金\*咨\]'),
    ('字面-六種相狀', r'六種相狀|善識其種相者'),
    ('字面-偷蘭遮', r'偷蘭遮|波羅夷'),
    ('字面-無根遮', r'若遮無根無餘作|無根無餘'),
    ('字面-且旦', r'且受四藥|旦受四藥|傳本作「且」'),
    ('字面-必盜', r'必盜而供養'),
    ('字面-九百千歲', r'九百千歲'),
    ('字面-搩磔', r'搩手|磔手'),
    ('字面-恆恒', r'恆|恒'),
    ('字面-浣澣', r'浣|澣'),
]

print('\n--- 命中統計（卷中；source/display_source/translation）---')
for name, pat in GROUPS:
    rx = re.compile(pat)
    hits = []
    for r in zhong:
        for f in FIELDS:
            text = field_text(r, f)
            for m in rx.finditer(text):
                hits.append((r['key'], f, ctx(text, m)))
    print('%-24s %4d' % (name, len(hits)))
    for key, f, c in hits[:3]:
        print('    %s [%s] %s' % (key, f, c))
