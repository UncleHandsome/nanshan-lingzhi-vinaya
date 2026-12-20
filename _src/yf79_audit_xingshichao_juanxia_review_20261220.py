# -*- coding: utf-8 -*-
"""yf79：行事鈔卷下 _REVIEW_new_45~47 逐項審計（只讀）。"""
import io
import json
import os
import re
from collections import Counter

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(B, '定稿', 'xingshichao.jsonl')
rows = [json.loads(x) for x in io.open(P, encoding='utf-8') if x.strip()]
xia = [r for r in rows if (r.get('vol') or '') == '卷下']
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
    ('結構-GAP佔位符', r'GAP[-\d]*'),
    ('結構-AI校核前言', r'以下為逐條反覆校核'),
    ('結構-十八法缺漏', r'第十四至第十八法|詳見下方《資持記》補列'),
    ('結構-內部條號', r'第\s*\d+\s*條'),
    ('結構-鈔文白話標籤', r'【鈔文（白話）】'),
    ('結構-分卷標題', r'卷下之[一二三四]'),
    ('結構-MD粗體', r'\*\*'),
    ('結構-星號條列', r'(?m)^\s*\*\s'),
    ('結構-短橫條列', r'(?m)^\s*-\s'),
    ('結構-孤立右括號', r'(?m)^\s*〕\s*$'),
    ('結構-鈔文後句號', r'【鈔文】。'),
    ('結構-六作法失', r'六作法失不之義。六、'),
    ('結構-鈔文原註', r'【鈔文原註】'),
    ('結構-白話意譯', r'白話意譯'),
    ('結構-校勘標籤', r'\[校勘\]'),
    ('結構-雙重編號', r'\d+\.\s+[一二三四五六]、'),
    ('字面-木屐', r'木展|木屐'),
    ('字面-蒲闍尼', r'蒲闇尼|佉闇尼|蒲闍尼|佉闍尼'),
    ('字面-熱病', r'火大熟病|火大熱病'),
    ('字面-孔臼', r'孔白|孔臼'),
    ('字面-鵄頭', r'鵓頭|鵄頭'),
    ('字面-排蹙', r'排麤|排蹙'),
    ('字面-齗', r'上斷|出斷|上齗|出齗'),
    ('字面-葶藶', r'葦䔲|葶藶'),
    ('字面-臭澱', r'臭淚|臭澱'),
    ('字面-輿屍', r'興屍|興之|輿屍'),
    ('字面-六扃', r'六鳥|六烏|六局|六扃'),
    ('字面-揲葉', r'撲葉|揲葉'),
    ('字面-据', r'据|據'),
    ('字面-水几', r'水几|水凢|水卮'),
    ('系統-瞰', r'瞰'),
    ('系統-麩', r'麩|麨'),
    ('系統-昆', r'昆(?!蟲|明|侖)'),
    ('字面-尼昆婆沙', r'尼昆婆沙|毘尼毘婆沙'),
    ('字面-赤色', r'赤色|紅色'),
    ('字面-薩婆多中', r'今準《薩婆多》中：|今準《薩婆多》：中'),
    ('字面-音調', r'音\s*[a-z]+\s*[）)]|音\s*[a-z]+ˋ|音\s*[a-z]+ˊ'),
    ('字面-差音', r'ㄔㄞˋ|chài'),
    ('字面-袼膊', r'袼膊（袼膊）'),
    ('字面-六味', r'六味定者|甘、酸、辛、苦、澀'),
    ('字面-䩙', r'施鞓|鞓紐|衣鉤（鞓）|施䩙|䩙紐'),
    ('字面-槨', r'宏榔|宏槨'),
    ('字面-𨄔', r'護蹲|護𨄔'),
    ('字面-鍵𨩲', r'鏈錧|鍵錧|鍵𨩲'),
    ('字面-簏韋', r'篦韋|簏韋'),
    ('字面-橛', r'銅概|銅橛'),
    ('字面-挃', r'指桎|指挃'),
    ('字面-羈', r'翥|羈'),
    ('字面-墼', r'摯揩|墼揩'),
    ('字面-洋銅', r'洋銅'),
]

print('xingshichao 總列 %d；卷下 %d' % (len(rows), len(xia)))
print('--- 卷下 chunk 分布 ---')
print(Counter((r.get('vol'), r.get('chunk')) for r in xia).most_common())

print('\n--- 命中統計（卷下；source/display_source/translation）---')
for name, pat in GROUPS:
    rx = re.compile(pat)
    hits = []
    for r in xia:
        for f in FIELDS:
            text = field_text(r, f)
            for m in rx.finditer(text):
                hits.append((r['key'], f, ctx(text, m)))
    print('%-24s %4d' % (name, len(hits)))
    for key, f, c in hits[:3]:
        print('    %s [%s] %s' % (key, f, c))

print('\n--- 卷下之一～四 標記位置 ---')
rx = re.compile(r'卷下之[一二三四]')
for r in xia:
    for f in ('display_source', 'translation'):
        text = field_text(r, f)
        for m in rx.finditer(text):
            print('  %s %s raw=%s [%s] %s' % (
                r['key'], r.get('chunk'), r.get('raw_start'), f, ctx(text, m, 36)))
