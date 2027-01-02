# -*- coding: utf-8 -*-
"""檢查極簡科判樹 _kepan_tree.json（只查 at 存在、單調不倒跳、父不晚於子），
並可匯出單頁「樹＋正文」供 AI 直接補／修 at。

用法：
  python scripts/check_kepan_tree.py --book yeshu
  python scripts/check_kepan_tree.py --book yeshu --dump p001 > p001_review.md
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
    'yichao': 'yichao',
    'nicao': 'nicao',
    'yeshu': 'yeshu',
    'jieshu': 'jieshu',
    'xingshichao': 'hebian',
}


def plain_raw(s):
    return ''.join(m.group(0) for m in re.finditer(r'<[^>]+>|[^<]+', s)
                   if not m.group(0).startswith('<'))


def load_pages(out_dir):
    pdir = os.path.join(B, 'docs', out_dir)
    pages = {}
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
        id2ord = {}
        pairs = []
        for idx, c in enumerate(chunks):
            mid = re.search(r'\bid="([^"]+)"', c[:240])
            pid = mid.group(1) if mid else ''
            mo = re.search(r'<div class="o[^"]*">(.*?)</div><div class="t', c, re.S)
            label, plain = '', ''
            if mo:
                o_html = mo.group(1)
                ip = o_html.find('class="seg-prose"')
                if ip >= 0:
                    j = o_html.find('>', ip) + 1
                    k = o_html.find('</div>', j)
                    inner = o_html[j:k] if k >= 0 else o_html[j:]
                else:
                    inner = o_html
                mlab = re.match(r'^【[^】]+】', inner)
                shift = len(mlab.group(0)) if mlab and not inner.startswith('<') else 0
                if shift and not label:
                    label = mlab.group(0)
                plain = plain_raw(inner)[shift:]
            if pid:
                id2ord[pid] = idx
            pairs.append({'ord': idx, 'id': pid, 'label': label, 'plain': plain})
        pages[stem] = {'pairs': pairs, 'id2ord': id2ord}
    return pages


def stem_num(s):
    m = re.match(r'^p(\d+)$', s or '')
    return int(m.group(1)) if m else 999999


def parse_at(at):
    if not at or '#' not in at:
        return None, None
    return at.split('#', 1)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--book', required=True, choices=sorted(OUT_DIRS))
    ap.add_argument('--dump', default=None, help='匯出指定分頁（如 p001）的樹＋正文給 AI')
    args = ap.parse_args()

    book = args.book
    data = json.load(io.open(os.path.join(B, '定稿', book + '_kepan_tree.json'), encoding='utf-8'))
    pages = load_pages(OUT_DIRS[book])

    if args.dump:
        stem = args.dump
        if stem not in pages:
            sys.exit('找不到 %s.html' % stem)
        print('# %s %s 科判對位材料\n' % (book, stem))
        print('請只填／修 `"at"`（`"pNNN#pair_id"`，須照抄正文行首）；'
              '段中起科改填 `"split"`、不確定填 `"unsure"`；不改 `t`、不增刪節點、不改 `c` 層級。\n')
        print('## 1. 目前相關科判樹\n```text')

        def subtree_has(nd):
            st, _ = parse_at(nd.get('at')) or parse_at((nd.get('split') or {}).get('at'))
            return st == stem or any(subtree_has(ch) for ch in nd.get('c', ()))

        def dump_node(nd, depth=0):
            if not subtree_has(nd):
                return
            indent = '  ' * depth
            extra = ''
            if nd.get('at'):
                extra += '  @%s' % nd['at']
            if nd.get('split'):
                extra += '  split=%s before=%r' % (nd['split'].get('at'), nd['split'].get('before'))
            if nd.get('unsure'):
                extra += '  unsure=%r' % nd['unsure']
            print('%s- %s%s' % (indent, nd['t'], extra))
            for ch in nd.get('c', ()):
                dump_node(ch, depth + 1)

        for rt in data['roots']:
            dump_node(rt, 0)
        print('```\n\n## 2. 本頁正文段落\n')
        for pr in pages[stem]['pairs']:
            lbl = (' ' + pr['label']) if pr['label'] else ''
            print('`[%s#%s]`%s %s' % (stem, pr['id'], lbl, pr['plain'].replace('\n', ' ')))
        return

    errs = []
    splits, unsures = [], []
    prev_in_stem = {}
    prev_page = None

    def walk(nd, crumb):
        nonlocal prev_page
        here = '%s › %s' % (crumb, nd['t']) if crumb else nd['t']
        loc = None
        at = nd.get('at')
        if at:
            st, pid = parse_at(at)
            if not st or st not in pages:
                errs.append('[無效分頁] %s: at=%r' % (here, at))
            elif pid not in pages[st]['id2ord']:
                errs.append('[找不到id] %s: at=%r' % (here, at))
            else:
                od = pages[st]['id2ord'][pid]
                loc = (stem_num(st), od)
                if prev_page and loc[0] < prev_page[0]:
                    errs.append('[跨頁倒跳] %s: p%03d -> %s' % (here, prev_page[0], st))
                prev_page = loc
                pv = prev_in_stem.get(st)
                if pv and od < pv[0]:
                    errs.append('[同頁倒跳] %s: %s (ord=%d) 早於前科 %s (ord=%d)'
                                % (here, at, od, pv[1], pv[0]))
                prev_in_stem[st] = (od, here)
        sp = nd.get('split')
        if sp:
            splits.append((here, sp))
            sat = sp.get('at')
            if sat:
                st, pid = parse_at(sat)
                if not st or st not in pages or pid not in pages[st]['id2ord']:
                    errs.append('[split找不到at] %s: %r' % (here, sat))
        if nd.get('unsure'):
            unsures.append((here, nd['unsure']))
        ch_locs = [x for x in (walk(ch, here) for ch in nd.get('c', ())) if x]
        if loc and ch_locs:
            same = [x for x in ch_locs if x[0] == loc[0]]
            if same and loc[1] > min(x[1] for x in same):
                errs.append('[父科晚於子科] %s: 父ord=%d > 子最小ord=%d'
                            % (here, loc[1], min(x[1] for x in same)))
        return loc or (ch_locs[0] if ch_locs else None)

    for rt in data['roots']:
        walk(rt, '')

    print('%s: 發現 %d 個問題 | split 待切定稿 %d 筆 | unsure %d 筆'
          % (book, len(errs), len(splits), len(unsures)))
    for e in errs[:60]:
        print(' ', e)
    if len(errs) > 60:
        print('  ... 其餘 %d 筆省略' % (len(errs) - 60))
    if splits:
        print('--- split 待切定稿（前 10）---')
        for here, sp in splits[:10]:
            print(' ', here, sp)
    if unsures:
        print('--- unsure（前 10）---')
        for here, u in unsures[:10]:
            print(' ', here, u)
    sys.exit(1 if errs else 0)


if __name__ == '__main__':
    main()
