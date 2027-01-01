# -*- coding: utf-8 -*-
"""元照系「X下／注X下」科判單調 DP 對位（義鈔 X0746／行事鈔 X0738）。

與允堪系（尼鈔 X0723 尾綴二字起字）不同，元照系科名以「序號(注)?(單字)下」
標示正文起首字，且有雙向繼承、`○` 前向佔位、`(如文)`、無括號計數等體例。

核心設計（依《科判對位避坑指南》）：
* 只取 T1804 鈔文流：合編頁 `.pair.c` 的 `.o.chao`，排除 T1805《資持記》記文
  （`.pair.j` 的 `.o2`）以免「故下／又下／僧祇」等被記文吸走。
* `X下` 解析：`^序號(注)?(單字)下`，排除「下卷／下文／下明／下品／下列／下釋」；
  清除 `[A1]` 等 CBETA 校勘碼、`(如文)`、末尾計數（含無括號寫法）。
* 起字校正對照表（X0746 原典訛字）：比下→此、故下→鼻 等。
* 雙向繼承：父有起字＋首子無起字 → 下傳至首子；父無起字 → 由下而上承首子位置。
* 分區塊 DP：依上層大門／戒條切塊，逐塊跑單調 DP，避免一科失誤拖垮整篇。
* 位置邊界加分（段首／句讀後／引號後／夾注起首）＋異體形近混淆表＋高頻詞降權；
  不使用寬鬆二字模糊比對。
* 輸出精確 `off`（段內字元偏移）供段內嵌科；低信心警示＋overrides.json 硬錨點。

用法：
  python -X utf8 _src/align_xia_dp.py --book yichao
  python -X utf8 _src/align_xia_dp.py --book xingshichao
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
NUM_END = re.compile(r'(?:\(\s*(?:[一二三四五六七八九十\d]+|如文)\s*\)|(?:\s*[一二三四五六七八九十\d]+)?\s*如文|\s*\(\s*\d+\s*\))$')
XIA_RE = re.compile(r'^(?:' + ORD + r')(注)?([一-鿿])下')
BAD_NEXT = set('卷篇門文品明列釋說入生')

CONFUSABLE = {
    '已': '巳', '巳': '已', '梨': '黎', '黎': '梨', '祇': '祗', '祗': '祇',
    '盋': '鉢', '鉢': '盋', '隄': '堤', '堤': '隄', '知': '如', '如': '知',
    '章': '竟', '竟': '章', '比': '此', '此': '比', '故': '鼻', '鼻': '故',
}
# 高頻泛詞（起字單字或二字提示），降權避免濫撞
HIGH_FREQ_CUE = set('若今又云此然故卽即如下彼有問答僧婆祇律')
# 義鈔原典僅極少數處「比→此」「故→鼻」（如 鼻奈耶云）；
# 絕不可盲目覆寫全部「故/比」，否則 7/8 正常「故下」（如 故善見云／故多論云）會降成 fuzzy 誤撞。
CUE_FIX = {}
GENERIC_TITLE_RE = re.compile(
    r'隨釋|正釋|別釋|隨明|正明|標章|標示|總標|結示|簡示|引證|引示|引文|諸文|證成|'
    r'釋妨|釋疑|釋難|問答|示相|略明|廣明|通釋|通示|正示|列釋|別列|對辨|會通|'
    r'牒名|列緣|隨相|別解|通列|通標|舉號|示緣|隨篇'
)
TOPIC_STOP = set('之以於而則故此彼者也與及不無有無為是如一二三四五六七八九十初前後上下中大小諸眾並皆亦更又今昔明辨解示標結簡別總通廣略引隨正')
NON_ANCHOR_TITLE_RE = re.compile(r'^(?:標|標章|標示|標名|標目|舉號|總標|總示|正明|正釋|隨釋|別釋|隨明|通標|通示|通釋|分文|分章|牒名|牒章|敘意|敘問|答釋|問答|結示|釋妨|釋疑|釋難|初標|初分|初敘|初正|初隨|初別|初總|初通|二隨|二別|二正|二釋|二答|二問)$')
# X0746 校勘／原典瑕疵（僅供警示與校註，不自動改底本）
KNOWN_ISSUES = {
    'yichao': {
        '比下簡示': 'X0746 原典「比下」疑為「此下」（對應「此言不通者」）',
        '故下引證': 'X0746 原典「故下」疑為「鼻下」（對應「鼻奈耶云」）',
        '因問二事': 'X0746 原典作「因問二事」，正文作「因茲更問三事」',
        '點八敬': 'X0746 原典作「點八敬」，正文作「其八戒者」',
        '七殺父母': 'X0746 原典「六殺父母」後重出「七殺父母」',
    },
}

BOOKS = {
    'yichao': {
        'data': '定稿/yichao_kepan.json',
        'align': '定稿/yichao_kepan_align.json',
        'dir': 'yichao', 'chapters': 17, 'stream': 'all',
        'blocks': [('k01', 'p001', 0, 4), ('k02', 'p001', 4, 40)],
    },
    'xingshichao': {
        'data': '定稿/xingshichao_kepan.json',
        'align': '定稿/xingshichao_kepan_align.json',
        'dir': 'hebian', 'chapters': 34, 'stream': 'chao',
        'blocks': [],
    },
}


def clean_t(s):
    s = re.sub(r'\[[A-Z]\d+\]', '', s or '')
    s = re.sub(r'\s*\(\s*如文\s*\)', '', s)
    s = NUM_END.sub('', s.strip())
    return s.strip().lstrip('▲○').strip()


def parse_xia(t, book='yichao'):
    """回傳 (cue, note_flag, orig_marker)；非 X下 回 (None, False, '')。"""
    s = clean_t(t)
    m = XIA_RE.match(s)
    if not m:
        return None, False, ''
    note, cue = bool(m.group(1)), m.group(2)
    # 排除「下卷／下文／下明…」等非起字用法
    if cue in BAD_NEXT and re.match(r'^' + ORD + r'(注)?' + re.escape(cue) + r'下['
                                    + ''.join(BAD_NEXT) + ']', s):
        return None, False, ''
    orig = cue
    if book == 'yichao' and cue in CUE_FIX:
        cue = CUE_FIX[cue]
    return cue, note, orig


def strip_text(inner):
    """平衡移除含巢狀 span/a 的 .kp-inline，避免重跑時殘字污染本文與 offset。"""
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
    s = re.sub(r'<br\s*/?>', '\n', ''.join(out))
    return html.unescape(re.sub(r'<[^>]+>', '', s)).strip()


def div_end(t, start):
    depth, i = 0, start
    for m in re.finditer(r'<div\b|</div>', t[start:]):
        depth += -1 if m.group(0) == '</div>' else 1
        if depth == 0:
            return start + m.end()
    return len(t)


def first_div(block, cls):
    m = re.search(r'<div class="%s(?:[^"]*)"[^>]*>' % cls, block)
    if not m:
        return None
    end = div_end(block, m.start())
    return block[m.end():max(m.end(), end - len('</div>'))]


def load_pairs(book, cfg):
    """只取鈔文流（行事鈔排除 .pair.j 記文），回傳 pair 列表。"""
    pairs = []
    for i in range(1, cfg['chapters'] + 1):
        stem = 'p%03d' % i
        t = io.open(os.path.join(DOCS, cfg['dir'], stem + '.html'), encoding='utf-8').read()
        i0 = t.find('<main id="main"')
        i1 = t.find('</main>', i0)
        for j, c in enumerate(t[i0:i1].split('<div class="pair')[1:]):
            is_ji = c[:6].startswith(' j"') or c[:9].startswith(' j tie"')
            if cfg['stream'] == 'chao' and is_ji:
                continue
            o = first_div(c, 'o')
            if o is None:
                continue
            s = re.sub(r'^【[^】]+】', '', strip_text(o))
            idm = re.search(r'id="([^"]+)"', c[:120])
            pairs.append({'stem': stem, 'ord': j, 'idx': len(pairs),
                          'id': idm.group(1) if idm else '', 'o': s})
    return pairs


OPEN_PUNCT = '《「『〔（〈【'
CLAUSE_END = '。；：！？，　\n'


def at_clause_start(q, text, pstart, pi):
    """判斷是否為真正的句／段／引文起首，杜絕句中單字誤撞。"""
    if q == pstart[pi]:
        return True
    if text[q - 1] in CLAUSE_END:
        return True
    if text[q - 1] in OPEN_PUNCT:
        k = q - 2
        while k >= pstart[pi] and text[k] in OPEN_PUNCT:
            k -= 1
        return k < pstart[pi] or text[k] in CLAUSE_END + '云曰問答'
    return False


def topic_bonus(title, text, q, p_end):
    """以科名主題詞（去泛稱後之二字詞／特徵字）加權候選段，減少高頻 X下 單字誤撞。"""
    if not title:
        return 0.0
    desc = clean_t(title)
    desc = re.sub(r'^' + ORD + r'(?:注)?[一-鿿]下', '', desc)
    desc = re.sub(r'^' + ORD, '', desc)
    desc = re.sub(r'[○〇▲（）()\[\]\d]', '', desc).strip()
    if not desc:
        return 0.0
    win = text[q:min(p_end, q + 180)]
    bonus = 0.0
    if '問' in desc and '問' in text[q:min(p_end, q + 12)]:
        bonus += 18.0
    core = GENERIC_TITLE_RE.sub('', desc)
    if len(core) < 2:
        return bonus
    b_hits = 0
    for i in range(len(core) - 1):
        bg = core[i:i + 2]
        if bg[0] in TOPIC_STOP and bg[1] in TOPIC_STOP:
            continue
        if bg in win:
            b_hits += 1
    bonus += min(56.0, 28.0 * b_hits)
    c_hits = 0
    seen_ch = set()
    for ch in core:
        if ch not in TOPIC_STOP and ch not in seen_ch and ch in win:
            seen_ch.add(ch)
            c_hits += 1
    bonus += min(18.0, 6.0 * c_hits)
    return bonus


def candidates(cue, note, text, lo, hi, pstart, pos2pair, book, title=''):
    """句首硬閘門＋引用起首加分＋主題詞加權＋混淆表＋詞頻降權的候選句點。"""
    pat = re.escape(cue)
    exact = [(m, 100, False) for m in re.finditer(pat, text[lo:hi])]
    ms = list(exact)
    alt = CONFUSABLE.get(cue)
    if alt and alt != cue:
        ms += [(m, 76, True) for m in re.finditer(re.escape(alt), text[lo:hi])]
    if not ms:
        return []
    freq = max(1, len(exact))
    out = []
    for m, base, fuzzy in ms:
        q = lo + m.start()
        pi = pos2pair(q)
        # 不切開《書名》／「引文」：僅允許匹配落在引號緊後第一字
        if text.rfind('《', pstart[pi], q) > text.rfind('》', pstart[pi], q) and text[q - 1] != '《':
            continue
        if text.rfind('「', pstart[pi], q) > text.rfind('」', pstart[pi], q) and text[q - 1] != '「':
            continue
        boundary = at_clause_start(q, text, pstart, pi)
        # 單字起字（非注科）必須落在句／段／引文起首，句中一律不候選
        if len(cue) == 1 and not note and not boundary:
            continue
        s = base - 10 * math.log(1 + freq)
        if cue in HIGH_FREQ_CUE:
            s -= 20
        if q == pstart[pi]:
            s += 45
        elif text[q - 1] in OPEN_PUNCT:
            s += 28
        elif text[q - 1] in '　':
            s += 35
        elif text[q - 1] in '。；：！？':
            s += 18
        # 引律／引論起首（如「善見亦云」「如善見云」）為元照 X下 最典型落點
        if re.match(r'^' + re.escape(cue) + r'.{0,5}(?:云|曰|律|論|經)', text[q:q + 10]):
            s += 40
        if not boundary and (cue in HIGH_FREQ_CUE or fuzzy):
            s -= 25
        p_end = pstart[pi + 1] if pi + 1 < len(pstart) else len(text)
        s += topic_bonus(title, text, q, p_end)
        l = text.rfind('〔', pstart[pi], q)
        r = text.find('〕', q, p_end)
        in_note = l >= 0 and r >= 0 and r > l
        at_note_start = in_note and text[l + 1:q] == ''
        if note:
            s += 60 if at_note_start else (20 if in_note else -140)
        elif in_note:
            s -= 60
        out.append((q, s, fuzzy, boundary))
    return out


def build_flat(nodes, prefix, book, inherited=None):
    """前序展開＋父→首子起字下傳。"""
    flat = []
    def walk(ns, path, inherit):
        for i, n in enumerate(ns):
            p = '%s/%d' % (path, i)
            cue, note, orig = parse_xia(n['t'], book)
            inh = False
            if cue is None and inherit and i == 0:
                cue, note = inherit
                inh = True
            rec = {'path': p, 't': clean_t(n['t']), 'cue': cue, 'note': note,
                   'inherited': inh,
                   'orig': orig, 'children': len(n['c']), 'own': None, 'pos': None,
                   'warn': ''}
            flat.append(rec)
            nxt = (cue, note) if (cue and not n['c'] or (cue and i == 0)) else None
            walk(n['c'], p, nxt)
    walk(nodes, prefix, inherited)
    return flat


def core_phrase(t):
    """無起字科的科名核心詞（去序數、括號、尾綴○/欠科、X下提示字）。"""
    s = clean_t(t)
    s = re.sub(r'[○〇]+$', '', s).strip()
    s = re.sub(r'[（(](?:欠科|如文|[一二三四五六七八九十廿卅\d]+)[）)]\s*$', '', s).strip()
    s = re.sub(r'^(?:第)?(?:初|廿[一二三四五六七八九]?|卅[一二三四五六七八九]?|十[一二三四五六七八九]|[一二三四五六七八九十]+)', '', s)
    s = re.sub(r'\([^)]*\)|（[^）]*）', '', s)
    s = re.sub(r'^[一-鿿]{1,2}下', '', s)
    return s.strip()


def _in_inline_note(text, pstart, pi, q):
    p_end = pstart[pi + 1] if pi + 1 < len(pstart) else len(text)
    l = text.rfind('〔', pstart[pi], q)
    r = text.find('〕', q, p_end)
    return l >= 0 and r >= 0 and r > l


def _subseq_head_match(phrase, text, lo, hi, pstart, pos2pair):
    """緊縮科名（如「開不犯」／「減半浴」／「藏衣鉢」／「不知請」）比對段首戒目，僅限段首 24 字內。"""
    if len(phrase) < 3 or lo >= hi:
        return None
    p0, p1 = pos2pair(lo), pos2pair(max(lo, hi - 1))
    norm_p = phrase.replace('鉢', '盋').replace('祇', '祗')
    best = None
    for pi in range(p0, p1 + 1):
        ps = pstart[pi]
        pe = min(hi, pstart[pi + 1] if pi + 1 < len(pstart) else len(text), ps + 24)
        if pe <= lo:
            continue
        head = text[ps:pe].replace('鉢', '盋').replace('祇', '祗')
        # 需為真正的段首戒條／小節標（排除夾注與長引文）
        if head.startswith('〔') or head.startswith('《'):
            continue
        # 依序子序列匹配（跨度 <= len+8）
        idx = 0
        first = -1
        for k, ch in enumerate(head):
            if ch == norm_p[idx]:
                if first < 0:
                    first = k
                idx += 1
                if idx == len(norm_p):
                    q = ps + first
                    if q >= lo and (k - first + 1) <= len(norm_p) + 8 and not _in_inline_note(text, pstart, pi, q):
                        sc = 30 - (k - first) - first
                        if best is None or sc > best[0]:
                            best = (sc, ps)
                    break
    return best[1] if best else None


def find_core(phrase, text, lo, hi, pstart, pos2pair, raw_t=''):
    """在錨點區間內定位無起字科：精確詞 → 去動詞/尾綴戒尼法 → 段首緊縮戒名（皆排除夾注與書名號內）。"""
    if len(phrase) < 2 or lo >= hi:
        return None
    is_note_heading = '注' in (raw_t or '')[:4]
    cands_p = [(phrase, 0)]
    if '解' in phrase:
        cands_p.append((phrase.replace('解', '釋'), -1))
    if '釋' in phrase:
        cands_p.append((phrase.replace('釋', '解'), -1))
    # 戒條科名常帶「戒／尼／法／篇」（如「衣纏頸戒」「覆頭戒」「七滅諍篇」），正文常省尾字或作「…者」
    if len(phrase) >= 3 and phrase[-1] in '戒尼法篇':
        cands_p.append((phrase[:-1], -2))
    # 「開不犯」→「不犯」、「明教宗」→「教宗」等常見前置動詞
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
            # 不切開《書名》／「引文」：僅允許匹配落在引號起首
            if text.rfind('《', pstart[pi], q) > text.rfind('》', pstart[pi], q):
                continue
            if text.rfind('「', pstart[pi], q) > text.rfind('」', pstart[pi], q):
                continue
            if not is_note_heading and _in_inline_note(text, pstart, pi, q):
                continue
            s = base_s
            if q == pstart[pi]:
                s += 45
            elif q - pstart[pi] <= 5 and re.match(r'^(?:第)?[一二三四五六七八九十廿卅\d]+[、，．.\s]*$', text[pstart[pi]:q]):
                s += 42
            elif q > 0 and text[q - 1] == '言':
                s += 30
            elif q > 0 and text[q - 1] in CLAUSE_END:
                s += 25
            # 略過純句子中間的非標題出現（除非精確長詞 >= 3）
            if base_s <= -4 and s < 20:
                continue
            # 「第X…戒」等段首匹配時，吸附至段首而非跳過序數
            anchor_q = pstart[pi] if (q - pstart[pi] <= 5 and re.match(r'^(?:第)?[一二三四五六七八九十廿卅\d]+[、，．.\s]*$', text[pstart[pi]:q])) else q
            if best is None or s > best[0] or (s == best[0] and anchor_q < best[1]):
                best = (s, anchor_q)
    if best is not None:
        return best[1]
    if len(phrase) >= 3 and not NON_ANCHOR_TITLE_RE.match(phrase):
        return _subseq_head_match(phrase, text, lo, hi, pstart, pos2pair)
    return None


def run_dp(flat, text, pstart, pos2pair, lo, hi, book, overrides, pindex):
    """單塊單調 DP＋雙向繼承＋無起字葉科夾縫規則。"""
    seq = []
    info = {}
    for k, n in enumerate(flat):
        if not n['cue']:
            continue
        cands = candidates(n['cue'], n['note'], text, lo, hi, pstart, pos2pair, book, title=n['t'])
        if cands:
            seq.append((k, cands))
            info[k] = {q: (f, b) for q, _s, f, b in cands}
        else:
            n['warn'] = 'unmatched'
    # 狀態 {q 或 None(尚未匹配任何科): (score, prev_q, matched_here)}；
    # 略過時保留 qp（重罰 140），絕不洗成 None 以免後續科倒退重配後被單調收斂壓扁。
    states = {None: (0.0, None, False)}
    step_states = [states]
    for k, cands in seq:
        nxt = {qp: (sp - 140.0, qp, False) for qp, (sp, _, _) in states.items()}
        strict = not flat[k].get('inherited')
        for q, s, _f, _b in cands:
            best, bp = -1e9, None
            for qp, (sp, _, _) in states.items():
                if qp is None or (qp < q if strict else qp <= q):
                    v = sp + s - (0.008 * (q - qp) if qp is not None else 0)
                    if v > best:
                        best, bp = v, qp
            if best > nxt.get(q, (-1e9, None, False))[0]:
                nxt[q] = (best, bp, True)
        states = nxt
        step_states.append(states)
    q = max(states, key=lambda k: states[k][0])
    pos, warn = {}, {}
    for j in range(len(seq) - 1, -1, -1):
        k, _cands = seq[j]
        _sc, bp, matched = step_states[j + 1][q]
        if matched and q is not None:
            pos[k] = q
            f, b = info[k].get(q, (False, False))
            if f or not b:
                warn[k] = 'fuzzy' if f else 'non-boundary'
        else:
            warn[k] = 'unmatched'
        q = bp
    for k, n in enumerate(flat):
        n['own'] = pos.get(k)
        n['pos'] = pos.get(k)
        n['warn'] = warn.get(k, 'ok' if n['cue'] else 'no-hint')
    # overrides 硬錨點（先於無起字科區間定位）
    # overrides.json 條目有兩種 schema：硬錨點 {stem, ord, off?} 與
    # post_clamp 單調豁免 {post_clamp: true, note}（僅供 apply_kepan_split_match
    # 排除單調檢查，無 stem／ord）。只把具備 stem 且非 post_clamp 的條目當錨點。
    for n in flat:
        ov = overrides.get(n['path'])
        if ov and 'stem' in ov and not ov.get('post_clamp'):
            p0, p1 = pos2pair(lo), pos2pair(hi - 1)
            for pi in range(p0, p1 + 1):
                p = pindex.get(pi)
                if p and p['stem'] == ov['stem'] and p['ord'] == ov['ord']:
                    n['pos'] = pstart[pi] + ov.get('off', 0)
                    n['own'] = n['pos']
                    n['warn'] = 'override'
                    break
    # 無起字科：錨點區間＋科名核心詞完全匹配
    # 不「由下而上承首子科」、不「夾縫往後推」，避免「初標／初制門／初就教」滑到 X下 句後
    next_own = [hi - 1] * len(flat)
    nxt = hi - 1
    for i in range(len(flat) - 1, -1, -1):
        next_own[i] = nxt
        if flat[i]['own'] is not None:
            nxt = flat[i]['own']
    prev_own, prev_pos = lo, lo
    for i, n in enumerate(flat):
        n['core_hit'] = False
        if n['own'] is not None:
            n['pos'] = n['own']
            prev_own = prev_pos = n['own']
            continue
        lower = max(prev_own, prev_pos)
        upper = max(lower, next_own[i])
        q = find_core(core_phrase(n['t']), text, lower, upper + 1 if upper >= lower else hi,
                      pstart, pos2pair, raw_t=n['t'])
        if q is not None and lower <= q <= upper:
            n['pos'] = q
            n['core_hit'] = True
        else:
            n['pos'] = lower
        n['pos'] = min(max(n['pos'], lower), upper)
        prev_pos = n['pos']
    # 未匹配到自身詞的容器科：若首子科（後代）已明確定位在較後段落，
    # 由下而上對齊至該後代起點，避免整個大科／戒條黏在上一科開頭（如五十屏共語留在一九〇）。
    for i in range(len(flat) - 1, -1, -1):
        n = flat[i]
        if n['own'] is not None or n['core_hit'] or not n['children']:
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
            # 不跨越前一個已定位節點或下一個同級之後
            n['pos'] = desc_pos
    # 確認單調
    prev_m = lo
    for n in flat:
        n['pos'] = min(max(n['pos'], prev_m), hi - 1)
        prev_m = n['pos']
    return flat


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--book', required=True, choices=sorted(BOOKS))
    ap.add_argument('--force', action='store_true', help='忽略人工鎖定檔強制重跑 DP')
    a = ap.parse_args()
    book, cfg = a.book, BOOKS[a.book]
    lock_path = os.path.join(B, '定稿', book + '_kepan_align.lock')
    if os.path.exists(lock_path) and not a.force:
        lock = json.load(io.open(lock_path, encoding='utf-8'))
        if lock.get('mode') == 'manual' and not lock.get('stems'):
            print('%s 已存在人工鎖定檔（%s），跳過 DP 對位；需強制重算請加 --force。'
                  % (book, os.path.relpath(lock_path, B)))
            return
    d = json.load(io.open(os.path.join(B, cfg['data']), encoding='utf-8'))
    pairs = load_pairs(book, cfg)
    pstart, text = [], ''
    for p in pairs:
        pstart.append(len(text))
        text += p['o'] + '\n'
    pindex = {p['idx']: p for p in pairs}
    def pos2pair(q):
        lo, hi = 0, len(pstart) - 1
        while lo < hi:
            mid = (lo + hi + 1) // 2
            if pstart[mid] <= q: lo = mid
            else: hi = mid - 1
        return lo
    ov_path = os.path.join(B, '定稿', book + '_kepan_overrides.json')
    overrides = json.load(io.open(ov_path, encoding='utf-8')) if os.path.exists(ov_path) else {}

    # 依卷根 ID 對應篇章範圍（義鈔 k01/k02 序＋毗尼大綱，k03–k18 對應 p003–p017）
    ranges = {}
    if book == 'yichao':
        # k10「▲中卷分」與 k11「九十三僧殘」同在 p010 起頭，故 k11 起對 p010..p017
        stem_of = {'k01': 'p001', 'k02': 'p001'}
        for i in range(3, 11):
            stem_of['k%02d' % i] = 'p%03d' % i
        for i in range(11, 19):
            stem_of['k%02d' % i] = 'p%03d' % (i - 1)
        for rid, stem in stem_of.items():
            idx = [i for i, p in enumerate(pairs) if p['stem'] == stem]
            lo = pstart[idx[0]] if idx else 0
            hi = pstart[idx[-1] + 1] if (idx and idx[-1] + 1 < len(pstart)) else len(text)
            if rid == 'k01':
                s_idx = next((ii for ii in idx if '校勘義鈔序' in pairs[ii]['o']), idx[0] if idx else 0)
                e_idx = next((ii for ii in idx if ii > s_idx and '四分律拾毗尼義鈔卷上' in pairs[ii]['o']),
                             idx[-1] + 1 if idx else len(pairs))
                lo = pstart[s_idx]
                hi = pstart[e_idx] if e_idx < len(pstart) else len(text)
            if rid == 'k02':
                s_idx = next((ii for ii in idx if '四分律拾毗尼義鈔卷上' in pairs[ii]['o']), idx[0] if idx else 0)
                nxt = [i for i, p in enumerate(pairs) if p['stem'] == 'p003']
                lo = pstart[s_idx]
                hi = pstart[nxt[0]] if nxt else hi
            ranges[rid] = (lo, hi)
    else:
        # 行事鈔：依 pian_volume_map.json 34 篇切分，每篇內所有科分根一起跑 DP
        # （二級切分：篇 → 科分根 → 細科），避免 257 根全局 DP 崩潰。
        pvm = json.load(io.open(os.path.join(DOCS, 'pian_volume_map.json'),
                                encoding='utf-8')).get('hebian', [])
        chap_range = {}
        for e in pvm:
            idx = [i for i, p in enumerate(pairs) if p['stem'] == e['stem']]
            if idx:
                chap_range[e['stem']] = (pstart[idx[0]],
                                         pstart[idx[-1] + 1] if idx[-1] + 1 < len(pstart) else len(text))
        def chap_of(title):
            title = re.sub(r'^[一二三四五六七八九十]+', '', title)
            m = re.search(r'([一-鿿]{2,})篇第', title)
            if not m:
                return None
            core = m.group(1)
            for e in pvm:
                if core in e['label'] or e['label'].replace('第', '').split('篇')[-1].startswith(core[:2]):
                    return e['stem']
            return None
        # 序文與前兩篇、以及「XX下N篇」總科的根 → 篇章對照
        early = {'x001': 'p001', 'x012': 'p002', 'x013': 'p002', 'x014': 'p003',
                 'x053': 'p014', 'x054': 'p014', 'x055': 'p015',
                 'x210': 'p019', 'x215': 'p020', 'x225': 'p021',
                 'x226': 'p021', 'x238': 'p022'}
        core_map = {}
        for e in pvm:
            lab = re.sub(r'^第\d+篇\s*', '', e['label'])
            core = re.split(r'[（(]', lab)[0].strip()
            if len(core) >= 2:
                core_map[core[:2]] = e['stem']
        stem_i = {e['stem']: i for i, e in enumerate(pvm)}
        cur = pvm[0]['stem'] if pvm else 'p001'
        for root in d['roots']:
            rt = clean_t(root['t'])
            bare = re.sub(r'^[一二三四五六七八九十]+', '', rt)
            c = early.get(root['id']) or chap_of(rt)
            if not c:
                for core, stem in core_map.items():
                    if bare.startswith(core) or bare.startswith('○' + core):
                        c = stem
                        break
            if c and stem_i.get(c, -1) >= stem_i.get(cur, 0):
                cur = c
            ranges[root['id']] = chap_range.get(cur, (0, len(text)))
        # 第14篇〈隨戒釋相〉橫跨 p015–p018：以根代表有起字科在 4 頁範圍內跑
        # 二級單調 DP，把 155 個戒條科分分配到正確分頁（不全部擠在 p015）
        grp = [r for r in d['roots'] if ranges[r['id']] == chap_range.get('p015')]
        if grp and all(k in chap_range for k in ('p015', 'p016', 'p017', 'p018', 'p019')):
            g_lo, g_hi = chap_range['p015'][0], chap_range['p018'][1]
            seq = []
            for ri, root in enumerate(grp):
                flat = build_flat(root['c'], root['id'], book)
                n = next((x for x in flat if x['cue']), None)
                if n:
                    cands = candidates(n['cue'], n['note'], text, g_lo, g_hi,
                                       pstart, pos2pair, book, title=n['t'])
                    if cands:
                        seq.append((ri, cands))
            st = {None: (0.0, None, False)}; steps = [st]
            for _ri, cands in seq:
                nxt = {qp: (sp - 140.0, qp, False) for qp, (sp, _, _) in st.items()}
                for q, s, _f, _b in cands:
                    best, bp = -1e9, None
                    for qp, (sp, _, _) in st.items():
                        if qp is None or qp < q:
                            v = sp + s - (0.008 * (q - qp) if qp is not None else 0)
                            if v > best: best, bp = v, qp
                    if best > nxt.get(q, (-1e9, None, False))[0]:
                        nxt[q] = (best, bp, True)
                st = nxt; steps.append(st)
            q = max(st, key=lambda k: st[k][0]) if seq else None
            rpos = {}
            for j in range(len(seq) - 1, -1, -1):
                ri, _cands = seq[j]
                _sc, bp, matched = steps[j + 1][q]
                rpos[ri] = q if matched else None
                q = bp
            page_stems = ['p015', 'p016', 'p017', 'p018']
            cur_stem = 'p015'
            for ri, root in enumerate(grp):
                v = rpos.get(ri)
                if isinstance(v, int):
                    stem = pairs[pos2pair(v)]['stem']
                    if stem in page_stems and page_stems.index(stem) >= page_stems.index(cur_stem):
                        cur_stem = stem
                # 未配上的根跟隨目前進度頁（不退回 p015 觸發跨頁夾斷壓扁）
                ranges[root['id']] = chap_range[cur_stem]
    # 依同範圍連續卷根合併跑單調 DP（避免前一根誤撞篇尾 cue 拖垮後續所有根）
    results, warnings = [], []
    groups = []
    for root in d['roots']:
        rng = ranges.get(root['id'], (0, len(text)))
        if groups and groups[-1][0] == rng:
            groups[-1][1].append(root)
        else:
            groups.append((rng, [root]))
    for (lo, hi), groots in groups:
        flat = []
        for root in groots:
            rf = build_flat(root['c'], root['id'], book)
            for n in rf:
                n['_block'] = root['id']
            flat.extend(rf)
        run_dp(flat, text, pstart, pos2pair, lo, hi, book, overrides, pindex)
        for r in flat:
            p = pairs[pos2pair(r['pos'])]
            off = max(0, r['pos'] - pstart[p['idx']])
            aid = 'kp-%s-%d' % (book, len(results))
            results.append({'block': r['_block'], 'path': r['path'], '_aid': aid,
                            't': r['t'], 'depth': r['path'].count('/'),
                            'pos': r['pos'], 'stem': p['stem'], 'ord': p['ord'],
                            'off': off, 'id': p['id'],
                            'anchored': r['own'] is not None, 'warn': r['warn']})
            if r['warn'] in ('fuzzy', 'non-boundary', 'unmatched'):
                warnings.append({'path': r['path'], '_aid': aid, 't': r['t'],
                                 'stem': p['stem'], 'ord': p['ord'], 'off': off,
                                 'why': r['warn']})
    # 全書單調收斂（跨根不回頭）
    prev = 0
    for r in results:
        r['pos'] = min(max(r['pos'], prev), len(text) - 1)
        prev = r['pos']
        p = pairs[pos2pair(r['pos'])]
        r['stem'], r['ord'], r['id'] = p['stem'], p['ord'], p['id']
        r['off'] = max(0, r['pos'] - pstart[p['idx']])
        for w in warnings:
            if w['_aid'] == r['_aid']:
                w['stem'], w['ord'], w['off'] = r['stem'], r['ord'], r['off']
    # 無子目葉根（如 x011／x209／x222–x224／x257）：附加穩定 ID（不位移既有 kp-book-N）
    # 以相鄰有子目根夾出語意區間，優先匹配 X下 起字，否則落於區間起點（停留本卷/本篇尾）。
    block_span = {}
    for r in results:
        b = r['block']
        if b not in block_span:
            block_span[b] = [r['pos'], r['pos']]
        else:
            block_span[b][1] = r['pos']
    roots = d['roots']
    leaf_rows = []
    prev_leaf_pos = {}
    for idx_r, root in enumerate(roots):
        if root['c']:
            continue
        rid = root['id']
        prev_pos = 0
        for j in range(idx_r - 1, -1, -1):
            pr = roots[j]['id']
            if pr in block_span:
                prev_pos = block_span[pr][1]
                break
            if pr in prev_leaf_pos:
                prev_pos = prev_leaf_pos[pr]
                break
        next_pos = len(text)
        for j in range(idx_r + 1, len(roots)):
            nr = roots[j]['id']
            if nr in block_span:
                next_pos = block_span[nr][0]
                break
        lo = prev_pos
        hi = max(lo + 1, next_pos)
        cue, note, _orig = parse_xia(root['t'], book)
        pos = lo
        anchored = False
        warn = 'no-hint'
        if rid in overrides and 'stem' in overrides[rid]:
            ov = overrides[rid]
            for pi, pp in enumerate(pairs):
                if pp['stem'] == ov['stem'] and pp['ord'] == ov['ord']:
                    pos = pstart[pi] + ov.get('off', 0)
                    anchored, warn = True, 'override'
                    break
        elif cue:
            cands = candidates(cue, note, text, lo, hi, pstart, pos2pair, book, title=root['t'])
            if cands:
                # 區間內取分數最高且最靠前的真正句首／引文起首
                best = max(cands, key=lambda x: x[1] - 0.008 * (x[0] - lo))
                pos, anchored, warn = best[0], True, ('fuzzy' if best[2] else 'ok')
        # 若無起字且恰好橫跨篇界（如欠科、批文），停留於前一篇尾而非跳至下一篇首
        if not anchored and pairs[pos2pair(lo)]['stem'] != pairs[pos2pair(min(hi - 1, len(text) - 1))]['stem']:
            pos = lo
        elif not anchored and idx_r == len(roots) - 1:
            pos = len(text) - 1
        pos = min(max(pos, lo), len(text) - 1)
        prev_leaf_pos[rid] = pos
        p = pairs[pos2pair(pos)]
        off = max(0, pos - pstart[p['idx']])
        aid = 'kp-%s-root-%s' % (book, rid)
        leaf_rows.append({'block': rid, 'path': rid, '_aid': aid,
                          't': clean_t(root['t']), 'depth': 0,
                          'stem': p['stem'], 'ord': p['ord'], 'off': off,
                          'id': p['id'], 'anchored': anchored, 'warn': warn})
    results.extend(leaf_rows)
    for r in results:
        r.pop('pos', None)
    out = os.path.join(B, cfg['align'])
    io.open(out, 'w', encoding='utf-8', newline='\n').write(
        json.dumps(results, ensure_ascii=False, indent=1) + '\n')
    wpath = os.path.join(B, '定稿', book + '_kepan_warnings.json')
    io.open(wpath, 'w', encoding='utf-8', newline='\n').write(
        json.dumps(warnings, ensure_ascii=False, indent=1) + '\n')
    print('%s 科判 DP：%d 科（有錨點 %d）→ %d 鈔文段，段內嵌科 %d，低信心 %d'
          % (book, len(results), sum(1 for r in results if r['anchored']),
             len(pairs), sum(1 for r in results if r['off'] > 0), len(warnings)))


if __name__ == '__main__':
    main()
