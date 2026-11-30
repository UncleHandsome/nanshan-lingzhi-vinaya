# -*- coding: utf-8 -*-
"""把合編材料 + tr.txt 白話回覆做成審閱版。

做法（使用者定）：
- 以「翻譯材料」（`合編材料/合編_*.md`）為底：提示詞換成審閱提示詞；
- 每段在原文後面接上 tr.txt 該段的白話（`**【鈔文白話】**`／`**【記文白話】**`）；
- 只做「有回覆」的材料檔；沒回覆的檔不產生。
- tr.txt 依 AAA 分段讀取，段內以 `## 代號` 切段（不切、不跨塊）。

輸出：`材料/03_業疏_自恣法篇第七/審閱版/<原材料檔名>`（同名 .md）＋ README。
"""
import glob
import io
import os
import re

B = '.'
D = os.path.join(B, '材料', '03_業疏_自恣法篇第七')
MAT = os.path.join(D, '合編材料')
OUT = os.path.join(D, '審閱版')
SRC = os.path.join(D, 'tr.txt')

PROMPT = '''審核校閱 把備註併回各段後直接照此格式輸出：

## 代號

白話譯文

**補註**：只留必要考證或存疑處（無則略）'''
OLD_PROMPT = '翻成白話文　沒把握的地方去查母本經律與南山宗疏記'
HAN = re.compile(r'[\u4e00-\u9fff]')
KEY = re.compile(r'^(?:P\d+|GAP[0-9\-]+|\d+(?:-\d+)+)')
HEAD = re.compile(r'^#{2,3} (.+?)\s*$', re.M)


def parse_reply(text):
    """tr.txt → key -> (head, label, body)；AAA 分段、段內 ## 切段。"""
    mp = {}
    blocks = [b.strip() for b in re.split(r'^AAA[ \t]*$', text, flags=re.M) if b.strip()]
    for b in blocks:
        ms = list(HEAD.finditer(b))
        for i, m in enumerate(ms):
            head = m.group(1).strip()
            km = KEY.match(head)
            if not km:
                continue
            key = km.group(0)
            end = ms[i + 1].start() if i + 1 < len(ms) else len(b)
            body = b[m.end():end].strip()
            body = re.sub(r'(\n-{3,}\s*)+$', '', body).strip()
            lm = re.match(r'\*\*【(.+?)】\*\*\s*', body)
            if lm:
                label = lm.group(1)
                content = body[lm.end():].strip()
            else:
                lm = re.match(r'【(.+?)】\s*', body)
                if lm:
                    label = lm.group(1) + '白話'
                    content = body[lm.end():].strip()
                else:
                    label = '白話'
                    content = body
            if key not in mp:
                mp[key] = (head, label, content)
    return mp


def main():
    reply = parse_reply(io.open(SRC, encoding='utf-8').read())
    os.makedirs(OUT, exist_ok=True)
    for fn in os.listdir(OUT):
        if fn.endswith('.txt') or fn.endswith('.md'):
            os.remove(os.path.join(OUT, fn))

    rows = []
    mats = sorted(glob.glob(os.path.join(MAT, '合編_*.md'))) + \
        sorted(glob.glob(os.path.join(MAT, '已回覆', '合編_*.md')))
    for p in mats:
        name = os.path.basename(p)
        t = io.open(p, encoding='utf-8').read()
        if OLD_PROMPT not in t:
            raise SystemExit('%s 找不到原提示詞' % name)
        # 提示詞換成審閱版；標題「翻譯材料」→「審閱材料」
        t = t.replace(OLD_PROMPT, PROMPT, 1)
        t = re.sub(r'^(# .+?)翻譯材料', r'\1審閱材料', t, count=1, flags=re.M)

        # 逐段接白話：以 ## 切段，於該段原文後插入
        heads = list(HEAD.finditer(t))
        out = []
        last = 0
        n_fill = n_seg = 0
        for i, m in enumerate(heads):
            head = m.group(1).strip()
            if head == '提示詞':
                continue
            km = KEY.match(head)
            if not km:
                continue
            key = km.group(0)
            n_seg += 1
            end = heads[i + 1].start() if i + 1 < len(heads) else len(t)
            sec = t[m.end():end].rstrip()
            if key in reply:
                rh, lab, body = reply[key]
                lab = lab or '白話'
                sec = sec + '\n\n**【%s】**\n%s' % (lab, body)
                n_fill += 1
            out.append((m.start(), m.end(), end, sec))
        # 重組
        res = []
        pos = 0
        for s, e, end2, sec in out:
            res.append(t[pos:e])
            res.append(sec + '\n\n')
            pos = end2
        res.append(t[pos:])
        new = ''.join(res)
        new = re.sub(r'\n{3,}', '\n\n', new)
        # 只保留有回覆的檔
        if n_fill == 0:
            continue
        fp = os.path.join(OUT, name)
        io.open(fp, 'w', encoding='utf-8', newline='\n').write(new.rstrip() + '\n')
        rows.append((name, n_seg, n_fill, len(HAN.findall(new))))

    all_mat = sorted(os.path.basename(x) for x in mats)
    made = {r[0] for r in rows}
    missing = [n for n in all_mat if n not in made]

    lines = ['# 合編材料・審閱版（原文＋白話）', '',
             '- 來源：`合編材料/` 原文 ＋ `tr.txt` 翻譯回覆（AAA 分段取白話）。',
             '- 每檔＝原翻譯材料：提示詞換成審閱提示詞，每段**原文後面直接接白話**'
             '（`**【鈔文白話】**`／`**【記文白話】**`）。',
             '- 只產生有回覆的材料檔；未回覆的檔不產生。',
             '- 已回覆的合編材料已收進 `合編材料/已回覆/`；未回覆的留在 `合編材料/`。',
             '- 共 %d 檔。' % len(rows), '',
             '| 檔 | 段數 | 已回覆段 | 漢字 |', '|:--|--:|--:|--:|']
    for n, ns, nf, h in rows:
        lines.append('| `%s` | %d | %d | %d |' % (n, ns, nf, h))
    partial = [(n, ns, nf) for n, ns, nf, h in rows if nf < ns]
    if partial:
        lines += ['', '## 部分段未回覆（僅原文）', '']
        lines += ['- `%s`：%d／%d 段有白話' % (n, nf, ns) for n, ns, nf in partial]
    if missing:
        lines += ['', '## 未回覆、未產生的材料檔', '']
        lines += ['- `%s`' % n for n in missing]
    io.open(os.path.join(OUT, 'README.md'), 'w', encoding='utf-8', newline='\n').write(
        '\n'.join(lines) + '\n')
    print('審閱檔', len(rows), '未回覆檔', len(missing),
          '段合計', sum(r[1] for r in rows), '已回覆段', sum(r[2] for r in rows))


if __name__ == '__main__':
    main()
