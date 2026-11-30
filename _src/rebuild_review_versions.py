# -*- coding: utf-8 -*-
"""重建審閱材料（82 檔）：保留註腳、依 final.txt 分「已回覆／待回覆」。

- 白話來源：tr.txt、tr2.txt、tr3.txt（AAA 分段；段內標記）
- 原文來源：合編材料/、翻譯材料/（含各自 已回覆/）
- final.txt 已審的檔（該檔所有 key 都在 final.txt）→ 審閱版/已回覆/
- 其餘 → 審閱版/（待回覆）
"""
import glob
import io
import importlib.util
import os
import re

D = '材料/03_業疏_自恣法篇第七'
spec = importlib.util.spec_from_file_location('G', '_src/mk_tr_review_versions.py')
G = importlib.util.module_from_spec(spec)
spec.loader.exec_module(G)

OUT = os.path.join(D, '審閱版')
HAN = re.compile(r'[\u4e00-\u9fff]')


def keys_of(txt):
    out = []
    for h in G.HEAD.findall(txt):
        m = G.KEY_RE.match(h.strip())
        if m:
            out.append(m.group(0))
    return out


def build_one(p, mp, byk):
    t = io.open(p, encoding='utf-8').read()
    if G.OLD_PROMPT not in t:
        return None
    t = t.replace(G.OLD_PROMPT, G.PROMPT, 1)
    t = re.sub(r'^(# .+?)翻譯材料', r'\1審閱材料', t, count=1, flags=re.M)
    heads = list(G.HEAD.finditer(t))
    res, nseg, nfill = [], 0, 0
    for i, m in enumerate(heads):
        head = m.group(1).strip()
        key, lab = G.split_head(head)
        if not G.KEY_RE.match(key):
            continue
        nseg += 1
        end = heads[i + 1].start() if i + 1 < len(heads) else len(t)
        sec = t[m.end():end].rstrip()
        if not lab:
            lm = re.search(r'【(' + '|'.join(G.LABELS) + r')】', sec)
            lab = lm.group(1) if lm else ''
        txt = G.sec_text(mp, byk, key, lab)
        if txt:
            txt = re.sub(r'(\n>\s*)+$', '', txt).rstrip()
            sec = sec + '\n\n**【%s白話】**\n%s' % (lab or '譯文', txt)
            nfill += 1
        res.append((m.start(), m.end(), end, sec))
    new, pos = [], 0
    for s0, e0, end2, sec in res:
        new.append(t[pos:e0])
        new.append(sec + '\n\n')
        pos = end2
    new.append(t[pos:])
    new = re.sub(r'\n{3,}', '\n\n', ''.join(new)).rstrip() + '\n'
    return (new, nseg, nfill) if nfill else None


def main():
    mp, byk = {}, {}
    for rp in G.REPLIES:
        if os.path.isfile(rp):
            a, b = G.parse_replies(rp)
            mp.update(a)
            for k, v in b.items():
                byk.setdefault(k, []).extend(v)
    fin = set(keys_of(io.open(os.path.join(D, 'final.txt'), encoding='utf-8').read()))

    built = {}
    for matdir, pattern in ((os.path.join(D, '合編材料'), '合編_*.md'),
                            (os.path.join(D, '翻譯材料'), '業疏第*.md')):
        for p in sorted(glob.glob(os.path.join(matdir, pattern))) + \
                sorted(glob.glob(os.path.join(matdir, '已回覆', pattern))):
            r = build_one(p, mp, byk)
            if r:
                built[os.path.basename(p)] = r
    print('產出審閱檔', len(built))

    # 清空舊檔
    for d in (OUT, os.path.join(OUT, '已回覆')):
        os.makedirs(d, exist_ok=True)
        for fn in os.listdir(d):
            if fn.endswith('.md') and fn != 'README.md':
                os.remove(os.path.join(d, fn))

    rows_done, rows_todo = [], []
    for name, (txt, nseg, nfill) in sorted(built.items()):
        ks = set(keys_of(txt))
        done = bool(ks) and ks <= fin
        dst = os.path.join(OUT, '已回覆', name) if done else os.path.join(OUT, name)
        io.open(dst, 'w', encoding='utf-8', newline='\n').write(txt)
        (rows_done if done else rows_todo).append((name, nseg, nfill, len(HAN.findall(txt))))
    print('已回覆', len(rows_done), '待回覆', len(rows_todo))

    def table(rows):
        return ['| 檔 | 段數 | 已回覆段 | 漢字 |', '|:--|--:|--:|--:|'] + [
            '| `%s` | %d | %d | %d |' % r for r in rows]

    lines = ['# 審閱材料（原文＋白話；業疏 7–10 篇相關）', '',
             '- 原文：`合編材料/`、`翻譯材料/`；白話：`tr.txt`／`tr2.txt`／`tr3.txt`'
             '（依 AAA 分段、依 key 對應；註腳區塊完整保留）。',
             '- `final.txt` 已審完的檔收在 `已回覆/`；其餘在 `審閱版/` 待回覆。',
             '- 共 %d 檔；已回覆 %d 檔、待回覆 %d 檔。' % (
                 len(built), len(rows_done), len(rows_todo)), '',
             '## 已回覆（已收在 `已回覆/`）', '']
    lines += table(rows_done)
    lines += ['', '## 待回覆', '']
    lines += table(rows_todo)
    io.open(os.path.join(OUT, 'README.md'), 'w', encoding='utf-8',
            newline='\n').write('\n'.join(lines) + '\n')


if __name__ == '__main__':
    main()
