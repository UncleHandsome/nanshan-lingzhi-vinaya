# -*- coding: utf-8 -*-
"""《南山律在家備覽略編》送譯材料產生器（1500 字版，2026-12-23 v3）。

規則（與 _src/make_beilan_dinggao.py、_src/apply_gepian_reply.py 聯動）：
  - 純圖表段（含框線且無長散文行）：不翻譯，不進材料（網站用原文逐行顯示）。
  - 混合段（含框線且有長散文行，如 BL0257 濟緣釋云＋科判圖＋資持云）：
    散文行要翻、圖表行不翻，故**進材料**，【原文】用逐行 display_source
    （保留圖表行對齊；譯者照抄原文漢字、只把散文行翻成白話）。
    套用時 apply_gepian_reply.py 的「漢字相同視為回顯、不覆寫 display_source」
    保護會保留逐行圖表顯示，只更新【白話】。
  - 純散文段：進材料，【原文】用 source（display!=source 者用 display_source）。
  - 已有譯文段：不進材料（已翻）。
  - 按 BL 代號順序、約 1500 漢字/檔（完整段收尾），檔名
    `南山律在家備覽略編_NNN_<chunk>.txt`，檔首為 TRANSLATE 提示詞常數。

用法：
  python -X utf8 _src/make_beilan_materials.py
"""
import glob
import io
import json
import os
import re
import shutil

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(B, '南山律在家備覽略編_翻譯材料1500字')
HAN = re.compile(r'[\u4e00-\u9fff]')
BOX = set('┌┐└┘│├┤┬┴┼')
LIMIT = 1500
TRANSLATE = '''幫我翻成白話文 反覆確認直到沒有問題 照下面格式輸出

## 代號

【原文】完整原文

【白話】翻好的完整白話'''


def hanzi(s):
    return ''.join(HAN.findall(s or ''))


def has_long_prose(disp_text):
    # 與 make_beilan_dinggao.py 同判準：任一行無框線且漢字 >=20 即為長散文
    return any(len(hanzi(ln)) >= 20 for ln in (disp_text or '').split('\n')
               if not any(c in BOX for c in ln))


rows = [json.loads(l) for l in io.open(os.path.join(B, '定稿', 'beilan.jsonl'),
                                       encoding='utf-8') if l.strip()]
assert all(r['key'] == 'BL%04d' % (i + 1) for i, r in enumerate(rows))

# 備份舊材料（保留 _備份 子目錄）
if os.path.isdir(OUT):
    bak = os.path.join(B, '_src', '_備份_beilan材料_before_mixedfix_20261223')
    if not os.path.exists(bak):
        shutil.copytree(OUT, bak)
        print('backup ->', bak)
    for f in glob.glob(os.path.join(OUT, '*.txt')):
        os.remove(f)
os.makedirs(OUT, exist_ok=True)

selected = []
n_skip_pure = n_skip_tr = 0
for r in rows:
    disp = r.get('display_source') or r['source']
    src = r.get('source') or ''
    if (r.get('translation') or '').strip():
        n_skip_tr += 1
        continue
    if any(c in BOX for c in disp) and not has_long_prose(disp):
        n_skip_pure += 1
        continue
    # 混合段與 display!=source 段用逐行 display_source；純散文段用 source（單行）
    orig = disp if (any(c in BOX for c in disp) or disp != src) else src
    selected.append((r, orig))

# 打包：約 LIMIT 漢字/檔，完整段收尾；單段 >=600 漢字者單獨成檔（不與前段合併超標）
BIG = 600
files, cur, cur_chars = [], [], 0
for r, orig in selected:
    n = len(hanzi(orig))
    if cur and cur_chars + n >= LIMIT:
        files.append(cur)
        cur, cur_chars = [], 0
    if n >= BIG:
        if cur:
            files.append(cur)
            cur, cur_chars = [], 0
        files.append([(r, orig)])
        continue
    cur.append((r, orig))
    cur_chars += n
if cur:
    files.append(cur)

for idx, batch in enumerate(files, 1):
    chunk = batch[0][0].get('chunk') or '正文'
    # 檔名安全：去除檔名非法字元
    chunk = re.sub(r'[\\/:*?"<>|]', '', chunk)
    fn = '南山律在家備覽略編_%03d_%s.txt' % (idx, chunk)
    parts = [TRANSLATE]
    for r, orig in batch:
        parts.append('## %s\n\n【原文】%s\n\n【白話】' % (r['key'], orig))
    io.open(os.path.join(OUT, fn), 'w', encoding='utf-8', newline='\n').write('\n\n'.join(parts) + '\n')

print('wrote %d files, %d segments (skip pure-diagram %d, translated %d)'
      % (len(files), len(selected), n_skip_pure, n_skip_tr))
