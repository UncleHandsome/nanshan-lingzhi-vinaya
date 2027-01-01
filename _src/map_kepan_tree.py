# -*- coding: utf-8 -*-
"""把 CBETA 獨立科判樹（X0727／X0713）與底本排科落點（X0728／X0714）對齊。

* 科判樹 `定稿/<book>_kepan.json`：CBETA 原書 <ul><li> 嵌套，層級權威。
* 排科落點 `定稿/<book>_kepan_align.json`：底本 [科NN] 錨點，正文位置精確。
* 產出 `定稿/<book>_kepan_tree_align.json`：每個樹節點 path → 對應排科列
  （_aid／stem／ord／note），供 site_kepan.py 產生樹狀總表與正文科名。

對齊方式：卷內依前序序列做「單調加權最長遞增」比對，以正規化科名
完全相同或子串包含為錨點，其餘節點沿錨點單調插值，绝不回頭。
只執行一次即可，日常重建不需網路。

用法：python -X utf8 _src/map_kepan_tree.py --book yeshu
"""
import argparse
import io
import json
import os
import re

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def norm(s):
    s = re.sub(r'[○▲]|（[^）]*）|\([^)]*\)|〔[^〕]*〕|．.*', '', s or '')
    s = re.sub(r'^(?:初|[二三四五六七八九十]+)下', '', s)
    return re.sub(r'[^一-鿿]', '', s)


def flatten(nodes, path=''):
    out = []
    for i, n in enumerate(nodes):
        p = '%s/%d' % (path, i)
        out.append((p, n['t']))
        out.extend(flatten(n['c'], p))
    return out


def align_root(root, native):
    tree = flatten(root['c'], root['id'])
    tn = [norm(t) for _, t in tree]
    nn = [norm(r['t']) for r in native]
    cand = []
    for i, a in enumerate(tn):
        if len(a) < 2:
            continue
        for j, b in enumerate(nn):
            if not b:
                continue
            if a == b:
                sc = 100 + len(a)
            elif a in b and len(a) >= 3:
                sc = 30 + len(a)
            else:
                continue
            cand.append((i, j, sc))
    cand.sort()
    best = [(0, -1) for _ in cand]
    for k, (i, j, sc) in enumerate(cand):
        for l in range(k):
            if cand[l][1] < j and cand[l][0] < i and best[l][0] + sc > best[k][0]:
                best[k] = (best[l][0] + sc, l)
    mx = max(range(len(cand)), key=lambda k: best[k][0]) if cand else -1
    chain = []
    while mx >= 0:
        chain.append(cand[mx])
        mx = best[mx][1]
    chain.sort()
    # 錨點 + 單調插值
    anchors = {i: j for i, j, _ in chain}
    res = []
    cur = 0
    for i in range(len(tree)):
        if i in anchors:
            cur = anchors[i]
        else:
            # 找前一個錨點 j，保持不回頭
            prev = [j for ii, j, _ in chain if ii < i]
            if prev:
                cur = max(cur, prev[-1])
        p, t = tree[i]
        r = native[min(cur, len(native) - 1)] if native else None
        res.append({
            'block': root['id'], 'path': p, 'tree_t': t, 'exact': i in anchors,
            '_aid': r['_aid'] if r else '', 'stem': r['stem'] if r else '',
            'ord': r['ord'] if r else 0, 'note': r['note'] if r else '',
            'native_t': r['t'] if r else '',
        })
    return res, len(chain)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--book', required=True, choices=['yeshu', 'jieshu'])
    a = ap.parse_args()
    book = a.book
    tree = json.load(io.open(os.path.join(B, '定稿', book + '_kepan.json'), encoding='utf-8'))
    native = json.load(io.open(os.path.join(B, '定稿', book + '_kepan_align.json'), encoding='utf-8'))
    rows = []
    tot_a = 0
    for root in tree['roots']:
        sub = [r for r in native if r['block'] == root['id']]
        rs, na = align_root(root, sub)
        rows.extend(rs)
        tot_a += na
        print('  %s %s：%d 樹科 → %d 排科列，%d 錨點'
              % (book, root['id'], len(rs), len(sub), na))
    p = os.path.join(B, '定稿', book + '_kepan_tree_align.json')
    io.open(p, 'w', encoding='utf-8', newline='\n').write(
        json.dumps(rows, ensure_ascii=False, indent=1) + '\n')
    print('%s：共 %d 樹科、%d 錨點 → %s' % (book, len(rows), tot_a, p))


if __name__ == '__main__':
    main()
