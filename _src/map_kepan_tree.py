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
from collections import defaultdict

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOCS = os.path.join(B, 'docs')


VARIANTS = str.maketrans({
    '癈': '廢', '辯': '辨', '弐': '式', '盋': '鉢', '佗': '他', '闕': '缺',
    '祗': '祇', '巳': '已', '它': '他', '𢍉': '卑', '䔉': '蒜', '胷': '胸',
    '葢': '蓋', '牀': '床', '廻': '迴', '汙': '污',
    '摠': '總', '衆': '眾', '虗': '虛', '爲': '為', '註': '注',
    # 2027-01-01 補：X0714/X0728 排科串與 X0713/X0727 樹名用字差異（歸一到排科本用字）
    '𨳝': '閏', '𣑽': '梵', '煑': '煮', '淫': '婬', '厨': '廚', '藉': '籍',
    '愽': '博',
})
# 序數只認「初／十X／單一字」，絕不貪婪吞併科名開頭的數字（舊版 `[二三四五六七八九十]+`
# 把「二七戒不同」的「二七」整個當序數剝掉，core 只剩「戒不同」而誤中上一串「五戒不同」）。
ORD_RE = r'(?:初|十[一二三四五六七八九]|[二三四五六七八九十])'
# 剝除科首「二元下／三高下／二注X下／二下」起字標記（保留序號以便與原書排科精確對位），
# 惟須在其後仍有實質科名（至少 1 字）時才剝除，以免誤傷「就下」無後文者。
# 起字可為 1–3 字（如「二若下」「三然下」「二人示下」），一律連序數剝除，保留序號對位
XIA_PREFIX_RE = re.compile(r'^(' + ORD_RE + r')(?:注?[一-鿿]{1,3}下(?=[一-鿿])|下(?=[一-鿿]))')
STRIP_ORD_RE = re.compile(r'^(?:初|十[一二三四五六七八九]|[二三四五六七八九十])(?=[一-鿿]{2})')


def norm(s):
    s = re.sub(r'[○〇▲]|（[^）]*）|\([^)]*\)|〔[^〕]*〕|\[[A-Z]\d+\]|．.*', '', s or '')
    # 先歸一異體（𨳝 等擴展區字不在 一-鿿 內，必須在刪除非漢字前替換）
    s = s.translate(VARIANTS)
    s = re.sub(r'[^一-鿿]', '', s)
    return XIA_PREFIX_RE.sub(r'\1', s)


def core_of(s_norm):
    return STRIP_ORD_RE.sub('', s_norm)


def near1(a, b):
    """僅供逐科 token 解析容納真實刊刻異文（如「初釋捨墮物／初釋捨隨物」）：
    序數相同、長度 ≥3、僅 1 字替換或 1 字增刪。絕不拿它直接把整個樹科
    判成 exact（舊版 near() 把「初明內→二明外」「初上品→二中品」等對舉科名
    誤判 exact，是早掛／晚掛一格的主因）。"""
    if len(a) < 3 or len(b) < 3 or a[0] != b[0] or abs(len(a) - len(b)) > 1:
        return False
    x, y = (a, b) if len(a) <= len(b) else (b, a)
    if len(x) == len(y):
        return sum(1 for p, q in zip(x, y) if p != q) == 1
    i = j = diff = 0
    while i < len(x) and j < len(y):
        if x[i] == y[j]:
            i += 1
            j += 1
        else:
            diff += 1
            j += 1
            if diff > 1:
                return False
    return True


def cn_num(n):
    if n <= 10:
        return '十' if n == 10 else '一二三四五六七八九'[n - 1]
    if n < 20:
        return '十' + '一二三四五六七八九'[n - 11]
    return ''


def token_anchors(native_rows, tree_nodes):
    """以 X0713/X0727 樹骨架逐科解析 X0714/X0728 合併排科串。

    排科串格式為「科名＋子科數＋子科名…」的树前序線性展開
    （例：`二法二初總分` = 二就下法(二)＋初總分，`二隨釋二初釋八難` = 二言下隨釋(二)＋初釋八難）。
    沿 S（本塊所有排科串漢字流）與樹前序同步貪心前進，只接受**精確科名 token**
    （或真實 1 字刊刻異文），回傳 {tree_index: native_row_index}。
    這從成因上取代「整串模糊打分」，杜絕對舉科名互吸與母科前黏。
    """
    N, L = len(tree_nodes), len(native_rows)
    chars, row_of = [], []
    for ri, r in enumerate(native_rows):
        for ch in norm(r['t']):
            chars.append(ch)
            row_of.append(ri)
    S = ''.join(chars)
    if tree_nodes and len(tree_nodes[0]) == 3:
        sigs = [norm(t) for _, t, _ in tree_nodes]
        ncs = [nc for _, _, nc in tree_nodes]
    else:
        sigs = [norm(t) for _, t in tree_nodes]
        pcount = defaultdict(int)
        for p, _ in tree_nodes:
            pcount[p.rsplit('/', 1)[0]] += 1
        ncs = [pcount[p] for p, _ in tree_nodes]
    alts = [[s] + ([STRIP_ORD_RE.sub('', s)] if STRIP_ORD_RE.match(s) else []) for s in sigs]
    cnts = [cn_num(nc) if nc else '' for nc in ncs]
    anchors = {}
    pos = i = 0
    max_skip = 3
    while pos < L and i < N:
        hit = None
        for k in range(i, min(N, i + max_skip + 1)):
            for alt in alts[k]:
                if alt and S.startswith(alt, pos):
                    p2 = pos + len(alt)
                    if cnts[k] and S.startswith(cnts[k], p2):
                        p2 += len(cnts[k])
                    cand = (k - i, 0 if alt == sigs[k] else 1, p2)
                    if hit is None or cand < hit[0]:
                        hit = (cand, k, p2)
                    break
            if hit and hit[0][0] == 0 and hit[0][1] == 0:
                break
        if hit is None:
            sig = sigs[i]
            for ln in range(min(len(sig), 12), 2, -1):
                seg = S[pos:pos + ln]
                if near1(sig[:ln], seg):
                    p2 = pos + ln
                    if cnts[i] and S.startswith(cnts[i], p2):
                        p2 += len(cnts[i])
                    hit = ((0, 2, p2), i, p2)
                    break
        if hit:
            _, k, p2 = hit
            anchors[k] = row_of[pos]
            i = k + 1
            pos = p2
        else:
            pos += 1
    return anchors


def flatten(nodes, path=''):
    out = []
    for i, n in enumerate(nodes):
        p = '%s/%d' % (path, i)
        out.append((p, n['t']))
        out.extend(flatten(n['c'], p))
    return out


def flatten3(nodes, path=''):
    """含子科數的樹前序（供 token_anchors 解析排科串中的子科數記號）。"""
    out = []
    for i, n in enumerate(nodes):
        p = '%s/%d' % (path, i)
        out.append((p, n['t'], len(n['c'])))
        out.extend(flatten3(n['c'], p))
    return out


def align_tree_list(tree, native, hard=None):
    """對任意 (path, title) 前序清單與 native 排科列做單調加權 DP。

    只接受**嚴格包含／完全相同**的科名匹配；`hard` 為 token_anchors() 產出的
    逐科精確錨點（tree_index → native_row_index），直接釘死為 DP 錨點，
    絕不讓模糊相似度把對舉科名（明內／明外、上品／中品）互相吸走。
    """
    tn = [norm(t) for _, t in tree]
    tc = [core_of(x) for x in tn]
    nn = [norm(r['t']) for r in native]
    nc = [core_of(x) for x in nn]
    m = len(native)
    if not m or not tree:
        return [], 0
    # 短泛名（「二隨釋」「初分文」「二牒釋」等）在同一排科串常出現數次，
    # 若僅凭子串包含極易吸到上一段的同名母科；要求其子女科名亦出現在該串中才准匹配。
    child_sigs = defaultdict(list)
    for i, (p, _) in enumerate(tree):
        child_sigs[p.rsplit('/', 1)[0]].append(tn[i])
    # 只對「有子女且名極短（≤4字）」的泛名母科啓用子女印證，
    # 免得排科串省略子科名時誤砍大量合法錨點
    short_generic = {tree[i][0]: (len(tn[i]) <= 4 and bool(child_sigs[tree[i][0]]))
                     for i in range(len(tree))}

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
            # 逐科 token 解析已釘死的精確錨點：給最高分，只取嚴格遞增（j 不回頭）
            if hard and hard.get(i) == j:
                sc = 5000 + len(a)
            elif a == b:
                sc = 150 + len(a)
            elif len(ca) >= 2 and ca == cb:
                sc = 130 + len(ca)
            elif len(a) >= 3 and a in b and (not short_generic[tree[i][0]]
                                             or any(cs and cs in b for cs in child_sigs[tree[i][0]])):
                sc = 95 + len(a)
            elif len(ca) >= 3 and ca in b and (not short_generic[tree[i][0]]
                                               or any(cs and cs in b for cs in child_sigs[tree[i][0]])):
                sc = 55 + len(ca)
            elif len(b) >= 3 and b in a:
                sc = 80 + len(b)
            elif len(cb) >= 2 and cb in ca:
                sc = 48 + len(cb)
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
    # 逐科 token 錨點若因 DP 局部最優而未入 chain，強制補入（僅在嚴格單調位置）
    if hard:
        for i, j in sorted(hard.items()):
            if i in anchors or j >= m:
                continue
            lo = max((ii for ii in anchors if ii < i), default=-1)
            hi = min((ii for ii in anchors if ii > i), default=len(tree))
            jlo = anchors[lo] if lo >= 0 else -1
            jhi = anchors[hi] if hi < len(tree) else m
            if jlo < j < jhi:
                anchors[i] = j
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
    return align_tree_list(full, native, token_anchors(native, full))


def pull_up_descendants(rows, native):
    """無直接錨點的科（多為「二X下法(二)」等母科）不再前黏上一段，
    改挂在「最近已精確錨定的子孫」所在排科列——母科與其首子同起，
    根治「母科早掛一格」。僅在嚴格單調（j 不回退）時執行。"""
    aid2j = {r['_aid']: k for k, r in enumerate(native)}
    anchored = [(i, aid2j[rows[i]['_aid']]) for i, r in enumerate(rows)
                if r.get('exact') and r['_aid'] in aid2j]
    moved = 0
    prev_j = -1
    for i, r in enumerate(rows):
        j_cur = aid2j.get(r['_aid'], prev_j)
        if not r.get('exact'):
            cand = next((jj for ii, jj in anchored
                         if ii > i and rows[ii]['path'].startswith(r['path'] + '/')
                         and jj >= max(prev_j, j_cur)), None)
            if cand is not None:
                nat = native[cand]
                r.update({'_aid': nat['_aid'], 'stem': nat['stem'], 'ord': nat['ord'],
                          'note': nat['note'], 'native_t': nat['t'], 'exact': False})
                j_cur = cand
                moved += 1
        prev_j = max(prev_j, j_cur)
    return moved


def get_subtree_node(roots, path):
    parts = path.split('/')
    cur = next((r for r in roots if r['id'] == parts[0]), None)
    for k in parts[1:]:
        cur = cur['c'][int(k)]
    return cur


def cross_vol_specs(book, native):
    """X0713/X0727 與 X0714/X0728 分卷／分支順序不同：
    將折進卷二總科下的整篇開章／全文子樹，跨卷直接對齊回其真正所在的 X0714/X0728 篇目錨點；
    並將 X0727 樹中排在主幹之後、X0728 排科卻置於卷首前段的並列子樹獨立對齊，
    避免單一單調 DP 把 150 餘科全壓到卷末最後一個錨點（或少數科誤傾倒進下一篇）。"""
    if book == 'yeshu':
        p7 = [r for r in native if r['stem'] == 'p007' and '安居法篇第六' not in r['t']]
        y01 = [r for r in native if r['block'] == 'y01']
        i0 = next((i for i, r in enumerate(y01) if '○二明所被事' in r['t']), None)
        i1 = next((i for i, r in enumerate(y01) if '○二對法相攝分齊' in r['t']), len(y01))
        early = y01[i0:i1] if i0 is not None else []
        p12 = [r for r in native if r['stem'] == 'p012' and '○三批記' in r['t']]
        return [
            ('y02/0/1/1/0/3', p7),
            ('y01/0/2', p12),
            ('y01/1', early), ('y01/2', early), ('y01/3', early),
        ]
    if book == 'jieshu':
        p6 = [r for r in native if r['stem'] == 'p006']
        p7_all = [r for r in native if r['stem'] == 'p007']
        cut7 = next((i for i, r in enumerate(p7_all) if '離衣' in r['t']), len(p7_all))
        p8_all = [r for r in native if r['stem'] == 'p008']
        cut8 = next((i for i, r in enumerate(p8_all) if '行罵' in r['t']), len(p8_all))
        p11 = [r for r in native if r['stem'] == 'p011']
        p12 = [r for r in native if r['stem'] == 'p012']
        i12 = next((i for i, r in enumerate(p12) if '二隨文解釋三初序分' in r['t']), 0)
        j12 = next((i for i, r in enumerate(p12) if r['t'].startswith('三流通')), len(p12))
        return [
            ('j02/0/1/2', p6),
            ('j02/0/1/3', p7_all[:cut7]),
            ('j02/0/1/4', p8_all[:cut8]),
            ('j02/0/1/7', p11),
            # X0713 把「略教二就下隨文解釋（七佛說戒偈）」排在卷一流通分內，
            # X0714 將同一子樹排在卷末 p012；獨立對齊以防整批壓在 p003/p001 錨點
            ('j01/0/1/1/1/1/1/1/1/1/1/1/1/1/1/1', p12[i12:j12 + 1]),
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


def collapse_rescue(native, rows, min_group=8, cross_exceptions=()):
    """塌陷群救援：同一排科錨點被 ≥min_group 個樹節點共用時，在**所屬 block 的
    native 排科列**內重跑單調對齊，寫回 rows。

    根因修正（2027-01-02）：
    * 原先窗口直接用全書 native 切片，y01（卷一）塌陷群會被救援到 y02 排科列
      （kp-X0728-0148k03／p003 等），造成「卷一 64 科判傾倒進第 2 篇」。
    * 窗口嚴格限同 block；只有落在 cross_vol_specs 合法跨卷子樹內的塌陷群，
      或錨點已在本 block 最末（剩餘 <3 排科列）時，才放寬到全書窗口。
    * 非連續群按連續 run 分段救援，不再整群跳過。
    """
    by_aid = defaultdict(list)
    for i, r in enumerate(rows):
        by_aid[r['_aid']].append(i)
    block_native = defaultdict(list)
    for k, r in enumerate(native):
        block_native[r['block']].append((k, r))
    gmap = {r['_aid']: k for k, r in enumerate(native)}
    fixed = skipped = 0
    for aid, idxs in sorted(by_aid.items(), key=lambda kv: kv[1][0]):
        if len(idxs) < min_group:
            continue
        runs = []
        for i in idxs:
            if runs and i == runs[-1][-1] + 1:
                runs[-1].append(i)
            else:
                runs.append([i])
        for run in runs:
            i0, i1 = run[0], run[-1]
            blk = rows[i0]['path'].split('/')[0]
            bn = block_native.get(blk)
            if not bn or len(bn) < 2:
                skipped += 1
                continue
            local = {r['_aid']: k for k, (_gk, r) in enumerate(bn)}
            j0 = local.get(aid)
            if j0 is None:
                skipped += 1
                continue
            sub = [(rows[k]['path'], rows[k]['tree_t']) for k in run]
            prev_aid = rows[i0 - 1]['_aid'] if i0 > 0 else None
            nxt_aid = rows[i1 + 1]['_aid'] if i1 + 1 < len(rows) else None
            in_exception = any(
                rows[k]['path'] == ex or rows[k]['path'].startswith(ex + '/')
                or ex.startswith(rows[k]['path'] + '/')
                for k in run for ex in cross_exceptions)
            if len(bn) - j0 >= 3 and not in_exception:
                # 本卷尚有排科列：窗口嚴格限同 block，絕不跨卷傾倒
                j1 = min(len(bn), j0 + max(60, 3 * len(sub)))
                jn = local.get(nxt_aid)
                if jn is not None:
                    j1 = max(j1, min(len(bn), jn + 1))
                j_prev = local.get(prev_aid)
                w0 = j_prev if (j_prev is not None and j_prev < j1) else j0
                sub_native = [r for _gk, r in bn[w0:j1]]
                tag = '%s:block %d..%d' % (blk, w0, j1)
            else:
                # 錨點已在本 block 最末：合法跨卷子樹，窗口放到全書 native
                g0 = gmap.get(aid)
                if g0 is None:
                    skipped += 1
                    continue
                j1 = min(len(native), g0 + max(60, 3 * len(sub)))
                gn = gmap.get(nxt_aid)
                if gn is not None:
                    j1 = max(j1, min(len(native), gn + 1))
                g_prev = gmap.get(prev_aid)
                w0 = g_prev if (g_prev is not None and g_prev < j1) else g0
                sub_native = native[w0:j1]
                tag = 'cross %d..%d' % (w0, j1)
            if len(sub_native) < 2:
                skipped += 1
                continue
            rs, na = align_tree_list(sub, sub_native, token_anchors(sub_native, sub))
            if na <= 1 or not any(r['exact'] for r in rs):
                print('  塌陷群 %s（%s，%d 節點）救援失敗：僅 %d 錨點，保留原位'
                      % (aid, blk, len(run), na))
                skipped += 1
                continue
            for k, r2 in zip(run, rs):
                rows[k].update({'_aid': r2['_aid'], 'stem': r2['stem'], 'ord': r2['ord'],
                                'note': r2['note'], 'native_t': r2['native_t'],
                                'exact': r2['exact']})
            fixed += 1
            print('  塌陷救援 %s（%s）：%d 節點 → %d 錨點（%s）'
                  % (aid, blk, len(run), na, tag))
    return fixed, skipped


def fix_root_anchor_outliers(native, rows):
    """卷首合併排科串（如 X0714 p008 首列「二隨釋二初先以義求二二後隨相解九十○…」）
    把卷末大科名提前嵌在卷首，令卷根首節點（j04/0 ○二後隨相解(九十)）誤對 ord 0，
    而真正的次節點（初故妄語戒）在 ord 98。若卷根首、次節點同頁但排科序落差 ≥10 列，
    將首節點改對齊次節點的排科列（兩者同屬該卷首合併串），避免大科提前懸掛卷首。"""
    jmap = {r['_aid']: k for k, r in enumerate(native)}
    fixed = 0
    for root_id in sorted({r['path'].split('/')[0] for r in rows}):
        i0 = next((i for i, r in enumerate(rows) if r['path'] == root_id + '/0'), None)
        if i0 is None or i0 + 1 >= len(rows):
            continue
        r1, r2 = rows[i0], rows[i0 + 1]
        if not r2['path'].startswith(root_id + '/0/') or r1['stem'] != r2['stem']:
            continue
        j1, j2 = jmap.get(r1['_aid']), jmap.get(r2['_aid'])
        if j1 is None or j2 is None or j2 - j1 < 10:
            continue
        nat = native[j2]
        old_aid = r1['_aid']
        r1.update({'_aid': nat['_aid'], 'stem': nat['stem'], 'ord': nat['ord'],
                   'note': nat['note'], 'native_t': nat['t'], 'exact': False})
        print('  卷首合併串校正 %s：%s → %s（native %d→%d）'
              % (r1['tree_t'][:20], old_aid[9:], nat['_aid'][9:], j1, j2))
        fixed += 1
    return fixed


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
        rs, na = align_tree_list(sub_tree, sub_native, token_anchors(sub_native, sub_tree))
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
    pulled = pull_up_descendants(rows, native)
    rescued, skipped = collapse_rescue(native, rows, cross_exceptions=ex_prefixes)
    fixed_root = fix_root_anchor_outliers(native, rows)
    moved = snap_next_shu_by_xia(book, native, rows)
    if moved:
        write_json(align_p, native)
    p = os.path.join(B, '定稿', book + '_kepan_tree_align.json')
    write_json(p, rows)
    # 塌陷告警：仍被 ≥8 節點共用的錨點
    from collections import defaultdict as _dd
    resid = _dd(int)
    for r in rows:
        resid[r['_aid']] += 1
    big = [(a, n) for a, n in resid.items() if n >= 8]
    print('%s：共 %d 樹科、%d 錨點、母科下pull %d、塌陷救援 %d 群（跳過 %d）、校準 %d 處、殘餘塌陷群 %d → %s'
          % (book, len(rows), tot_a, pulled, rescued, skipped, moved, len(big), p))
    for a, n in sorted(big, key=lambda kv: -kv[1])[:10]:
        ex = next(r for r in rows if r['_aid'] == a)
        print('  殘餘塌陷 %s：%d 節點（%s %s ord%d）' % (a, n, ex['stem'], ex['note'], ex['ord']))


if __name__ == '__main__':
    main()
