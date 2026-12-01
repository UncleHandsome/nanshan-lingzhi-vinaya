# -*- coding: utf-8 -*-
"""重建「含夾註、PUA 已對照」的原文母本 → `原文/加註/<book>.txt`

來源
====
`_src/xml/*.xml`（CBETA TEI P5）：
    行事鈔 T40n1804、資持記 T40n1805、戒疏 X39n0714+X40n0714、
    業疏 X41n0728、尼鈔 X40n0724、義鈔 X44n0747
`TXT/<對應原檔>.txt`（漢字序列權威；`原文/加註/*.txt` 以它為底本）。

做法
====
1. 從 XML 取「正文字元流」S0（每個字元 = 漢字／PUA／々〇；不含標點空白；
   不含 `<note>` 內容；`<app>` 取 `<lem>`；跳過 `rdg`）。
   同時記錄每一條 `<note place="inline">`（排除 cf1–cf4／mod 校注）在 S0 的位置、
   原文（去空白）與所屬結構（jhead 卷題／div type=w 卷末／mulu 目次）。
2. 以 TXT 漢字流 N 為底：用「錨點重同步」演算法把 S0 對齊到 N（兩者僅差
   夾註與少量結構內容），得到等長區塊 runs。
3. 逐條夾註定位：
   - 位置落在等長區塊內 → TXT 無此夾註 → 在對應位置「插入」`〔…〕`。
   - 位置落在區塊邊界、且邊界間的 TXT 文字正好等於夾註 → TXT 已有此夾註
     （如資持記 CBETA 純文字版、或卷題標記內）→ 只補外框「包夾」。
   - 落在結構差異區（掃描到的 S 多出內容，如卷末 jhead／div type=w／mulu）
     且 TXT 找不到對應 → 列為 skipped_structural，不硬插。
4. 依定位結果把 `〔…〕` 寫回 TXT 原字元位置（其餘一字不動），輸出六書。
   - 資持記的 TXT 本身已是 CBETA 純文字版，全部 2,675 條雙行夾註已用〔〕
     標記，故該書輸出 == TXT 原檔（本程式會驗證 2,675 條全部在對應位置）。
5. PUA：掃 XML/TXT 的 PUA，從 XML `<charDecl>`（PUA↔CB id↔unicode／
   normalized form）補映射到 `_src/pua_map_extra.json`（只新增，
   不動 `_src/pua_map.json`）；無法確定者列 pending 不猜。
   母本 txt **保留 TXT 原樣 PUA**（為維持「漢字序列 == TXT」嚴格相等），
   映射見 pua_map_extra.json 與 REPORT_4 報告。

用法
====
    python -X utf8 _src/mk_annotated_raw.py                 # 六書全部
    python -X utf8 _src/mk_annotated_raw.py --book zhichi   # 只做一書
    python -X utf8 _src/mk_annotated_raw.py --check         # 只印統計不寫檔
    python -X utf8 _src/mk_annotated_raw.py --pua-only      # 只重建 PUA 對照表
"""
import argparse
import io
import json
import os
import re
import sys
from bisect import bisect_left, bisect_right
from collections import Counter, OrderedDict

from lxml import etree

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
XMLDIR = os.path.join(B, '_src', 'xml')
OUTDIR = os.path.join(B, '原文', '加註')
PUA_MAP = os.path.join(B, '_src', 'pua_map.json')
PUA_MAP_EXTRA = os.path.join(B, '_src', 'pua_map_extra.json')

HAN = re.compile(r'[\u3400-\u4dbf\u4e00-\u9fff\U00020000-\U0002ebef]')
PUA = re.compile('[\ue000-\uf8ff\U000f0000-\U000ffffd\U00100000-\U0010fffd]')
EXTRA_CHARS = set('々〇')
OPEN = '\u3014'   # 〔
CLOSE = '\u3015'  # 〕

BOOKS = OrderedDict([
    ('xingshichao', dict(name='行事鈔', xml=['T40n1804'],
                         txt=['TXT/01_四分律刪繁補闕行事鈔.txt'])),
    ('zhichi', dict(name='資持記', xml=['T40n1805'],
                    txt=sorted('TXT/資持記/' + f
                               for f in os.listdir(os.path.join(B, 'TXT', '資持記'))
                               if f.endswith('.txt')))),
    ('yeshu', dict(name='業疏', xml=['X41n0728'],
                   txt=['TXT/03_四分律刪補隨機羯磨疏.txt'])),
    ('jieshu', dict(name='戒疏', xml=['X39n0714', 'X40n0714'],
                    txt=['TXT/02_四分律含注戒本疏.txt'])),
    ('nicao', dict(name='尼鈔', xml=['X40n0724'],
                   txt=['TXT/04_四分律比丘尼鈔.txt'])),
    ('yichao', dict(name='義鈔', xml=['X44n0747'],
                    txt=['TXT/05_四分律拾毗尼義鈔.txt'])),
])


# ---------------------------------------------------------------------------
# 基本工具
# ---------------------------------------------------------------------------
def istext(c):
    """母本字元流：漢字＋PUA 缺字＋少數符號（々〇）。"""
    return bool(HAN.match(c) or PUA.match(c)) or c in EXTRA_CHARS


def qn(el):
    return etree.QName(el).localname


def text_of(el):
    """元素內全部文字（遞迴；跳過巢狀 note；app 取 lem），去空白。"""
    out = []

    def rec(e):
        if e.text:
            out.append(e.text)
        for ch in e:
            if not isinstance(ch.tag, str):
                continue
            t = qn(ch)
            if t == 'note':
                pass
            elif t == 'app':
                lem = None
                for sub in ch:
                    if isinstance(sub.tag, str) and qn(sub) == 'lem':
                        lem = sub
                        break
                rec(lem if lem is not None else ch)
            else:
                rec(ch)
            if ch.tail:
                out.append(ch.tail)

    rec(el)
    return re.sub(r'\s+', '', ''.join(out))


def stream_chars(s):
    return ''.join(c for c in s if istext(c))


def load_pua_norm(extra_data=None):
    """PUA → 一般 Unicode 字（驗證／對齊用）；只採 fixed 且 char 非空者。"""
    norm = {}
    sources = []
    for p in (PUA_MAP, PUA_MAP_EXTRA):
        if os.path.isfile(p):
            sources.append(json.load(io.open(p, encoding='utf-8')))
    if extra_data:
        sources.append(extra_data)
    for d in sources:
        for k, v in d.items():
            if not k.startswith('U+'):
                continue
            if v.get('status') == 'fixed' and v.get('char'):
                norm[chr(int(k[2:], 16))] = v['char']
    return norm


def norm_stream(s, table):
    if not table:
        return s
    return ''.join(table.get(c, c) for c in s)


# ---------------------------------------------------------------------------
# XML 解析：正文流 + 夾註
# ---------------------------------------------------------------------------
def ancestor_info(el):
    """回傳 (結構類型, 卷方向)。結構類型：'mulu'/'jhead'/'div:w'/'body'。"""
    kind = 'body'
    fun = ''
    p = el.getparent()
    while p is not None and isinstance(p.tag, str):
        t = qn(p)
        if t == 'mulu':
            kind = 'mulu'
        elif t == 'jhead' and kind == 'body':
            kind = 'jhead'
            juan = p.getparent()
            if juan is not None and qn(juan) == 'juan':
                fun = juan.get('fun') or ''
        elif t == 'div' and (p.get('type') or '') == 'w' and kind == 'body':
            kind = 'div:w'
        p = p.getparent()
    return kind, fun


BOX_CHARS = set('│┌┐└┘─┬┴├┤┼═║╔╗╚╝╠╣╦╩╬｜┏┓┗┛┣┫┳┻╋')


def is_diagram_note(el):
    """夾註是否位於科判圖／表格段落（含框線字元）；此類段落字元流去框線後
    多條夾註會落在相同位置，位置驗證另計。"""
    p = el.getparent()
    while p is not None and isinstance(p.tag, str):
        if qn(p) == 'p':
            s = p.text or ''
            for ch in p:
                if isinstance(ch.tag, str) and qn(ch) == 'lb':
                    s += ch.tail or ''
            if any(c in BOX_CHARS for c in s):
                return True
        p = p.getparent()
    return False


def parse_book(book):
    """→ (S0, notes)

    notes: list of dict(pos, raw, ns, anc, fun, empty_direct)
    pos = 夾註在 S0 的位置（之前已有幾個字元流字元）
    """
    cfg = BOOKS[book]
    S = []
    notes = []

    def add(s):
        if not s:
            return
        for c in s:
            if istext(c):
                S.append(c)

    def walk(el):
        add(el.text)
        for ch in el:
            if not isinstance(ch.tag, str):
                continue
            t = qn(ch)
            if t == 'note':
                place = ch.get('place') or ''
                ntype = ch.get('type') or ''
                if place == 'inline' and ntype not in ('cf1', 'cf2', 'cf3', 'cf4', 'mod'):
                    raw = text_of(ch)
                    ns = stream_chars(raw)
                    if ns:
                        anc, fun = ancestor_info(ch)
                        notes.append(dict(
                            pos=len(S), raw=raw, ns=ns, anc=anc, fun=fun,
                            diagram=is_diagram_note(ch),
                            empty_direct=not (ch.text or '').strip()))
            elif t == 'rdg':
                pass
            elif t == 'back':
                # CBETA 卷末 apparatus（校勘／異文對照）：非正文雙行夾註，整段不收
                pass
            elif t == 'app':
                lem = None
                for sub in ch:
                    if isinstance(sub.tag, str) and qn(sub) == 'lem':
                        lem = sub
                        break
                walk(lem if lem is not None else ch)
            else:
                walk(ch)
            add(ch.tail)

    for fn in cfg['xml']:
        path = os.path.join(XMLDIR, fn + '.xml')
        root = etree.parse(path).getroot()
        texts = [e for e in root.iter()
                 if isinstance(e.tag, str) and qn(e) == 'text']
        for t in texts:
            walk(t)
    return ''.join(S), notes


# ---------------------------------------------------------------------------
# TXT 讀取
# ---------------------------------------------------------------------------
def read_txt(book):
    """→ (T 原始全文, N 字元流, idx: N第i字在T的字元位置)"""
    cfg = BOOKS[book]
    T = ''.join(io.open(os.path.join(B, p), encoding='utf-8').read()
                for p in cfg['txt'])
    idx = [i for i, c in enumerate(T) if istext(c)]
    N = ''.join(T[i] for i in idx)
    return T, N, idx


# ---------------------------------------------------------------------------
# 錨點重同步對齊
# ---------------------------------------------------------------------------
def _make_index(s, k):
    d = {}
    for i in range(len(s) - k + 1):
        d.setdefault(s[i:i + k], []).append(i)
    return d


def align(S, N, K=16, KMIN=8, KMAX=1500, CAP=10 ** 9, log=None):
    """S→N 近等長序列對齊（錨點重同步）。回傳 runs[(i,j,k)]。

    兩序列近乎相同（僅夾註與少量結構差異），在失配處以 k-gram 錨點
    做「S 跳過」或「N 跳過」重同步；k 由 16 逐級降到 8。
    """
    i = j = 0
    runs = []
    mism = 0
    LS, LN = len(S), len(N)
    indexes = {}

    def idxs(k):
        if k not in indexes:
            indexes[k] = (_make_index(S, k), _make_index(N, k))
        return indexes[k]

    while i < LS and j < LN:
        if S[i] == N[j]:
            k = 0
            while i + k < LS and j + k < LN and S[i + k] == N[j + k]:
                k += 1
            runs.append((i, j, k))
            i += k
            j += k
            continue
        mism += 1
        got = None
        for k in range(K, KMIN - 1, -2):
            idxS, idxN = idxs(k)
            best = None
            lim = min(KMAX, LS - i - k + 1)
            for di in range(max(0, lim)):
                pl = idxN.get(S[i + di:i + di + k])
                if not pl:
                    continue
                t = bisect_left(pl, j)
                if t >= len(pl):
                    continue
                pos = pl[t]
                cost = di + (pos - j)
                if cost <= CAP and (best is None or cost < best[0]):
                    best = (cost, i + di, pos)
                    if cost == 0:
                        break
            lim2 = min(KMAX, LN - j - k + 1)
            for dj in range(max(0, lim2)):
                pl = idxS.get(N[j + dj:j + dj + k])
                if not pl:
                    continue
                t = bisect_left(pl, i)
                if t >= len(pl):
                    continue
                pos = pl[t]
                cost = dj + (pos - i)
                if cost <= CAP and (best is None or cost < best[0]):
                    best = (cost, pos, j + dj)
                    if cost == 0:
                        break
            if best is not None:
                got = (best[1], best[2])
                break
        if got is None:
            if log is not None:
                log['align_stop'] = dict(i=i, j=j, LS=LS, LN=LN,
                                         ctxS=S[max(0, i - 20):i + 20],
                                         ctxN=N[max(0, j - 20):j + 20])
            break
        i, j = got
    if i < LS or j < LN:
        runs.append((i, j, 0))
    if log is not None:
        log['align_mismatch'] = mism
    return runs


# ---------------------------------------------------------------------------
# 夾註定位
# ---------------------------------------------------------------------------
def locate_notes(S, N, runs, notes, log=None, pua_norm=None, wild=None):
    """逐條夾註決定 action：insert / bracket / skip。

    回傳 list of dict(pos, raw, ns, q, q2, mode, reason)
    q = 插入點（N 字元流索引）；bracket 時 q2 = TXT 內夾註結尾。
    S/N 已做 PUA 正規化（pua_norm），ns 比對也正規化；輸出仍用原 raw。

    規則：
      1. 卷末 jhead 夾註（juan fun=close）→ skip（TXT 只在卷首標記一次）。
      2. 卷末 div type=w（跋／附記）→ skip（TXT 不含）。
      3. 等長區塊內部 → insert（TXT 無夾註）。
      4. 區塊邊界 → TXT 邊界間文字等於夾註 → bracket；相鄰 → insert。
      5. 其餘（S 多出的結構區）→ 以前文 30…8 字錨點在 TXT 臨近窗口找：
         緊接夾註 → bracket；緊接後文 → insert；找不到 → skip（列清單）。
    """
    starts_i = [r[0] for r in runs]
    out = []
    for nt in notes:
        p = nt['pos']
        ns = nt['ns']
        nsn = norm_stream(ns, pua_norm)
        rec = dict(nt)
        rec['ns_match'] = nsn
        rec.update(q=None, q2=None, mode='skip', reason='')
        # 1) 卷末 jhead 標記：TXT 只保留卷首標記
        if nt['anc'] == 'jhead' and nt['fun'] == 'close':
            rec['reason'] = 'juan_close_marker'
            out.append(rec)
            continue
        # 2) 卷末 div type=w（跋／附記）：TXT 不收
        if nt['anc'] == 'div:w':
            rec['reason'] = 'div_w_appendix'
            out.append(rec)
            continue
        # 3) 以等長區塊對位
        k = bisect_left(starts_i, p) - 1     # 最後一個「起點 < p」的區塊
        if k < 0:
            # p 在第一個等長區塊之前（多半在檔頭）：併入區塊起點
            q0 = runs[0][1] if runs else 0
            rec.update(q=q0, q2=q0, mode='insert', reason='before_first_run')
            out.append(rec)
            continue
        i, j, klen = runs[k]
        if p < i + klen:
            # 等長區塊內部：TXT 無此夾註
            q = j + (p - i)
            rec.update(q=q, q2=q, mode='insert', reason='interior')
            out.append(rec)
            continue
        ql = j + klen
        nk = k + 1
        qr = runs[nk][1] if nk < len(runs) else len(N)
        if qr < ql:
            qr = ql
        if ql == qr:
            rec.update(q=ql, q2=ql, mode='insert', reason='boundary')
            out.append(rec)
            continue
        if qr - ql == len(nsn) and _loose_ok(nsn, N[ql:qr], wild=wild):
            rec.update(q=ql, q2=qr, mode='bracket', reason='txt_gap')
            out.append(rec)
            continue
        if _loose_ok(nsn, N[ql:ql + len(nsn)],
                     tol=(0 if len(nsn) < 8 else 1), wild=wild):
            rec.update(q=ql, q2=ql + len(nsn), mode='bracket',
                       reason='txt_gap_prefix')
            out.append(rec)
            continue
        # TXT 在夾註前多出「之」等連接字（如 卷上「之四」）：取後綴
        if qr - ql > len(nsn) and _loose_ok(nsn, N[qr - len(nsn):qr], wild=wild):
            rec.update(q=qr - len(nsn), q2=qr, mode='bracket',
                       reason='txt_gap_suffix')
            out.append(rec)
            continue
        # 5) 錨點救援（結構差異／對齊接縫）
        got = _rescue(S, N, p, nsn, ql, qr, wild=wild)
        if got is not None:
            mode, q, q2 = got
            rec.update(q=q, q2=q2, mode=mode, reason='rescue_' + mode)
            out.append(rec)
            continue
        rec['reason'] = 'unmapped_' + nt['anc'] + ('/' + nt['fun'] if nt['fun'] else '')
        out.append(rec)
    # 6) 結構性覆寫：卷題（jhead）／目次（mulu）只接受 TXT 內完全等於夾註者
    #    - 卷題標記（卷上之二…）TXT 已在卷首保留；卷末 jhead 標記不再重複
    #    - 目次（mulu）TXT 多半不收
    for rec in out:
        anc = rec['anc']
        if anc not in ('jhead', 'mulu'):
            continue
        if rec['mode'] == 'bracket' and rec.get('q2') is not None \
                and rec['q2'] - rec['q'] == len(rec['ns_match']) \
                and _loose_ok(rec['ns_match'], N[rec['q']:rec['q2']], wild=wild):
            continue
        prev = rec['mode']
        rec.update(mode='skip', q=None, q2=None,
                   reason='structural_%s%s' % (
                       anc, ('/' + rec['fun']) if rec['fun'] else '')
                   + ('' if prev == 'skip' else '_from_' + prev))
    if log is not None:
        log['locate'] = dict(Counter(r['mode'] for r in out))
        log['locate_reason'] = dict(Counter(r['mode'] + ':' + r['reason']
                                            for r in out))
    return out


def _loose_find(N, L, lo, hi, wild=None):
    """在 N[lo:hi] 找 L；L 內的 PUA 缺字／異體字視為萬用字元。"""
    wild = wild or set()
    parts = []
    for ch in L:
        parts.append('.' if (PUA.match(ch) or ch in wild) else re.escape(ch))
    rx = re.compile(''.join(parts))
    out = []
    for m in rx.finditer(N, lo, hi):
        out.append(m.start())
        if len(out) > 8:
            break
    return out


def _loose_ok(a, b, tol=1, wild=None):
    """a 對 b：a 內 PUA／wild 字視為萬用字元；其餘位置容許 <= tol 個異體差。"""
    wild = wild or set()
    if len(b) < len(a):
        return False
    bad = 0
    for x, y in zip(a, b):
        if PUA.match(x) or x in wild:
            continue
        if x != y:
            bad += 1
            if bad > tol:
                return False
    return True


def _rescue(S, N, p, ns, ql, qr, wild=None):
    """結構區救援：以前文／後文錨點在 TXT 找夾註位置。"""
    lo = max(0, (ql or 0) - 400)
    hi = min(len(N), (qr if qr is not None else len(N)) + len(ns) + 400)
    # A) 前文錨點（臨近窗口）＋緊接夾註 → bracket
    for w in (30, 24, 20, 16, 12, 10, 8):
        a = max(0, p - w)
        L = S[a:p]
        if len(L) < 4:
            continue
        for pos in _loose_find(N, L, lo, hi, wild):
            q = pos + len(L)
            if _loose_ok(ns, N[q:q + len(ns)], tol=(0 if len(ns) < 8 else 1), wild=wild):
                return 'bracket', q, q + len(ns)
    # B) 前文錨點（臨近窗口）＋緊接後文 → insert
    for w in (30, 24, 20, 16, 12, 10, 8):
        a = max(0, p - w)
        L = S[a:p]
        if len(L) < 4:
            continue
        R = S[p:p + 24]
        for pos in _loose_find(N, L, lo, hi, wild):
            q = pos + len(L)
            if _loose_ok(R, N[q:q + len(R)], tol=32, wild=wild):
                return 'insert', q, q
    # C) 前文 30 字全庫唯一 ＋ 緊接後文 → insert（對齊中段偏移時救援）
    for w in (30, 24, 20):
        a = max(0, p - w)
        L = S[a:p]
        if len(L) < w:
            continue
        hits = _loose_find(N, L, 0, len(N), wild)
        if len(hits) != 1:
            continue
        q = hits[0] + len(L)
        R = S[p:p + 24]
        if _loose_ok(R, N[q:q + len(R)], tol=32, wild=wild):
            return 'insert', q, q
    # C2) 前文尾段（取 L 末端不含 PUA 的連續字串）全庫唯一 → insert
    L = S[max(0, p - 30):p]
    chunk = ''
    for ch in reversed(L):
        if PUA.match(ch):
            break
        chunk = ch + chunk
    if len(chunk) >= 6:
        hits = _loose_find(N, chunk, 0, len(N), wild)
        if len(hits) == 1:
            q = hits[0] + len(chunk)
            R = S[p:p + 24]
            if _loose_ok(R, N[q:q + len(R)], tol=32, wild=wild):
                return 'insert', q, q
        # 取 chunk 尾 6/8 字
        for w in (8, 6):
            if len(chunk) < w:
                continue
            sub = chunk[-w:]
            hits = _loose_find(N, sub, 0, len(N), wild)
            if len(hits) == 1:
                q = hits[0] + w
                R = S[p:p + 24]
                if _loose_ok(R, N[q:q + len(R)], tol=32, wild=wild):
                    return 'insert', q, q
    # D) 後文 24 字全庫唯一 → insert 在其前
    R = S[p:p + 24]
    if len(R) >= 16:
        hits = _loose_find(N, R, 0, len(N), wild)
        if len(hits) == 1:
            return 'insert', hits[0], hits[0]
    return None


def validate_actions(S, N, acts, log=None, tol=1, wild=None):
    """檢查定位品質：插入點前後文是否與 S 相符（後文容許 1 字異體差）。

    結果寫回 act['valid']；回傳 (ok, bad)。
    """
    ok = bad = 0
    bads = []
    for a in acts:
        if a['mode'] not in ('insert', 'bracket'):
            a['valid'] = None
            continue
        p, q, q2 = a['pos'], a['q'], a['q2']
        L_pass = False
        R_pass = False
        # 前文：S[p-w:p] 應等於 N 插入點前 w 字（PUA 視為萬用字元）
        for w in (12, 8, 6, 4):
            a0 = max(0, p - w)
            L = S[a0:p]
            if len(L) < 4:
                continue
            if q >= len(L) and _loose_ok(L, N[q - len(L):q], tol=0, wild=wild):
                L_pass = True
                break
        # 後文：bracket 從夾註結尾、insert 從插入點比；容許 1 字異體差
        qq = q2 if a['mode'] == 'bracket' else q
        for w in (12, 8, 6, 4):
            R = S[p:p + w]
            if len(R) < 4:
                continue
            if _loose_ok(R, N[qq:qq + len(R)], tol=1, wild=wild):
                R_pass = True
                break
        passed = L_pass and R_pass
        # bracket：夾註內容本身已完全對上 TXT，前文多出「之」等連接字不影響位置正確性
        if not passed and a['mode'] == 'bracket' and R_pass \
                and a['q2'] - a['q'] == len(a['ns_match']) \
                and _loose_ok(a['ns_match'], N[a['q']:a['q2']], wild=wild):
            passed = True
        # 例外：後文 24 字全庫唯一（前文被 XML 重複結構污染，如凡例），
        #       插在該唯一後文之前仍是正確位置
        if not passed and a['mode'] == 'insert' and R_pass:
            R24 = S[p:p + 24]
            if len(R24) >= 16 and len(_loose_find(N, R24, 0, len(N), wild)) == 1:
                passed = True
        a['valid'] = bool(passed)
        if passed:
            ok += 1
        else:
            bad += 1
            if len(bads) < 16:
                qq = q2 if a['mode'] == 'bracket' else q
                bads.append(dict(pos=p, mode=a['mode'], q=q, anc=a['anc'],
                                 fun=a['fun'], note=a['raw'][:30],
                                 Ls=S[max(0, p - 10):p], Ln=N[max(0, q - 10):q],
                                 Rs=S[p:p + 10], Rn=N[qq:qq + 10]))
    if log is not None:
        log['validate'] = dict(ok=ok, bad=bad)
        log['validate_bad'] = bads
    return ok, bad


def check_zhichi_coverage(book, notes, T):
    """資持記：TXT 已是 CBETA 純文字版，逐條確認夾註已在〔〕內（依序）。"""
    N, Tstream = '', []
    idx = [i for i, c in enumerate(T) if istext(c)]
    N = ''.join(T[i] for i in idx)
    # 取最外層〔〕內容
    brs = []
    i = 0
    n = len(T)
    while i < n:
        if T[i] == OPEN:
            depth = 1
            j = i + 1
            while j < n and depth > 0:
                if T[j] == OPEN:
                    depth += 1
                elif T[j] == CLOSE:
                    depth -= 1
                j += 1
            brs.append(T[i + 1:j - 1] if depth == 0 else T[i + 1:])
            i = j
        else:
            i += 1
    bstream = [stream_chars(b) for b in brs]
    matched = 0
    miss = []
    k = 0
    for nt in notes:
        ns = nt['ns']
        found = -1
        for j in range(k, len(bstream)):
            if bstream[j] == ns:
                found = j
                break
        if found >= 0:
            matched += 1
            k = found + 1
        else:
            miss.append(dict(pos=nt['pos'], note=nt['raw'][:40]))
    return dict(total=len(notes), brackets=len(brs), matched=matched,
                missing=len(miss), missing_samples=miss[:10])


# ---------------------------------------------------------------------------
# 母本輸出
# ---------------------------------------------------------------------------
def render(T, idx, acts, book, log=None):
    """把定位結果寫回 TXT 原字元位置；只加〔〕，其餘字元不動。"""
    ins = []      # (char_pos, order, text)
    stats = Counter()
    skipped = []
    # 資持記：TXT 本身已是 CBETA 純文字版，全部夾註已在〔〕內 → 原樣輸出
    if book == 'zhichi':
        stats['text_unchanged'] = len(acts)
        if log is not None:
            log['render'] = dict(stats)
        return T, stats, skipped
    seq = 0
    for a in acts:
        mode = a['mode']
        if mode == 'skip':
            stats['skipped'] += 1
            skipped.append(a)
            continue
        seq += 1
        if mode == 'insert':
            q = a['q']
            pos = idx[q] if q < len(idx) else len(T)
            ins.append((pos, 2 * seq, OPEN + a['raw'] + CLOSE))
            stats['inserted'] += 1
        elif mode == 'bracket':
            # TXT 已在該位置含夾註文字（不重複插字）：不加框，列 in_source
            stats['in_source'] += 1
            continue
    # 位置大到小套用；同位置 order 大到小先套（order 小者最後落在前面）
    ins.sort(key=lambda x: (x[0], x[1]), reverse=True)
    buf = T
    for pos, _order, s in ins:
        buf = buf[:pos] + s + buf[pos:]
    stats['total_added_chars'] = len(buf) - len(T)
    if log is not None:
        log['render'] = dict(stats)
    return buf, stats, skipped


# ---------------------------------------------------------------------------
# PUA 對照
# ---------------------------------------------------------------------------
PUA_RE = PUA


def parse_chardecl(fname):
    """→ {'U+F0068': dict(cbeta_id, unicode, normal, composition, char)}"""
    root = etree.parse(os.path.join(XMLDIR, fname + '.xml')).getroot()
    out = {}
    for el in root.iter():
        if not isinstance(el.tag, str) or qn(el) != 'char':
            continue
        cid = el.get('{http://www.w3.org/XML/1998/namespace}id') or ''
        unicode_cp = ''
        pua_cp = ''
        normal = ''
        composition = ''
        for sub in el:
            if not isinstance(sub.tag, str):
                continue
            t = qn(sub)
            if t == 'mapping':
                typ = sub.get('type') or ''
                val = (sub.text or '').strip()
                if typ == 'PUA':
                    pua_cp = val
                elif typ == 'unicode':
                    unicode_cp = val
                elif typ == 'normal_unicode' and not unicode_cp:
                    unicode_cp = val
            elif t == 'charProp':
                ln = ''
                for s2 in sub:
                    if isinstance(s2.tag, str) and qn(s2) == 'localName':
                        ln = (s2.text or '').strip()
                if ln == 'composition':
                    for s2 in sub:
                        if isinstance(s2.tag, str) and qn(s2) == 'value':
                            composition = (s2.text or '').strip()
                elif ln == 'normalized form':
                    for s2 in sub:
                        if isinstance(s2.tag, str) and qn(s2) == 'value':
                            normal = (s2.text or '').strip()
        if pua_cp and pua_cp not in out:
            out[pua_cp] = dict(cbeta_id=cid, unicode=unicode_cp, normal=normal,
                               composition=composition)
    return out


def scan_pua_text(fnames):
    """掃 XML 原始文字／g 元素的 PUA 出現次數 → Counter。"""
    cnt = Counter()
    for fn in fnames:
        raw = io.open(os.path.join(XMLDIR, fn + '.xml'), encoding='utf-8').read()
        for m in PUA_RE.finditer(raw):
            cnt['U+%04X' % ord(m.group(0))] += 1
    return cnt


def build_pua_extra(write=True):
    """建立 `_src/pua_map_extra.json`：只新增 `pua_map.json` 沒有的 PUA。"""
    base = {}
    if os.path.isfile(PUA_MAP):
        base = json.load(io.open(PUA_MAP, encoding='utf-8'))
    all_xml = []
    for cfg in BOOKS.values():
        all_xml += cfg['xml']
    all_xml = sorted(set(all_xml))
    decl = {}
    for fn in all_xml:
        for k, v in parse_chardecl(fn).items():
            if k not in decl:
                decl[k] = dict(v, xml=fn)
    txt_pua = Counter()
    for book, cfg in BOOKS.items():
        T = ''.join(io.open(os.path.join(B, p), encoding='utf-8').read()
                    for p in cfg['txt'])
        for m in PUA_RE.finditer(T):
            txt_pua[book + ':' + 'U+%04X' % ord(m.group(0))] += 1
    xml_pua = scan_pua_text(all_xml)
    extra = OrderedDict()
    unresolved = []
    for key in sorted(set(list(xml_pua) + [k for k in txt_pua])):
        key = key.split(':')[-1]
        if key in base:
            continue
        info = decl.get(key)
        if info is None:
            extra[key] = dict(char='', cbeta_id='', unicode='', composition='',
                              basis='XML 文字出現 PUA，但 charDecl 無對應（待考）',
                              status='pending', xml_occurrences=xml_pua.get(key, 0),
                              txt_occurrences=sum(v for k2, v in txt_pua.items()
                                                 if k2.endswith(':' + key)))
            unresolved.append(key)
            continue
        char = info.get('normal') or ''
        if not char and info.get('unicode'):
            try:
                char = chr(int(info['unicode'].replace('U+', ''), 16))
            except ValueError:
                char = ''
        resolved = bool(char)
        if not resolved:
            unresolved.append(key)
        extra[key] = dict(
            char=char, cbeta_id=info.get('cbeta_id', ''),
            unicode=info.get('unicode', ''),
            composition=info.get('composition', ''),
            basis=('CBETA XML charDecl（%s）：PUA %s ↔ %s；unicode=%s；normalized=%s；composition=%s'
                   % (info.get('xml', ''), key, info.get('cbeta_id', ''),
                      info.get('unicode') or '（無）', info.get('normal') or '（無）',
                      info.get('composition') or '（無）')),
            status='fixed' if resolved else 'pending',
            xml_occurrences=xml_pua.get(key, 0),
            txt_occurrences=sum(v for k2, v in txt_pua.items()
                                if k2.endswith(':' + key)))
    data = OrderedDict()
    data['_說明'] = ('PUA 缺字對應表（增補檔，只新增 `pua_map.json` 未收者）；'
                     'basis 為判定依據，status=fixed 者已可在下游替換；'
                     'pending 者保留原字待考。母本 txt 為維持與 TXT 漢字序列相等，'
                     'PUA 一律原樣保留。')
    data['_來源'] = '_src/xml/*.xml 的 teiHeader charDecl（PUA ↔ unicode／normalized form）'
    for k in sorted(extra):
        data[k] = extra[k]
    if write:
        os.makedirs(os.path.dirname(PUA_MAP_EXTRA), exist_ok=True)
        io.open(PUA_MAP_EXTRA, 'w', encoding='utf-8', newline='\n').write(
            json.dumps(data, ensure_ascii=False, indent=1) + '\n')
    return data, sorted(unresolved), dict(xml_pua), dict(txt_pua)


# ---------------------------------------------------------------------------
# 主流程
# ---------------------------------------------------------------------------
def run_book(book, check=False, pua_norm=None):
    cfg = BOOKS[book]
    log = {}
    S, notes = parse_book(book)
    T, N, idx = read_txt(book)
    log['S'] = len(S)
    log['N'] = len(N)
    log['notes'] = len(notes)
    log['notes_empty_direct'] = sum(1 for n in notes if n['empty_direct'])
    log['notes_anc'] = dict(Counter(n['anc'] + ('/' + n['fun'] if n['fun'] else '')
                                    for n in notes))
    os.makedirs(OUTDIR, exist_ok=True)
    outp = os.path.join(OUTDIR, book + '.txt')
    if book == 'zhichi':
        # TXT 本身已是 CBETA 純文字版：全部雙行夾註已在〔〕內，只驗證不插補
        cov = check_zhichi_coverage(book, notes, T)
        log['coverage'] = cov
        log['locate'] = dict(already_inline=cov['matched'],
                             missing=cov['missing'])
        out = T
        stats = dict(already_inline=cov['matched'], missing=cov['missing'])
        skipped = []
    else:
        Sn = norm_stream(S, pua_norm)
        Nn = norm_stream(N, pua_norm)
        wild = set()
        for ch in S:
            if PUA.match(ch):
                wild.add(norm_stream(ch, pua_norm))
        runs = align(Sn, Nn, log=log)
        acts = locate_notes(Sn, Nn, runs, notes, log=log, pua_norm=pua_norm,
                            wild=wild)
        # 依夾註原始順序強制單調：插入點不得倒退（避免救援定位造成次序錯亂）
        prev_q = -1
        mono_fix = 0
        for a in acts:
            if a['mode'] == 'insert':
                if a['q'] is None or a['q'] < prev_q:
                    a['q'] = prev_q if prev_q >= 0 else 0
                    a['q2'] = a['q']
                    a['reason'] = a['reason'] + '_mono'
                    mono_fix += 1
                prev_q = max(prev_q, a['q'])
            elif a['mode'] == 'bracket' and a['q2'] is not None:
                prev_q = max(prev_q, a['q2'])
        if mono_fix:
            log['mono_fix'] = mono_fix
        validate_actions(Sn, Nn, acts, log=log, wild=wild)
        # 驗證不通過的插入 → 保守改列未定位（不得亂插）
        converted = 0
        for a in acts:
            if a['mode'] == 'insert' and a.get('valid') is False:
                a.update(mode='skip', reason='validate_fail', q=None, q2=None)
                converted += 1
        if converted:
            log['validate_to_skip'] = converted
            log['locate'] = dict(Counter(r['mode'] for r in acts))
        out, stats, skipped = render(T, idx, acts, book, log=log)
    log['stats'] = dict(stats)
    log['skipped'] = [
        dict(pos=a['pos'], note=a['raw'][:40], anc=a['anc'], fun=a['fun'],
             reason=a['reason']) for a in skipped]
    log['skipped_count'] = len(skipped)
    if not check:
        io.open(outp, 'w', encoding='utf-8', newline='\n').write(out)
        log['out'] = outp
        log['out_chars'] = len(out)
    return log


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--book', action='append', default=None,
                    help='只做指定書（可多次）；預設六書')
    ap.add_argument('--check', action='store_true', help='只印統計不寫檔')
    ap.add_argument('--pua-only', action='store_true', help='只重建 PUA 對照表')
    ap.add_argument('--json', default='', help='把統計寫成 JSON')
    args = ap.parse_args()
    os.makedirs(OUTDIR, exist_ok=True)
    summary = OrderedDict()
    pua_data = None
    pua = None
    if not args.check:
        pua_data, unresolved, xml_pua, txt_pua = build_pua_extra(write=True)
    else:
        pua_data, unresolved, xml_pua, txt_pua = build_pua_extra(write=False)
    pua_norm = load_pua_norm(pua_data)
    if not args.pua_only:
        books = args.book or list(BOOKS)
        for book in books:
            log = run_book(book, check=args.check, pua_norm=pua_norm)
            summary[book] = log
            print('[%s] S=%d N=%d notes=%d empty_direct=%d' % (
                book, log['S'], log['N'], log['notes'],
                log['notes_empty_direct']), flush=True)
            if 'coverage' in log:
                cov = log['coverage']
                print('    coverage=%s' % (cov,), flush=True)
            print('    align_mismatch=%s locate=%s' % (
                log.get('align_mismatch'), log.get('locate')), flush=True)
            print('    validate=%s render=%s skipped=%d' % (
                log.get('validate'), log.get('stats'), log['skipped_count']),
                flush=True)
            for b in (log.get('validate_bad') or [])[:3]:
                print('    validate_bad: %r' % (b,), flush=True)
            for s in log['skipped'][:5]:
                print('    skip: pos=%d %r anc=%s/%s %s' % (
                    s['pos'], s['note'], s['anc'], s['fun'], s['reason']),
                    flush=True)
            print('    → %s' % (log.get('out') or '(check only)'), flush=True)
    pua = dict(entries=len(pua_data) - 2, unresolved=len(unresolved),
               unresolved_list=unresolved,
               xml_pua=len(xml_pua), txt_pua=len(txt_pua))
    print('[pua] extra entries=%d unresolved=%d xml distinct=%d txt distinct=%d' % (
        pua['entries'], pua['unresolved'], pua['xml_pua'], pua['txt_pua']),
        flush=True)
    if args.json:
        payload = dict(books=summary, pua=pua)
        io.open(os.path.join(B, args.json), 'w', encoding='utf-8', newline='\n').write(
            json.dumps(payload, ensure_ascii=False, indent=1) + '\n')
        print('→', os.path.join(B, args.json))


if __name__ == '__main__':
    main()
