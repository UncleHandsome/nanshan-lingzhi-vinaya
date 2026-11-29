# -*- coding: utf-8 -*-
"""xz0101 覆蓋檢查：找出缺的卷首/篇1段落與對應的 xz01 AAA 區塊，產補審閱材料。"""
import io
import json
import os
import re

B = '.'
D = os.path.join(B, '行事鈔資持記_翻譯材料_卷首_第03篇_20261129')
PROMPT = '''審核校閱 把備註併回各段後直接照此格式輸出：

## 代號

白話譯文

**補註**：只留必要考證或存疑處（無則略）

---

'''
HAN = re.compile(r'[\u4e00-\u9fff]')


def keys_of(txt):
    out = []
    for m in re.finditer(r'(?m)^## (.+)$', txt):
        k = m.group(1).strip().split('（')[0].split()[0]
        if k.startswith('鈔') or k.startswith('P'):
            out.append(k)
    return out


def main():
    x = io.open(os.path.join(D, 'xz0101.txt'), encoding='utf-8').read()
    have = set(keys_of(x))
    mat = json.load(io.open(os.path.join(
        B, '行事鈔資持記_分段材料_卷首_第01篇_20261129', '第01篇_分段對照.json'),
        encoding='utf-8'))
    exp = ['P%d' % i for i in range(1, 205)] + ['鈔%d' % i for i in range(1, 111)]
    exp += ['鈔' + c['key'] for c in mat['chao'] if not c['key'].isdigit()]
    missing = [k for k in exp if k not in have]
    print('xz0101 有', len(have), '/', len(exp), '缺', len(missing))
    print(missing)

    # 用 xz01 的 AAA 區塊補
    t = io.open(os.path.join(D, 'xz01.txt'), encoding='utf-8').read()
    blocks = [b.strip() for b in re.split(r'(?m)^AAA\s*$', t) if b.strip()]
    ms = set(missing)
    made = []
    for bi, b in enumerate(blocks, 1):
        bk = set(keys_of(b))
        hit = sorted(bk & ms)
        if not hit:
            continue
        # 也收同區塊的鄰近段（整批重跑較穩）
        fn = 'xz01_補審_%02d.txt' % bi
        io.open(os.path.join(D, fn), 'w', encoding='utf-8', newline='\n').write(
            PROMPT + b + '\n')
        made.append((fn, len(bk), len(hit), hit[:6]))
    print('補審檔：')
    for row in made:
        print(' ', row)
    print('合計', len(made), '檔')


if __name__ == '__main__':
    main()
