# -*- coding: utf-8 -*-
"""行事鈔科判（CBETA X0738）樹狀階層修復（根源腳本，冪等）。

CBETA X0738 原書把數科擠在同一列，HTMLParser 還原 <ul>/<li> 時會把並列子科
誤掛到前一個子科底下，或讓某科退化成葉節點、其子科掉到外層。本模組以
「節點路徑搬移表」同時修復 `定稿/xingshichao_kepan.json`（roots 與 blocks.tree）
與 `定稿/xingshichao_kepan_align.json`（path／depth），保留所有 _aid 與原文、
對位錨點不變，並提供 repair_tree() 供 extract_kepan_x0738.py 重跑時呼叫。

用法：python -X utf8 _src/fix_xingshichao_kepan.py
"""
import io
import json
import os
import sys

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DING = os.path.join(B, '定稿')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import map_kepan_tree as M  # noqa: E402

# (舊父路徑, [(old_index, new_index), ...], 新父路徑)
# 每筆搬移後，新父路徑下的兄弟序號依 new_index 排列；原有子樹一併隨節點搬移。
MOVES = [
    # 第12篇 自恣宗要：「二若下明舉罪(三)」下應並列 3 科；三若下僧數具缺誤掛在「二五下反治須否」下
    ('x050/1/0/1/1/1/1/0/0/1/1/1/3/1/1/1', [(0, 2)],
     'x050/1/0/1/1/1/1/0/0/1/1/1/3/1/1'),
    # 第17篇 二衣總別：「二十下釋(四)」下應並列 4 科；3 科誤吞入「初淨法和合」下
    ('x225/2/0/1/1/1/0/1/0/1/0/1/3/1/1/1/0',
     [(0, 1), (1, 2), (2, 3)],
     'x225/2/0/1/1/1/0/1/0/1/0/1/3/1/1/1'),
    # 第17篇 六定物輕重：「七四藥(二)」應含 初標、二無下釋(二) 二子科
    ('x233/1/2/1/1/1/2', [(7, 0), (8, 1)],
     'x233/1/2/1/1/1/2/6'),
]


def path_map(roots=None):
    """回傳 {舊路徑: 新路徑}（含所有子孫路徑）；路徑不存在時跳過以保冪等。"""
    if roots is None:
        d = json.load(io.open(os.path.join(DING, 'xingshichao_kepan.json'), encoding='utf-8'))
        roots = d['roots']
    paths = set()
    for r in roots:
        paths.add(r['id'])
        for p, _t in M.flatten(r['c'], r['id']):
            paths.add(p)
    mp = {}
    for old_par, pairs, new_par in MOVES:
        for old_i, new_i in pairs:
            op = '%s/%d' % (old_par, old_i)
            np = '%s/%d' % (new_par, new_i)
            if op not in paths or np in paths:
                continue  # 已修復或路徑不存在
            mp[op] = np
            pre = op + '/'
            for p in paths:
                if p.startswith(pre):
                    mp[p] = np + p[len(op):]
    return mp


def apply_move(roots, mp):
    """依 mp 搬移樹節點（只在實際存在於新舊路徑時執行，冪等）。"""
    pos = {}

    def walk(ns, path=''):
        for i, n in enumerate(ns):
            p = '%s/%d' % (path, i)
            pos[p] = (ns, i, n)
            walk(n['c'], p)

    for r in roots:
        walk(r['c'], r['id'])
    # 先記下所有來源節點，再按各父清單由大索引到小索引移除，避免索引位移
    taken, removes = {}, {}
    for old_p in sorted(mp, key=lambda x: -x.count('/')):
        if old_p in pos:
            ns, i, n = pos[old_p]
            taken[mp[old_p]] = n
            removes.setdefault(id(ns), []).append((ns, i))
    for lst in removes.values():
        for ns, i in sorted(lst, key=lambda x: -x[1]):
            ns.pop(i)
    # 依目標路徑插入（由淺到深）
    for new_p in sorted(taken, key=lambda x: x.count('/')):
        parts = new_p.split('/')
        parent = next((r for r in roots if r['id'] == parts[0]), None)
        for k in parts[1:-1]:
            parent = parent['c'][int(k)]
        idx = int(parts[-1])
        parent['c'].insert(min(idx, len(parent['c'])), taken[new_p])
    return roots


def remap_align(rows, mp):
    for r in rows:
        p = mp.get(r['path'])
        if p:
            r['path'] = p
            r['depth'] = p.count('/')
    return rows


def verify(roots, rows):
    tp = set()
    for r in roots:
        tp.add(r['id'])
        for p, _t in M.flatten(r['c'], r['id']):
            tp.add(p)
    ap = [r['path'] for r in rows]
    assert len(ap) == len(set(ap)), 'align 路徑重複'
    # align 含全部子科路徑 + 10 筆「無子科葉根」存根列（path == root id）
    root_ids = {r['id'] for r in roots}
    want = (tp - root_ids) | {p for p in ap if p in root_ids}
    if set(ap) != want:
        raise AssertionError('align 與樹不一致：多 %s／缺 %s'
                             % (sorted(set(ap) - want)[:5], sorted(want - set(ap))[:5]))
    assert all(r['depth'] == r['path'].count('/') for r in rows), 'depth 不一致'


def repair_tree(data, rows):
    mp = path_map(data['roots'])
    if not mp:
        return data, rows, 0
    apply_move(data['roots'], mp)
    for b in data.get('blocks', []):
        bid = b['id']
        apply_move([{'id': bid, 'c': b['tree']}], mp)
    remap_align(rows, mp)
    verify(data['roots'], rows)
    return data, rows, len(mp)


def main():
    dp = os.path.join(DING, 'xingshichao_kepan.json')
    ap = os.path.join(DING, 'xingshichao_kepan_align.json')
    d = json.load(io.open(dp, encoding='utf-8'))
    a = json.load(io.open(ap, encoding='utf-8'))
    d, a, n = repair_tree(d, a)
    if n:
        with io.open(dp, 'w', encoding='utf-8', newline='\n') as f:
            f.write(json.dumps(d, ensure_ascii=False, indent=1) + '\n')
        with io.open(ap, 'w', encoding='utf-8', newline='\n') as f:
            f.write(json.dumps(a, ensure_ascii=False, indent=1) + '\n')
    print('行事鈔科判樹階層修復：%d 路徑重映射，%d 科目，%d 對位（已核對一致）'
          % (n, sum(1 + len(list(M.flatten(r['c'], r['id']))) for r in d['roots']) - len(d['roots']), len(a)))


if __name__ == '__main__':
    main()
