# -*- coding: utf-8 -*-
"""yf72：業疏卷四 _REVIEW_new_38~41 逐項審計（只讀）。"""
import io
import json
import os
import re
from collections import Counter, defaultdict

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(B, '定稿', 'yeshu.jsonl')
rows = [json.loads(x) for x in io.open(P, encoding='utf-8') if x.strip()]
j4 = [r for r in rows if (r.get('vol') or '') == '卷四']

FIELDS = ('display_source', 'translation')


def field_text(r, f):
    parts = [r.get(f) or '']
    parts.extend(s.get(f) or '' for s in (r.get('segments') or []))
    return '\n'.join(parts)


def ctx(text, m, width=30):
    a = max(0, m.start() - width)
    b = min(len(text), m.end() + width)
    return text[a:b].replace('\n', '⏎')


GROUPS = [
    ('結構-雙羯磨標籤', r'【羯磨文】\s*【羯磨文】'),
    ('結構-內部ID', r'(?<![0-9A-Za-z_])\d+[ab]_\d+(?![0-9A-Za-z_])'),
    ('結構-重複夾註-受前受後', r'舊云受前受後者非'),
    ('結構-重複夾註-尼師壇', r'世云為尼師制又不識揲故謂之壇者謬矣'),
    ('結構-重複夾註-閏四月', r'近閏四月僧錄司曉告令閏四月十六結夏謬哉'),
    ('結構-重複夾註-二界可解', r'二界可解'),
    ('結構-重複書名括注', r'《薩婆多論》〔《薩婆多論》〕|《薩婆多論》（《薩婆多論》）'),
    ('結構-外部底本標記', r'四分律刪補隨機羯磨卷上|四分律刪補隨機羯磨卷002（略）|四分律刪補隨機羯磨卷下（略）'),
    ('結構-僧祇律卷次', r'摩訶僧祇律.{0,20}第四十卷|摩訶僧祇律.{0,20}二十七|第四十卷|二十七卷'),
    ('結構-道宣跋文', r'右道宣比丘以唐貞觀中'),
    ('結構-小界缺題', r'爾許比丘集結小界'),
    ('字面-金票', r'金票|票'),
    ('字面-昆', r'昆尼|昆婆沙|修多羅昆尼|違法昆尼|昆'),
    ('字面-冥猿', r'冥猿|冥置|寘猿|寘置'),
    ('字面-蒲閣尼', r'蒲閣尼|佉閣尼|蒲闍尼|佉闍尼'),
    ('字面-飽瓜', r'飽瓜|匏瓜'),
    ('字面-擎鉢前宵', r'擎鉢前宵|擎鉢前胸'),
    ('字面-長衣', r'沒有是長衣|汝有是長衣'),
    ('字面-頓草', r'頓草|輭草'),
    ('字面-本日懺摩', r'本日懺摩|本曰懺摩'),
    ('字面-兩儀', r'釋成兩儀|釋成兩懺'),
    ('字面-闇王', r'闇王|闍王'),
    ('字面-跋閣', r'跋閣|跋闍'),
    ('字面-辯袈', r'辯袈|澼褺|擗褺'),
    ('字面-自乞', r'自乞餘用|白已餘用'),
    ('字面-紗穀', r'紗穀|紗縠'),
    ('字面-跺迦羅毗', r'跺迦羅毗|𨃓迦羅毗'),
    ('字面-蔈', r'蔈|蕤'),
    ('字面-禍福', r'禍福無門|福禍無門'),
    ('字面-鷲巢', r'鷲巢|鸞巢'),
    ('字面-涕淨', r'以水涕淨|以水滴淨'),
    ('字面-俱貪著', r'俱貪著之意|俱淨貪著之意'),
    ('字面-同搏', r'同「搏」|同「博」'),
    ('字面-銅鑢', r'銅鑢|銅鐝|銅橛'),
    ('字面-姪女', r'姪女家|婬女家'),
    ('字面-盆', r'減盆|次盆|小盆|減鉢|次鉢|小鉢'),
    ('字面-榮祿', r'榮祿匪傾|榮祿匪及|榮祿匪頒'),
    ('字面-僧得施', r'五時僧得施法|六非時僧得施法'),
    ('字面-痟', r'乾痟|痟痛'),
    ('字面-泌部', r'泌部|沁部|沁州'),
    ('字面-聽許', r'聽許|雨安居'),
    ('字面-懸空括號', r'……\)|\)……|義加受法云\)|以水涕淨已'),
]

print('yeshu 總列 %d；卷四 %d' % (len(rows), len(j4)))
print('--- 卷四 key 前綴分布 ---')
def keyprefix(key):
    m = re.match(r'^(\d+[a-z]?)_', key)
    return m.group(1) if m else key.split('_')[0]


print(Counter(keyprefix(r['key']) for r in j4).most_common())
print('--- 卷四 chunk 分布 ---')
print(Counter((r.get('vol'), r.get('chunk')) for r in j4).most_common())

print('\n--- 命中統計（卷四；display_source/translation）---')
for name, pat in GROUPS:
    rx = re.compile(pat)
    hits = []
    for r in j4:
        for f in FIELDS:
            text = field_text(r, f)
            for m in rx.finditer(text):
                hits.append((r['key'], f, ctx(text, m)))
    print('%-26s %4d' % (name, len(hits)))
    for key, f, c in hits[:3]:
        print('    %s [%s] %s' % (key, f, c))

print('\n--- 卷四之一～四 標記位置 ---')
rx = re.compile(r'卷四之[一二三四]')
for r in j4:
    for f in FIELDS:
        text = field_text(r, f)
        for m in rx.finditer(text):
            print('  %s %s raw=%s [%s] %s' % (
                r['key'], r.get('chunk'), r.get('raw_start'), f, ctx(text, m, 40)))

print('\n--- 卷四末尾 90 列 ---')
for r in j4[-90:]:
    s = (r.get('display_source') or '').replace('\n', '⏎')[:70]
    print('  %s | %s | %s | %s | %s' % (
        r['key'], r.get('chunk'), r.get('label'), r.get('raw_start'), s))
