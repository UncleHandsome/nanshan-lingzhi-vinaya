# -*- coding: utf-8 -*-
"""yf88：戒疏卷二 _REVIEW_new_50 逐項審計（只讀）。"""
import io
import json
import os
import re
from collections import Counter
from itertools import groupby

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(B, '定稿', 'jieshu.jsonl')
rows = [json.loads(x) for x in io.open(P, encoding='utf-8') if x.strip()]
j2 = [r for r in rows if (r.get('vol') or '') == '卷二']
FIELDS = ('source', 'display_source', 'translation')


def field_text(r, f):
    parts = [r.get(f) or '']
    parts.extend(s.get(f) or '' for s in (r.get('segments') or []))
    return '\n'.join(parts)


def ctx(text, m, width=30):
    a = max(0, m.start() - width)
    b = min(len(text), m.end() + width)
    return text[a:b].replace('\n', '⏎')


print('jieshu 總列 %d；卷二 %d' % (len(rows), len(j2)))
print('--- 卷二 chunk 連續區段 ---')
for key, grp in groupby(j2, key=lambda r: r.get('chunk')):
    g = list(grp)
    print('  %-18s %4d 列  %s ~ %s  raw %s-%s' % (
        key, len(g), g[0]['key'], g[-1]['key'], g[0].get('raw_start'), g[-1].get('raw_end')))

GROUPS = [
    ('內部-檔名標記', r'\b0[5-9][a-d]_卷二[上下]之[一二三]'),
    ('內部-孤立卷標', r'(?m)^\s*卷二[上下]之[一二三]\s*$'),
    ('內部-raw_start', r'raw_start'),
    ('內部-數字偏移', r'174082|174139'),
    ('內部-條號ID', r'\b0{3,4}[0-9]\b|09[ab]_0\d+'),
    ('圖表-模板按語', r'CBETA 電子文本圖檔（GIF）未隨純文字呈現'),
    ('圖表-作圖', r'作圖|圖中可見'),
    ('考訂-頌頒', r'「頌」字音誤|頒字音誤|逆頌譏醜|逆頒譏醜|明其頒位'),
    ('考訂-橛槶', r'槶|橛|巨月反|椿也|樁也'),
    ('考訂-勃敕', r'勃豔反|敕豔反|覘'),
    ('撞字-汰汏', r'「汰」名作「汰」|「汏」名作「汰」|汏'),
    ('撞字-役伇', r'「役」同「役」|「伇」同「役」|伇'),
    ('撞字-擯', r'「擯」同「擯」'),
    ('形訛-杭杌', r'轉想當杭|轉想當杌'),
    ('脫字-二是', r'一是眾生，二是|二知道是眾生'),
    ('形訛-遠身', r'劍輪遠身|劍輪遶身|劍輪繞身'),
    ('形訛-後亼', r'後亼|从入、一'),
    ('用語-擴擯', r'「擴」即「擯」字異體|形近訛字'),
    ('用語-梅旃', r'梅陀羅|旃陀羅'),
    ('反切-戶甘', r'戶甘反|音 hān|音 hán'),
    ('譯漏-互向說', r'互向說|對方自己向自己說麁語|對方向自己說麁語'),
    ('譯漏-非作歹', r'指非作歹而過度|指為非作歹而過度'),
    ('體例-元照題署', r'大宋餘杭沙門\s*元照\s*述'),
    ('體例-白話前綴', r'(?m)^\s*(疏文|記文)：'),
    ('體例-按標籤', r'（※按：|〔按：|〔查證說明〕：|（註：'),
    ('體例-鈔記', r'《鈔記》'),
]

print('\n--- 命中統計（卷二；source/display_source/translation）---')
for name, pat in GROUPS:
    rx = re.compile(pat)
    hits = []
    for r in j2:
        for f in FIELDS:
            text = field_text(r, f)
            for m in rx.finditer(text):
                hits.append((r['key'], f, ctx(text, m)))
    print('%-24s %4d' % (name, len(hits)))
    for key, f, c in hits[:4]:
        print('    %s [%s] %s' % (key, f, c))

print('\n--- 圖表模板按語全部位置 ---')
rx = re.compile(r'CBETA 電子文本圖檔（GIF）未隨純文字呈現')
for r in j2:
    for f in FIELDS:
        text = field_text(r, f)
        if rx.search(text):
            n = len(rx.findall(text))
            print('  %s [%s] %d 次 %s' % (r['key'], f, n, ctx(text, rx.search(text), 50)))
