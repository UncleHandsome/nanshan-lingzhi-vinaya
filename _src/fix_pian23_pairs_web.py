# -*- coding: utf-8 -*-
"""修正 篇2/3 合編鈔↔記對位：一個對位單元的記文可能有多段，
每個 chao 要對到該單元全部的記文 key（新版對位完整上網）。"""
import io
import json
import os
import shutil

B = '.'
MAT = os.path.join(B, '行事鈔資持記_原文重編材料_第02_03篇_20261129')
PAIRS = os.path.join(B, '定稿', '對位結果_20261125', 'pairs_v2_index.json')
BAK = os.path.join(B, '定稿', '對位結果_20261125',
                   'pairs_v2_index_before_pian23web_20261130.json')
OLD_KEYS = {str(k) for k in range(449, 566)}   # 已刪的舊 row
NEW_START = 5001


def main():
    if os.path.isfile(BAK):
        shutil.copyfile(BAK, PAIRS)
    idx = json.load(io.open(PAIRS, encoding='utf-8'))
    c2j, j2c = idx['chao2ji'], idx['ji2chao']

    # 1) 清掉已刪舊 row
    for k in list(j2c):
        if str(k) in OLD_KEYS:
            del j2c[k]
    for k, lst in list(c2j.items()):
        c2j[k] = [x for x in lst if str(x) not in OLD_KEYS]
        if not c2j[k]:
            del c2j[k]

    # 2) 新版完整對位
    units = []
    for f in ('對位_第02篇.json', '對位_第03篇.json'):
        units += json.load(io.open(os.path.join(MAT, f), encoding='utf-8'))['units']
    key_of_unit = {str(i): str(NEW_START + (i - 205)) for i in range(205, 322)}
    touched_chao = set()
    for u in units:
        newkeys = [key_of_unit[str(j)] for j in u['ji']]
        chao = [str(c) for c in u['chao']]
        touched_chao |= set(chao)
        for c in chao:
            cur = [x for x in c2j.get(c, []) if x != '448']
            for nk in newkeys:
                if nk not in cur:
                    cur.append(nk)
            c2j[c] = cur
        for nk in newkeys:
            j2c[nk] = chao
    # 448 是 P204 尾巴，不屬篇2
    for c in touched_chao:
        c2j[c] = [x for x in c2j.get(c, []) if x != '448']

    io.open(PAIRS, 'w', encoding='utf-8', newline='\n').write(
        json.dumps(idx, ensure_ascii=False, indent=1) + '\n')
    print('pairs 修正：chao 鍵', len(touched_chao), '新記文 key', len(key_of_unit))


if __name__ == '__main__':
    main()
