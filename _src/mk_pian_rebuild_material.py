# -*- coding: utf-8 -*-
"""產生「第02篇〈集僧通局〉／第03篇〈足數眾相〉」重編材料（人工直接重編用）。

每篇一份：
  Part A：CBETA 段落原文（一段一單位，標新單位 key）
  Part B：現行白話（依舊 row 順序，標舊 key → 新單位 key）
  Part C：回填格式（每段一行，留白給人切／填）
"""
import io
import json
import os
import re

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SK = os.path.join(B, '定稿', 'zhichi_cbeta.jsonl')
Z = os.path.join(B, '定稿', 'zhichi.jsonl')
OUT = os.path.join(B, '資持記_重編材料_第02_03篇_20261129')

LABEL_RE = re.compile(r'^\s*(?:【(?:疏文|記文|鈔文|律文|註文|序文)】\s*)+')


def strip_label(t):
    return LABEL_RE.sub('', (t or '').strip())


def main():
    sk = [json.loads(x) for x in io.open(SK, encoding='utf-8') if x.strip()]
    rows = [json.loads(x) for x in io.open(Z, encoding='utf-8') if x.strip()]
    by_row = {str(r['key']): r for r in rows}

    # 篇起點：含「釋X篇」的單位
    def find(name):
        for i, u in enumerate(sk):
            if ('釋%s篇' % name) in (u['source'] or ''):
                return i
        raise SystemExit('找不到 %s' % name)

    p2 = find('集僧')
    p3 = find('足數')
    p4 = find('受欲')
    pian = [
        ('第02篇_集僧通局', '第02篇〈集僧通局〉', p2, p3),
        ('第03篇_足數眾相', '第03篇〈足數眾相〉', p3, p4),
    ]
    if not os.path.isdir(OUT):
        os.makedirs(OUT)

    for fname, title, a, b in pian:
        units = sk[a:b]
        # 舊 row（依 raw 位置排序），只收在本篇單位出現過的
        keys = []
        for u in units:
            for k in u['old_keys']:
                if k not in keys:
                    keys.append(k)
        keys.sort(key=lambda k: (by_row[k].get('raw_start', 10 ** 9), int(k)))
        row2units = {}
        for u in units:
            for k in u['old_keys']:
                row2units.setdefault(k, []).append(u['key'])

        lines = ['# %s：重編材料（CBETA 段落為準）' % title, '',
                 '本篇 CBETA 段落：**%d 段**（下列 Part A）；舊定稿 row：**%d 筆**（Part B）。'
                 % (len(units), len(keys)),
                 '',
                 '## 用法',
                 '',
                 '1. 以 Part A 的 CBETA 段落為單位（一段一段）；把 Part B 的白話重切、重組到各段。',
                 '2. **不改字、不增刪、不重譯**；只調整段落歸屬（必要時可移動標點位置）。',
                 '3. 結果寫在 Part C 的「【P…】白話：」後面（或另存新檔回傳）。',
                 '4. 某段白話若本來就對，直接照抄即可。',
                 '',
                 '---',
                 '',
                 '## Part A：CBETA 段落原文',
                 '']
        for u in units:
            src = (u['source'] or '').strip()
            lines.append('### 【P%s】（舊 row：%s）' % (u['key'], '、'.join(u['old_keys'])))
            lines.append('')
            lines.append('原文：%s' % src)
            lines.append('')
        lines += ['---', '', '## Part B：現行白話（舊 row 順序）', '']
        for k in keys:
            r = by_row[k]
            tr = strip_label(r.get('translation'))
            tr = re.sub(r'\n{3,}', '\n\n', tr).strip()
            lines.append('### 〔舊 row %s → P%s〕' % (k, '、P'.join(row2units.get(k, []))))
            lines.append('')
            lines.append(tr if tr else '（此 row 無白話）')
            lines.append('')
        lines += ['---', '', '## Part C：回填區（每段一段白話）', '']
        for u in units:
            lines.append('【P%s】白話：' % u['key'])
            lines.append('')
        io.open(os.path.join(OUT, fname + '.md'), 'w', encoding='utf-8',
                newline='\n').write('\n'.join(lines) + '\n')
        print(fname, 'units', len(units), 'old rows', len(keys))

    readme = ['# 資持記 重編材料（第02、03篇）', '',
              '以 **CBETA 大正藏 T40n1805 的 `<p>` 段落**為單位，人工把現行白話重切／重組。',
              '',
              '| 檔 | 篇 | CBETA 段數 |',
              '|:--|:--|--:|']
    for fname, title, a, b in pian:
        readme.append('| %s.md | %s | %d |' % (fname, title, b - a))
    readme += ['',
               '兩檔格式相同：Part A 原文段落（P＋新單位 key）、Part B 現行白話（標舊 row → 新單位）、'
               'Part C 回填區。',
               '不改字、不增刪、不重譯，只重切段落。']
    io.open(os.path.join(OUT, 'README.md'), 'w', encoding='utf-8',
            newline='\n').write('\n'.join(readme) + '\n')
    print('WROTE', OUT)


if __name__ == '__main__':
    main()
