# -*- coding: utf-8 -*-
"""把 tr.txt（翻譯回覆）依 AAA 分段，做成審閱版：每塊一檔，檔頭附審閱提示詞。

輸出：`材料/03_業疏_自恣法篇第七/審閱版/tr_審閱_001.txt` …
README 列出每塊對應的合編材料檔、重複代號、尚未回覆的材料檔。
"""
import glob
import io
import os
import re

B = '.'
D = os.path.join(B, '材料', '03_業疏_自恣法篇第七')
SRC = os.path.join(D, 'tr.txt')
OUT = os.path.join(D, '審閱版')
PROMPT = '''審核校閱 把備註併回各段後直接照此格式輸出：

## 代號

白話譯文

**補註**：只留必要考證或存疑處（無則略）

---


'''
HAN = re.compile(r'[\u4e00-\u9fff]')
HEAD = re.compile(r'^#{2,3}\s+(.+?)\s*$', re.M)
KEY = re.compile(r'^(?:P\d+|GAP[0-9\-]+|\d+(?:-\d+)+)')


def keys_of(txt):
    out = []
    for h in HEAD.findall(txt):
        m = KEY.match(h.strip())
        if m:
            out.append(m.group(0))
    return out


def main():
    t = io.open(SRC, encoding='utf-8').read()
    blocks = [b.strip() for b in re.split(r'^AAA[ \t]*$', t, flags=re.M) if b.strip()]
    os.makedirs(OUT, exist_ok=True)
    for fn in os.listdir(OUT):
        if fn.endswith('.txt'):
            os.remove(os.path.join(OUT, fn))

    files = sorted(glob.glob(os.path.join(D, '合編材料', '合編_*.md')))
    fkeys = {os.path.basename(p): keys_of(io.open(p, encoding='utf-8').read()) for p in files}

    seen, rows, covered_files = {}, [], set()
    for i, b in enumerate(blocks, 1):
        ks = keys_of(b)
        fn = 'tr_審閱_%03d.txt' % i
        io.open(os.path.join(OUT, fn), 'w', encoding='utf-8', newline='\n').write(
            PROMPT + b + '\n')
        for k in ks:
            seen[k] = seen.get(k, 0) + 1
        hit = [n for n, fk in fkeys.items() if set(fk) & set(ks)]
        covered_files |= set(hit)
        rows.append((fn, ks, len(HAN.findall(b)), hit))

    dup = sorted([k for k, n in seen.items() if n > 1])
    all_mk = set(k for v in fkeys.values() for k in v)
    got = set(seen)
    miss_keys = sorted(all_mk - got)
    miss_files = sorted(set(fkeys) - covered_files)

    lines = ['# 業疏 7–10 篇相關・翻譯回覆審閱版（tr.txt）', '',
             '- 來源：`材料/03_業疏_自恣法篇第七/tr.txt`（翻譯回覆）',
             '- 依 **AAA** 行分段：共 %d 塊，每塊一檔 `tr_審閱_NNN.txt`（檔頭附審閱提示詞；內容不切、不跨塊）。' % len(blocks),
             '- 合計 %d 個段落代號、%d 漢字。' % (len(seen) and sum(len(r[1]) for r in rows),
                                           sum(r[2] for r in rows)),
             '- 重複代號（同一代號出現在多塊）：%s' % (dup if dup else '無'),
             '- 合編材料 68 檔、%d 個代號；回覆涵蓋 %d 個代號、%d 檔，尚未回覆 %d 檔、%d 個代號。' % (
                 len(all_mk), len(all_mk & got), len(covered_files),
                 len(miss_files), len(miss_keys)),
             '', '## 未回覆的合編材料檔', '']
    lines += ['- `%s`' % n for n in miss_files] or ['- 無']
    lines += ['', '## 各塊對應材料檔', '']
    for fn, ks, h, hit in rows:
        lines.append('- `%s`：%d 代號、%d 漢字 → %s' % (
            fn, len(ks), h, '、'.join('`%s`' % x for x in hit) if hit else '（對不上材料檔）'))
    io.open(os.path.join(OUT, 'README.md'), 'w', encoding='utf-8', newline='\n').write(
        '\n'.join(lines) + '\n')
    print('blocks', len(blocks), 'keys', len(seen), 'files covered', len(covered_files),
          'missing files', len(miss_files))


if __name__ == '__main__':
    main()
