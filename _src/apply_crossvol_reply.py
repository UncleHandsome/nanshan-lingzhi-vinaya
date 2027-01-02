# -*- coding: utf-8 -*-
"""套用跨卷子樹裁定（通用，零單科常數）：依材料的最大跨卷子樹口徑重建案號，
只move／保留整棵子樹，不改任何 t／at／note，不增刪節點。

用法：
  python -X utf8 _src/apply_crossvol_reply.py --book yeshu --reply <TSV>   # 乾跑
  python -X utf8 _src/apply_crossvol_reply.py --book yeshu --reply <TSV> --apply
"""
import argparse
import collections
import io
import json
import os
import re
import shutil
import sys
import time

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DING = os.path.join(B, '定稿')
DOCS = os.path.join(B, 'docs')
CN = '一二三四'
PREFIX = {'yeshu': 'YESHU-CV', 'jieshu': 'JIESHU-CV'}
sys.path.insert(0, os.path.join(B, '_src'))
import site_kepan as SK  # noqa: E402


def load(p):
    with io.open(p, encoding='utf-8') as f:
        return json.load(f)


def walk(ns):
    for n in ns:
        yield n
        yield from walk(n.get('c', ()))


def major_vol(v):
    m = re.match(r'^卷([1-4一二三四])', v or '')
    if not m:
        return ''
    c = m.group(1)
    return '卷' + (CN[int(c) - 1] if c.isdigit() else c)


def crossvol_cases(book, tree):
    pvm = load(os.path.join(DOCS, 'pian_volume_map.json')).get(book, [])
    stem_vol = {e['stem']: major_vol((e.get('vols') or [''])[0]) for e in pvm}
    roots = tree['roots']
    vol_of_root = {r['id']: '卷' + CN[int(r['id'][1:]) - 1]
                   for r in roots if re.match(r'^[yj]\d+$', r['id'])}
    cands = []
    for root in roots:
        rv = vol_of_root.get(root['id'])
        if not rv:
            continue
        for nd in walk(root.get('c', ())):
            stems = {x.get('at', '').split('#')[0] for x in walk([nd]) if '#' in (x.get('at') or '')}
            vols = {stem_vol[s] for s in stems if stem_vol.get(s)}
            if len(vols) == 1 and next(iter(vols)) != rv:
                cands.append({'root': root, 'nd': nd, 'tv': next(iter(vols))})
    desc = set()
    for c in cands:
        for x in walk(c['nd'].get('c', ())):
            desc.add(id(x))
    return [c for c in cands if id(c['nd']) not in desc], vol_of_root


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--book', required=True, choices=['yeshu', 'jieshu'])
    ap.add_argument('--reply', required=True)
    ap.add_argument('--apply', action='store_true')
    a = ap.parse_args()

    fp = os.path.join(DING, a.book + '_kepan_tree.json')
    tree = load(fp)
    cases, vol_of_root = crossvol_cases(a.book, tree)
    by_cid = {'%s%03d' % (PREFIX[a.book], i): c for i, c in enumerate(cases, 1)}
    root_by_id = {r['id']: r for r in tree['roots']}

    reps = {}
    for ln in io.open(a.reply, encoding='utf-8-sig'):
        ln = ln.rstrip('\r\n')
        if not ln.strip() or ln.startswith('#'):
            continue
        p = ln.split('\t')
        if len(p) != 2:
            raise SystemExit('欄數不是 2：%r' % ln[:80])
        cid, dec = p[0].strip(), p[1].strip()
        reps[cid] = dec

    moves, keeps, errs = [], [], []
    for cid, dec in reps.items():
        c = by_cid.get(cid)
        if not c:
            errs.append('未知案號：%s' % cid)
            continue
        m = re.match(r'^移至\s+([yj]\d\d)$', dec)
        if m:
            tgt = root_by_id.get(m.group(1))
            if not tgt:
                errs.append('未知卷根：%s' % dec)
                continue
            moves.append((cid, c, tgt))
        elif dec.startswith('保留'):
            keeps.append(cid)
        else:
            errs.append('不明裁定：%s %s' % (cid, dec))
    print('%s：案數 %d，移至 %d，保留 %d，誤 %d'
          % (a.book, len(reps), len(moves), len(keeps), len(errs)))
    for e in errs:
        print('  ERR', e)
    if errs:
        raise SystemExit(1)
    for cid, c, tgt in moves:
        print('  %s %s → %s（%d 科）' % (cid, c['nd']['t'], tgt['id'], len(list(walk([c['nd']])))))

    if a.apply and moves:
        # 通用插入規則：依 at 的（頁號、段序）插入到目標卷根的單調位置，不破壞頁序
        out_dir = {'yeshu': 'yeshu', 'jieshu': 'jieshu'}[a.book]
        ord_map = {}
        for fn in sorted(os.listdir(os.path.join(DOCS, out_dir))):
            m = re.match(r'^p(\d+)\.html$', fn)
            if not m:
                continue
            stem = fn[:-5]
            clean = SK.strip_local(io.open(os.path.join(DOCS, out_dir, fn), encoding='utf-8').read())
            for i, pid in enumerate(re.findall(r'<div class="pair[^"]*" id="([^"]+)"', clean)):
                ord_map[(stem, pid)] = (int(m.group(1)), i)

        def loc(nd):
            ls = [ord_map[(st, pid)] for x in walk([nd])
                  for st, pid in [tuple((x.get('at') or '').split('#', 1))]
                  if (st, pid) in ord_map]
            return min(ls) if ls else (999999, 999999)

        moves = sorted(moves, key=lambda m: loc(m[1]['nd']))
        for _cid, c, tgt in moves:
            nd = c['nd']
            for r in tree['roots']:
                def detach(ns):
                    for i, x in enumerate(ns):
                        if x is nd:
                            ns.pop(i)
                            return True
                        if detach(x.get('c', ())):
                            return True
                    return False
                if detach(r.get('c', ())):
                    break
            my_loc = loc(nd)
            ch = tgt.setdefault('c', [])
            at = next((i for i, x in enumerate(ch) if loc(x) > my_loc), len(ch))
            ch.insert(at, nd)
        bak = os.path.join(B, '_備份_跨卷裁定_' + time.strftime('%Y%m%d_%H%M%S'))
        os.makedirs(bak, exist_ok=True)
        shutil.copyfile(fp, os.path.join(bak, a.book + '_kepan_tree.json'))
        with io.open(fp, 'w', encoding='utf-8', newline='\n') as f:
            json.dump(tree, f, ensure_ascii=False, indent=1)
            f.write('\n')
        print('已寫回，備份', bak)


if __name__ == '__main__':
    main()
