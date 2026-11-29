# -*- coding: utf-8 -*-
"""xz01.txt 依 AAA 拆成審閱版：每個 AAA 區塊一檔，檔頭附審閱提示詞。"""
import io
import os
import re

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D = os.path.join(B, '行事鈔資持記_翻譯材料_卷首_第03篇_20261129')
SRC = os.path.join(D, 'xz01.txt')

PROMPT = '''審核校閱 把備註併回各段後直接照此格式輸出：

## 代號

白話譯文

**補註**：只留必要考證或存疑處（無則略）

---

'''

HAN = re.compile(r'[\u4e00-\u9fff]')


def main():
    t = io.open(SRC, encoding='utf-8').read()
    blocks = [b.strip() for b in re.split(r'^AAA\s*$', t, flags=re.M) if b.strip()]
    print('AAA 區塊數', len(blocks))
    for i, b in enumerate(blocks, 1):
        heads = re.findall(r'^## (.+)$', b, flags=re.M)
        fn = 'xz01_審閱_%02d.txt' % i
        io.open(os.path.join(D, fn), 'w', encoding='utf-8', newline='\n').write(
            PROMPT + '\n' + b + '\n')
        print(' %s 段%d 漢字%d  %s..%s' % (
            fn, len(heads), len(HAN.findall(b)),
            heads[0][:20] if heads else '-', heads[-1][:20] if heads else '-'))


if __name__ == '__main__':
    main()
