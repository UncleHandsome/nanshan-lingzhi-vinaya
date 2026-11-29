# -*- coding: utf-8 -*-
"""xz23.txt 依 AAA 拆塊，重新打包成送審材料（每塊一檔＋合併版，都附提示詞）。"""
import io
import os
import re

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D = os.path.join(B, '行事鈔資持記_翻譯材料_卷首_第03篇_20261129')
SRC = os.path.join(D, 'xz23.txt')

PROMPT = '''審核校閱 把備註併回各段後直接照此格式輸出：

## 代號

白話譯文

**補註**：只留必要考證或存疑處（無則略）
'''


def clean_block(block):
    b = block.strip()
    # 去掉第一個 ## 之前的 AI 開場白
    m = re.search(r'^## ', b, flags=re.M)
    if m:
        b = b[m.start():]
    b = re.sub(r'^---+$\s*$', '', b, flags=re.M)
    b = re.sub(r'^#\s.*$', '', b, flags=re.M)      # 區塊大標題
    b = re.sub(r'\n{3,}', '\n\n', b)
    return b.strip()


def main():
    t = io.open(SRC, encoding='utf-8').read()
    blocks = [b for b in re.split(r'^AAA\s*$', t, flags=re.M) if b.strip()]
    print('AAA 塊數', len(blocks))
    for i, b in enumerate(blocks, 1):
        c = clean_block(b)
        ks = re.findall(r'^## (\S+)\s*$', c, re.M)
        fn = 'xz23_分塊_%02d_送審.txt' % i
        out = PROMPT + '\n---\n\n' + c + '\n'
        io.open(os.path.join(D, fn), 'w', encoding='utf-8', newline='\n').write(out)
        print(' %s 段%d  %s..%s' % (fn, len(ks), ks[0] if ks else '-',
                                    ks[-1] if ks else '-'))
    # 合併版：提示詞＋原內容（AAA 保留）
    whole = PROMPT + '\n---\n\n' + t.strip() + '\n'
    io.open(os.path.join(D, 'xz23_合併_送審.txt'), 'w', encoding='utf-8',
            newline='\n').write(whole)
    print('wrote xz23_合併_送審.txt')


if __name__ == '__main__':
    main()
