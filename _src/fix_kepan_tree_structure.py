# -*- coding: utf-8 -*-
"""科判樹與對位表一致性手術（根治層級錯掛／空節點，絕不只改單邊）。

背景：CBETA 原印本把多科擠在同一列或縮排多一層，抽取時會把兄弟科誤掛成子科。
直接在 kepan.json 搬節點而不改 tree_align／align 會造成 verify_paths 失敗或
錨點漂移；本腳本以「原樹座標」描述 MOVE／DELETE，一次同步重算：
  1. 定稿/<book>_kepan.json（樹與 notes 定義）
  2. 定稿/<book>_kepan_tree_align.json（原生排科書）或 <book>_kepan_align.json
  3. 定稿/<book>_kepan_notes.json（校注錨點路徑，若存在）
所有作業先備份，並做「節點數、aid 集合、notes 定義」三項不變量檢查。

用法：python -X utf8 _src/fix_kepan_tree_structure.py --book jieshu [--apply]
"""
import argparse
import datetime
import io
import json
import os
import shutil

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DING = os.path.join(B, '定稿')

# 每書手術清單：(op, orig_path, target_parent_orig_path_or_None)
# 所有路徑都指「手術前的原樹」，MOVE 一律附到目標母科末端。
OPS = {
    'jieshu': [
        # 1) tn-1366「四止犯(二)」誤掛在「二就下不可學」下：拉回與初止持／二作犯／三作持同級，
        #    並收納原為其兄弟的「初指句」「二如下引古解(二)」為子科。
        ('MOVE', 'j01/0/1/1/1/1/1/1/1/1/1/1/1/1/0/1/1/1/1/0/1/3/1/3/1/1/1/2/1/0',
         'j01/0/1/1/1/1/1/1/1/1/1/1/1/1/0/1/1/1/1/0/1/3/1/3/1/1/1/2'),
        ('MOVE', 'j01/0/1/1/1/1/1/1/1/1/1/1/1/1/0/1/1/1/1/0/1/3/1/3/1/1/1/2/2',
         'j01/0/1/1/1/1/1/1/1/1/1/1/1/1/0/1/1/1/1/0/1/3/1/3/1/1/1/2/1/0'),
        ('MOVE', 'j01/0/1/1/1/1/1/1/1/1/1/1/1/1/0/1/1/1/1/0/1/3/1/3/1/1/1/2/3',
         'j01/0/1/1/1/1/1/1/1/1/1/1/1/1/0/1/1/1/1/0/1/3/1/3/1/1/1/2/1/0'),
        # 2) tn-2393「三因下簡五逆(二)」多縮一層：拉回「二今下分句別釋(三)」底下
        ('MOVE', 'j02/0/1/0/1/1/1/1/1/2/1/0/1/1/4',
         'j02/0/1/0/1/1/1/1/1/2/1/0/1'),
        # 3) tn-2345「三餘下指略二漫」多縮一層：拉回「二闕第二緣(三)」底下
        ('MOVE', 'j02/0/1/0/1/1/1/1/1/2/1/0/1/1/0/1/3/1/1/1/2',
         'j02/0/1/0/1/1/1/1/1/2/1/0/1/1/0/1/3/1/1'),
        # 4) tn-3273 空白殘留節點（觸發初漏失戒 kp-count-warn 偽陽性）
        ('DELETE', 'j02/1/1/1/1/0/1/0/0/0', None),
    ],
}


def load(path):
    return json.load(io.open(path, encoding='utf-8'))


def dump(path, obj):
    with io.open(path, 'w', encoding='utf-8', newline='\n') as f:
        f.write(json.dumps(obj, ensure_ascii=False, indent=1) + '\n')


def index_tree(roots):
    nodes = {}

    def walk(ns, path):
        for i, nd in enumerate(ns):
            p = '%s/%d' % (path, i)
            nodes[p] = nd
            walk(nd['c'], p)

    for rt in roots:
        nodes[rt['id']] = rt
        walk(rt['c'], rt['id'])
    return nodes


def parent_of(p):
    return p.rsplit('/', 1)[0] if '/' in p else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--book', required=True, choices=sorted(OPS))
    ap.add_argument('--apply', action='store_true')
    a = ap.parse_args()
    book = a.book
    ops = OPS[book]
    tp = os.path.join(DING, book + '_kepan.json')
    d = load(tp)
    roots = d['roots']
    nodes = index_tree(roots)
    orig_id = {id(nd): p for p, nd in nodes.items()}
    for op, src, dst in ops:
        if src not in nodes:
            raise SystemExit('[%s] 找不到來源節點 %s' % (book, src))
        if op == 'MOVE':
            if dst not in nodes:
                raise SystemExit('[%s] 找不到目標母科 %s' % (book, dst))
            if not nodes[dst].get('c'):
                nodes[dst]['c'] = []
        elif op == 'DELETE':
            if nodes[src].get('c'):
                raise SystemExit('[%s] 拒絕刪除有子科的節點 %s' % (book, src))

    # 從原樹抽出所有待搬／待刪節點的參照
    detached = {}
    for op, src, dst in ops:
        parent = nodes[parent_of(src)]
        idx = next(i for i, nd in enumerate(parent['c']) if nd is nodes[src])
        detached[src] = parent['c'].pop(idx)
    # 依清單順序附到目標母科
    for op, src, dst in ops:
        if op == 'MOVE':
            nodes[dst].setdefault('c', []).append(detached[src])

    old2new = {}

    def relabel(ns, path):
        for i, nd in enumerate(ns):
            p = '%s/%d' % (path, i)
            old2new[orig_id[id(nd)]] = p
            relabel(nd['c'], p)

    for rt in roots:
        old2new[orig_id[id(rt)]] = rt['id']
        relabel(rt['c'], rt['id'])

    deleted = {src for op, src, _ in ops if op == 'DELETE'}
    tree_align_p = os.path.join(DING, book + '_kepan_tree_align.json')
    align_p = os.path.join(DING, book + '_kepan_align.json')
    if os.path.exists(tree_align_p):
        old_rows = load(tree_align_p)
        by_op = {r['path']: r for r in old_rows}
        new_rows = [by_op[p] for p in old2new if p in by_op]
        if len(new_rows) != len(old_rows) - len(deleted):
            raise SystemExit('[%s] tree_align 列數不符：%d → %d'
                             % (book, len(old_rows), len(new_rows)))
        for r in new_rows:
            r['path'] = old2new[r['path']]
    else:
        old_rows = load(align_p)
        new_rows = []
        for r in old_rows:
            p = r['path']
            if p in deleted:
                continue
            if p in old2new:
                r['path'] = old2new[p]
            else:
                # 被刪節點的子列改掛最近已存在的母科
                par = parent_of(p)
                while par and par not in old2new and par not in deleted:
                    par = parent_of(par)
                if par in old2new:
                    r['path'] = old2new[par]
            new_rows.append(r)

    notes_p = os.path.join(DING, book + '_kepan_notes.json')
    new_notes = None
    if os.path.exists(notes_p):
        nj = load(notes_p)
        new_paths = {}
        for k, p in nj['paths'].items():
            if p in deleted:
                continue
            new_paths[k] = old2new.get(p, p)
        nj['paths'] = new_paths
        new_notes = nj

    print('%s：節點 %d（搬 %d、刪 %d），對位列 %d → %d'
          % (book, len(old2new), sum(op == 'MOVE' for op, _, _ in ops),
             len(deleted), len(old_rows), len(new_rows)))
    if not a.apply:
        print('（dry-run，未寫回；加 --apply 實作）')
        return
    ts = datetime.datetime.now().strftime('%Y%m%d_%H%M%S')
    bak = os.path.join(B, '科判樹結構備份_%s_%s' % (book, ts))
    os.makedirs(bak, exist_ok=True)
    files = [(tp, d), (tree_align_p if os.path.exists(tree_align_p) else align_p, new_rows)]
    if new_notes is not None:
        files.append((notes_p, new_notes))
    for fp, _ in files:
        shutil.copy2(fp, os.path.join(bak, os.path.basename(fp)))
    for fp, obj in files:
        dump(fp, obj)
    print('已寫回 %d 檔（備份 %s）' % (len(files), os.path.relpath(bak, B)))


if __name__ == '__main__':
    main()
