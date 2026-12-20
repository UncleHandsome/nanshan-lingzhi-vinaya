# -*- coding: utf-8 -*-
"""yf90：依 _REVIEW_new_50 修正戒疏卷二定稿（source 受底本座標保護，只改顯示／譯文）。"""
import io
import json
import os
import re

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(B, '定稿', 'jieshu.jsonl')
rows = [json.loads(x) for x in io.open(P, encoding='utf-8') if x.strip()]
idx = {r['key']: i for i, r in enumerate(rows)}
changes = []
SAFE = ('display_source', 'translation')


def apply_text(r, old, new, fields=SAFE):
    n = 0
    for f in fields:
        v = r.get(f) or ''
        if old in v:
            r[f] = v.replace(old, new)
            n += 1
    for s in (r.get('segments') or []):
        for f in fields:
            v = s.get(f) or ''
            if old in v:
                s[f] = v.replace(old, new)
                n += 1
    return n


def apply_rx(r, pattern, repl, fields=SAFE, flags=0):
    rx = re.compile(pattern, flags)
    n = 0
    for f in fields:
        v = r.get(f) or ''
        v2, k = rx.subn(repl, v)
        if k:
            r[f] = v2
            n += k
    for s in (r.get('segments') or []):
        for f in fields:
            v = s.get(f) or ''
            v2, k = rx.subn(repl, v)
            if k:
                s[f] = v2
                n += k
    return n


def apply_all(old, new, fields=SAFE):
    n = 0
    for r in rows:
        n += apply_text(r, old, new, fields)
    return n


TEMPLATE = '（按：原典此處附有圖表，CBETA 電子文本圖檔（GIF）未隨純文字呈現，今文僅存「作圖」「圖中可見」等語。）'

# ---------- 一、chunk 錯標 ----------
r = rows[idx['06c_卷二上之二_0028b']]
if r.get('chunk') == '卷二上之一':
    r['chunk'] = '06c_卷二上之二'
    changes.append('06c_卷二上之二_0028b chunk 卷二上之一→06c_卷二上之二')
else:
    changes.append('06c_卷二上之二_0028b chunk 已非錯值：%s' % r.get('chunk'))

# ---------- 二、內部條號／raw_start 外洩 ----------
n = apply_text(rows[idx['06c_卷二上之二_0039']],
               '置於下條 0040【疏文】之首', '置於下一條疏文之首')
changes.append('0039 內部條號 0040 清除 %d 處' % n)

n = apply_text(rows[idx['07b_卷二上之三_0023']], '（見0027節）', '（見下文疏文）')
changes.append('0023 內部條號 0027 清除 %d 處' % n)

n = apply_text(rows[idx['09a_卷二下之二_0023']],
               '故 raw_start 自 174082 移至 174139。前列所舉實計十一戒（下條 09a_0025 記文總計',
               '故本列自「汙家」起。前列所舉實計十一戒（下一條記文總計')
changes.append('09a_0023 raw_start／內部條號清除 %d 處' % n)

n = apply_text(rows[idx['09b_卷二下之二_0048']],
               '前條 09b_0046 註文作', '前一條註文作')
changes.append('09b_0048 內部條號清除 %d 處' % n)

n = apply_text(rows[idx['09c_卷二下之二_0001']],
               '參前條 09b_0091', '參見前一條')
changes.append('09c_0001 內部條號清除 %d 處' % n)

n = apply_all('下接 0027 律文「取衣」', '下接後面律文「取衣」')
changes.append('全書下接 0027 清除 %d 處' % n)

# ---------- 三、圖表缺失按語重整 ----------
n = apply_text(rows[idx['05d_卷二上之一_0026']], TEMPLATE,
               '（按：原典此處言「為圖括之」，顯示原有圖表；CBETA 電子文本未附圖檔，今文僅存圖表位置之說明。）')
changes.append('05d_0026 為圖括之按語改寫 %d 處' % n)

n = apply_text(rows[idx['07b_卷二上之三_0016']], TEMPLATE,
               '（按：原典此處原有「五心五取」圖表，CBETA 電子文本未附圖檔；今文僅存圖表前後之說明。）')
changes.append('07b_0016 形勝處按語改寫 %d 處' % n)

n = apply_text(rows[idx['08a_卷二下之一_0012']], TEMPLATE,
               '（按：原典此處原有「剋心」句法圖表，CBETA 電子文本未附圖檔，今文僅存圖表位置與前後說明。）')
changes.append('08a_0012 剋心圖按語改寫 %d 處' % n)

for k in ('08a_卷二下之一_0013', '08a_卷二下之一_0014'):
    n = apply_text(rows[idx[k]], '\n\n' + TEMPLATE, '')
    changes.append('%s 重複圖表按語刪除 %d 處' % (k, n))

n = apply_text(rows[idx['06c_卷二上之二_0016']],
               '現在繪圖來顯示。\n\n（按：',
               '現在繪圖來顯示。\n\n（按：原典此處言「作圖示之」，顯示原有圖表；CBETA 電子文本未附圖檔，今文僅存圖表位置與前後說明。）\n\n（按：')
changes.append('06c_0016 補作圖示之圖表按語 %d 處' % n)

# ---------- 四、考訂按語與譯文 ----------
n = apply_text(rows[idx['05a_卷二上之一_0011']],
               '四斷其命。」「心」字以下',
               '四斷其命。」（按：底本「二是」下脫「知」字，白話依《成實論》補譯「知道是眾生」。）「心」字以下')
changes.append('0011 補底本脫「知」字按語 %d 處' % n)

n = apply_text(rows[idx['05c_卷二上之一_0007']],
               '依《經典釋文》當作「戶甘反」，音 hān）',
               '依《經典釋文》當作「戶甘反」；中古音近 hán，今國語標準讀 hān）')
changes.append('0007 戶甘反音讀區分 %d 處' % n)

n = apply_text(rows[idx['07b_卷二上之三_0027']],
               '《行事鈔資持記》（簡稱《鈔記》）',
               '《行事鈔》與《資持記》')
changes.append('0027 《鈔記》釋義統一 %d 處' % n)

# ---------- 五、題署標籤 ----------
r = rows[idx['05a_卷二上之一_0001']]
if r.get('label') == '疏文':
    r['label'] = '序文'
    changes.append('0001 元照題署 label 疏文→序文')
for s in (r.get('segments') or []):
    if s.get('label') == '疏文':
        s['label'] = '序文'
        changes.append('0001 segment 元照題署 label 疏文→序文')

# ---------- 六、全書 jieshu 體例統一（只動譯文） ----------
n = apply_rx_all = 0
for r in rows:
    n += apply_rx(r, r'(?m)^(疏文|記文)：', '')
changes.append('全書譯文移除疏文：／記文：前綴 %d 處' % n)

n = 0
for r in rows:
    n += apply_text(r, '（※按：', '（按：')
    n += apply_text(r, '〔按：', '（按：')
    n += apply_text(r, '〔查證說明〕：依北涼譯本', '（按：查證說明——依北涼譯本')
    n += apply_text(r, '（註：', '（按：')
changes.append('全書校按標籤統一為（按：） %d 處' % n)

# ---------- 寫回 ----------
with io.open(P, 'w', encoding='utf-8', newline='\n') as f:
    for r in rows:
        f.write(json.dumps(r, ensure_ascii=False, sort_keys=False) + '\n')

print('戒疏卷二定稿修正完成，列數 %d' % len(rows))
for c in changes:
    print('  -', c)
