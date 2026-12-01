# -*- coding: utf-8 -*-
"""第14篇完整重配材料（不切 50K）。

每檔＝原 `第14篇_句級重編材料_N.md` 的完整內容：
  - 該區全部鈔文（含夾註）＋全部記文
  - 不挑「未配」、不切 50K、不把鈔/記拆檔
原因：舊版只挑全域未配且有 50K 切檔，導致真正對應的記文不在同一檔，
      AI 無法配對（例：GAP30-12 的記文 P2049 已被配走，不在未配清單）。
"""
import io
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mk_ju_unproduced_materials as U

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(B, '材料', '01_行事鈔資持記_句級重編')
OUT = os.path.join(B, '材料', '22_行事鈔資持記_第14篇_跨檔配對材料')
PROMPT = ('本檔＝第14篇原第{N}區的完整內容，同時含【鈔文】與【記文】。'
          '請把鈔文依記文換段處切段（代號 鈔<key>-<n>），配成 unit：'
          '{"scope":"第14篇_part{N}","segs":{…},'
          '"units":[{"chao":["鈔563-1"],"ji":["P1396"],"note":"…"}]}。'
          '沒有對應記文者 note 說明、ji 留空；沒有對應鈔文者 note 說明、chao 留空。')


def main():
    chao, ji = U.parse_material(14)
    os.makedirs(OUT, exist_ok=True)
    for f in os.listdir(OUT):
        if f.endswith('.md'):
            os.remove(os.path.join(OUT, f))
    stats = []
    for n in range(1, 7):
        t = io.open(os.path.join(SRC, '第14篇_句級重編材料_%d.md' % n),
                    encoding='utf-8').read()
        ks = [m.group(1) for m in re.finditer(r'(?m)^###\s+鈔([^\s（(]+)', t)]
        ps = [m.group(1) for m in re.finditer(r'(?m)^###\s+P(\d+)', t)]
        L = ['# 第14篇 完整重配材料 — 原第 %d 區（%d／6）' % (n, n), '',
             '## 提示詞', '', PROMPT.replace('{N}', str(n)), '',
             '> 本檔鈔 %d 個 key、記 %d 個 P（原 `第14篇_句級重編材料_%d.md` 全部）。'
             % (len(ks), len(ps), n), '',
             '---', '', '## 一、鈔文（%d 個 key）' % len(ks), '']
        for k in ks:
            L += ['## 鈔%s' % k, '', '【鈔文】%s' % chao.get(k, ''), '']
        L += ['## 二、記文（%d 個 P）' % len(ps), '']
        for p in ps:
            L += ['## P%s' % p, '', '【記文】%s' % ji.get(p, ''), '']
        fmt = ('{"scope":"第14篇_part%d","segs":{},"units":'
               '[{"chao":["…"],"ji":["P…"],"note":"…"}]}' % n)
        L += ['## 回覆格式（只輸出 JSON）', '', '```json', fmt, '```', '']
        name = '14篇_完整重配_part%d.md' % n
        data = '\n'.join(L)
        io.open(os.path.join(OUT, name), 'w', encoding='utf-8',
                newline='\n').write(data)
        stats.append((name, len(ks), len(ps), len(data.encode())))
        print(name, 'keys', len(ks), 'P', len(ps), 'bytes', len(data.encode()))

    readme = ['# 第14篇 完整重配材料（不切 50K）', '',
              '- 每檔＝原 `第14篇_句級重編材料_N.md` 的**完整內容**：全部鈔文＋全部記文。',
              '- 不再只挑「未配」、不再切 50K、不把鈔/記拆檔。',
              '- 原因：舊版挑未配＋50K 切檔，導致真正對應的記文不在同檔'
              '（例：GAP30-12 的記文 P2049 已被 AI 配到別處，不在未配清單），無法配對。',
              '- 一次餵一個 part；回覆 JSON：'
              '`{"scope":"第14篇_partN","segs":{…},"units":[{"chao":[…],"ji":[…],"note":…}]}`。', '',
              '| 檔 | 鈔 key | P | bytes |', '|:--|--:|--:|--:|']
    for name, nk, np_, sz in stats:
        readme.append('| `%s` | %d | %d | %d |' % (name, nk, np_, sz))
    io.open(os.path.join(OUT, 'README.md'), 'w', encoding='utf-8',
            newline='\n').write('\n'.join(readme) + '\n')
    print('DONE', len(stats))


if __name__ == '__main__':
    main()
