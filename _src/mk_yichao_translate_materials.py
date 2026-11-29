# -*- coding: utf-8 -*-
"""義鈔 翻譯材料（批次腳本 JSONL 版，重翻用）。

* 來源：定稿/yichao.jsonl（274 個單位，依定稿順序）
* 每檔：提示詞＋原文；每段 `## <key>`，正文用 display_source（有句讀）
* 上限 1000 漢字/檔，小段合併；單段本身超過 1000 就單獨一檔（不切斷段落）
"""
import io
import json
import os
import re
import sys

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(B, '_src'))
from mk_pian_translate_materials import PROMPT  # noqa: E402

SRC = os.path.join(B, '定稿', 'yichao.jsonl')
OUT = os.path.join(B, '義鈔_翻譯材料_20261129')
LIMIT = 1000

HAN = re.compile(r'[\u4e00-\u9fff]')


def han(s):
    return len(HAN.findall(s or ''))


def main():
    rows = [json.loads(x) for x in io.open(SRC, encoding='utf-8') if x.strip()]
    secs = []
    for r in rows:
        text = (r.get('display_source') or r.get('source') or '').strip()
        secs.append(dict(key=str(r['key']), text=text, h=han(text),
                         vol=r.get('vol') or '', chunk=r.get('chunk') or ''))

    files = []
    cur = []

    def flush():
        nonlocal cur
        if cur:
            files.append(cur)
            cur = []

    curh = 0
    for s in secs:
        if s['h'] > LIMIT:
            flush()
            curh = 0
            files.append([s])
            continue
        if curh + s['h'] > LIMIT:
            flush()
            curh = 0
        cur.append(s)
        curh += s['h']
    flush()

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
        fname = '義鈔_%02d.md' % i
        io.open(os.path.join(OUT, fname), 'w', encoding='utf-8',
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
              '- 依 `定稿/yichao.jsonl` 順序；274 個單位（含 GAP 補段），全部都是要翻的原文。',
              '- 每檔上限 **1000 漢字**：小段合併到接近 1000；單段本身超過 1000（4 段）就單獨一檔，不切斷段落。',
              '- 每檔開頭都有提示詞（直接翻譯＋共用核心＋批次 JSONL 輸出）；`## <key>` 的 key 就是 JSONL 的 key。',
              '- 原文用 `display_source`（有句讀）；原典自注照錄，照提示詞一併譯出。',
              '',
              '| 卷 | 單位 | 原文漢字 |', '|:--|--:|--:|']
    for (v, ch), (n, h) in stats.items():
        readme.append('| %s／%s | %d | %d |' % (v, ch, n, h))
    readme += ['| **合計** | **%d** | **%d** |' % (len(rows), sum(s['h'] for s in secs)), '',
               '共 %d 檔。' % total]
    io.open(os.path.join(OUT, 'README.md'), 'w', encoding='utf-8', newline='\n').write(
        '\n'.join(readme) + '\n')
    print('files', total, 'rows', len(rows), 'total_han', sum(s['h'] for s in secs))
    for i, f in enumerate(files, 1):
        print('義鈔_%02d.md' % i, 'secs', len(f), 'han', sum(s['h'] for s in f))


if __name__ == '__main__':
    main()
