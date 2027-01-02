# -*- coding: utf-8 -*-
"""匯出「純科判樹」與「乾淨段落」供 AI 從頭對位（零舊 at／ord／off 干擾）。

輸出：
  ai_align/<book>/tree.json          只留 t / c（根留 id）
  ai_align/<book>/pages/pNNN.txt     每行 `[pNNN#pair_id] 【標籤】原文`

用法：
  python scripts/export_for_ai_align.py --book yeshu
  python scripts/export_for_ai_align.py --book yeshu --block y01
"""
import argparse
import io
import json
import os
import re
import sys

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
S = os.path.join(B, '_src')
sys.path.insert(0, S)
import site_kepan as SK  # noqa: E402

MAIN_OPEN = '<main id="main" tabindex="-1">'
MAIN_CLOSE = '</main>'
OUT_DIRS = {
    'yichao': 'yichao', 'nicao': 'nicao', 'yeshu': 'yeshu',
    'jieshu': 'jieshu', 'xingshichao': 'hebian',
}


def plain_raw(s):
    return ''.join(m.group(0) for m in re.finditer(r'<[^>]+>|[^<]+', s)
                   if not m.group(0).startswith('<'))


def strip_to_pure_tree(nd, is_root=False):
    out = {'id': nd['id']} if is_root else {}
    out['t'] = nd['t']
    if nd.get('c'):
        out['c'] = [strip_to_pure_tree(ch) for ch in nd['c']]
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--book', required=True, choices=sorted(OUT_DIRS))
    ap.add_argument('--block', default=None, help='只匯出指定根（如 y01 / k01 / x001）')
    a = ap.parse_args()
    book = a.book
    out_root = os.path.join(B, 'ai_align', book)
    pout = os.path.join(out_root, 'pages')
    os.makedirs(pout, exist_ok=True)

    src = json.load(io.open(os.path.join(B, '定稿', book + '_kepan_tree.json'), encoding='utf-8'))
    roots = src['roots']
    if a.block:
        roots = [rt for rt in roots if rt['id'] == a.block]
    pure = [strip_to_pure_tree(rt, is_root=True) for rt in roots]
    tfile = ('tree_%s.json' % a.block) if a.block else 'tree.json'
    with io.open(os.path.join(out_root, tfile), 'w', encoding='utf-8', newline='\n') as f:
        f.write(json.dumps(pure, ensure_ascii=False, indent=1) + '\n')

    pdir = os.path.join(B, 'docs', OUT_DIRS[book])
    n_pages = 0
    for fn in sorted(os.listdir(pdir)):
        if not re.match(r'^p\d+\.html$', fn):
            continue
        stem = fn[:-5]
        clean = SK.strip_local(io.open(os.path.join(pdir, fn), encoding='utf-8').read())
        i0 = clean.find(MAIN_OPEN)
        i1 = clean.find(MAIN_CLOSE, i0)
        if i0 < 0 or i1 < 0:
            continue
        chunks = clean[i0 + len(MAIN_OPEN):i1].split('<div class="pair')[1:]
        lines = []
        for c in chunks:
            mid = re.search(r'\bid="([^"]+)"', c[:240])
            pid = mid.group(1) if mid else ''
            mo = re.search(r'<div class="o[^"]*">(.*?)</div><div class="t', c, re.S)
            if not pid or not mo:
                continue
            o_html = mo.group(1)
            ip = o_html.find('class="seg-prose"')
            if ip >= 0:
                lbl = re.sub(r'\s+', '', plain_raw(o_html[:ip]))
                j = o_html.find('>', ip) + 1
                k = o_html.find('</div>', j)
                inner = o_html[j:k] if k >= 0 else o_html[j:]
            else:
                lbl, inner = '', o_html
            txt = plain_raw(inner).replace('\n', ' ').strip()
            lines.append('[%s#%s] %s%s' % (stem, pid, lbl, txt))
        with io.open(os.path.join(pout, stem + '.txt'), 'w', encoding='utf-8', newline='\n') as f:
            f.write('\n'.join(lines) + '\n')
        n_pages += 1
    print('%s: 已匯出 %s（%d 根）與 %d 個段落檔至 ai_align/%s/'
          % (book, tfile, len(pure), n_pages, book))


if __name__ == '__main__':
    main()
