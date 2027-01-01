# -*- coding: utf-8 -*-
"""科判逐科對位（義鈔 CBETA X0746／尼鈔 CBETA X0723 共用）。

元照《四分律拾毗尼義鈔科》用「X下」標起字（如「二夫下隨釋」＝從「夫」字起）；
允堪《四分比丘尼鈔科》在科名後附「(起字)」（如「初顯說處(原夫)」＝從「原夫」起）。
本腳本依各書科判型態取起字錨點，在**所屬篇章的段落範圍內**依序對位，
採「距離近＋段首／句首加分」；無錨點的結構科（初標章、二隨釋等）由有錨點
後代／父科繼承，並強制全篇單調不回頭。

用法：
  python -X utf8 _src/align_kepan.py --book yichao
  python -X utf8 _src/align_kepan.py --book nicao

輸出 定稿/<book>_kepan_align.json，每列含 path／_aid／stem／ord／id，
供 site_kepan.py 逐科插入 .kp-head 並讓 kepan.html 每條連到對應原文白話。
"""
import argparse
import html
import io
import json
import os
import re

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOCS = os.path.join(B, 'docs')
ORD = '[一二三四五六七八九十]+'
ORD_ONLY = re.compile(r'^[一二三四五六七八九十\d]+$')

# groups: (stem, 起始段 0-based, 結束段 0-based 不含, [(block_label, 節點路徑)])
# 節點路徑指向「其 children 要對位」的節點；與 site_kepan.py 的樹遍歷路徑一致。
BOOKS = {
    'yichao': {
        'data': '定稿/yichao_kepan.json',
        'align': '定稿/yichao_kepan_align.json',
        'anchor': 'xia',
        'chapters': 17,
        'groups': [
            ('p001', 4, 38, [('k01', 'k01')]),
            ('p001', 54, 56, [('k02-1', 'k02/0')]),
            ('p002', None, None, [('k02-2-1', 'k02/1/0')]),
            ('p003', None, None, [('k03', 'k03')]),
            ('p004', None, None, [('k04', 'k04')]),
            ('p005', None, None, [('k05', 'k05')]),
            ('p006', None, None, [('k06', 'k06')]),
            ('p007', None, None, [('k07', 'k07')]),
            ('p008', None, None, [('k08', 'k08')]),
            ('p009', None, None, [('k09', 'k09')]),
            ('p010', None, None, [('k11', 'k11')]),
            ('p011', None, None, [('k12', 'k12')]),
            ('p012', None, None, [('k13', 'k13')]),
            ('p013', None, None, [('k14', 'k14')]),
            ('p014', None, None, [('k15', 'k15')]),
            ('p015', None, None, [('k16', 'k16')]),
            ('p016', None, None, [('k17', 'k17')]),
            ('p017', None, None, [('k18', 'k18')]),
            ('p010', 0, 1, [('k10', 'k10')]),
        ],
    },
    'nicao': {
        'data': '定稿/nicao_kepan.json',
        'align': '定稿/nicao_kepan_align.json',
        'anchor': 'paren',
        'chapters': 31,
        'groups': [
            ('p001', 0, 19, [('n00-題目', 'n00/0'),
                             ('n00-序分', 'n00/1/0'),
                             ('n00-篇目', 'n00/1/1/0')]),
            ('p002', None, None, [('n00-勸學篇', 'n00/1/1/1/0')]),
            ('p003', None, None, [('n01', 'n01')]),
            ('p004', None, None, [('n02', 'n02')]),
            ('p005', None, None, [('n03', 'n03')]),
            ('p006', None, None, [('n04', 'n04')]),
            ('p007', None, None, [('n05', 'n05')]),
            ('p008', None, None, [('n06', 'n06')]),
            ('p009', None, None, [('n07', 'n07')]),
            ('p010', None, None, [('n08', 'n08')]),
            ('p011', None, None, [('n09', 'n09')]),
            ('p012', None, None, [('n10', 'n10')]),
            ('p013', None, None, [('n11', 'n11')]),
            ('p014', None, None, [('n12', 'n12')]),
            ('p015', None, None, [('n13', 'n13')]),
            ('p016', None, None, [('n14', 'n14')]),
            ('p017', None, None, [('n15', 'n15')]),
            ('p018', None, None, [('n16', 'n16')]),
            ('p019', None, None, [('n17', 'n17')]),
            ('p020', None, None, [('n18', 'n18')]),
            ('p021', None, None, [('n19', 'n19')]),
            ('p022', None, None, [('n%02d' % i, 'n%02d' % i) for i in range(20, 28)]),
            ('p023', None, None, [('n28', 'n28')]),
            ('p024', None, None, [('n29', 'n29')]),
            ('p025', None, None, [('n30', 'n30')]),
            ('p026', None, None, [('n31', 'n31')]),
            ('p027', None, None, [('n32', 'n32')]),
            ('p028', None, None, [('n33', 'n33')]),
            ('p029', None, None, [('n34', 'n34')]),
            ('p030', None, None, [('n35', 'n35')]),
            ('p031', None, None, [('n36', 'n36'), ('n37', 'n37')]),
        ],
    },
    'yeshu': {
        'data': '定稿/yeshu_kepan.json',
        'align': '定稿/yeshu_kepan_align.json',
        'anchor': 'xia',
        'chapters': 12,
        'groups': [
            (['p001', 'p002'], None, None, [('y01', 'y01')]),
            (['p003', 'p004'], None, None, [('y02', 'y02')]),
            (['p005'], None, None, [('y03', 'y03')]),
            (['p006'], None, None, [('y04', 'y04', 0, 5)]),
            (['p007'], None, None, [('y04', 'y04', 5, 8)]),
            (['p008'], None, None, [('y04', 'y04', 8, 16)]),
            (['p009'], None, None, [('y04', 'y04', 16, 17)]),
            (['p010'], None, None, [('y04', 'y04', 17, 18)]),
            (['p011'], None, None, [('y04', 'y04', 18, 21)]),
            (['p012'], None, None, [('y04', 'y04', 21, 23)]),
        ],
    },
    'jieshu': {
        'data': '定稿/jieshu_kepan.json',
        'align': '定稿/jieshu_kepan_align.json',
        'anchor': 'xia',
        'chapters': 12,
        'groups': [
            (['p001'], None, None, [('j01', 'j01')]),
            (['p002', 'p003'], None, None, [('j02', 'j02', 0, 9)]),
            (['p004'], None, None, [('j02', 'j02', 9, 18)]),
            (['p005'], None, None, [('j03', 'j03', 0, 8)]),
            (['p006'], None, None, [('j03', 'j03', 8, 9)]),
            (['p007'], None, None, [('j03', 'j03', 9, 41)]),
            (['p008'], None, None, [('j04', 'j04', 0, 91)]),
            (['p009'], None, None, [('j04', 'j04', 91, 92)]),
            (['p010'], None, None, [('j04', 'j04', 92, 93)]),
            (['p011'], None, None, [('j04', 'j04', 93, 94)]),
            (['p012'], None, None, [('j04', 'j04', 94, 97)]),
        ],
    },
}


def txt(s):
    return html.unescape(re.sub(r'<[^>]+>', '', s)).strip()


def get_node(roots, path):
    """依 'n00/1/1/0' 取節點。"""
    parts = path.split('/')
    node = next(r for r in roots if r['id'] == parts[0])
    for p in parts[1:]:
        node = node['c'][int(p)]
    return node


def anchor(t, style):
    """回傳起字錨點字串（或 None）。"""
    if style == 'xia':
        t = re.sub(r'\([一二三四五六七八九十\d]+\)$', '', t).strip().lstrip('▲○')
        m = re.match(r'^' + ORD + r'(.)下', t)
        return m.group(1) if m else None
    # paren：取科名中最後一個非「子科數」括號內容
    hints = [x for x in re.findall(r'\(([^()]+)\)', t) if not ORD_ONLY.match(x)]
    return hints[-1] if hints else None


def find_anchor(a, cur, hi, pstart, text, pos2pair):
    """距離近優先，段首／句首加分；多字起字找不到時退回首字／末字。"""
    candidates = [a]
    if len(a) > 1:
        candidates += [a[0], a[-1]]
    for cand in candidates:
        if not cand:
            continue
        best, bestscore = None, None
        for m in re.finditer(re.escape(cand), text[cur:hi]):
            q = cur + m.start()
            bonus = (120 if q == pstart[pos2pair(q)]
                     else (60 if (q > 0 and text[q - 1] in '。；：！？' + chr(10)) else 0))
            score = (q - cur) - bonus
            if bestscore is None or score < bestscore:
                bestscore, best = score, q
        if best is not None:
            return best
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--book', required=True, choices=sorted(BOOKS))
    a = ap.parse_args()
    cfg = BOOKS[a.book]
    ydir = os.path.join(DOCS, a.book)
    data = json.load(io.open(os.path.join(B, cfg['data']), encoding='utf-8'))
    roots = data['roots']

    # 由已生成的章節頁取出所有 .pair 原文
    pairs = []
    for i in range(1, cfg['chapters'] + 1):
        stem = 'p%03d' % i
        t = io.open(os.path.join(ydir, stem + '.html'), encoding='utf-8').read()
        i0 = t.find('<main id="main"')
        i1 = t.find('</main>', i0)
        for j, c in enumerate(t[i0:i1].split('<div class="pair')[1:]):
            o = re.search(r'<div class="o[^"]*">(.*?)</div></div><div class="t">', c, re.S)
            s = re.sub(r'^【[^】]+】', '', txt(o.group(1))) if o else ''
            idm = re.search(r'id="([^"]+)"', c[:120])
            pairs.append({'stem': stem, 'ord': j,
                          'id': idm.group(1) if idm else '', 'o': s})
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

    def scope(stem, a0, b0):
        stems = [stem] if isinstance(stem, str) else stem
        sset = set(stems)
        idx = [i for i, p in enumerate(pairs) if p['stem'] in sset]
        lo = pstart[idx[0]] if a0 is None else pstart[idx[a0]]
        end = pstart[idx[-1] + 1] if idx[-1] + 1 < len(pairs) else len(text)
        hi = end if (b0 is None or b0 >= len(idx)) else pstart[idx[b0]]
        return lo, hi

    def align(nodes, lo, hi, out, state, prefix, offset=0):
        for i, n in enumerate(nodes):
            rec = {'t': n['t'], 'own': None, 'c': [],
                   'path': '%s/%d' % (prefix, offset + i)}
            out.append(rec)
            h = anchor(n['t'], cfg['anchor'])
            if h:
                q = find_anchor(h, state[0], hi, pstart, text, pos2pair)
                if q is not None:
                    rec['own'] = q
                    state[0] = q + 1 if len(h) == 1 else q
            align(n['c'], lo, hi, rec['c'], state, rec['path'])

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

    def flatten(nodes, out=None):
        out = out if out is not None else []
        for n in nodes:
            out.append(n)
            flatten(n['c'], out)
        return out

    results = []
    for stem, a0, b0, items in cfg['groups']:
        lo, hi = scope(stem, a0, b0)
        subtrees = []
        for item in items:
            label, node_path = item[0], item[1]
            lo_i, hi_i = (item[2], item[3]) if len(item) >= 4 else (0, None)
            node = get_node(roots, node_path)
            subtrees.append((label, node['c'][lo_i:hi_i], node_path, lo_i))
        tree = []
        state = [lo]
        for label, nodes, prefix, offset in subtrees:
            align(nodes, lo, hi, tree, state, prefix, offset)
        for r in tree:
            resolve(r, lo)
        flat = flatten(tree)
        prev = lo
        for r in flat:
            r['pos'] = min(max(r['pos'], prev), hi - 1)
            prev = r['pos']
        for r in flat:
            p = pairs[pos2pair(r['pos'])]
            results.append({'block': r['path'].split('/')[0], 'path': r['path'],
                            '_aid': 'kp-%s-%d' % (a.book, len(results)),
                            't': r['t'], 'depth': r['path'].count('/'),
                            'stem': p['stem'], 'ord': p['ord'], 'id': p['id'],
                            'anchored': r['own'] is not None})

    out = os.path.join(B, cfg['align'])
    io.open(out, 'w', encoding='utf-8', newline='\n').write(
        json.dumps(results, ensure_ascii=False, indent=1) + '\n')
    print('%s 科判對位：%d 科（有錨點 %d）→ %d 段，寫入 %s'
          % (a.book, len(results), sum(1 for r in results if r['anchored']),
             len(pairs), os.path.relpath(out, B)))


if __name__ == '__main__':
    main()
