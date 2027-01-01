# -*- coding: utf-8 -*-
"""義鈔科判逐科對位：把 CBETA X0746《四分律拾毗尼義鈔科》對到 X0747 白話對照段。

原理
----
元照科判以「初／二／三…」標次第，並以「X下」指出該科所釋正文的起字
（如「二夫下隨釋」＝正文從「夫」字起，「三是下雙結」＝從「是」字起）。
本腳本以 X0746 科判樹為骨架，在**所屬篇章的段落範圍內**依序尋找「X下」錨點，
採「距離近＋段首／句首加分」score 選位；無錨點的結構科（初標章、二隨釋等）
則 inheritance 自最近的有錨點後代或父科，並強制全篇單調不回頭。

輸出 `定稿/yichao_kepan_align.json`：
  [{block, t, depth, stem, ord, id, anchored}, ...]
  stem/ord/id 指向 docs/yichao/<stem>.html 的第 ord 個 .pair，供 site_yichao_kepan.py
  把科名逐條插到該對照段之前。

must run after site_chapters.py, before site_yichao_kepan.py.
"""
import html
import io
import json
import os
import re

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOCS = os.path.join(B, 'docs')
YDIR = os.path.join(DOCS, 'yichao')
DATA = os.path.join(B, '定稿', 'yichao_kepan.json')
OUT = os.path.join(B, '定稿', 'yichao_kepan_align.json')

ORD = '[一二三四五六七八九十]+'
# 各頂層科分 → 對照正文範圍（頁內 0-based 段序，上界不含）
BLOCK_SCOPES = [
    ('k01', 'p001', 4, 38),          # 校勘義鈔序科分 → 校勘序正文（#5–#38）
    ('k02-1', 'p001', 54, 56),       # 拾毗尼義鈔科分・初題號 → 卷首題號／撰號（#55–#56）
    ('k02-2-1', 'p002', None, None), # 二本文・初毗尼大綱 → 第1篇全篇
    ('k03', 'p003', None, None),
    ('k04', 'p004', None, None),
    ('k05', 'p005', None, None),
    ('k06', 'p006', None, None),
    ('k07', 'p007', None, None),
    ('k08', 'p008', None, None),
    ('k09', 'p009', None, None),
    ('k11', 'p010', None, None),
    ('k12', 'p011', None, None),
    ('k13', 'p012', None, None),
    ('k14', 'p013', None, None),
    ('k15', 'p014', None, None),
    ('k16', 'p015', None, None),
    ('k17', 'p016', None, None),
    ('k18', 'p017', None, None),
    ('k10', 'p010', 0, 1),           # ▲中卷分 → 卷中卷首
]


def txt(s):
    return html.unescape(re.sub(r'<[^>]+>', '', s)).strip()


def load_pairs():
    """由已生成的 17 篇章節頁取出所有 .pair 原文（只讀 o 欄，不受科判插入影響）。"""
    out = []
    for i in range(1, 18):
        stem = 'p%03d' % i
        t = io.open(os.path.join(YDIR, stem + '.html'), encoding='utf-8').read()
        i0 = t.find('<main id="main"')
        i1 = t.find('</main>', i0)
        for j, c in enumerate(t[i0:i1].split('<div class="pair')[1:]):
            o = re.search(r'<div class="o[^"]*">(.*?)</div></div><div class="t">', c, re.S)
            s = re.sub(r'^【[^】]+】', '', txt(o.group(1))) if o else ''
            idm = re.search(r'id="([^"]+)"', c[:120])
            out.append({'stem': stem, 'ord': j,
                        'id': idm.group(1) if idm else '', 'o': s})
    return out


def main():
    pairs = load_pairs()
    pstart, text = [], ''
    for p in pairs:
        pstart.append(len(text))
        text += p['o'] + '\n'

    def pos2pair(q):
        lo, hi = 0, len(pstart) - 1
        while lo < hi:
            mid = (lo + hi + 1) // 2
            if pstart[mid] <= q:
                lo = mid
            else:
                hi = mid - 1
        return lo

    def clean(t):
        return re.sub(r'\([一二三四五六七八九十\d]+\)$', '', t).strip().lstrip('▲○')

    def anchor(t):
        m = re.match(r'^' + ORD + r'(.)下', clean(t))
        return m.group(1) if m else None

    def find_char(a, cur, hi):
        """距離近優先，段首／句首加分（元照『X下』多指以 X 起句的段落）。"""
        best, bestscore = None, None
        for m in re.finditer(re.escape(a), text[cur:hi]):
            q = cur + m.start()
            bonus = (120 if q == pstart[pos2pair(q)]
                     else (60 if (q > 0 and text[q - 1] in '。；：！？' + chr(10)) else 0))
            score = (q - cur) - bonus
            if bestscore is None or score < bestscore:
                bestscore, best = score, q
        return best

    def align(nodes, lo, hi, out, state):
        for n in nodes:
            rec = {'t': n['t'], 'own': None, 'c': []}
            out.append(rec)
            a = anchor(n['t'])
            if a:
                q = find_char(a, state[0], hi)
                if q is not None:
                    rec['own'] = q
                    state[0] = q + 1
            align(n['c'], lo, hi, rec['c'], state)

    def resolve(rec, parent_pos):
        cps = [resolve(c, parent_pos) for c in rec['c']]
        if rec['own'] is not None:
            rec['pos'] = min([rec['own']] + [p for p in cps if p is not None])
        elif cps:
            vals = [p for p in cps if p is not None]
            rec['pos'] = min(vals) if vals else parent_pos
        else:
            rec['pos'] = parent_pos
        return rec['pos']

    def flatten(nodes, out=None, depth=0, path=''):
        out = out if out is not None else []
        for i, n in enumerate(nodes):
            p = '%s/%d' % (path, i)
            out.append((n, depth, p))
            flatten(n['c'], out, depth + 1, p)
        return out

    def scope(stem, a, b):
        idx = [i for i, p in enumerate(pairs) if p['stem'] == stem]
        lo = pstart[idx[0]] if a is None else pstart[idx[a]]
        end = pstart[idx[-1] + 1] if idx[-1] + 1 < len(pairs) else len(text)
        hi = end if (b is None or b >= len(idx)) else pstart[idx[b]]
        return lo, hi

    def do_block(nodes, lo, hi, block, results, path_prefix=None):
        tree = []
        align(nodes, lo, hi, tree, [lo])
        for r in tree:
            resolve(r, lo)
        flat = flatten(tree, path=path_prefix or block)
        prev = lo
        for r, _dep, _path in flat:
            r['pos'] = min(max(r['pos'], prev), hi - 1)
            prev = r['pos']
        for k, (r, dep, path) in enumerate(flat):
            p = pairs[pos2pair(r['pos'])]
            results.append({'block': block, 'path': path,
                            '_aid': 'kp-%s-%d' % (block, k),
                            't': r['t'], 'depth': dep,
                            'stem': p['stem'], 'ord': p['ord'], 'id': p['id'],
                            'anchored': r['own'] is not None})

    d = json.load(io.open(DATA, encoding='utf-8'))
    blocks = {b['id']: b for b in d['blocks']}
    k02 = blocks['k02']
    tihao = next(x for x in k02['tree'] if x['t'].startswith('初題號'))
    benwen = next(x for x in k02['tree'] if x['t'].startswith('二本文'))
    dagang = next(x for x in benwen['c'] if x['t'].startswith('初毗尼大綱'))
    roots = {
        'k01': blocks['k01']['tree'],
        'k02-1': tihao['c'],
        'k02-2-1': dagang['c'],
        'k10': blocks['k10']['tree'],
    }
    for bid in ('k03', 'k04', 'k05', 'k06', 'k07', 'k08', 'k09',
                'k11', 'k12', 'k13', 'k14', 'k15', 'k16', 'k17', 'k18'):
        roots[bid] = blocks[bid]['tree']

    # k02 兩段在科判樹中的實際路徑（對應 tree_html 從 k02 根遍歷）
    PATH_PREFIX = {'k02-1': 'k02/0', 'k02-2-1': 'k02/1/0'}
    results = []
    for bid, stem, a, b in BLOCK_SCOPES:
        lo, hi = scope(stem, a, b)
        do_block(roots[bid], lo, hi, bid, results, PATH_PREFIX.get(bid))
    io.open(OUT, 'w', encoding='utf-8', newline='\n').write(
        json.dumps(results, ensure_ascii=False, indent=1) + '\n')
    print('義鈔科判對位：%d 科（有錨點 %d）→ %d 段，寫入 %s'
          % (len(results), sum(1 for r in results if r['anchored']),
             len(pairs), os.path.relpath(OUT, B)))


if __name__ == '__main__':
    main()
