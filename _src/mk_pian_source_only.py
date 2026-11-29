# -*- coding: utf-8 -*-
"""只給第02篇、第03篇的 CBETA 段落原文（給使用者重翻用）。"""
import io
import json
import os
import re

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SK = os.path.join(B, '定稿', 'zhichi_cbeta.jsonl')
OUT = os.path.join(B, '資持記_原文_第02_03篇_20261129')

# 篇首的科文篇題（「2 釋集僧篇(上一下)釋集僧篇」）不屬於正文，獨立成一行
HEAD_RE = re.compile(r'^(\d+\s*)?釋[\u4e00-\u9fff]{1,8}篇(?:\([^)]*\))?\s*釋[\u4e00-\u9fff]{1,8}篇\s*')


def main():
    sk = [json.loads(x) for x in io.open(SK, encoding='utf-8') if x.strip()]

    def find(name):
        for i, u in enumerate(sk):
            if ('釋%s篇' % name) in (u['source'] or ''):
                return i
        raise SystemExit('找不到 %s' % name)

    p2, p3, p4 = find('集僧'), find('足數'), find('受欲')
    if not os.path.isdir(OUT):
        os.makedirs(OUT)
    for fname, title, a, b in (
            ('第02篇_集僧通局_原文.txt', '第02篇　集僧通局', p2, p3),
            ('第03篇_足數眾相_原文.txt', '第03篇　足數眾相', p3, p4)):
        units = sk[a:b]
        lines = ['%s（CBETA 段落 %d 段）' % (title, len(units)), '']
        for i, u in enumerate(units):
            src = (u['source'] or '').strip()
            if i == 0:
                m = HEAD_RE.match(src)
                if m:
                    lines.append('篇題：%s' % m.group(0).strip())
                    lines.append('')
                    src = src[m.end():].strip()
            lines.append('P%s' % u['key'])
            lines.append(src)
            lines.append('')
        io.open(os.path.join(OUT, fname), 'w', encoding='utf-8',
                newline='\n').write('\n'.join(lines).rstrip() + '\n')
        print(fname, 'segments', len(units))

    readme = ['# 資持記 原文（第02篇、第03篇）', '',
              'CBETA 大正藏 T40n1805 的 `<p>` 段落，一段一單位；`P…` 是新單位編號。', '',
              '| 檔 | 段落數 |', '|:--|--:|',
              '| 第02篇_集僧通局_原文.txt | %d |' % (p3 - p2),
              '| 第03篇_足數眾相_原文.txt | %d |' % (p4 - p3)]
    io.open(os.path.join(OUT, 'README.md'), 'w', encoding='utf-8',
            newline='\n').write('\n'.join(readme) + '\n')
    print('WROTE', OUT)


if __name__ == '__main__':
    main()
