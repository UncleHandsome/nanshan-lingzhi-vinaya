# -*- coding: utf-8 -*-
"""義鈔 翻譯材料（批次腳本 JSONL 版，重翻用）。

* 來源：定稿/yichao.jsonl（274 個單位，依定稿順序）
* 超過 1000 字的 4 個大段，照舊 509 段版（_舊_yichao_before_dispfix_20261124.jsonl）
  的原本段界切回小段（標點歸屬用 zhichi_cut，重組後與現行原文逐字相同）。
* 每檔：提示詞＋原文；每段 `## <key>`，正文用 display_source（有句讀）
* 上限 1000 漢字/檔
"""
import io
import json
import os
import re
import sys

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(B, '_src'))
from mk_pian_translate_materials import PROMPT  # noqa: E402
from zhichi_cut import cut_source  # noqa: E402

SRC = os.path.join(B, '定稿', 'yichao.jsonl')
OLDF = os.path.join(B, '定稿', '_舊_yichao_before_dispfix_20261124.jsonl')
OUT = os.path.join(B, '義鈔_翻譯材料_20261129')
LIMIT = 1000

HAN = re.compile(r'[\u4e00-\u9fff]')


def han(s):
    return len(HAN.findall(s or ''))


def hz(s):
    return ''.join(HAN.findall(s or ''))


def build_sections(rows, old, limit):
    curkeys = set(str(r['key']) for r in rows)

    def split_big(r):
        text = (r.get('display_source') or r.get('source') or '').strip()
        k = str(r['key'])
        c = hz(text)
        if len(c) <= limit:
            return None
        started, acc, parts = False, '', []
        for o in old:
            ok = str(o['key'])
            if not started:
                if ok == k:
                    started = True
                else:
                    continue
            t = hz(o.get('display_source') or o['source'])
            acc += t
            parts.append((ok, t))
            if acc == c:
                break
            if len(acc) > len(c):
                return None
        if acc != c or len(parts) < 2:
            return None
        if any(ok != k and ok in curkeys for ok, _ in parts):
            return None
        if any(len(t) > limit for _, t in parts):
            return None
        out, start = [], 0
        for ok, t in parts:
            end = start + len(t)
            out.append((ok, cut_source(text, start, end)))
            start = end
        if ''.join(x[1] for x in out) != text:
            return None
        return out

    secs, splits = [], []
    for r in rows:
        text = (r.get('display_source') or r.get('source') or '').strip()
        parts = split_big(r)
        if parts:
            for ok, txt in parts:
                secs.append(dict(key=ok, text=txt, h=han(txt),
                                 vol=r.get('vol') or '', chunk=r.get('chunk') or ''))
            splits.append((str(r['key']), [ok for ok, _ in parts]))
        else:
            secs.append(dict(key=str(r['key']), text=text, h=han(text),
                             vol=r.get('vol') or '', chunk=r.get('chunk') or ''))
    return secs, splits


def main():
    rows = [json.loads(x) for x in io.open(SRC, encoding='utf-8') if x.strip()]
    old = [json.loads(x) for x in io.open(OLDF, encoding='utf-8') if x.strip()]
    secs, splits = build_sections(rows, old, LIMIT)

    files, cur, curh = [], [], 0
    for s in secs:
        if s['h'] > LIMIT:
            if cur:
                files.append(cur)
                cur, curh = [], 0
            files.append([s])
            continue
        if curh + s['h'] > LIMIT:
            files.append(cur)
            cur, curh = [], 0
        cur.append(s)
        curh += s['h']
    if cur:
        files.append(cur)

    if os.path.isdir(OUT):
        for fn in os.listdir(OUT):
            if re.match(r'^義鈔_\d+\.md$', fn):
                os.remove(os.path.join(OUT, fn))
    else:
        os.makedirs(OUT)

    total = len(files)
    stats = {}
    for i, f in enumerate(files, 1):
        volchunks = []
        for s in f:
            vc = s['vol'] + ('／' + s['chunk'] if s['chunk'] else '')
            if not volchunks or volchunks[-1][0] != vc:
                volchunks.append([vc, s['key'], s['key']])
            else:
                volchunks[-1][2] = s['key']
        lines = ['# 義鈔 翻譯材料（%02d／%02d）' % (i, total), '', PROMPT, '---', '',
                 '## 材料說明（勿輸出）', '',
                 '- 依《義鈔》定稿順序排列；`##` 後面是代號，就是 JSONL 的 key。',
                 '- 【鈔文】是《義鈔》原文（含原典自注），要全部翻譯；原文照錄，不改字。',
                 '- 本檔原文合計約 %d 字。' % sum(s['h'] for s in f)]
        lines.append('- 本檔範圍：%s' % '；'.join('%s（%s–%s）' % (vc, a, b) if a != b else '%s（%s）' % (vc, a)
                                               for vc, a, b in volchunks))
        lines += ['', '---', '']
        for s in f:
            lines += ['## %s' % s['key'], '', '【鈔文】' + s['text'], '']
        io.open(os.path.join(OUT, '義鈔_%02d.md' % i), 'w', encoding='utf-8',
                newline='\n').write('\n'.join(lines).rstrip() + '\n')
        for s in f:
            k = (s['vol'], s['chunk'])
            stats[k] = stats.get(k, [0, 0])
            stats[k][0] += 1
            stats[k][1] += s['h']

    io.open(os.path.join(OUT, 'Step1_翻譯提示詞.md'), 'w', encoding='utf-8',
            newline='\n').write('# Step 1｜逐段翻譯提示詞（批次腳本 JSONL 版）\n\n' + PROMPT)
    step2_src = os.path.join(B, '行事鈔資持記_翻譯材料_第02_03篇_20261129',
                             'Step2_名相辭典整理提示詞.md')
    step2 = (io.open(step2_src, encoding='utf-8').read()
             if os.path.isfile(step2_src) else '# Step 2｜名相辭典整理提示詞\n')
    io.open(os.path.join(OUT, 'Step2_名相辭典整理提示詞.md'), 'w', encoding='utf-8',
            newline='\n').write(step2)

    readme = ['# 義鈔 翻譯材料（重翻用）', '',
              '- 依 `定稿/yichao.jsonl` 順序；原本 274 個單位（含 GAP 補段），其中 4 個超過 1000 字的大段'
              '**照舊 509 段版切回小段**，共 %d 段。' % len(secs),
              '- 每檔上限 **1000 漢字**：小段合併到接近 1000；現在已沒有單段超過 1000。',
              '- 每檔開頭都有提示詞（直接翻譯＋共用核心＋批次 JSONL 輸出）；`## <key>` 的 key 就是 JSONL 的 key。',
              '- 原文用 `display_source`（有句讀）；原典自注照錄，照提示詞一併譯出。',
              '',
              '## 大段切回舊版段界（4 段）', '',
              '| 原段 | 切回 | 段數 |', '|:--|:--|--:|']
    for k, ks in splits:
        readme.append('| %s | %s–%s | %d |' % (k, ks[0], ks[-1], len(ks)))
    readme += ['', '| 卷 | 單位 | 原文漢字 |', '|:--|--:|--:|']
    for (v, ch), (n, h) in stats.items():
        readme.append('| %s／%s | %d | %d |' % (v, ch, n, h))
    readme += ['| **合計** | **%d** | **%d** |' % (len(secs), sum(s['h'] for s in secs)), '',
               '共 %d 檔。' % total]
    io.open(os.path.join(OUT, 'README.md'), 'w', encoding='utf-8', newline='\n').write(
        '\n'.join(readme) + '\n')
    print('files', total, 'units', len(secs), 'total_han', sum(s['h'] for s in secs))
    print('splits:', [(k, len(ks), ks[0], ks[-1]) for k, ks in splits])


if __name__ == '__main__':
    main()
