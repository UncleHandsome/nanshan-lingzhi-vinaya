# -*- coding: utf-8 -*-
"""把第14篇句級重編材料（缺 s4 回覆的 1/4/5 份）重切成 50K bytes/檔。

每檔含：原提示詞＋鈔文子區段＋記文子區段（兩邊都依原順序按比例切），
並註明跨檔需合併前後檔；輸出到 材料/21_行事鈔資持記_第14篇_重編材料_50K/。
"""
import io
import os
import re

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(B, '材料', '01_行事鈔資持記_句級重編')
OUT = os.path.join(B, '材料', '21_行事鈔資持記_第14篇_重編材料_50K')
FILES = [1, 4, 5]
LIMIT = 49000        # 目標 50K bytes 以內
PREFIX_RE = re.compile(r'^(# .*?)\n\n(## 提示詞.*?)\n\n---\n\n' , re.S)


def split_sections(text):
    """回傳 (header, chao_sections, ji_sections)。"""
    m = PREFIX_RE.match(text)
    header = m.group(0) if m else ''
    rest = text[len(header):]
    ci = rest.find('## 二、記文')
    if ci < 0:
        return header, [rest.strip()], []
    chao_part = rest[:ci].strip()
    ji_part = rest[ci:].strip()

    def secs(part):
        idx = [m.start() for m in re.finditer(r'(?m)^## (?:一、鈔文|二、記文)', part)]
        if idx:
            part = part[idx[0]:]
            j = part.find('\n')
            part = part[j + 1:].strip() if j >= 0 else ''
        blocks = re.split(r'(?m)^(?=### )', part)
        return [b.strip() for b in blocks if b.strip()]

    return header, secs(chao_part), secs(ji_part)


def build(header, chao, ji, num, part_no, orig_name):
    chunks = max(1, int(-(-(sum(len(s.encode()) for s in chao) +
                           sum(len(s.encode()) for s in ji) + len(header.encode())) // LIMIT)))
    # 逐次增加 chunk 直到每檔 <= LIMIT
    while True:
        info = []
        ok = True
        for k in range(chunks):
            a = len(chao) * k // chunks
            b = len(chao) * (k + 1) // chunks
            c = len(ji) * k // chunks
            d = len(ji) * (k + 1) // chunks
            body = (header + '## 一、鈔文（原文，待切段）\n\n'
                    + '\n\n'.join(chao[a:b])
                    + '\n\n## 二、記文（CBETA 原文，待配對）\n\n'
                    + '\n\n'.join(ji[c:d])
                    + '\n\n---\n\n> 本檔為 %s 的第 %d/%d 段；鈔文與記文均依原順序按比例切分，'
                      '跨檔配對請合併前後段。回覆 JSON 的 scope 請用 `第14篇(%d/%d)`。\n'
                    % (orig_name, k + 1, chunks, k + 1, chunks))
            size = len(body.encode())
            info.append((k + 1, a, b, c, d, size))
            if size > LIMIT:
                ok = False
        if ok or chunks > 12:
            return chunks, info
        chunks += 1


def main():
    os.makedirs(OUT, exist_ok=True)
    readme = ['# 第14篇 句級重編材料（50K bytes/檔）', '',
              '來源：`材料/01_行事鈔資持記_句級重編/第14篇_句級重編材料_{1,4,5}.md`',
              '（這 3 份是 s4 尚未回覆的 1/6、4/6、5/6）。', '',
              '因原檔 111–150K，重切為每檔 ≤49K bytes；每檔保留原提示詞、',
              '鈔文子區段與記文子區段（依原順序比例切），跨檔配對需前後段合併。', '',
              '| 檔 | 對應原檔 | 鈔段 | 記段 | bytes |', '|:--|:--|--:|--:|--:|']
    idx = 0
    for n in FILES:
        p = os.path.join(SRC, '第14篇_句級重編材料_%d.md' % n)
        text = io.open(p, encoding='utf-8').read()
        header, chao, ji = split_sections(text)
        chunks, info = build(header, chao, ji, n, n, os.path.basename(p))
        for k, a, b, c, d, size in info:
            idx += 1
            name = '第14篇_重編_50K_%02d.md' % idx
            a_ = len(chao) * (k - 1) // chunks
            b_ = len(chao) * k // chunks
            c_ = len(ji) * (k - 1) // chunks
            d_ = len(ji) * k // chunks
            body = (header + '## 一、鈔文（原文，待切段）\n\n'
                    + '\n\n'.join(chao[a_:b_])
                    + '\n\n## 二、記文（CBETA 原文，待配對）\n\n'
                    + '\n\n'.join(ji[c_:d_])
                    + '\n\n---\n\n> 本檔為 第14篇_句級重編材料_%d 的第 %d/%d 段；'
                      '鈔文與記文均依原順序按比例切分，跨檔配對請合併前後段。'
                      '回覆 JSON 的 scope 請用 `第14篇(%d/%d)`。\n'
                    % (n, k, chunks, k, chunks))
            io.open(os.path.join(OUT, name), 'w', encoding='utf-8',
                    newline='\n').write(body)
            readme.append('| `%s` | 第14篇_句級重編材料_%d.md | %d–%d | %d–%d | %d |'
                          % (name, n, a_ + 1, b_, c_ + 1, d_, size))
    io.open(os.path.join(OUT, 'README.md'), 'w', encoding='utf-8',
            newline='\n').write('\n'.join(readme) + '\n')
    print('DONE', OUT, 'files', idx)


if __name__ == '__main__':
    main()
