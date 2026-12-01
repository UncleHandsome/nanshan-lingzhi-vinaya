# -*- coding: utf-8 -*-
"""把 材料/10 業疏羯磨文翻譯材料（尚未回覆的檔）裡 S 參考行的原文，
改成定稿的 display_source（句讀校定）。

用法：
  python -X utf8 _src/fix_yeshu_jm_material_display.py --dry-run
  python -X utf8 _src/fix_yeshu_jm_material_display.py --apply
"""
import argparse
import glob
import io
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import yeshu_display_ref as YDR

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MAT = os.path.join(B, '材料', '03_業疏羯磨文/翻譯材料')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--apply', action='store_true')
    a = ap.parse_args()
    mp = YDR.load_display_map(B, 'yeshu')
    files = sorted(glob.glob(os.path.join(MAT, '第*.md')))
    tot = dict(lines=0, fixed=0, miss=0, changed=0)
    for f in files:
        t = io.open(f, encoding='utf-8').read()
        nt, st = YDR.fix_s_blocks(t, mp)
        for k in ('lines', 'fixed', 'miss'):
            tot[k] += st[k]
        changed = nt != t
        if changed:
            tot['changed'] += 1
        print('%-28s lines=%3d fixed=%3d miss=%d %s'
              % (os.path.basename(f), st['lines'], st['fixed'], st['miss'],
                 'CHANGED' if changed else ''))
        if a.apply and changed:
            io.open(f, 'w', encoding='utf-8', newline='\n').write(nt)
    print('TOTAL', tot, 'files', len(files))
    if not a.apply:
        print('（dry-run；加 --apply 才寫檔）')


if __name__ == '__main__':
    main()
