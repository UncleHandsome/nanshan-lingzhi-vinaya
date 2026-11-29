# -*- coding: utf-8 -*-
"""把 xz01.txt（卷首～第01篇翻譯回覆）拆成「審閱版」批次（v2：標題可含說明文字）。"""
import io
import os
import re
from collections import OrderedDict

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D = os.path.join(B, '行事鈔資持記_翻譯材料_卷首_第03篇_20261129')
SRC = os.path.join(D, 'xz01.txt')
LIMIT = 3000

PROMPT = '''審核校閱 把備註併回各段後直接照此格式輸出：

## 代號

白話譯文

**補註**：只留必要考證或存疑處（無則略）

---

'''

HAN = re.compile(r'[\u4e00-\u9fff]')


def han(s):
    return len(HAN.findall(s or ''))


def main():
    t = io.open(SRC, encoding='utf-8').read()
    t = re.sub(r'^AAA\s*$', '', t, flags=re.M)
    parts = re.split(r'^## (.+)$', t, flags=re.M)
    secs = []
    for i in range(1, len(parts), 2):
        head = parts[i].strip()
        body = re.sub(r'\n{3,}', '\n\n', parts[i + 1]).strip()
        secs.append((head, body))
    print('段落', len(secs), '總漢字', sum(han(b) for _, b in secs))

    keys = [h.split('（')[0].split()[0] for h, _ in secs]
    dup = [k for k in keys if keys.count(k) > 1]
    print('重複段', sorted(set(dup))[:20], '共', len(set(dup)))

    batches, cur, curh = [], [], 0
    for head, body in secs:
        h = han(body)
        if cur and curh + h > LIMIT:
            batches.append(cur)
            cur, curh = [], 0
        cur.append((head, body))
        curh += h
    if cur:
        batches.append(cur)

    for i, group in enumerate(batches, 1):
        txt = PROMPT + '\n\n'.join('## %s\n\n%s\n' % (h, b) for h, b in group)
        io.open(os.path.join(D, 'xz01_審閱_%02d.txt' % i), 'w', encoding='utf-8',
                newline='\n').write(txt)
        print(' %02d 段%d 漢字%d  %s .. %s' % (i, len(group), han(''.join(b for _, b in group)),
              group[0][0][:24], group[-1][0][:24]))

    whole = PROMPT + '\n\n'.join('## %s\n\n%s\n' % (h, b) for h, b in secs)
    io.open(os.path.join(D, 'xz01_合併_審閱.txt'), 'w', encoding='utf-8',
            newline='\n').write(whole)
    print('批數', len(batches))


if __name__ == '__main__':
    main()
