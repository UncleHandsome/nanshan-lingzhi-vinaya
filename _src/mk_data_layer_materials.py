# -*- coding: utf-8 -*-
"""產出資料層判讀材料（通用，不含單科常數）：

--split    ：從所有極簡樹的 split／unsure 標記，配對定稿原文＋白話全文，產切定稿判讀材料。
--crossvol ：從原生排科書（卷根 y01…／j01…）列出所有跨卷子樹，附卷別分佈供人工裁定。

材料只讀寫 _最終表材料_20270102/，不改定稿、不改樹、不改 docs。
用法：python -X utf8 _src/mk_data_layer_materials.py --split [--apply]
      python -X utf8 _src/mk_data_layer_materials.py --crossvol [--apply]
"""
import argparse
import collections
import io
import json
import os
import re
import sys

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
S = os.path.join(B, '_src')
sys.path.insert(0, S)
import site_assets as SA  # noqa: E402

DING = os.path.join(B, '定稿')
OUT = os.path.join(B, '_最終表材料_20270102')
BOOKS = ('yichao', 'nicao', 'xingshichao', 'yeshu', 'jieshu')
CN = '一二三四'


def load(p):
    with io.open(p, encoding='utf-8') as f:
        return json.load(f)


def rows_of(book):
    return [json.loads(l) for l in io.open(os.path.join(DING, book + '.jsonl'), encoding='utf-8')]


def pair_index(book):
    """重現 render_canonical_cb.make_id：pid -> (row, seg_i)。"""
    idx = {}
    for r in rows_of(book):
        for si, seg in enumerate(r.get('segments') or ()):
            pid = SA.uid('u', r.get('key'), (si + 1) if si else '')
            if pid and pid not in idx:
                idx[pid] = (r, si)
    return idx


def walk(nd, path=''):
    yield path, nd
    for i, ch in enumerate(nd.get('c', ())):
        yield from walk(ch, ('%s/%d' % (path, i)) if path else str(i))


def major_vol(vols):
    v = (vols or [''])[0]
    m = re.match(r'^卷([1-4一二三四])', v)
    if not m:
        return ''
    c = m.group(1)
    return '卷' + (CN[int(c) - 1] if c.isdigit() else c)


def gen_split():
    out = []
    for book in BOOKS:
        tree = load(os.path.join(DING, book + '_kepan_tree.json'))
        idx = pair_index(book)
        cases = []
        for rt in tree['roots']:
            for path, nd in walk(rt, rt['id']):
                sp = nd.get('split')
                if sp:
                    cases.append(('split', path, nd, sp))
                elif nd.get('unsure'):
                    cases.append(('unsure', path, nd, {'reason': nd['unsure']}))
        if not cases:
            continue
        lines = ['# %s 切定稿判讀材料（split / unsure 共 %d 案）' % (book, len(cases)), '',
                 '每案列出該科所屬定稿列的完整原文與白話，以及建議切點起首原字。',
                 '裁定格式（一案一行，Tab 分隔）：',
                 '  案號<TAB>拆至第N段起首：<該新段白話起首片語>',
                 '  案號<TAB>不拆（理由）',
                 '  案號<TAB>保留 unsure（理由）', '',
                 '只填裁定，不改原文／白話；套管由 §2 標準工具執行。', '']
        for ci, (kind, path, nd, info) in enumerate(cases, 1):
            cid = '%s-%03d' % (book.upper(), ci)
            at = info.get('at') or nd.get('at') or ''
            pid = at.split('#', 1)[1] if '#' in at else ''
            row, si = idx.get(pid, (None, None))
            lines += ['## %s　%s' % (cid, kind), '',
                      '- 樹路徑：%s' % path, '- 科名：%s' % nd['t'],
                      '- at：%s（定稿 key=%s，segment=%s）' % (at, row['key'] if row else '?', si + 1 if si is not None else '?'),
                      '- 切點起首原字：%s' % info.get('before', '') if kind == 'split' else '- unsure 原因：%s' % info.get('reason', '')]
            if row is not None:
                seg = (row.get('segments') or [])[si]
                lines += ['', '【句讀原文（本 segment 全文）】', seg.get('display_source') or seg.get('source', ''), '',
                          '【底本原字（本 segment 全文）】', seg.get('source', ''), '',
                          '【白話（本 segment 全文）】', seg.get('translation', '') or '（空白）', '']
            else:
                lines += ['', '⚠ 找不到對應定稿 segment', '']
        out.append((book, lines))
    return out


def gen_crossvol():
    pvm = load(os.path.join(DOCS := os.path.join(B, 'docs'), 'pian_volume_map.json'))
    out = []
    for book, out_dir in (('yeshu', 'yeshu'), ('jieshu', 'jieshu')):
        tree = load(os.path.join(DING, book + '_kepan_tree.json'))
        idx = pair_index(book)
        roots = tree['roots']
        vol_of_root = {r['id']: '卷' + CN[int(r['id'][1:]) - 1]
                       for r in roots if re.match(r'^[yj]\d+$', r['id'])}
        stem_vol = {e['stem']: major_vol(e.get('vols'))
                    for e in pvm.get(out_dir, []) if major_vol(e.get('vols'))}
        lines = ['# %s 跨卷子樹判讀材料（只列最大子樹，附原文／白話）' % book, '',
                 '每案附起點在定稿的原文與白話全文、子樹科名樣例、分頁分佈。',
                 '含「尾 ○ 懸科存根」者可能忠實反映原典嵌套，不必移動。',
                 '請逐案裁定「移至〈卷根〉」或「保留（原典懸科）」。', '',
                 '裁定格式（一案一行，Tab 分隔）：',
                 '  案號<TAB>移至 y03 / y04 / …',
                 '  案號<TAB>保留（理由）', '']
        cands = []
        for root in roots:
            rv = vol_of_root.get(root['id'])
            if not rv:
                continue
            for parent, nd in walk(root, root['id']):
                if parent is None:
                    continue
                stems, names, first_at = set(), [], ''
                def sub(x):
                    nonlocal first_at
                    names.append(x['t'])
                    at = x.get('at') or ''
                    if '#' in at:
                        st = at.split('#', 1)[0]
                        if st in stem_vol:
                            stems.add(st)
                        if not first_at:
                            first_at = at
                    for ch in x.get('c', ()):
                        sub(ch)
                sub(nd)
                vols = {stem_vol[st] for st in stems}
                if len(vols) == 1 and next(iter(vols)) != rv:
                    cands.append({'root': root, 'nd': nd, 'rv': rv, 'tv': next(iter(vols)),
                                  'stems': stems, 'names': names, 'first_at': first_at})
        # 只保留最大跨卷子樹（其祖先已同屬跨卷者不另列）
        desc_of = {}
        for c in cands:
            ids = set()
            def collect(x):
                ids.add(id(x))
                for ch in x.get('c', ()):
                    collect(ch)
            collect(c['nd'])
            desc_of[id(c)] = ids
        maximal = [c for c in cands
                   if not any(c['nd'] is not o['nd'] and id(c['nd']) in desc_of[id(o)]
                              for o in cands)]
        ci = 0
        for c in maximal:
            ci += 1
            nd, tv = c['nd'], c['tv']
            cid = '%s-CV%03d' % (book.upper(), ci)
            names = c['names']
            sample = names[:5] + (['…（共 %d 科）' % len(names)] + names[-3:] if len(names) > 8 else names[5:])
            lines += ['## %s　%s' % (cid, nd['t']), '',
                      '- 現屬卷根：%s（%s）' % (c['root']['id'], c['rv']),
                      '- at 所屬卷：%s（分頁：%s）' % (tv, '、'.join(sorted(c['stems']))),
                      '- 子樹科數：%d；尾綴 ○：%s' % (len(names), '是' if nd['t'].rstrip().endswith('○') else '否'),
                      '- 子樹科名樣例：%s' % '｜'.join(sample)]
            at = c['first_at']
            pid = at.split('#', 1)[1] if '#' in at else ''
            row, si = idx.get(pid, (None, None))
            lines += ['- 對應起點 at：%s' % (at or '（無）')]
            if row is not None:
                seg = (row.get('segments') or [])[si]
                lines += ['', '【句讀原文（本 segment 全文）】', seg.get('display_source') or seg.get('source', ''), '',
                          '【底本原字（本 segment 全文）】', seg.get('source', ''), '',
                          '【白話（本 segment 全文）】', seg.get('translation', '') or '（空白）', '']
            else:
                lines += ['', '⚠ 找不到對應定稿 segment', '']
        out.append((book + '_crossvol', lines))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--split', action='store_true')
    ap.add_argument('--crossvol', action='store_true')
    ap.add_argument('--apply', action='store_true')
    a = ap.parse_args()
    items = (gen_split() if a.split else []) + (gen_crossvol() if a.crossvol else [])
    for name, lines in items:
        d = os.path.join(OUT, '資料層裁定材料_20270102')
        fp = os.path.join(d, name + '.txt')
        txt = '\n'.join(lines) + '\n'
        print('%s：%d 行' % (fp, len(lines)))
        if a.apply:
            os.makedirs(d, exist_ok=True)
            with io.open(fp, 'w', encoding='utf-8', newline='\n') as f:
                f.write(txt)


if __name__ == '__main__':
    main()
