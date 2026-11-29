# -*- coding: utf-8 -*-
"""合編本某篇 → 3K 材料（提示詞＋鈔文/記文對照；原文350字/檔，不硬拆段）。

用法：
  python -X utf8 _src/mk_hebian_3k.py --page docs/hebian/卷上之一__p2.html \
      --title "第02篇_集僧通局" --label 集僧通局 --limit 350

注意：篇頁最前面可能是「篇題釋」記文（在首個鈔文之前），必須自成 item，
不可因尚無鈔文而丟棄（2026-11-29 曾因此漏掉第2篇開頭 448/449，已修）。
"""
import argparse
import html as H
import io
import os
import re

B = r'C:\Users\lionc\OneDrive\桌面\XW\三大部'
PROMPT_FILE = os.path.join(B, '_src', 'review_prompt_universal.md')
HAN = re.compile(r'[\u4e00-\u9fff]')
BLOCK = re.compile(
    r'<div class="pair (c|j)[^"]*" id="u([cj])-([^"]+)">'
    r'<div class="(o|o2)">(.*?)</div><div class="t">(.*?)</div></div>', re.S)


def clean(s):
    s = re.sub(r'<br\s*/?>', '\n', s)
    s = re.sub(r'<[^>]+>', '', s)
    s = H.unescape(s)
    s = re.sub(r'^\s*【[^】]+】\s*', '', s)
    return s.strip()


def han(s):
    return len(HAN.findall(s))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--page', required=True)
    ap.add_argument('--title', required=True, help='資料夾名，如 第02篇_集僧通局')
    ap.add_argument('--label', required=True, help='## 後的篇標，如 集僧通局')
    ap.add_argument('--out-root', default='重審_合編_3K_20261129')
    ap.add_argument('--limit', type=int, default=350)
    a = ap.parse_args()

    page = a.page if os.path.isabs(a.page) else os.path.join(B, a.page)
    out = os.path.join(B, a.out_root, a.title)
    os.makedirs(out, exist_ok=True)
    for f in os.listdir(out):
        if f.endswith('.md'):
            os.remove(os.path.join(out, f))
    prompt = io.open(PROMPT_FILE, encoding='utf-8').read().strip() + '\n'

    t = io.open(page, encoding='utf-8').read()
    main_html = re.search(r'<main[^>]*>(.*?)</main>', t, re.S).group(1)
    items, cur = [], None
    for m in BLOCK.finditer(main_html):
        kind, _k2, key, _oc, o, tr = m.groups()
        src, trn = clean(o), clean(tr)
        if kind == 'c':
            cur = {'ck': key, 'src': src, 'tr': trn, 'ji': []}
            items.append(cur)
        else:
            if cur is None:
                # 首鈔之前的篇題釋記文：自成 item（ck 用記文 key，供回覆對號）
                cur = {'ck': key, 'src': '', 'tr': '', 'ji': [(key, src, trn)]}
                items.append(cur)
            else:
                cur['ji'].append((key, src, trn))

    def block_text(it):
        out = ['## %s／%s' % (a.label, it['ck']), '']
        if it['src']:
            out += ['### 鈔文・原文', '', '【鈔文】', it['src'], '',
                    '### 鈔文・白話', '', '【鈔文】', it['tr'], '']
        for jk, jsrc, jtr in it['ji']:
            out += ['### 記文・原文（%s）' % jk, '', '【記文】', jsrc, '',
                    '### 記文・白話（%s）' % jk, '', '【記文】', jtr, '']
        return '\n'.join(out)

    buf, size, idx = [], 0, 0

    def flush():
        nonlocal buf, size, idx
        if not buf:
            return
        idx += 1
        io.open(os.path.join(out, '%03d.md' % idx), 'w',
                encoding='utf-8', newline='\n').write(prompt + '\n' + '\n'.join(buf))
        buf, size = [], 0

    for it in items:
        n = han(it['src']) + sum(han(j[1]) for j in it['ji'])
        if buf and size + n > a.limit:
            flush()
        buf.append(block_text(it))
        size += n
    flush()
    print('items', len(items), 'files', idx, '->', out)


if __name__ == '__main__':
    main()
