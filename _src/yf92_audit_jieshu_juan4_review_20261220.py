# -*- coding: utf-8 -*-
"""yf92：戒疏卷四 _REVIEW_new_51~52 逐項審計（只讀）。"""
import io
import json
import os
import re
from itertools import groupby

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(B, '定稿', 'jieshu.jsonl')
rows = [json.loads(x) for x in io.open(P, encoding='utf-8') if x.strip()]
j4 = [r for r in rows if (r.get('vol') or '') == '卷四']
FIELDS = ('source', 'display_source', 'translation')


def field_text(r, f):
    parts = [r.get(f) or '']
    parts.extend(s.get(f) or '' for s in (r.get('segments') or []))
    return '\n'.join(parts)


def ctx(text, m, width=36):
    a = max(0, m.start() - width)
    b = min(len(text), m.end() + width)
    return text[a:b].replace('\n', '⏎')


print('jieshu 總列 %d；卷四 %d' % (len(rows), len(j4)))
print('--- 卷四 chunk 連續區段 ---')
for key, grp in groupby(j4, key=lambda r: r.get('chunk')):
    g = list(grp)
    print('  %-18s %4d 列  %s ~ %s  raw %s-%s' % (
        key, len(g), g[0]['key'], g[-1]['key'], g[0].get('raw_start'), g[-1].get('raw_end')))

GROUPS = [
    ('內部-檔名標記', r'\b1[6-9][a-d]_卷四[上下]之[一二三]'),
    ('內部-孤立卷標', r'(?m)^\s*卷四[上下]之[一二三]\s*$'),
    ('內部-段落ID', r'\b1[6-9][a-d]_\d{2,4}\b'),
    ('內部-四位ID', r'(?<![0-9])0{2,3}[0-9]{1,2}(?![0-9])'),
    ('Markdown-星號', r'\*[^*]*\*|\*(?=\[)'),
    ('Markdown-其餘', r'\*\*|###|^> '),
    ('空括號', r'（）|\(\s*\)'),
    ('組字式', r'〔[^\]]+\+[^\]]+〕|［[^\]]+\+[^\]]+］|\[[^\]]+\+[^\]]+\]'),
    ('同字相校', r'「([^」]+)」(?:疑作|同|之|當為|為|即)「\1」|原文「([^」]+)」為「\2」|原文作「([^」]+)」[^\n]{0,12}本多作「\3」'),
    ('義理-比丘尼', r'比丘總共有一百七十八'),
    ('錯字-識譏', r'識教尼人戒|第\s*23\s*戒|－\s*識|-\s*識'),
    ('錯字-據掘', r'據地戒'),
    ('換算-搩手', r'一搩手（四尺）'),
    ('錯字-襲褻', r'襲狎'),
    ('己已-律文', r'安佛在下房，已在上房住|已在非座|已在下座|已在後行|已在下經行處|已在非道|人坐已立'),
    ('己已-校注', r'說五語已|「已」當為「已」|「已」同「已」|原文「已」當作「已」'),
    ('圖表-不存在', r'附有一張圖表|查閱前文所附的圖表|七藥配四諍九品表'),
    ('訛字-眼藥鏡', r'眼藥鏡|挑耳鏡'),
    ('音義-栓梐', r'入栓|栓（bi）|「陛／栓」|栓也'),
    ('訛字-臘䞋', r'臘身衣'),
    ('栗粟', r'栗散小?王'),
    ('吡毗', r'拒吡|吡〔毀吡尼〕|毀吡尼'),
    ('襪韤', r'襪子（「襪」同「襪」）|「裹」同「裏」'),
    ('編遍', r'「編」為「編／遍」'),
    ('藏經編號', r'No\.\s*714-F'),
    ('引文-期其', r'期同船者|其同船者'),
    ('通假-寮撩', r'後寮高也|寮通撩'),
    ('地名-拘俱', r'拘睒彌|俱睒彌國'),
    ('用語-越比尼', r'越比尼罪'),
    ('微處-洒酒', r'洒水擊半白|酒〔飲酒〕'),
    ('語氣-雙重否定', r'並非不會招致世俗譏嫌醜惡'),
    ('拼音-無調', r'\bqin\b|\bqing\b|\bzi\b'),
    ('模板-前綴', r'(?m)^\s*(疏文|記文)：'),
    ('模板-白話標籤', r'(?m)・白話翻譯：|^\s*白話：'),
    ('重複標題', r'(二、食尼指授食戒。){2}|食尼指授食戒。食尼指授食戒。'),
    ('跋文-標籤', r'【疏文】【跋文】|【序文】|No\. 714-F'),
]

print('\n--- 命中統計（卷四；source/display_source/translation）---')
for name, pat in GROUPS:
    rx = re.compile(pat)
    hits = []
    for r in j4:
        for f in FIELDS:
            text = field_text(r, f)
            for m in rx.finditer(text):
                hits.append((r['key'], f, ctx(text, m)))
    print('%-22s %4d' % (name, len(hits)))
    for key, f, c in hits[:4]:
        print('    %s [%s] %s' % (key, f, c))

print('\n--- 同字相校全部位置 ---')
rx = re.compile(GROUPS[8][1])
for r in j4:
    for f in FIELDS:
        text = field_text(r, f)
        for m in rx.finditer(text):
            print('  %s [%s] %s' % (r['key'], f, ctx(text, m, 50)))
