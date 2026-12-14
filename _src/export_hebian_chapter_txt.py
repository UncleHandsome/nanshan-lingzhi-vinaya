# -*- coding: utf-8 -*-
"""合編本（docs/hebian/p001..p035）→ 每一章一份簡單 TXT（原文＋白話）。

用法：
  python -X utf8 _src/export_hebian_chapter_txt.py
  python -X utf8 _src/export_hebian_chapter_txt.py --outdir 合編本TXT_20261214
"""
import argparse
import io
import os
import re

import export_hebian_books as EB


def clean(s):
    s = (s or '').replace('\r\n', '\n')
    s = re.sub(r'\n{3,}', '\n\n', s)
    return s.strip()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--outdir', default='合編本TXT_20261214')
    a = ap.parse_args()
    out = os.path.join(EB.B, a.outdir)
    os.makedirs(out, exist_ok=True)
    total = 0
    for i, (cid, label, stem) in enumerate(EB.HB_NAV['chapters'], 1):
        t = io.open(os.path.join(EB.HB_DIR, stem + '.html'), encoding='utf-8').read()
        name = '%03d_%s.txt' % (i, label.replace('\u3000', '_').replace('/', '_'))
        lines = ['四分律行事鈔資持記合編本', label, '']
        n = 0
        for m in EB.PAIR_RE.finditer(t):
            side = m.group(1)
            body = EB._txt(m.group(2))
            mm = re.match(r'^【([^】]+)】(.*)$', body, re.S)
            if mm:
                lab, src = mm.group(1), mm.group(2).strip()
            else:
                lab = '鈔文' if side == 'c' else '記文'
                src = body
            tr = clean(EB._txt(m.group(3)))
            n += 1
            lines.append('%d. 【%s】%s' % (n, lab, clean(src)))
            if tr:
                lines.append('白話：' + tr)
            lines.append('')
        io.open(os.path.join(out, name), 'w', encoding='utf-8', newline='\n').write('\n'.join(lines))
        total += n
        print('%s  %3d 段  %s' % (name, n, label))
    print('共 %d 章、%d 段 → %s' % (len(EB.HB_NAV['chapters']), total, out))


if __name__ == '__main__':
    main()
