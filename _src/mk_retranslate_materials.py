# -*- coding: utf-8 -*-
"""產出「資持記【記文】淺譯重譯」送譯材料（參照備覽翻譯流程 2026-12-23）。

背景：定稿七書「空譯文（完全沒翻）」= 0，皆已翻好。但資持記（zhichi）有 336 段
【記文】的既有譯文與原文漢字序列相似度 >0.80（202 段 >0.90），即只換少數虛詞、
加引號，幾乎照搬文言（如「寄語來學，細覽斯文」「肯斆諸佛，而甘同鬼畜」），
與「白話對照本」定位不符。本腳本把這些段重切成送譯材料，交外部重譯，
回覆後走「翻譯回覆 → 審閱 → apply_reply_all.py --book zhichi --apply」標準流程。

格式完全比照 _src/翻譯流程_20261223.md 第 1／3 節（＝ render_prompt_page.TRANSLATE）：
- 檔首第一行固定翻譯提示詞＋模板，不加任何書名／來源／說明前言。
- 每段 `## <定稿 key>` ＋ `【原文】<有句讀原文>` ＋ `【白話】`（留空）。
- 每檔約 1500 原文漢字（比照備覽 1500 字版）、以完整段收尾，序號在一書內全域連續。
- 另產 批次紀錄.md（含篩選標準、相似度分檔、誤報提醒、重點段 key、套用流程）與
  覆核清單.csv（供送譯前先剔除名相列舉／科判短句等不宜硬翻者）。

執行：python -X utf8 _src/mk_retranslate_materials.py
"""
import csv
import difflib
import io
import json
import os
import re

import render_prompt_page as RPP

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(B, '補譯材料_資持記記文_1500字_20261224')
BOOK = 'zhichi'
LABEL = '記文'
MIN_LEN = 20       # 原文漢字數下限（太短的科判不納入）
THRESH = 0.80      # 相似度上限（高於此視為「淺譯／照搬」候選）
BATCH_CHARS = 1500 # 每檔目標原文漢字數（完整段收尾；比照備覽 1500 字版）


def han(s):
    return ''.join(re.findall(r'[\u4e00-\u9fff]', s or ''))


def is_name_list(a):
    """粗略判定是否為純名相列舉／科判（頓號特多、無動詞性白話），供覆核清單標記。"""
    if a.count('、') >= 6:
        return True
    if len(a) <= 32 and not re.search(r'[，。；：]', a):
        return True
    return False


def main():
    rows = [json.loads(l) for l in io.open(
        os.path.join(B, '定稿', BOOK + '.jsonl'), encoding='utf-8')]
    cand = []
    for d in rows:
        for s in (d.get('segments') or []):
            if s.get('label') != LABEL:
                continue
            a = han(s.get('source'))
            c = han(s.get('translation'))
            if len(a) < MIN_LEN or not c:
                continue
            r = difflib.SequenceMatcher(None, a, c).ratio()
            if r > THRESH:
                cand.append({
                    'key': d['key'], 'vol': d.get('vol', ''),
                    'ratio': r, 'chars': len(a),
                    'source': (s.get('source') or '').strip(),
                    'old_tr': (s.get('translation') or '').strip(),
                })
    # 依定稿順序（不改 key 順序）
    keys = [d['key'] for d in rows]
    order = {k: i for i, k in enumerate(keys)}
    cand.sort(key=lambda x: order.get(x['key'], 10**9))

    os.makedirs(OUT, exist_ok=True)
    # 切檔：每檔約 BATCH_CHARS 原文漢字，完整段收尾（不切斷段落）
    batches, cur, acc = [], [], 0
    for c in cand:
        if cur and acc + c['chars'] > BATCH_CHARS:
            batches.append(cur); cur, acc = [], 0
        cur.append(c); acc += c['chars']
    if cur:
        batches.append(cur)

    prompt = RPP.TRANSLATE.rstrip()
    files = []
    for i, batch in enumerate(batches, 1):
        fn = '%s_%03d_%s.txt' % (BOOK, i, '記文淺譯重譯')
        fp = os.path.join(OUT, fn)
        parts = [prompt]
        for c in batch:
            parts.append('## %s\n\n【原文】%s\n\n【白話】' % (c['key'], c['source']))
        io.open(fp, 'w', encoding='utf-8', newline='\n').write('\n\n'.join(parts) + '\n')
        files.append((fn, len(batch), sum(x['chars'] for x in batch)))

    # 覆核清單 CSV
    with io.open(os.path.join(OUT, '覆核清單.csv'), 'w', encoding='utf-8-sig', newline='') as f:
        w = csv.writer(f)
        w.writerow(['key', 'vol', '相似度', '原文漢字數', '疑似名相或科判(可剔除)', '原文前60字'])
        for c in cand:
            w.writerow([c['key'], c['vol'], '%.3f' % c['ratio'], c['chars'],
                        '是' if is_name_list(han(c['source'])) else '',
                        c['source'].replace('\n', ' ')[:60]])

    # 批次紀錄
    hi90 = sum(1 for c in cand if c['ratio'] > 0.90)
    hi95 = sum(1 for c in cand if c['ratio'] > 0.95)
    nameish = sum(1 for c in cand if is_name_list(han(c['source'])))
    rec = [
        '# 批次紀錄：資持記【記文】淺譯重譯材料（2026-12-24）',
        '',
        '## 性質（先讀）',
        '- 這**不是「漏翻／沒翻」**：七書定稿「空譯文」= 0，全部已翻好。',
        '- 本批是**既有譯文過度貼近原文**（只換虛詞、加引號，幾乎照搬文言）的段落，重新送譯成白話。',
        '- 依 `_src/翻譯流程_20261223.md` 第 1 節用**翻譯提示詞**（無現成譯文／不採用舊譯），',
        '  回覆後仍須過第 5 節審閱，再走 `apply_reply_all.py --book zhichi --apply`。',
        '',
        '## 來源與篩選',
        '- 唯一資料來源：`定稿/zhichi.jsonl`（資持記，合編本《記文》即此書）。',
        '- 篩選：label=記文、原文漢字 ≥%d、既有譯文非空、'
        '原文與譯文漢字序列 `SequenceMatcher.ratio() > %.2f`。' % (MIN_LEN, THRESH),
        '- 命中 **%d 段**、原文漢字合計 **%d 字**；'
        '其中 >0.90 者 %d 段、>0.95 者 %d 段。' % (
            len(cand), sum(c['chars'] for c in cand), hi90, hi95),
        '- 代號＝定稿 `key`（唯一，不跳號、不改 Order）；vol 依定稿。',
        '- 分檔：每檔約 %d 原文漢字、完整段收尾，共 %d 檔；檔首直接提示詞，無前言。' % (
            BATCH_CHARS, len(batches)),
        '',
        '## 送譯前請先複核（重要）',
        '- 相似度是用演算法篩的**候選**，摻有「名相列舉」（如「得、非得、同分、命根……」）',
        '  與「科判短句」（「標中」「初科」），這類本就不宜硬翻。',
        '- `覆核清單.csv` 的「疑似名相或科判」欄已粗略標記約 %d 段，'
        '建議先人工勾掉再送譯，避免把名相表誤當未譯。' % nameish,
        '- 報告點名、務必重譯的警策／論義段（附定稿 key 與相似度）：',
        '  - `11845`（0.927）「寄語來學，細覽斯文……早須改跡」（書頁 149／PDF p.150）',
        '  - `12401`（0.949）「肯斆諸佛，而甘同鬼畜，不知何意乎」'
        '（書頁 354／PDF p.355，反詰語氣，勿誤譯為「願意效法」）',
        '  - `12122`（0.970）指廣中、`12457`（0.971）十對文解犯中，'
        '其餘詳見覆核清單。',
        '',
        '## 檔案清單',
    ]
    for fn, n, ch in files:
        rec.append('- `%s`：%d 段／%d 原文漢字' % (fn, n, ch))
    rec += [
        '',
        '## 送譯與套用流程',
        '1. 先勾掉 `覆核清單.csv` 中不宜重譯的段，再整份（含提示詞）送翻譯。',
        '2. 譯者只填【白話】，不得增刪／合併／拆段、不得改【原文】與代號。',
        '3. 收回覆先備份原件 → 接審閱提示詞送審 → '
        '`python -X utf8 _src/apply_reply_all.py --reply <回覆> --book zhichi`（dry-run，errors 0 才繼續）',
        '   → 加 `--apply` 寫回定稿 → `build_all.py` 或 §3.2 流程重建 → 兩支驗證腳本 errors 0。',
    ]
    io.open(os.path.join(OUT, '批次紀錄.md'), 'w', encoding='utf-8', newline='\n').write(
        '\n'.join(rec) + '\n')

    print('產出 %d 檔，%d 段／%d 原文漢字，覆核清單 %d 列（疑似名相／科判 %d）' % (
        len(batches), len(cand), sum(c['chars'] for c in cand), len(cand), nameish))
    for fn, n, ch in files:
        print('  %s：%d 段／%d 字' % (fn, n, ch))


if __name__ == '__main__':
    main()
