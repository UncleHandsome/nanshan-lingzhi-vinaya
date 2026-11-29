# -*- coding: utf-8 -*-
"""行事鈔資持記 卷首、第01篇：重翻翻譯材料（依 AI 編排對位）。

* 對位：卷首_對位.json（55 單元）、第01篇_對位.json（34 單元）
* 每檔：提示詞＋該批原文；每段 `## 鈔N` / `## Pxxx`，照對位順序（鈔文在前、記文在後）
* 上限 1000 漢字/檔；單元太大只沿 P 段邊界分檔，不切斷段落
"""
import io
import json
import os
import re
import sys

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(B, '_src'))
from mk_pian_translate_materials import PROMPT  # noqa: E402

SRC = os.path.join(B, '行事鈔資持記_分段材料_卷首_第01篇_20261129')
OUT = os.path.join(B, '行事鈔資持記_翻譯材料_卷首_第01篇_20261129')
LIMIT = 1000

HAN = re.compile(r'[\u4e00-\u9fff]')
HEAD_RE = re.compile(r'^(\d+\s*)?釋[\u4e00-\u9fff]{1,8}篇(?:\([^)]*\))?\s*釋[\u4e00-\u9fff]{1,8}篇\s*')

SCOPES = [
    ('卷首', '卷首'),
    ('第01篇', '第01篇'),
]


def han(s):
    return len(HAN.findall(s or ''))


def build_sections(scope):
    mat = json.load(io.open(os.path.join(SRC, '%s_分段對照.json' % scope), encoding='utf-8'))
    al = json.load(io.open(os.path.join(SRC, '%s_對位.json' % scope), encoding='utf-8'))
    cmap = {c['key']: c['source'] for c in mat['chao']}
    jmap = {u['p']: u['source'] for u in mat['ji']}
    head_note = ''
    first_p = mat['ji'][0]['p']
    m = HEAD_RE.match(jmap[first_p])
    if scope == '第01篇' and m:
        head_note = m.group(0).strip()
        jmap[first_p] = jmap[first_p][m.end():].strip()

    units = []
    for u in al['units']:
        secs = []
        for k in u['chao']:
            secs.append(dict(key='鈔' + k, kind='鈔', text=cmap[k], h=han(cmap[k])))
        for p in u['ji']:
            secs.append(dict(key='P' + p, kind='記', text=jmap[p], h=han(jmap[p])))
        units.append(dict(id=u['id'], note=u.get('note') or '', secs=secs,
                          h=sum(s['h'] for s in secs)))
    return units, head_note, first_p


def make_blocks(units):
    """單元 ≤1000 整組成 block；>1000 只沿段邊界切成數個 block（鈔文留第一塊）。"""
    blocks = []
    for u in units:
        if u['h'] <= LIMIT:
            blocks.append(dict(secs=u['secs'], units=[u['id']], part=0, nparts=1))
            continue
        nparts = max(2, -(-u['h'] // LIMIT))
        chao = [s for s in u['secs'] if s['kind'] == '鈔']
        ji = [s for s in u['secs'] if s['kind'] == '記']
        parts, cur, curh = [], [], sum(s['h'] for s in chao)
        cur = list(chao)
        for s in ji:
            if s['h'] > LIMIT:
                # 單一 CBETA 段落本身超過上限：先收掉前面部分，讓它自己一檔（不切段落）
                if cur:
                    parts.append(cur)
                    cur, curh = [], 0
                parts.append([s])
                continue
            if curh + s['h'] > LIMIT and any(x['kind'] == '記' for x in cur):
                parts.append(cur)
                cur, curh = [], 0
            cur.append(s)
            curh += s['h']
        if cur:
            parts.append(cur)
        for pi, p in enumerate(parts, 1):
            blocks.append(dict(secs=p, units=[u['id']], part=pi, nparts=len(parts)))
    return blocks


def pack(blocks):
    """把相鄰 block 併成 ≤1000 字一檔（oversized block 單獨一檔）。"""
    bh = [sum(s['h'] for s in b['secs']) for b in blocks]
    nb = len(blocks)
    cum = [0]
    for x in bh:
        cum.append(cum[-1] + x)
    INF = 10 ** 9
    dp, prev = {0: 0}, {}
    for e in range(1, nb + 1):
        best, bs = INF, None
        if bh[e - 1] > LIMIT:
            if e - 1 in dp and dp[e - 1] + 1 < best:
                best, bs = dp[e - 1] + 1, e - 1
        else:
            total, st = 0, e - 1
            while st >= 0 and total + bh[st] <= LIMIT:
                total += bh[st]
                if st in dp:
                    cand = dp[st] + 1
                    if cand < best or (cand == best and (bs is None or st < bs)):
                        best, bs = cand, st
                st -= 1
        if bs is not None:
            dp[e] = best
            prev[e] = bs
    groups, e = [], nb
    while e > 0:
        groups.append((prev[e], e))
        e = prev[e]
    groups.reverse()
    return [blocks[a:b] for a, b in groups]


def main():
    if not os.path.isdir(OUT):
        os.makedirs(OUT)
    for fn in os.listdir(OUT):
        if fn.endswith('.md'):
            os.remove(os.path.join(OUT, fn))

    step2_src = os.path.join(B, '行事鈔資持記_翻譯材料_第02_03篇_20261129',
                             'Step2_名相辭典整理提示詞.md')
    if os.path.isfile(step2_src):
        io.open(os.path.join(OUT, 'Step2_名相辭典整理提示詞.md'), 'w', encoding='utf-8',
                newline='\n').write(io.open(step2_src, encoding='utf-8').read())
    io.open(os.path.join(OUT, 'Step1_翻譯提示詞.md'), 'w', encoding='utf-8',
            newline='\n').write('# Step 1｜逐段翻譯提示詞（批次腳本 JSONL 版）\n\n' + PROMPT)

    readme = ['# 行事鈔資持記 卷首、第01篇 重翻翻譯材料', '',
              '- 依 AI 編排對位（卷首 55 單元、第01篇 34 單元）。',
              '- 每檔：提示詞＋原文；`## 鈔N` / `## Pxxx` 照對位順序（鈔文在前、記文在後）。',
              '- 每檔上限 1000 漢字；大單元只沿 CBETA 段落邊界分檔，不切斷段落。',
              '- 單一 CBETA 段落本身超過 1000 字者（卷首 P9=3198、P11=1077、P93=1360）不切段，該檔會超過 1000 字。', '']

    for scope, _ in SCOPES:
        units, head_note, first_p = build_sections(scope)
        blocks = make_blocks(units)
        files = pack(blocks)
        total = len(files)
        readme += ['## %s' % scope, '',
                   '- 單元 %d、段 %d、原文 %d 字、%d 檔。' % (
                       len(units), sum(len(u['secs']) for u in units),
                       sum(u['h'] for u in units), total), '']
        for i, group in enumerate(files, 1):
            secs, uids, notes = [], [], []
            for b in group:
                secs += b['secs']
                for uid in b['units']:
                    if uid not in uids:
                        uids.append(uid)
            hsum = sum(s['h'] for s in secs)
            lines = ['# %s 重翻材料（%02d／%02d）' % (scope, i, total), '', PROMPT, '---', '',
                     '## 材料說明（勿輸出）', '',
                     '- 依《行事鈔資持記》%s 的編排對位順序；`##` 後面是代號（JSONL 的 key）。' % scope,
                     '- 【鈔文】是《行事鈔》舊分段，【記文】是《資持記》CBETA 段落；都要翻。',
                     '- 原文照錄，不改字；本檔原文合計約 %d 字。' % hsum,
                     '- 本檔單元：%s' % '、'.join(uids)]
            if head_note and any(s['key'] == 'P' + first_p for s in secs):
                lines.append('- （篇首科文，不譯）' + head_note)
            lines += ['', '---', '']
            for s in secs:
                label = '【鈔文】' if s['kind'] == '鈔' else '【記文】'
                lines += ['## %s' % s['key'], '', label + s['text'], '']
            fn = '%s_%02d.md' % (scope, i)
            io.open(os.path.join(OUT, fn), 'w', encoding='utf-8', newline='\n').write(
                '\n'.join(lines).rstrip() + '\n')
        print('%s: units %d, files %d' % (scope, len(units), total))

    io.open(os.path.join(OUT, 'README.md'), 'w', encoding='utf-8', newline='\n').write(
        '\n'.join(readme) + '\n')
    print('WROTE', OUT)


if __name__ == '__main__':
    main()
