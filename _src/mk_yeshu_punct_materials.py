# -*- coding: utf-8 -*-
"""產生「業疏 補標點材料」：把 yeshu.txt 中 >80 字無句讀的段落抽出，附前後文。"""
import io
import os
import re

B = '.'
SRC = os.path.join(B, '原文材料', '01_句讀', 'yeshu.txt')
OUT = os.path.join(B, '材料', '04_業疏_補標點材料_20261130')
LIMIT_BYTES = 30000
HAN = re.compile(r'[\u3400-\u4dbf\u4e00-\u9fff\U00020000-\U0002ebef]')
RUN = re.compile(r'[\u3400-\u4dbf\u4e00-\u9fff\U00020000-\U0002ebef]{80,}')
PROMPT = '''## 提示詞

請為下面每一段的「待補句讀」補上新式標點（，。！？；：、（）「」『』等）。

規則：
1. 只補標點，**不可改動、增刪任何漢字**。
2. 前文／後文只供判斷文意，不用重打；回覆時每段照下列格式，只回傳補好標點的整段：
```
## 段001
<補好標點的整段文字>
```
3. 引文、書名、夾注照原文處理；不確定處保留原樣並在該段後加註「（疑）」，不要臆改。
'''


def han(s):
    return len(HAN.findall(s or ''))


def main():
    t = io.open(SRC, encoding='utf-8', errors='ignore').read()
    items = []
    for m in RUN.finditer(t):
        s, e = m.start(), m.end()
        pre = t[max(0, s - 80):s]
        post = t[e:e + 80]
        items.append(dict(no=len(items) + 1, run=m.group(), pre=pre, post=post,
                          pos=s, line=t.count('\n', 0, s) + 1))
    print('待補段', len(items), '總漢字', sum(han(x['run']) for x in items))

    os.makedirs(OUT, exist_ok=True)
    for fn in os.listdir(OUT):
        if fn.endswith('.md'):
            os.remove(os.path.join(OUT, fn))

    files, cur, curh = [], [], 0
    for it in items:
        blk = ['## 段%03d（本文第 %d 行，%d 字）' % (it['no'], it['line'], han(it['run'])), '',
               '【前文】' + it['pre'].strip(), '',
               '【待補句讀】' + it['run'], '',
               '【後文】' + it['post'].strip(), '']
        bh = len('\n'.join(blk).encode('utf-8'))
        if cur and curh + bh > LIMIT_BYTES:
            files.append(cur)
            cur, curh = [], 0
        cur += blk
        curh += bh
    if cur:
        files.append(cur)
    print('輸出檔數', len(files))
    readme = ['# 業疏 補標點材料（2026-11-30）', '',
              '- 來源：`原文材料/01_句讀/yeshu.txt`（已對齊底本，業疏 99.9993%）',
              '- 對象：>80 字連續無句讀的正文段（%d 段、%d 漢字）' % (
                  len(items), sum(han(x['run']) for x in items)),
              '- 每檔約 30KB（UTF-8 bytes）；每段附前文／待補／後文，方便判斷文意',
              '- 只補標點、不可改字；回覆格式 `## 段NNN` ＋補好標點的整段。', '']
    for i, blk in enumerate(files, 1):
        lines = ['# 業疏 補標點材料（%02d／%02d）' % (i, len(files)), '', PROMPT, '---', ''] + blk
        fn = '業疏補標點_%03d.md' % i
        io.open(os.path.join(OUT, fn), 'w', encoding='utf-8', newline='\n').write(
            '\n'.join(lines).rstrip() + '\n')
        readme.append('- `%s`' % fn)
    io.open(os.path.join(OUT, 'README.md'), 'w', encoding='utf-8',
            newline='\n').write('\n'.join(readme))


if __name__ == '__main__':
    main()
