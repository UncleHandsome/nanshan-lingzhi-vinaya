# -*- coding: utf-8 -*-
"""逐案核定後的科判對位單點修正（根源寫回對位表，不手改 HTML）。

每一筆都附核定理由；只改明確可證的錯配，不以推測硬湊。
用法：python -X utf8 _src/fix_kepan_align_points.py [--apply]
"""
import argparse
import datetime
import io
import json
import os
import shutil

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DING = os.path.join(B, '定稿')

# (book, align_file, 定位鍵, 欄位→新值, 核定理由)
FIXES = [
    ('jieshu', 'jieshu_kepan_tree_align.json',
     {'path': 'j02/1/1/1/1/1'},
     {'_aid': 'kp-X0714-0859k04', 'stem': 'p004', 'ord': 118,
      'note': '0859k04',
      'native_t': '二別釋二初釋章門二結章門〔第三上之一〕初文又二初標示'},
     '「二結章門(第三上卷)」屬僧殘篇，原誤配不定篇 0010k02（跨篇誤入 p006）；'
     'X0714 僧殘篇合併排科 0859k04 含「二結章門〔第三上之一〕」，與二就下別釋／初釋章門同錨點。'),
    ('nicao', 'nicao_kepan_align.json',
     {'_aid': 'kp-nicao-26'},
     {'id': 'u17-7', 'ord': 8},
     'u17-6《地持》為大乘論，屬上一科「二據二論辨」；「二引小乘律論」應與首子科'
     '「初明二律(此律)」同錨定於 u17-7（《四分律》起首）。'),
]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--apply', action='store_true')
    a = ap.parse_args()
    by_file = {}
    for book, fn, key, vals, _why in FIXES:
        p = os.path.join(DING, fn)
        if p not in by_file:
            by_file[p] = (book, json.load(io.open(p, encoding='utf-8')))
        rows = by_file[p][1]
        hit = [r for r in rows if all(r.get(k) == v for k, v in key.items())]
        if len(hit) != 1:
            raise SystemExit('[%s] 定位鍵 %s 命中 %d 列，中止' % (book, key, len(hit)))
        r = hit[0]
        print('%s %s：%s' % (book, r.get('_aid') or r.get('path'), _why))
        for k, v in vals.items():
            r[k] = v
    if not a.apply:
        print('（dry-run，未寫回；加 --apply 實作）')
        return
    ts = datetime.datetime.now().strftime('%Y%m%d_%H%M%S')
    bak = os.path.join(B, '科判對位單點備份_%s' % ts)
    os.makedirs(bak, exist_ok=True)
    for p, (book, rows) in by_file.items():
        shutil.copy2(p, os.path.join(bak, os.path.basename(p)))
        with io.open(p, 'w', encoding='utf-8', newline='\n') as f:
            f.write(json.dumps(rows, ensure_ascii=False, indent=1) + '\n')
    print('已寫回 %d 檔（備份 %s）' % (len(by_file), os.path.relpath(bak, B)))


if __name__ == '__main__':
    main()
