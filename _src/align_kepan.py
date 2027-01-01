# -*- coding: utf-8 -*-
"""科判逐科對位（義鈔 CBETA X0746／尼鈔 CBETA X0723 共用）。

元照《四分律拾毗尼義鈔科》用「X下」標起字（如「二夫下隨釋」＝從「夫」字起）；
允堪《四分比丘尼鈔科》在科名後附「(起字)」（如「初顯說處(原夫)」＝從「原夫」起）。
註：業疏／戒疏底本 X0728／X0714 自帶排科錨點，不使用本腳本，改由
extract_kepan_cbeta.py 直接抽取原書科文與落點，再由 map_kepan_tree.py 對齊嵌套樹。

尼鈔（anchor='paren'）採**全章節單調動態規劃**：
* 起字正規化：問何 → 問[：:]?何；一問 → 一[、，．.]?問；注次請 → 僅在 〔夾注〕 內找「次請」；
  二字起字另加一字模糊候選（如 (知是) → 「如是誡已」，底本疑刻誤）。
* 候選評分：段首／全形縮排／句首加分、高頻詞（僧祇、婆論、義云、此律）降權、
  夾注加減分；DP 沿途距扣分，避免貪婪游標跳飛造成骨牌式錯位。
* 無起字結構科（隨篇解、開章、分門、列釋、隨章正釋…）跟隨**第一個有錨點的後代**，
  不再往前黏到篇題；並輸出 `off`（段內字元偏移），供段內嵌科使用。

用法：
  python -X utf8 _src/align_kepan.py --book yichao
  python -X utf8 _src/align_kepan.py --book nicao

輸出 定稿/<book>_kepan_align.json，每列含 path／_aid／stem／ord／id／off，
供 site_kepan.py 逐科插入 .kp-head／.kp-inline 並讓 kepan.html 每條連到對應原文白話。
"""
import argparse
import html
import io
import json
import math
import os
import re

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOCS = os.path.join(B, 'docs')
ORD = '[一二三四五六七八九十]+'
ORD_ONLY = re.compile(r'^[一二三四五六七八九十\d]+$')
HIGH_FREQ = {'僧祇', '婆論', '義云', '此律', '如文', '知是', '今時', '問云', '問巳', '一汝'}
# 異體／形近字混淆表：僅對单字做小幅折價替換，不開通用二字模糊（避免濫撞）
CONFUSABLE = {
    '已': '巳', '巳': '已', '梨': '黎', '黎': '梨', '祇': '祗', '祗': '祇',
    '盋': '鉢', '鉢': '盋', '隄': '堤', '堤': '隄', '知': '如', '如': '知',
    '章': '竟', '竟': '章', '耶': '邪', '邪': '耶',
    '寫': '窯', '窯': '寫', '蓋': '葢', '葢': '蓋',
}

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
            ('p001', 2, 4, [('n00-題目', 'n00/0')]),
            ('p001', 4, 11, [('n00-序分', 'n00/1/0')]),
            ('p001', 11, 18, [('n00-篇目', 'n00/1/1', 0, 1)]),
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
}


def strip_kp_inline(inner):
    """平衡移除含巢狀 span 的 .kp-inline，避免重跑時殘字污染本文與 offset。"""
    out, i = [], 0
    while True:
        j = inner.find('<span class="kp-inline"', i)
        if j < 0:
            out.append(inner[i:])
            break
        out.append(inner[i:j])
        depth, k = 0, j
        while k < len(inner):
            m = re.search(r'<span\b|</span>', inner[k:])
            if not m:
                break
            depth += 1 if m.group(0).startswith('<span') else -1
            k += m.end()
            if depth == 0:
                break
        i = k
    return ''.join(out)


def txt(s):
    return html.unescape(re.sub(r'<[^>]+>', '', strip_kp_inline(s))).strip()


def clean_t(s):
    """清除 CBETA 校勘記號 [A3] 等，不更動底本原文。"""
    return re.sub(r'\[[A-Z]\d+\]', '', s or '')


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
    hints = [x for x in re.findall(r'\(([^()]+)\)', t) if not ORD_ONLY.match(x)]
    return hints[-1] if hints else None


def find_anchor(a, cur, hi, pstart, text, pos2pair):
    """義鈔舊演算法（X下 起字，距離近優先）。"""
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


def dp_hint_candidates(h, text, lo, hi, pstart, pos2pair):
    """尼鈔起字候選：正規化標點、夾注、二字模糊比對與詞頻降權。"""
    note = h.startswith('注')
    if note:
        h = h[1:]
    if h.startswith('問') and len(h) > 1:
        pat = '問[：:]?\\s*' + re.escape(h[1:])
    elif h.startswith('故') and len(h) > 1:
        pat = '故[《「『]?\\s*' + re.escape(h[1:])
    elif re.fullmatch(r'[一二三四五六七八九十]+問', h):
        pat = re.escape(h[:-1]) + '[、，．.]?\\s*問'
    else:
        pat = re.escape(h)
    exact = [(m, 100, False) for m in re.finditer(pat, text[lo:hi])]
    ms = list(exact)
    # 異體／形近字替換（僅單字，低權重），如 (知是) → 「如是」、(問巳) → 「問已」
    for k, ch in enumerate(h):
        alt = CONFUSABLE.get(ch)
        if alt and alt != ch:
            vh = h[:k] + alt + h[k + 1:]
            vpat = ('問[：:]?\\s*' + re.escape(vh[1:])) if (vh.startswith('問') and len(vh) > 1) else re.escape(vh)
            ms += [(m, 58, True) for m in re.finditer(vpat, text[lo:hi])]
    if not ms:
        return []
    freq = max(1, len(exact))
    out = []
    for m, base, fuzzy in ms:
        q = lo + m.start()
        s = base - 10 * math.log(1 + freq)
        if h in HIGH_FREQ:
            s -= 18
        pi = pos2pair(q)
        # 不切開《書名》／「引文」：僅允許匹配落在引號緊後第一字
        if text.rfind('《', pstart[pi], q) > text.rfind('》', pstart[pi], q) and text[q - 1] != '《':
            continue
        if text.rfind('「', pstart[pi], q) > text.rfind('」', pstart[pi], q) and text[q - 1] != '「':
            continue
        boundary = False
        if q == pstart[pi]:
            s += 45; boundary = True
        elif text[q - 1] in '　':
            s += 35; boundary = True
        elif text[q - 1] in '。；：！？，':
            s += 18; boundary = True
        elif text[q - 1] in '「『〔（《':
            s += 20; boundary = True
        # 單字起字必須落在真正句／段／引文起首，杜絕句中誤撞
        if len(h) == 1 and not note and not boundary:
            continue
        if not boundary and (h in HIGH_FREQ or fuzzy):
            s -= 25
        # 夾注判定僅限同一段，避免跨段誤判
        p_end = pstart[pi + 1] if pi + 1 < len(pstart) else len(text)
        l = text.rfind('〔', pstart[pi], q)
        r = text.find('〕', q, p_end)
        in_note = l >= 0 and r >= 0 and r > l
        at_note_start = in_note and text[l + 1:q] == ''
        if note:
            s += 60 if at_note_start else (20 if in_note else -140)
        elif in_note:
            s -= 60  # 去注正文流：一般起字不應落在夾注內
        out.append((q, s, fuzzy, boundary))
    return out


NON_ANCHOR_TITLE_RE = re.compile(r'^(?:標|標章|標示|標名|標目|舉號|總標|總示|正明|正釋|隨釋|別釋|隨明|通標|通示|通釋|分文|分章|牒名|牒章|敘意|敘問|答釋|問答|結示|釋妨|釋疑|釋難|初標|初分|初敘|初正|初隨|初別|初總|初通)$')


def core_phrase(t):
    """無起字科的科名核心詞（去序數、括號、○、尾綴計數）。"""
    s = clean_t(t).strip().lstrip('○〇▲').rstrip('○〇').strip()
    s = re.sub(r'\([^)]*\)|（[^）]*）', '', s)
    s = re.sub(r'^(?:第)?(?:初|廿[一二三四五六七八九]?|卅[一二三四五六七八九]?|十[一二三四五六七八九]|[一二三四五六七八九十]+)', '', s)
    return re.sub(r'[一二三四五六七八九十\d]+$', '', s).strip()


def _in_inline_note(text, pstart, pi, q):
    p_end = pstart[pi + 1] if pi + 1 < len(pstart) else len(text)
    l = text.rfind('〔', pstart[pi], q)
    r = text.find('〕', q, p_end)
    return l >= 0 and r >= 0 and r > l


def _subseq_head_match(phrase, text, lo, hi, pstart, pos2pair):
    """緊縮科名（如「減半浴」／「藏衣鉢」／「不知請」／「屏共語」）比對段首戒目，僅限段首 28 字內。"""
    if len(phrase) < 3 or lo >= hi:
        return None
    p0, p1 = pos2pair(lo), pos2pair(max(lo, hi - 1))
    norm_p = phrase.replace('鉢', '盋').replace('祇', '祗').replace('牀', '床')
    best = None
    for pi in range(p0, p1 + 1):
        ps = pstart[pi]
        pe = min(hi, pstart[pi + 1] if pi + 1 < len(pstart) else len(text), ps + 28)
        if pe <= lo:
            continue
        head = text[ps:pe].replace('鉢', '盋').replace('祇', '祗').replace('牀', '床')
        if head.startswith('〔') or head.startswith('《'):
            continue
        # 依序子序列匹配（跨度 <= len+9）
        idx = 0
        first = -1
        for k, ch in enumerate(head):
            if ch == norm_p[idx]:
                if first < 0:
                    first = k
                idx += 1
                if idx == len(norm_p):
                    q = ps + first
                    if q >= lo and (k - first + 1) <= len(norm_p) + 9 and not _in_inline_note(text, pstart, pi, q):
                        sc = 30 - (k - first) - first
                        if best is None or sc > best[0]:
                            best = (sc, ps)
                    break
        # 若為「露洗身」對「露身洗浴」這類相鄰二字換位戒題：段首 14 字內全字命中（僅限 len>=3 且至少 2 字相鄰或首字在段首 8 字內）
        if best is None and len(norm_p) >= 3:
            head_short = head[:16]
            if all(ch in head_short for ch in norm_p):
                # 限制必須真的落在戒題句（含「戒」或「者」或「篇」）且段首 >= lo
                full_head = text[ps:min(hi, ps + 24)]
                if ps >= lo and ('戒' in full_head or '篇' in full_head) and not _in_inline_note(text, pstart, pi, ps):
                    sc = 12 - sum(head_short.find(ch) for ch in norm_p) * 0.2
                    if best is None or sc > best[0]:
                        best = (sc, ps)
    return best[1] if best else None


def find_core(phrase, text, lo, hi, pstart, pos2pair, raw_t=''):
    """在錨點區間內定位無起字科：精確詞 → 去動詞/尾綴戒尼法 → 段首緊縮戒名（排除夾注與書名號內）。"""
    if len(phrase) < 2 or lo >= hi:
        return None
    is_note_heading = '注' in (raw_t or '')[:4]
    cands_p = [(phrase, 0)]
    if '解' in phrase:
        cands_p.append((phrase.replace('解', '釋'), -1))
    if '釋' in phrase:
        cands_p.append((phrase.replace('釋', '解'), -1))
    if len(phrase) >= 3 and phrase[-1] in '戒尼法篇':
        cands_p.append((phrase[:-1], -2))
    if len(phrase) >= 3 and phrase[0] in '開明辨釋論敘':
        cands_p.append((phrase[1:], -4))
    best = None
    for ph, base_s in cands_p:
        if len(ph) < 2:
            continue
        v = re.escape(ph)
        for m in re.finditer(v, text[lo:hi]):
            q = lo + m.start()
            pi = pos2pair(q)
            if text.rfind('《', pstart[pi], q) > text.rfind('》', pstart[pi], q):
                continue
            if text.rfind('「', pstart[pi], q) > text.rfind('」', pstart[pi], q):
                continue
            # 防止「二不犯」等非注科誤撞 〔除十六枚器，不犯。〕 夾注
            if not is_note_heading and _in_inline_note(text, pstart, pi, q):
                continue
            s = base_s
            if q == pstart[pi]:
                s += 45
            elif q - pstart[pi] <= 5 and re.match(r'^(?:第)?[一二三四五六七八九十廿卅\d]+[、，．.\s]*$', text[pstart[pi]:q]):
                s += 42
            elif q > 0 and text[q - 1] in '言':
                s += 30
            elif q > 0 and text[q - 1] in '。；：！？，　\n':
                s += 25
            if base_s <= -4 and s < 20:
                continue
            anchor_q = pstart[pi] if (q - pstart[pi] <= 5 and re.match(r'^(?:第)?[一二三四五六七八九十廿卅\d]+[、，．.\s]*$', text[pstart[pi]:q])) else q
            if best is None or s > best[0] or (s == best[0] and anchor_q < best[1]):
                best = (s, anchor_q)
    if best is not None:
        return best[1]
    if len(phrase) >= 3 and not NON_ANCHOR_TITLE_RE.match(phrase):
        return _subseq_head_match(phrase, text, lo, hi, pstart, pos2pair)
    return None


class NicaoDP:
    """章節內全序單調 DP：避免貪婪游標跳飛，結構科跟隨第一個有錨點後代。"""

    def __init__(self, text, pstart, pos2pair, lo, hi, overrides=None, pindex=None):
        self.text, self.pstart, self.pos2pair = text, pstart, pos2pair
        self.lo, self.hi = lo, hi
        self.overrides = overrides or {}
        self.pindex = pindex or {}

    def align(self, nodes, prefix=''):
        return self.align_many([(nodes, prefix, 0)])

    def align_many(self, subtrees):
        """同範圍多子樹合併跑單調 DP，杜絕前子樹末尾無錨點科越界壓扁後子樹（如 n21 壓垮 n22 離衣戒）。"""
        flat = []
        def walk(ns, path, offset=0):
            for i, n in enumerate(ns):
                p = '%s/%d' % (path, offset + i)
                flat.append({'path': p, 't': clean_t(n['t']),
                             'h': anchor(n['t'], 'paren'), 'own': None,
                             'has_ch': bool(n['c'])})
                walk(n['c'], p, 0)
        for nodes, prefix, offset in subtrees:
            walk(nodes, prefix, offset)
        # 只把有有效候選的科列入 DP 狀態序列
        seq = []
        cand_info = {}
        for k, n in enumerate(flat):
            cands = dp_hint_candidates(n['h'], self.text, self.lo, self.hi,
                                       self.pstart, self.pos2pair) if n['h'] else []
            if cands:
                seq.append((k, cands))
                cand_info[k] = {q: (fuzzy, boundary) for q, _s, fuzzy, boundary in cands}
        # 狀態 {q 或 None(尚未匹配任何科): (score, prev_q, matched_here)}；
        # 略過該科時保留 qp（重罰 140），絕不洗成 None 以免後續科倒退重配後被壓扁成同一段。
        states = {None: (0.0, None, False)}
        step_states = [states]
        for k, cands in seq:
            nxt = {qp: (sp - 140.0, qp, False) for qp, (sp, _, _) in states.items()}
            for q, s, _fuzzy, _boundary in cands:
                best, bp = -1e9, None
                for qp, (sp, _, _) in states.items():
                    if qp is None or qp <= q:
                        v = sp + s - (0.004 * (q - qp) if qp is not None else 0)
                        if v > best:
                            best, bp = v, qp
                if best > nxt.get(q, (-1e9, None, False))[0]:
                    nxt[q] = (best, bp, True)
            states = nxt
            step_states.append(states)
        # 回推 + 低信心標記（模糊／非句首／略過）
        q = max(states, key=lambda k: states[k][0])
        pos, warn = {}, {}
        for j in range(len(seq) - 1, -1, -1):
            k, cands = seq[j]
            _sc, bp, matched = step_states[j + 1][q]
            if matched and q is not None:
                pos[k] = q
                fuzzy, boundary = cand_info[k].get(q, (False, False))
                if fuzzy or not boundary:
                    warn[k] = 'fuzzy' if fuzzy else 'non-boundary'
            else:
                warn[k] = 'unmatched'
            q = bp
        for k, n in enumerate(flat):
            n['own'] = pos.get(k)
            n['pos'] = pos.get(k)
            n['warn'] = warn.get(k, 'ok' if n['h'] else 'no-hint')
        # 無起字葉科先驗（牒篇名／開章／分門／總標），不靠子科猜
        for n in flat:
            if '牒篇名' in n['t']:
                n['pos'] = self.lo
            elif '開章' in n['t'] or '分門' in n['t']:
                p0, p1 = self.pos2pair(self.lo), self.pos2pair(self.hi - 1)
                for pi in range(p0, p1 + 1):
                    e = self.pstart[pi + 1] if pi + 1 < len(self.pstart) else len(self.text)
                    if '大門' in self.text[self.pstart[pi]:e]:
                        n['pos'] = self.pstart[pi]
                        break
            elif '總標' in n['t']:
                p0, p1 = self.pos2pair(self.lo), self.pos2pair(self.hi - 1)
                for pi in range(p0, p1 + 1):
                    e = self.pstart[pi + 1] if pi + 1 < len(self.pstart) else len(self.text)
                    if '就中' in self.text[self.pstart[pi]:e]:
                        n['pos'] = self.pstart[pi]
                        break
        # 人工硬錨點 overrides.json（科判 path → {stem, ord, off}）
        if self.overrides:
            for n in flat:
                ov = self.overrides.get(n['path'])
                if ov and not ov.get('post_clamp') and 'stem' in ov:
                    for pi in range(self.pos2pair(self.lo), self.pos2pair(self.hi - 1) + 1):
                        p = self.pindex.get(pi)
                        if p and p['stem'] == ov['stem'] and p['ord'] == ov['ord']:
                            n['pos'] = self.pstart[pi] + ov.get('off', 0)
                            n['own'] = n['pos']
                            n['warn'] = 'override'
                            break
        # 無起字科：錨點區間＋科名核心詞完全匹配（不往後拉到子科起字）
        nxt = self.hi - 1
        next_own = [nxt] * len(flat)
        for i in range(len(flat) - 1, -1, -1):
            next_own[i] = nxt
            if flat[i]['own'] is not None:
                nxt = flat[i]['own']
        prev_own, prev_pos = self.lo, self.lo
        for i, n in enumerate(flat):
            n['core_hit'] = False
            if n['own'] is not None:
                n['pos'] = n['own']
                prev_own = prev_pos = n['own']
                continue
            if n['pos'] is not None:  # 先驗（牒篇名／開章／總標）或 overrides
                n['core_hit'] = True
                prev_pos = n['pos']
                continue
            lower = max(prev_own, prev_pos)
            upper = max(lower, next_own[i])
            q = find_core(core_phrase(n['t']), self.text, lower,
                          upper + 1 if upper >= lower else self.hi,
                          self.pstart, self.pos2pair, raw_t=n['t'])
            if q is not None and lower <= q <= upper:
                n['pos'] = q
                n['core_hit'] = True
            else:
                n['pos'] = lower
            n['pos'] = min(max(n['pos'], lower), upper)
            prev_pos = n['pos']
        # 未匹配到自身詞的容器科：若首後代已明確定位於較後段落，由下而上拉至該後代起點
        for i in range(len(flat) - 1, -1, -1):
            n = flat[i]
            if n['own'] is not None or n['core_hit'] or not n['has_ch']:
                continue
            pref = n['path'] + '/'
            desc_pos = None
            for j in range(i + 1, len(flat)):
                m = flat[j]
                if not m['path'].startswith(pref):
                    break
                if m['own'] is not None or m.get('core_hit'):
                    desc_pos = m['pos']
                    break
            if desc_pos is not None and desc_pos > n['pos']:
                n['pos'] = desc_pos
        # 強制全章節單調不回頭
        prev = self.lo
        for i, n in enumerate(flat):
            n['pos'] = min(max(n['pos'], prev), self.hi - 1)
            prev = n['pos']
        return flat


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--book', required=True, choices=sorted(BOOKS))
    ap.add_argument('--force', action='store_true', help='忽略人工鎖定檔強制重跑 DP')
    a = ap.parse_args()
    lock_path = os.path.join(B, '定稿', a.book + '_kepan_align.lock')
    if os.path.exists(lock_path) and not a.force:
        lock = json.load(io.open(lock_path, encoding='utf-8'))
        if lock.get('mode') == 'manual' and not lock.get('stems'):
            print('%s 已存在人工鎖定檔（%s），跳過 DP 對位；需強制重算請加 --force。'
                  % (a.book, os.path.relpath(lock_path, B)))
            return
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
            pairs.append({'stem': stem, 'ord': j, 'idx': len(pairs),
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

    def align_old(nodes, lo, hi, out, state, prefix, offset=0):
        for i, n in enumerate(nodes):
            rec = {'t': clean_t(n['t']), 'own': None, 'c': [],
                   'path': '%s/%d' % (prefix, offset + i)}
            out.append(rec)
            h = anchor(n['t'], cfg['anchor'])
            if h:
                q = find_anchor(h, state[0], hi, pstart, text, pos2pair)
                if q is not None:
                    rec['own'] = q
                    state[0] = q + 1 if len(h) == 1 else q
            align_old(n['c'], lo, hi, rec['c'], state, rec['path'])

    def resolve_old(rec, parent_pos):
        cps = [resolve_old(c, parent_pos) for c in rec['c']]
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

    ov_path = os.path.join(B, '定稿', a.book + '_kepan_overrides.json')
    overrides = (json.load(io.open(ov_path, encoding='utf-8'))
                 if os.path.exists(ov_path) else {})
    pindex = {p['idx']: p for p in pairs}
    results, warnings = [], []
    for stem, a0, b0, items in cfg['groups']:
        lo, hi = scope(stem, a0, b0)
        if cfg['anchor'] == 'paren':
            subtrees = []
            for item in items:
                _label, node_path = item[0], item[1]
                lo_i, hi_i = (item[2], item[3]) if len(item) >= 4 else (0, None)
                node = get_node(roots, node_path)
                subtrees.append((node['c'][lo_i:hi_i], node_path, lo_i))
            flat = NicaoDP(text, pstart, pos2pair, lo, hi,
                           overrides, pindex).align_many(subtrees)
            prev = lo
            for r in flat:
                r['pos'] = min(max(r['pos'], prev), hi - 1)
                prev = r['pos']
            # 總目／存根類節點（如尼鈔 n20/1/0/4..6、n20/1/1）在樹中位於 n21–n23 之前，
            # 正文卻落在該篇末尾；於單調 clamp 之後套用 post_clamp 硬錨點，不牽動後續節點。
            if overrides:
                for r in flat:
                    ov = overrides.get(r['path'])
                    if ov and ov.get('post_clamp') and 'stem' in ov:
                        for pi in range(pos2pair(lo), pos2pair(hi - 1) + 1):
                            p = pindex.get(pi)
                            if p and p['stem'] == ov['stem'] and p['ord'] == ov['ord']:
                                r['pos'] = pstart[pi] + ov.get('off', 0)
                                r['own'] = r['pos']
                                r['warn'] = 'override'
                                break
        else:
            subtrees = []
            for item in items:
                label, node_path = item[0], item[1]
                lo_i, hi_i = (item[2], item[3]) if len(item) >= 4 else (0, None)
                node = get_node(roots, node_path)
                subtrees.append((label, node['c'][lo_i:hi_i], node_path, lo_i))
            tree = []
            state = [lo]
            for label, nodes, prefix, offset in subtrees:
                align_old(nodes, lo, hi, tree, state, prefix, offset)
            for r in tree:
                resolve_old(r, lo)
            flat = flatten(tree)
            prev = lo
            for r in flat:
                r['pos'] = min(max(r['pos'], prev), hi - 1)
                prev = r['pos']
            # 總目／存根類節點（如尼鈔 n20/1/0/4..6、n20/1/1）在樹中位於 n21–n23 之前，
            # 正文卻落在該篇末尾；於單調 clamp 之後套用 post_clamp 硬錨點，不牽動後續節點。
            if overrides:
                for r in flat:
                    ov = overrides.get(r['path'])
                    if ov and ov.get('post_clamp') and 'stem' in ov:
                        for pi in range(pos2pair(lo), pos2pair(hi - 1) + 1):
                            p = pindex.get(pi)
                            if p and p['stem'] == ov['stem'] and p['ord'] == ov['ord']:
                                r['pos'] = pstart[pi] + ov.get('off', 0)
                                r['own'] = r['pos']
                                r['warn'] = 'override'
                                break
        for r in flat:
            p = pairs[pos2pair(r['pos'])]
            off = max(0, r['pos'] - pstart[p['idx']])
            aid = 'kp-%s-%d' % (a.book, len(results))
            results.append({'block': r['path'].split('/')[0], 'path': r['path'],
                            '_aid': aid,
                            't': r['t'], 'depth': r['path'].count('/'),
                            'stem': p['stem'], 'ord': p['ord'], 'off': off,
                            'id': p['id'], 'anchored': r['own'] is not None,
                            'warn': r.get('warn', '')})
            if r.get('warn') in ('fuzzy', 'non-boundary', 'unmatched'):
                warnings.append({'path': r['path'], '_aid': aid, 't': r['t'],
                                 'stem': p['stem'], 'ord': p['ord'], 'off': off,
                                 'why': r['warn']})

    out = os.path.join(B, cfg['align'])
    io.open(out, 'w', encoding='utf-8', newline='\n').write(
        json.dumps(results, ensure_ascii=False, indent=1) + '\n')
    if cfg['anchor'] == 'paren':
        wpath = os.path.join(B, '定稿', a.book + '_kepan_warnings.json')
        io.open(wpath, 'w', encoding='utf-8', newline='\n').write(
            json.dumps(warnings, ensure_ascii=False, indent=1) + '\n')
        print('低信心警示 %d 科（fuzzy %d／非句首 %d／未配 %d）→ %s'
              % (len(warnings),
                 sum(1 for w in warnings if w['why'] == 'fuzzy'),
                 sum(1 for w in warnings if w['why'] == 'non-boundary'),
                 sum(1 for w in warnings if w['why'] == 'unmatched'),
                 os.path.relpath(wpath, B)))
    print('%s 科判對位：%d 科（有錨點 %d）→ %d 段，段內嵌科 %d，寫入 %s'
          % (a.book, len(results), sum(1 for r in results if r['anchored']),
             len(pairs), sum(1 for r in results if r['off'] > 0),
             os.path.relpath(out, B)))


if __name__ == '__main__':
    main()
