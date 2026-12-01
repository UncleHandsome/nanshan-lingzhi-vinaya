# -*- coding: utf-8 -*-
"""產「業疏 第01篇 J↔S 重對位材料」（rt2 沒有第01篇）。

第01篇疏文範圍 S1–S724、羯磨文 J0101–J0156；因總量較大，切成 4 個 S 區段檔，
每檔都附全部 J 段（方便 AI 對照），只要求對本檔 S 區段給 unit。
"""
import io
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mk_yeshu_hebian_materials as H

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(B, '材料', '19_業疏第01篇_J對S重對位材料')
PROMPT = ('把【羯磨文】J 段對到本檔 S 區段的【疏文】S 段：依文意、換科／換義處；'
          '可一對多、多對一；本區段若只有疏文沒有羯磨文，用 jm:[]；'
          'J 的主要疏文若在其他區段檔，可在 note 寫「跨檔：S…」。只輸出 JSON：'
          '{"scope":"第01篇（S…–S…）","units":[{"jm":["J0101"],"shu":["S0001"],"note":"…"}]}')
CHUNKS = [(1, 180), (181, 360), (361, 540), (541, 724)]


def main():
    jm = H.parse_jm()
    segs, _ = H.build_ys()
    name, paras = jm[0]
    js = [p for p in paras if len(H.han(p)) >= 4]
    jblocks = ['J01%02d' % (i + 1) for i in range(len(js))]
    os.makedirs(OUT, exist_ok=True)
    stats = []
    for ci, (a, b) in enumerate(CHUNKS, 1):
        lines = ['# 業疏 第01篇 集法緣成 — J↔S 重對位材料（%d／%d，S%d–S%d）' % (ci, len(CHUNKS), a, b), '',
                 '## 提示詞', '', PROMPT, '', '---', '',
                 '## 一、《隨機羯磨》J 段（全部；本檔只處理 S%d–S%d）' % (a, b), '']
        for code, txt in zip(jblocks, js):
            lines += ['### ' + code, '', txt.strip(), '']
        lines += ['## 二、《業疏》疏文 S 段（本檔範圍 S%04d–S%04d）' % (a, b), '']
        for k in range(a - 1, b):
            sid = 'S%04d' % (k + 1)
            key, si, lab, txt = segs[k]
            lines += ['### %s｜`%s`｜seg%d｜%s' % (sid, key, si, lab), '', txt.strip(), '']
        lines += ['---', '', '## 回覆格式（只輸出 JSON）', '',
                  '```json',
                  '{"scope":"第01篇（S%d–S%d）","units":[{"jm":["…"],"shu":["S…"],"note":"…"}]}' % (a, b),
                  '```', '']
        path = os.path.join(OUT, '01_第01篇_集法緣成_J對S_part%d.md' % ci)
        io.open(path, 'w', encoding='utf-8', newline='\n').write('\n'.join(lines).rstrip() + '\n')
        stats.append((ci, a, b, len(js), b - a + 1, os.path.getsize(path)))
    readme = ['# 業疏 第01篇 J↔S 重對位材料', '',
              'rt2.txt 沒有第01篇；本篇疏文 S1–S724、羯磨文 J0101–J0156。', '',
              '- 切成 4 個 S 區段檔（見下表），每檔都附全部 J 段，只要求回覆本檔 S 區段的 units。',
              '- 回覆 JSON 合併後，S1–S724 每段都要被某個 unit 覆蓋（疏有而羯磨文無者用 jm:[]）。',
              '- 同一 J 若跨區段，回覆的 note 寫「跨檔：S…」，合併時保留一次並補上另一段 S。', '',
              '| 檔 | S 範圍 | J 數 | S 數 | bytes |', '|:--|:--|--:|--:|--:|']
    for ci, a, b, nj, ns, size in stats:
        readme.append('| `01_第01篇_集法緣成_J對S_part%d.md` | S%d–S%d | %d | %d | %d |'
                      % (ci, a, b, nj, ns, size))
    io.open(os.path.join(OUT, 'README.md'), 'w', encoding='utf-8',
            newline='\n').write('\n'.join(readme) + '\n')
    for s in stats:
        print(s)


if __name__ == '__main__':
    main()
