# -*- coding: utf-8 -*-
"""第02篇「補譯」材料：只補上次 AI 回覆缺的段落；並刪掉已翻完的批次材料。

缺段（依 new2.txt 比對）：
  鈔114（uncertain）；P227、P250（uncertain）；
  單元 02-018（鈔130、131、132、133、P256）、02-019（鈔134、P257、P258）整組未回。
"""
import io
import json
import os
import re
import sys

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(B, '_src'))
from mk_pian_translate_materials import PROMPT  # noqa: E402

SRC = os.path.join(B, '行事鈔資持記_原文重編材料_第02_03篇_20261129')
OUT = os.path.join(B, '行事鈔資持記_翻譯材料_第02_03篇_20261129')

HAN = re.compile(r'[\u4e00-\u9fff]')


def han(s):
    return len(HAN.findall(s or ''))


def main():
    mat = json.load(io.open(os.path.join(SRC, '材料對照.json'), encoding='utf-8'))
    ch = [c for c in mat['chapters'] if c['no'] == 2][0]
    cm = {r['key']: r['source'] for r in ch['chao']}
    jm = {u['p']: u['source'] for u in ch['ji']}

    # 檔名, 標題, 材料說明(額外), 段列表
    plan = [
        ('第02篇_補譯_01.md', '補譯 01（缺段：鈔114、P227）', [
            '- 本檔補：**鈔114**（前次存疑：「中食施者亦爾」出處不明，請重新處理）、**P227**（前次存疑：「分二」所指不明）。',
            '- 鈔118 已翻過，只是列在 P227 前面供上下文，不必重翻。',
        ], [('鈔114', '鈔', '114'), ('鈔118', '鈔', '118'), ('P227', '記', '227')]),
        ('第02篇_補譯_02.md', '補譯 02（缺段：P250）', [
            '- 本檔補：**P250**（前次存疑：「限分自然，四方六十三步，四維則剩二十餘步」的計算與指代）。',
            '- 鈔127 已翻過，只是列在 P250 前面供上下文，不必重翻。',
        ], [('鈔127', '鈔', '127'), ('P250', '記', '250')]),
        ('第02篇_補譯_03.md', '補譯 03（缺段：單元 02-018、02-019 整組）', [
            '- 本檔補：單元 **02-018**（鈔130、131、132、133＋P256）與 **02-019**（鈔134＋P257、258）；',
            '  上次回覆整批漏掉，這次整組給。',
        ], [('鈔130', '鈔', '130'), ('鈔131', '鈔', '131'), ('鈔132', '鈔', '132'),
            ('鈔133', '鈔', '133'), ('P256', '記', '256'),
            ('鈔134', '鈔', '134'), ('P257', '記', '257'), ('P258', '記', '258')]),
    ]

    made = []
    for fname, subtitle, extra, secs in plan:
        total = 0
        body = []
        for key, kind, k in secs:
            src = cm[k] if kind == '鈔' else jm[k]
            total += han(src)
            body += ['## %s' % key, '', '【%s】%s' % ('鈔文' if kind == '鈔' else '記文', src), '']
        lines = ['# 第02篇 翻譯材料・%s' % subtitle, '', PROMPT, '---', '',
                 '## 材料說明（勿輸出）', '',
                 '- 這是第02篇的「補譯」材料：只補之前缺的段落。',
                 '- 依「鈔文＋記文」對位順序排列；`##` 後面是代號，就是 JSONL 的 key。',
                 '- 【鈔文】是《行事鈔》原文，【記文】是《資持記》原文。',
                 '- 原文照錄，不改字；本檔原文合計約 %d 字。' % total]
        lines += extra
        lines += ['', '---', ''] + body
        io.open(os.path.join(OUT, fname), 'w', encoding='utf-8',
                newline='\n').write('\n'.join(lines).rstrip() + '\n')
        made.append(fname)
        print(fname, 'segments', len(secs), 'han', total)

    # 刪掉已處理完／已被補譯取代的第02篇批次材料（保留 new2.txt、第03篇材料、提示詞檔）
    removed = []
    for fn in sorted(os.listdir(OUT)):
        if re.match(r'^第02篇_\d+\.md$', fn):
            os.remove(os.path.join(OUT, fn))
            removed.append(fn)
    print('removed', len(removed), removed)

    # 更新 README 檔數表
    rp = os.path.join(OUT, 'README.md')
    if os.path.isfile(rp):
        t = io.open(rp, encoding='utf-8').read()
        t = re.sub(r'\| 第02篇 \| \d+ \|', '| 第02篇 | 補譯 3 檔（原 16 檔已翻完，刪除） |', t)
        io.open(rp, 'w', encoding='utf-8', newline='\n').write(t)
        print('README updated')


if __name__ == '__main__':
    main()
