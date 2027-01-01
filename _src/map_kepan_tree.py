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
import html
import io
import json
import os
import re
import time

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOCS = os.path.join(B, 'docs')


VARIANTS = str.maketrans({
    '癈': '廢', '辯': '辨', '弐': '式', '盋': '鉢', '佗': '他', '闕': '缺',
    '祗': '祇', '巳': '已', '它': '他', '𢍉': '卑', '䔉': '蒜', '胷': '胸',
    '葢': '蓋', '牀': '床', '廻': '迴', '汙': '污',
    '摠': '總', '衆': '眾', '虗': '虛', '爲': '為', '註': '注',
})
ORD_RE = r'(?:初|[二三四五六七八九十]+)'
# 剝除科首「二元下／三高下／二注X下／二下」起字標記（保留序號以便與原書排科精確對位），
# 惟須在其後仍有實質科名（至少 1 字）時才剝除，以免誤傷「就下」無後文者。
XIA_PREFIX_RE = re.compile(r'^(' + ORD_RE + r')(?:注?[一-鿿]下(?=[一-鿿])|下(?=[一-鿿]))')
STRIP_ORD_RE = re.compile(r'^' + ORD_RE + r'(?=[一-鿿]{2})')


def norm(s):
    s = re.sub(r'[○〇▲]|（[^）]*）|\([^)]*\)|〔[^〕]*〕|\[[A-Z]\d+\]|．.*', '', s or '')
    s = re.sub(r'[^一-鿿]', '', s).translate(VARIANTS)
    return XIA_PREFIX_RE.sub(r'\1', s)


def core_of(s_norm):
    return STRIP_ORD_RE.sub('', s_norm)


def flatten(nodes, path=''):
    out = []
    for i, n in enumerate(nodes):
        p = '%s/%d' % (path, i)
        out.append((p, n['t']))
        out.extend(flatten(n['c'], p))
    return out


def align_tree_list(tree, native):
    """對任意 (path, title) 前序清單與 native 排科列做單調加權 DP。"""
    tn = [norm(t) for _, t in tree]
    tc = [core_of(x) for x in tn]
    nn = [norm(r['t']) for r in native]
    nc = [core_of(x) for x in nn]
    m = len(native)
    if not m or not tree:
        return [], 0

    best_sc = [0] * m
    best_node = [None] * m
    for i in range(len(tree)):
        a, ca = tn[i], tc[i]
        if len(a) < 2:
            continue
        pref_sc = [0] * m
        pref_nd = [None] * m
        cur_s, cur_n = 0, None
        for jj in range(m):
            if best_sc[jj] > cur_s:
                cur_s, cur_n = best_sc[jj], best_node[jj]
            pref_sc[jj], pref_nd[jj] = cur_s, cur_n
        updates = []
        for j in range(m):
            b, cb = nn[j], nc[j]
            if not b:
                continue
            if a == b:
                sc = 150 + len(a)
            elif len(ca) >= 2 and ca == cb:
                sc = 120 + len(ca)
            elif len(a) >= 3 and a in b:
                sc = 90 + len(a)
            elif len(ca) >= 3 and ca in b:
                sc = 45 + len(ca)
            else:
                continue
            s_strict = (pref_sc[j - 1] + 5) if j > 0 else 5
            n_strict = pref_nd[j - 1] if j > 0 else None
            s_same = best_sc[j]
            n_same = best_node[j]
            if s_strict >= s_same:
                cand_s, cand_p = s_strict + sc, n_strict
            else:
                cand_s, cand_p = s_same + sc, n_same
            if cand_s > best_sc[j]:
                updates.append((j, cand_s, (i, j, cand_p)))
        for j, cand_s, nd in updates:
            best_sc[j] = cand_s
            best_node[j] = nd
    mx_j = max(range(m), key=lambda jj: best_sc[jj])
    chain = []
    nd = best_node[mx_j]
    while nd is not None:
        ci, cj, prev_nd = nd
        chain.append((ci, cj))
        nd = prev_nd
    chain.sort()
    anchors = {i: j for i, j in chain}
    res = []
    cur = 0
    for i in range(len(tree)):
        if i in anchors:
            cur = anchors[i]
        else:
            prev = [j for ii, j in chain if ii < i]
            if prev:
                cur = max(cur, prev[-1])
        p, t = tree[i]
        r = native[min(cur, m - 1)]
        res.append({
            'block': p.split('/')[0], 'path': p, 'tree_t': t, 'exact': i in anchors,
            '_aid': r['_aid'], 'stem': r['stem'],
            'ord': r['ord'], 'note': r['note'],
            'native_t': r['t'],
        })
    return res, len(chain)


def align_root(root, native, exclude_prefixes=()):
    full = flatten(root['c'], root['id'])
    if exclude_prefixes:
        full = [(p, t) for p, t in full
                if not any(p == ex or p.startswith(ex + '/') for ex in exclude_prefixes)]
    return align_tree_list(full, native)


def get_subtree_node(roots, path):
    parts = path.split('/')
    cur = next((r for r in roots if r['id'] == parts[0]), None)
    for k in parts[1:]:
        cur = cur['c'][int(k)]
    return cur


def cross_vol_specs(book, native):
    """X0713/X0727 與 X0714/X0728 分卷邊界不同：
    將折進卷二總科下的整篇開章／全文子樹，跨卷直接對齊回其真正所在的 X0714/X0728 篇目錨點。"""
    if book == 'yeshu':
        p7 = [r for r in native if r['stem'] == 'p007' and '安居法篇第六' not in r['t']]
        return [('y02/0/1/1/0/3', p7)]
    if book == 'jieshu':
        p6 = [r for r in native if r['stem'] == 'p006']
        p7_all = [r for r in native if r['stem'] == 'p007']
        cut7 = next((i for i, r in enumerate(p7_all) if '離衣' in r['t']), len(p7_all))
        p8_all = [r for r in native if r['stem'] == 'p008']
        cut8 = next((i for i, r in enumerate(p8_all) if '行罵' in r['t']), len(p8_all))
        p11 = [r for r in native if r['stem'] == 'p011']
        return [
            ('j02/0/1/2', p6),
            ('j02/0/1/3', p7_all[:cut7]),
            ('j02/0/1/4', p8_all[:cut8]),
            ('j02/0/1/7', p11),
        ]
    return []


def write_json(p, obj):
    tmp = p + '.tmp'
    s = json.dumps(obj, ensure_ascii=False, indent=1) + '\n'
    for i in range(6):
        try:
            with io.open(tmp, 'w', encoding='utf-8', newline='\n') as f:
                f.write(s)
            os.replace(tmp, p)
            return
        except OSError:
            if i == 5:
                raise
            time.sleep(0.4 * (i + 1))


def load_shu_pairs(book, stem):
    p = os.path.join(DOCS, book, stem + '.html')
    with io.open(p, encoding='utf-8') as f:
        t = f.read()
    m = t[t.find('<main id="main"'):t.find('</main>')]
    out = []
    for k, c in enumerate(m.split('<div class="pair')[1:]):
        if 'class="o shu"' in c or 'class="o shu ' in c:
            mo = re.search(r'<div class="o[^"]*">(.*?)</div></div><div class="t">', c, re.S)
            txt = html.unescape(re.sub(r'<[^>]+>', '', mo.group(1))) if mo else ''
            txt = re.sub(r'^【[^】]+】', '', txt).strip()
            idm = re.search(r'id="([^"]+)"', c[:120])
            out.append((k, idm.group(1) if idm else '', txt))
    return out


def snap_next_shu_by_xia(book, native, rows):
    """修正 X0714/X0728 XML 偶見 [科] 落在前一個 <p> 尾端而早 1 段疏文的情況：
    若樹科含明確 X下 起字、當前疏文不含該起字（句首或句讀後皆無），
    且緊鄰的下一段疏文無人佔用並恰好以該起字開頭，則同步後移 align 與 tree_align。"""
    nat_by_aid = {r['_aid']: r for r in native}
    occupied = {(r['stem'], r['ord']) for r in native}
    shu_cache = {}
    moves = {}
    for r in rows:
        if not r.get('exact'):
            continue
        m = re.match(r'^[○〇▲\s]*(?:初|[二三四五六七八九十]+)注?([一-鿿])下[一-鿿]', r['tree_t'])
        if not m or r['_aid'] in moves:
            continue
        cue, st, cur_ord = m.group(1), r['stem'], r['ord']
        if st not in shu_cache:
            shu_cache[st] = load_shu_pairs(book, st)
        shus = shu_cache[st]
        idx = next((i for i, (k, _, _) in enumerate(shus) if k == cur_ord), None)
        if idx is None or idx + 1 >= len(shus):
            continue
        cur_txt = shus[idx][2]
        nxt_k, nxt_id, nxt_txt = shus[idx + 1]
        if cur_txt.startswith(cue) or re.search(r'[。；：！？「]' + re.escape(cue), cur_txt):
            continue
        if nxt_txt.startswith(cue) and (st, nxt_k) not in occupied:
            moves[r['_aid']] = (st, cur_ord, nxt_k, nxt_id, cue, r['tree_t'])
            occupied.add((st, nxt_k))
    if not moves:
        return 0
    for aid, (st, old_k, nxt_k, nxt_id, cue, tt) in moves.items():
        if aid in nat_by_aid:
            nat_by_aid[aid]['ord'] = nxt_k
            if nxt_id:
                nat_by_aid[aid]['id'] = nxt_id
        print('  校準跨 <p> 錨點 %s：%s:%d→%d（%s下｜%s）' % (aid, st, old_k, nxt_k, cue, tt))
    for r in rows:
        if r['_aid'] in moves:
            r['ord'] = moves[r['_aid']][2]
    return len(moves)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--book', required=True, choices=['yeshu', 'jieshu'])
    a = ap.parse_args()
    book = a.book
    tree = json.load(io.open(os.path.join(B, '定稿', book + '_kepan.json'), encoding='utf-8'))
    align_p = os.path.join(B, '定稿', book + '_kepan_align.json')
    native = json.load(io.open(align_p, encoding='utf-8'))
    cv = cross_vol_specs(book, native)
    ex_prefixes = tuple(p for p, _ in cv)
    by_path = {}
    tot_a = 0
    for root in tree['roots']:
        sub = [r for r in native if r['block'] == root['id']]
        rs, na = align_root(root, sub, exclude_prefixes=ex_prefixes)
        for r in rs:
            by_path[r['path']] = r
        tot_a += na
        print('  %s %s：%d 樹科 → %d 排科列，%d 錨點'
              % (book, root['id'], len(rs), len(sub), na))
    for sub_path, sub_native in cv:
        nd = get_subtree_node(tree['roots'], sub_path)
        sub_tree = [(sub_path, nd['t'])] + flatten(nd['c'], sub_path)
        rs, na = align_tree_list(sub_tree, sub_native)
        for r in rs:
            by_path[r['path']] = r
        tot_a += na
        print('  跨卷對齊 %s %s：%d 樹科 → %d 排科列，%d 錨點（%s）'
              % (book, sub_path, len(rs), len(sub_native), na, nd['t']))
    # 嚴格依全書樹前序組裝，確保每個節點都在且順序不變
    rows = []
    for root in tree['roots']:
        for p, _t in flatten(root['c'], root['id']):
            rows.append(by_path[p])
    moved = snap_next_shu_by_xia(book, native, rows)
    if moved:
        write_json(align_p, native)
    p = os.path.join(B, '定稿', book + '_kepan_tree_align.json')
    write_json(p, rows)
    print('%s：共 %d 樹科、%d 錨點、校準 %d 處 → %s' % (book, len(rows), tot_a, moved, p))


if __name__ == '__main__':
    main()
