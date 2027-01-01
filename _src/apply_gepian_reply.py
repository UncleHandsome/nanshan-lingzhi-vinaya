# -*- coding: utf-8 -*-
"""各篇txt（合編／單書）審閱回覆 → 定稿 標準套用器（2026-12-11 建立）。

回覆格式（現行提示詞）：
    ## 代號
    【原文】修正後的完整原文(無修正輸出"無修正")
    【白話】修正後的完整白話(無修正輸出"無修正")
（舊批格式：`【原文】`／`【白話】`＋`**補註**`／`以下僅列出…` 亦可解析，補註與分析段一律剝除。）

規則：
- 代號在 `--book` 對應的定稿 jsonl 找 row（`hebian` = xingshichao + zhichi，兩書 key 不重疊）。
- 【原文】/【白話】為「無修正」或空白 → 該欄不動。
- 【原文】無子標籤＝整段替換；有子標籤（鈔文/記文/註文/律文…）＝依 segments label＋順序替換；
  多段 row 用原分段切回（換行優先、difflib 備援）。
- 【白話】同法切回各 segment；row.translation = join(seg.translation)。
- 同步 source / display_source / translation / segments；不動 key、label、vol、chunk、
  raw_start/raw_end、note、revised 等。
- 自動處理回覆異常（皆寫入報告）：
  * 模型漏標的代號標頭（裸代號、`v## 726` 等）補回
  * 重複代號 → 依檔案順序套用、後者覆蓋（內容不同者列警告）
  * 區塊內夾帶的「經…核對／以下依指定格式／問題查核」分析段、譯文末尾 blockquote 補註、
    格式殘留（`### 【記文】白話`、`**【記文】**` 等）一律剝除，不進定稿
  * 回覆把「篇題」併進正文（如 xf4 #846）→ 若該篇題已有獨立 row，剝除重複的篇題
- 備份：`定稿/_舊_<book>_before_<tag>_<YYYYMMDD>.jsonl`（已存在則中止，避免覆蓋）。

用法：
  python -X utf8 _src/apply_gepian_reply.py --reply 各篇txt_合併_20261203/xf5.txt --book hebian
  python -X utf8 _src/apply_gepian_reply.py --reply ... --book hebian --apply
  python -X utf8 _src/apply_gepian_reply.py --reply ... --book hebian --apply --tag xf5
  # 其他書：--book yeshu|jieshu|nicao|yichao|xingshichao|zhichi|beilan
"""
import argparse
import copy
import datetime
import difflib
import hashlib
import io
import json
import os
import re
import shutil
import sys

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GEPIAN = os.path.join(B, '各篇txt_合併_20261203')
OUTDIR = os.path.join(B, '_apply_log')
BOOKSETS = {
    'hebian': ('xingshichao', 'zhichi'),
    'xingshichao': ('xingshichao',),
    'zhichi': ('zhichi',),
    'yeshu': ('yeshu',),
    'jieshu': ('jieshu',),
    'nicao': ('nicao',),
    'yichao': ('yichao',),
    'beilan': ('beilan',),
    't1895': ('t1895',),
}
PATHS = {b: os.path.join(B, '定稿', b + '.jsonl') for b in
         ('xingshichao', 'zhichi', 'yeshu', 'jieshu', 'nicao', 'yichao', 'beilan', 't1895')}

SENT_END = set('。！？」』…')
CJK = re.compile(r'[\u4e00-\u9fff\uf900-\ufaff\u3400-\u4dbf]')
HAN_RE = re.compile(r'[\u4e00-\u9fff]')


def han(s):
    return ''.join(HAN_RE.findall(s or ''))


def load_jsonl(path):
    with io.open(path, encoding='utf-8') as f:
        return [json.loads(l) for l in f if l.strip()]


def dump_jsonl(path, rows):
    tmp = path + '.tmp'
    with io.open(tmp, 'w', encoding='utf-8', newline='\n') as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + '\n')
    os.replace(tmp, path)


def sha256(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


# ---------------------------------------------------------------- parsing
CODE_TOKEN = re.compile(r'^[A-Za-z0-9][A-Za-z0-9\-]*$')


def normalize_headers(txt, rowmap):
    """把模型漏掉的內嵌代號行（裸代號、`v## 726` 等）補回 `## 代號`。"""
    lines = txt.split('\n')
    out = []
    added = []
    for idx, ln in enumerate(lines):
        s = ln.strip()
        if s.startswith('#'):
            m = re.match(r'^#+\s*(\S+)$', s)
            if m and m.group(1) in rowmap and s != '## ' + m.group(1):
                out.append('## ' + m.group(1))
                added.append((s, m.group(1)))
                continue
        else:
            # 變形標頭（如模型誤植 `v## 726`）
            m = re.match(r'^[A-Za-z]?#{1,3}\s*(\S+)$', s)
            if m and m.group(1) in rowmap:
                out.append('## ' + m.group(1))
                added.append((s, m.group(1)))
                continue
        if CODE_TOKEN.match(s) and s in rowmap:
            j = idx + 1
            while j < len(lines) and not lines[j].strip():
                j += 1
            if j < len(lines) and lines[j].strip().startswith('【原文】'):
                out.append('## ' + s)
                added.append(('bare', s))
                continue
        out.append(ln)
    return '\n'.join(out), added


def parse_blocks(path, rowmap):
    txt = io.open(path, encoding='utf-8-sig').read()
    txt, added = normalize_headers(txt, rowmap)
    parts = re.split(r'(?m)^##\s+(\S+)\s*$', txt)
    codes, bodies = parts[1::2], parts[2::2]
    blocks = []
    for code, body in zip(codes, bodies):
        secs = []
        cur = None
        for ln in body.split('\n'):
            m = re.match(r'^【(原文|白話)】\s*(.*)$', ln)
            if m:
                if cur is not None:
                    secs.append(cur)
                cur = {'kind': m.group(1), 'lines': [m.group(2)] if m.group(2).strip() else []}
            else:
                if cur is not None:
                    cur['lines'].append(ln)
        if cur is not None:
            secs.append(cur)
        out = []
        for sec in secs:
            out.append({'kind': sec['kind'], 'text': '\n'.join(sec['lines']).strip('\n')})
        blocks.append({'code': code, 'secs': out})
    return blocks, added


def split_items(text):
    """把一段文字依行首【鈔文】/【記文】… 拆成 items（label, text）。"""
    parts2 = re.split(r'(?m)^\*{0,2}【(鈔文|記文|註文|律文|疏文|序文|說明)】\*{0,2}\s*', text)
    items = []
    if len(parts2) == 1:
        if text.strip():
            items.append({'label': None, 'text': text.strip('\n').strip()})
    else:
        leftover = parts2[0].strip()
        if leftover:
            items.append({'label': '_PRE', 'text': leftover})
        for i in range(1, len(parts2), 2):
            # 保留行首全形空白（圖表縮排），只去半形空白與尾端空白
            items.append({'label': parts2[i], 'text': parts2[i + 1].strip('\n').lstrip(' \t').rstrip()})
    return items


# ---------------------------------------------------------------- cleanup
NOTE_RE = re.compile(
    r'(?m)^\s*>?\s*\*\*【(查考補充|義理補充|母本／疏記補充|母本考釋|母本與疏記查考|南山義理補充[^】]*|校按|譯註|母本補充說明|母本補充)】\*\*')
META_RE = re.compile(r'(?m)^以下(?:僅列出|為反覆核對)[^\n]*\n?')
HR_RE = re.compile(r'(?m)^\s*-{3,}\s*$')
HEAD_RE = re.compile(r'^(?:###\s*【[^】]{1,10}】\s*白話|【[^】]{1,10}】\s*白話|\*\*【[^】]{1,10}】\*\*)[ \t]*\n*')
NOMOD = re.compile(r'^無修正[。.]?\s*$')
# 回覆中夾帶的「查核說明／分析」段（模型在區塊內附上的審閱報告）；只切這些明確開頭
TAIL_RE = re.compile(
    r'(?m)^(?:-{3,}\s*$|###\s*(?:問題查核|查核說明|說明)|'
    r'經(?:逐字核對|逐字比對|逐條比對|逐條核對|反覆核對|比對|核對)|'
    r'以下依指定格式|\*\*總體核對說明[：:]?|總體核對說明[：:]?)')
# 模型自加在譯文末尾的引述式補註（blockquote）：一律切掉（本專案不保留補註）
NOTE_BQ_RE = re.compile(r'(?m)^>\s*\*\*[^\n]{0,16}(?:譯按|譯註|校注|校註|校按|名詞補充|母本補充|母本考釋|查考補充|補註|註釋|按語|按(?=\*\*|：|。|】))')


def cut_tail(text, log, code, kind):
    """切掉區塊內夾帶的審閱分析段／末尾補註。"""
    m = NOTE_BQ_RE.search(text)
    if m:
        log.append(('CUT_NOTE', code, kind, len(text) - m.start(),
                    text[m.start():m.start() + 40].replace('\n', ' ')))
        text = text[:m.start()].rstrip()
    m = TAIL_RE.search(text)
    if not m:
        return text
    removed = text[m.start():]
    log.append(('CUT_TAIL', code, kind, len(removed), removed.strip()[:50]))
    return text[:m.start()].rstrip()


# 回覆體例正規化：譯者偶用（註：）等按語變體，入庫前統一為守門體例（按：）
STYLE_NORM = [
    ('（（按：', '（按：'),
    ('〔校按：', '（按：'),
    ('〔按：', '（按：'),
    ('【按：', '（按：'),
    ('（註：', '（按：'),
    ('（注：', '（按：'),
    ('（原注：', '（原註：'),
]

# 圖表白話：譯者若以半形空白逐欄縮排（把框線字元當 1 欄寬），在 NSimSun 下框線字元寬 2，
# 會整體錯位；入庫前改排成實際欄寬（全形=2、半形=1），與原文圖表一致。
BOXCH = '┌┐└┘│├┤┬┴┼─'
_ASCII_TREE_RE = re.compile(r'^[ ]*[│├└┌┬┤┴┼]')
_BOX_PREFIX_RE = re.compile(r'^[ ' + BOXCH + r']+')


def norm_chart_indent(t):
    lines = (t or '').split('\n')
    if not any(_ASCII_TREE_RE.match(ln) for ln in lines):
        return t
    out = []
    for ln in lines:
        m = _BOX_PREFIX_RE.match(ln)
        if not m:
            out.append(ln)
            continue
        prefix, rest = m.group(0), ln[m.end():]
        if '\u3000' in prefix:
            out.append(ln)
            continue
        if not any(c in BOXCH for c in prefix):
            n = len(prefix)
            out.append('\u3000' * (n // 2) + ' ' * (n % 2) + rest)
            continue
        res, col, p, pend = [], 0, 0, 0
        for ch in prefix:
            if ch == ' ':
                pend += 1
                p += 1
            else:
                need = p - col
                if need > 0:
                    res.append('\u3000' * (need // 2) + ' ' * (need % 2))
                    col += need
                res.append(ch)
                col += 2
                p += 1
                pend = 0
        if pend:
            need = p - col
            if need > 0:
                res.append('\u3000' * (need // 2) + ' ' * (need % 2))
            else:
                res.append(' ')
        out.append(''.join(res) + rest)
    return '\n'.join(out)


def strip_md(t):
    """移除譯文殘留的 Markdown：圍籬 ```、粗體 **、行首 '- ' 條列改「・」（與全書體例一致）。"""
    t = re.sub(r'(?m)^\s*```[^\n]*\n?', '', t or '')
    t = t.replace('**', '')
    t = re.sub(r'(?m)^(\s*)- ', r'\1・', t)
    return t


def clean_body(text, log, code, kind):
    # 只去半形空白與尾端空白：行首全形空白是圖表縮排，不得剝除
    t = text.strip('\n').lstrip(' \t').rstrip()
    m = HEAD_RE.match(t)
    if m:
        log.append(('CLEAN_HEAD', code, kind, m.group(0).strip()))
        t = t[m.end():]
    m = NOTE_RE.search(t)
    if m:
        log.append(('DROP_NOTE', code, kind, m.group(1), len(t) - m.start()))
        t = t[:m.start()].rstrip()
    m2 = META_RE.search(t)
    if m2:
        log.append(('DROP_META', code, kind, m2.group(0).strip()[:60]))
        t = META_RE.sub('', t).rstrip()
    if HR_RE.search(t):
        log.append(('DROP_HR', code, kind))
        t = HR_RE.sub('', t).rstrip()
    for a, b in STYLE_NORM:
        if a in t:
            log.append(('STYLE_NORM', code, kind, a, b, t.count(a)))
            t = t.replace(a, b)
    t2 = strip_md(t)
    if t2 != t:
        log.append(('MD_STRIP', code, kind))
        t = t2
    t3 = norm_chart_indent(t)
    if t3 != t:
        log.append(('CHART_INDENT', code, kind))
        t = t3
    return t.rstrip()


# ---------------------------------------------------------------- split
def split_at_newlines(new, ns):
    if ns <= 1:
        return [new]
    cuts, i = [], 0
    while True:
        j = new.find('\n\n', i)
        if j < 0:
            break
        cuts.append(j + 2)
        i = j + 2
    if len(cuts) != ns - 1:
        return None
    out, start = [], 0
    for c in cuts:
        out.append(new[start:c])
        start = c
    out.append(new[start:])
    assert ''.join(out) == new
    return out


def map_boundaries(old, new, bounds):
    sm = difflib.SequenceMatcher(None, old, new, autojunk=False)
    ops = sm.get_opcodes()
    res = []
    for p in bounds:
        got = None
        for tag, i1, i2, j1, j2 in ops:
            if i1 <= p <= i2:
                if tag == 'equal':
                    got = j1 + (p - i1)
                elif i2 == i1:
                    got = j1
                else:
                    got = j1 + int(round((p - i1) * (j2 - j1) / float(i2 - i1)))
                break
        if got is None:
            got = len(new)
        res.append(got)
    res[0] = 0
    res[-1] = len(new)
    return res


def snap_cut(new, near, lo, hi):
    best = None
    for p in range(max(1, lo), min(len(new) - 1, hi) + 1):
        if new[p - 1] in SENT_END:
            d = abs(p - near)
            if best is None or d < best[0]:
                best = (d, p)
    return best[1] if best else near


def split_fallback(old_pieces, new, ns, log, label):
    old_text = ''.join(old_pieces)
    if not old_text.strip():
        return None
    old_bounds, acc = [0], 0
    for p in old_pieces:
        acc += len(p)
        old_bounds.append(acc)
    mapped = map_boundaries(old_text, new, old_bounds)
    cuts, prev = [], 0
    for k in range(1, ns):
        m = mapped[k]
        win = max(12, min(60, len(new) // (ns * 2) if ns else 40))
        c = snap_cut(new, m, max(prev + 1, m - win), min(len(new) - 1, m + win))
        while c < len(new) and new[c] == '\n':
            c += 1
        if c <= prev or c >= len(new):
            c = max(prev + 1, min(m, len(new) - 1))
        if c <= prev:
            return None
        cuts.append(c)
        prev = c
    cuts.append(len(new))
    out, start = [], 0
    for c in cuts:
        out.append(new[start:c])
        start = c
    assert ''.join(out) == new
    log.append(('SPLIT_FALLBACK', label, ns, [len(x) for x in out]))
    return out


def split_text(old_pieces, new, ns, log, label):
    if ns == 1:
        return [new]
    pieces = split_at_newlines(new, ns)
    if pieces is not None:
        log.append(('SPLIT_PARA', label, ns, [len(x) for x in pieces]))
        return pieces
    return split_fallback(old_pieces, new, ns, log, label)


# ---------------------------------------------------------------- 篇題重複防護
# 回覆有時把「○○篇第N」併進正文開頭，但定稿已有獨立的篇題 row（如 xf4 #846）；
# 若該篇題已存在，剝除重複的前置篇題，避免網站出現兩個篇題、錨點被搶走。
TITLE_HEAD_RE = re.compile(
    r'^([^\n（(〔]{2,30}篇第[一二三四五六七八九十]+)\s*(?=$|\n|（|\(|〔)')


def strip_dup_title(text, title_set, row, warnings, code):
    """→ (新文字, 被剝除的篇題或 None)"""
    m = TITLE_HEAD_RE.match((text or '').lstrip())
    if not m:
        return text, None
    pref = m.group(1).strip()
    if pref not in title_set:
        return text, None
    if (row.get('source') or '').strip().startswith(pref):
        return text, None
    warnings.append('%s 原文開頭多出既有篇題「%s」，已剝除' % (code, pref))
    return text.lstrip()[m.end():].lstrip('\n'), pref


def strip_tr_title(text, pref, warnings, code):
    if not pref or not text:
        return text
    first, _sep, rest = text.partition('\n')
    if han(first) == han(pref):
        warnings.append('%s 白話開頭多出既有篇題「%s」，已剝除' % (code, pref))
        return rest.lstrip('\n')
    return text


# ---------------------------------------------------------------- run
def run(reply_path, books=('xingshichao', 'zhichi'), apply=False,
        tag=None, out_dir=None, quiet=False):
    """回傳 dict(ok, touched, errors, warnings, report_path, ...)；errors 非空時不寫檔。"""
    books = tuple(books)
    reply_path = os.path.abspath(reply_path)
    tag = tag or os.path.splitext(os.path.basename(reply_path))[0]
    stamp = datetime.datetime.now().strftime('%Y%m%d')
    out_dir = out_dir or os.path.join(OUTDIR, '%s_%s' % (tag, datetime.datetime.now().strftime('%Y%m%d_%H%M%S')))
    os.makedirs(out_dir, exist_ok=True)

    rows = {b: load_jsonl(PATHS[b]) for b in books}
    raw0 = {}
    for b in books:
        with open(PATHS[b], 'rb') as f:
            for raw in f:
                if raw.strip():
                    r = json.loads(raw.decode('utf-8'))
                    raw0[(PATHS[b], r['key'])] = raw.rstrip(b'\r\n')
    before = {b: copy.deepcopy(rows[b]) for b in books}
    all_rows = [r for b in books for r in rows[b]]
    all_before = [r for b in books for r in before[b]]

    rowmap = {}
    for b in books:
        for r in rows[b]:
            assert r['key'] not in rowmap, 'key 重複（%s vs %s）：%s' % (rowmap[r['key']][0], b, r['key'])
            rowmap[r['key']] = (b, r)

    blocks, added_headers = parse_blocks(reply_path, rowmap)

    # 既有篇題列（供重複篇題防護）
    title_set = set()
    for r in all_rows:
        m = TITLE_HEAD_RE.match((r.get('source') or '').strip())
        if m:
            title_set.add(m.group(1).strip())

    log = []
    errors = []
    warnings = []
    touched = []
    skipped = []
    noop = []
    details = {}
    first_state = {}   # 重複代號：記錄該代號第一次處理前的狀態，最後用「淨變化」判斷是否 touched

    # 重複代號：依檔案順序逐塊套用，後者覆蓋前者（記錄內容不同者供報告）
    from collections import Counter, defaultdict
    if added_headers:
        warnings.append('補回漏失代號標頭 %d 處：%s' % (len(added_headers), added_headers))
    ccount = Counter(b['code'] for b in blocks)
    dups = [c for c, n in ccount.items() if n > 1]
    dup_sig = defaultdict(list)
    for b in blocks:
        if ccount[b['code']] > 1:
            dup_sig[b['code']].append(tuple((s['kind'], s['text'].strip()) for s in b['secs']))
    conflict = [c for c in sorted(dups) if len(set(dup_sig[c])) > 1]
    if dups:
        warnings.append('重複代號 %d 個（依序套用、後者覆蓋）：%s'
                        % (len(dups), ','.join(sorted(dups))))
    if conflict:
        warnings.append('其中內容不同者 %d 個（後者覆蓋前者，請人工複核）：%s'
                        % (len(conflict), ','.join(conflict)))
    use_blocks = blocks

    for b in use_blocks:
        code = b['code']
        if code not in rowmap:
            skipped.append((code, '代號在兩書都找不到（txt 備援 pair id？）'))
            continue
        book, row = rowmap[code]
        segs = row.get('segments') or []
        orig = copy.deepcopy(row)
        first_state.setdefault(code, json.dumps(orig, ensure_ascii=False, sort_keys=True))
        changes = []
        old_src = row.get('source') or ''

        # 清理區塊內夾帶的審閱分析段
        sec_clean = {}
        for sec in b['secs']:
            t = cut_tail(sec['text'].strip(), log, code, sec['kind']).strip()
            sec_clean[sec['kind']] = t

        # ---------------- 原文 ----------------
        title_pref = None
        src_txt = sec_clean.get('原文')
        if src_txt is not None:
            src_txt, title_pref = strip_dup_title(src_txt, title_set, row, warnings, code)
            items = [it for it in split_items(src_txt) if it['text']]
            joined = ''.join(it['text'] for it in items).strip()
            first_line = src_txt.split('\n', 1)[0].strip()
            if not items:
                skipped.append((code, '原文 section 空白'))
            elif NOMOD.match(first_line):
                if src_txt != first_line:
                    log.append(('DROP_AFTER_NOMOD', code, '原文', len(src_txt)))
                noop.append((code, '原文 無修正'))
            elif (row.get('display_source') and row.get('display_source') != old_src
                  and ''.join(CJK.findall(joined)) == ''.join(CJK.findall(old_src))):
                # 圖表/格式化段：回覆原文漢字與現行相同即視為回顯，不得以單行文字覆寫 display_source
                noop.append((code, '原文回顯（保留 display_source）'))
                src_txt = None
            else:
                sub = [it for it in items if it['label']]
                use_whole = False
                new_src = None
                if not sub:
                    if len(items) > 1:
                        errors.append('CODE %s 原文無標籤但多段，無法處理' % code)
                        continue
                    new_src = items[0]['text']
                    use_whole = True
                elif len(items) == 1 and len(segs) > 1:
                    ratio = difflib.SequenceMatcher(
                        None, items[0]['text'], row.get('display_source') or row.get('source') or '').ratio()
                    if ratio > 0.9:
                        new_src = items[0]['text']
                        use_whole = True
                        warnings.append('%s 原文僅一子標籤但等於整段（ratio=%.3f），以整段處理' % (code, ratio))
                if not segs:
                    new_src = '\n\n'.join(it['text'] for it in items)
                    use_whole = True
                elif not use_whole and len(items) != len(segs):
                    # 子標籤數與 segments 數不同：先看串接後是否與現行原文等價（回顯）
                    row_src = row.get('display_source') or row.get('source') or ''
                    if ''.join(CJK.findall(joined)) == ''.join(CJK.findall(row_src)):
                        noop.append((code, '原文回顯（子標籤數 %d / segments %d，內容相同）'
                                     % (len(items), len(segs))))
                        src_txt = None
                    else:
                        ratio = difflib.SequenceMatcher(None, joined, row_src).ratio()
                        if ratio > 0.9:
                            new_src = joined
                            use_whole = True
                            warnings.append('%s 原文子標籤 %d / segments %d，整段 ratio=%.3f 以整段切回'
                                            % (code, len(items), len(segs), ratio))
                        else:
                            errors.append('CODE %s 原文子標籤 %d 個 / segments %d 個 且內容不同'
                                          '（ratio=%.3f），無法對應' % (code, len(items), len(segs), ratio))
                            continue
                if src_txt is not None:
                    if use_whole:
                        if segs:
                            old_pieces = [s.get('display_source') or s.get('source') or '' for s in segs]
                            pieces = split_text(old_pieces, new_src, len(segs), log, code + '/src')
                            if pieces is None:
                                errors.append('CODE %s 原文無法切回 %d 段' % (code, len(segs)))
                                continue
                            for s, p in zip(segs, pieces):
                                s['source'] = p
                                if 'display_source' in s:
                                    s['display_source'] = p
                        row['source'] = new_src
                        if 'display_source' in row:
                            row['display_source'] = new_src
                    else:
                        seg_labels = [s.get('label') for s in segs]
                        if len(items) == len(segs):
                            mapping = list(range(len(segs)))
                        else:
                            by_label = {}
                            for si, sl in enumerate(seg_labels):
                                by_label.setdefault(sl, []).append(si)
                            mapping = []
                            ptr = {k: 0 for k in by_label}
                            ok = True
                            for it in items:
                                lst = by_label.get(it['label'])
                                if not lst or ptr[it['label']] >= len(lst):
                                    ok = False
                                    break
                                mapping.append(lst[ptr[it['label']]])
                                ptr[it['label']] += 1
                            if not ok:
                                errors.append('CODE %s 子標籤無法對應 segments %s / items %s' %
                                              (code, seg_labels, [it['label'] for it in items]))
                                continue
                            warnings.append('%s 原文子標籤 %d 個 / segments %d 個，依位置對應（%s）'
                                            % (code, len(items), len(segs),
                                               [(it['label'], si) for it, si in zip(items, mapping)]))
                        for it, si in zip(items, mapping):
                            s = segs[si]
                            s['source'] = it['text']
                            if 'display_source' in s:
                                s['display_source'] = it['text']
                        row['source'] = ''.join(s.get('source') or '' for s in segs)
                        if 'display_source' in row:
                            row['display_source'] = ''.join(
                                (s.get('display_source') if s.get('display_source') is not None
                                 else s.get('source') or '') for s in segs)
                    if row.get('source') != old_src or \
                            ('display_source' in row and row.get('display_source') != orig.get('display_source')) or \
                            row.get('segments') != orig.get('segments'):
                        changes.append('原文')
                        details.setdefault(code, {})['src_han_changed'] = (
                            han(row.get('source') or '') != han(old_src))
                        _new = row.get('source') or ''
                        _i = 0
                        while _i < min(len(_new), len(old_src)) and _new[_i] == old_src[_i]:
                            _i += 1
                        details.setdefault(code, {})['src_diff_at'] = _i
                        details.setdefault(code, {})['src_old'] = old_src[max(0, _i - 12):_i + 24]
                        details.setdefault(code, {})['src_new'] = _new[max(0, _i - 12):_i + 24]
                        details.setdefault(code, {})['old_src_len'] = len(old_src)
                        details.setdefault(code, {})['new_src_len'] = len(row.get('source') or '')
                    else:
                        noop.append((code, '原文與現行相同'))

        # ---------------- 白話 ----------------
        tr_txt = sec_clean.get('白話')
        if tr_txt is not None:
            items = [it for it in split_items(tr_txt) if it['text']]
            first_line = tr_txt.split('\n', 1)[0].strip()
            if not items:
                skipped.append((code, '白話 section 空白'))
            elif NOMOD.match(first_line):
                if tr_txt != first_line:
                    log.append(('DROP_AFTER_NOMOD', code, '白話', len(tr_txt)))
                noop.append((code, '白話 無修正'))
            else:
                labelled = [it for it in items if it['label']]
                old_tr = row.get('translation') or ''
                old_join = ''.join(s.get('translation') or '' for s in segs)
                if labelled and len(items) == len(segs) and len(segs) > 1:
                    # 白話自帶段別標籤且與 segments 數相同 → 逐段直接對應
                    new_tr = ''.join(clean_body(it['text'], log, code, '白話') for it in items)
                    if new_tr == old_tr:
                        noop.append((code, '白話與現行相同'))
                    else:
                        for s, it in zip(segs, items):
                            s['translation'] = clean_body(it['text'], log, code, '白話')
                        row['translation'] = ''.join(s.get('translation') or '' for s in segs)
                        changes.append('白話')
                        log.append(('TR_BY_LABEL', code, len(segs)))
                else:
                    new_tr = clean_body('\n\n'.join(it['text'] for it in items), log, code, '白話')
                    new_tr = strip_tr_title(new_tr, title_pref, warnings, code)
                    if new_tr == old_tr and (not segs or old_join == new_tr):
                        noop.append((code, '白話與現行相同'))
                    else:
                        if segs:
                            old_pieces = [s.get('translation') or '' for s in segs]
                            pieces = split_text(old_pieces, new_tr, len(segs), log, code + '/tr')
                            if pieces is None:
                                errors.append('CODE %s 白話無法切回 %d 段' % (code, len(segs)))
                                continue
                            for s, p in zip(segs, pieces):
                                s['translation'] = p
                        row['translation'] = new_tr
                        changes.append('白話')
                        details.setdefault(code, {})['tr_ratio'] = round(
                            difflib.SequenceMatcher(None, old_tr, new_tr, autojunk=False).ratio(), 4)
                        details.setdefault(code, {})['nseg'] = len(segs)
                        details.setdefault(code, {})['old_tr_len'] = len(old_tr)
                        details.setdefault(code, {})['new_tr_len'] = len(new_tr)

        if changes:
            if json.dumps(row, ensure_ascii=False, sort_keys=True) != \
                    json.dumps(orig, ensure_ascii=False, sort_keys=True):
                touched.append((code, book, '+'.join(dict.fromkeys(changes))))
            else:
                noop.append((code, '套用後與原值相同（重複區塊回捲）'))

    # 合併重複 touched
    merged = {}
    for code, book, ch in touched:
        if code not in merged:
            merged[code] = [book, []]
        for x in ch.split('+'):
            if x not in merged[code][1]:
                merged[code][1].append(x)
    touched = [(c, v[0], '+'.join(v[1])) for c, v in merged.items()]
    # 重複代號：只保留「淨變化」的 touched（先後區塊互相回捲者不算）
    net = []
    for c, b, ch in touched:
        cur = json.dumps(rowmap[c][1], ensure_ascii=False, sort_keys=True)
        if cur == first_state.get(c):
            noop.append((c, '重複區塊套用後與原值相同（淨無變化）'))
            continue
        net.append((c, b, ch))
    touched = net

    # ---------------- 稽核 ----------------
    def structural_ok(rows, before, label):
        if len(rows) != len(before):
            errors.append('%s row 數改變' % label)
        if [r['key'] for r in rows] != [r['key'] for r in before]:
            errors.append('%s key 順序改變' % label)
        for a, b in zip(rows, before):
            for f in ('book', 'book_id', 'key', 'label', 'vol', 'chunk', 'raw_start', 'raw_end',
                      'revised', 'note', 'origin', 'picksrc', 'loc_kind', 'tr_source'):
                if a.get(f) != b.get(f):
                    errors.append('row %s 欄位 %s 改變' % (a['key'], f))
            if len(a.get('segments') or []) != len(b.get('segments') or []):
                errors.append('row %s segments 數改變' % a['key'])
            for sa, sb in zip(a.get('segments') or [], b.get('segments') or []):
                if sa.get('label') != sb.get('label'):
                    errors.append('row %s segment label 改變' % a['key'])
                if set(sa.keys()) != set(sb.keys()):
                    errors.append('row %s segment 欄位集合改變' % a['key'])

    for b in books:
        structural_ok(rows[b], before[b], b)

    touched_set = {c for c, _b, _x in touched}
    src_touched = {c for c, _b, x in touched if '原文' in x}
    tr_touched = {c for c, _b, x in touched if '白話' in x}

    def invariant_ok(rows_, label):
        for r in rows_:
            if r['key'] not in touched_set:
                continue
            segs = r.get('segments') or []
            if not segs:
                continue
            if r['key'] in src_touched:
                if r['source'] != ''.join(s.get('source') or '' for s in segs):
                    errors.append('%s row %s source != join(seg.source)' % (label, r['key']))
                if 'display_source' in r:
                    if r['display_source'] != ''.join(
                            (s.get('display_source') if s.get('display_source') is not None
                             else s.get('source') or '') for s in segs):
                        errors.append('%s row %s display_source != join(seg.display)' % (label, r['key']))
            if r['key'] in tr_touched:
                if r['translation'] != ''.join(s.get('translation') or '' for s in segs):
                    errors.append('%s row %s translation != join(seg.translation)' % (label, r['key']))
            for s in segs:
                src = s.get('display_source') if s.get('display_source') is not None else s.get('source')
                if not CJK.search(src or ''):
                    errors.append('%s row %s segment 無漢字（pair 會消失）: %r'
                                  % (label, r['key'], (src or '')[:40]))
                if r['key'] in tr_touched and not (s.get('translation') or '').strip():
                    errors.append('%s row %s segment translation 空白' % (label, r['key']))

    for b in books:
        invariant_ok(rows[b], b)

    def unchanged_audit(rows_, before_, path, label):
        bmap = {r['key']: r for r in before_}
        n = 0
        for r in rows_:
            if r['key'] in touched_set:
                continue
            if json.dumps(r, ensure_ascii=False, sort_keys=True) != \
                    json.dumps(bmap[r['key']], ensure_ascii=False, sort_keys=True):
                errors.append('%s 未列入改動 row %s 物件有變' % (label, r['key']))
            if (json.dumps(r, ensure_ascii=False) + '\n').encode('utf-8').rstrip(b'\n') != raw0[(path, r['key'])]:
                errors.append('%s 未列入改動 row %s 原始行不 byte 相同' % (label, r['key']))
            n += 1
        return n

    n_unchanged = {}
    for b in books:
        n_unchanged[b] = unchanged_audit(rows[b], before[b], PATHS[b], b)

    FORBID = ['## 10', '## 60', 'WAIT', "Let's output", '查考補充', '義理補充', '母本考釋',
              '母本與疏記查考', '母本／疏記補充', '### 【', '**【記文', '以下僅列出',
              '以下為反覆核對', '【原文】', '【白話】', '無修正']
    before_blob = {}
    for r in all_before:
        blob = (r.get('source') or '') + (r.get('display_source') or '') + (r.get('translation') or '')
        for s in (r.get('segments') or []):
            blob += (s.get('source') or '') + (s.get('display_source') or '') + (s.get('translation') or '')
        before_blob[r['key']] = blob
    touched_rows = [r for r in all_rows if r['key'] in touched_set]
    for r in touched_rows:
        blob = (r.get('source') or '') + (r.get('display_source') or '') + (r.get('translation') or '')
        for s in (r.get('segments') or []):
            blob += (s.get('source') or '') + (s.get('display_source') or '') + (s.get('translation') or '')
        for f in FORBID:
            if f in blob and f not in before_blob.get(r['key'], ''):
                errors.append('row %s 新增殘留禁止字串 %r' % (r['key'], f))

    # ---------------- 輸出 ----------------
    cnt = Counter(b for _c, b, _x in touched)
    if not quiet:
        print('=== %s：區塊 %d（唯一代號 %d、重複 %d 個／內容不同 %d 個）===' %
              (tag, len(blocks), len(set(b['code'] for b in blocks)), len(dups), len(conflict)))
        print('有改動 row：%d（%s）' %
              (len(touched), '、'.join('%s %d' % (b, cnt[b]) for b in books)))
        print('未套用／略過：%d；無變更：%d' % (len(skipped), len(noop)))
        for x in skipped[:50]:
            print('  SKIP', x)
        print('\n=== 警告 %d ===' % len(warnings))
        for w in warnings:
            print('  WARN', w)
        print('\n=== 清理日誌 %d（前 80 筆）===' % len(log))
        for x in log[:80]:
            print('  ', x)
        print('\n=== touched（前 300 筆）===')
        for x in touched[:300]:
            print('  TOUCH', x)
        if len(touched) > 300:
            print('  … 共 %d 筆，完整清單見報告 json' % len(touched))
    report = dict(tag=tag, reply=reply_path, books=list(books), apply=bool(apply),
                  blocks=len(blocks), touched=[list(t) for t in touched],
                  skipped=skipped, noop=noop, warnings=warnings, log=log,
                  errors=errors, details=details, added_headers=added_headers,
                  unchanged=n_unchanged,
                  generated=datetime.datetime.now().isoformat(timespec='seconds'))
    report_path = os.path.join(out_dir, 'apply_report.json')
    json.dump(report, io.open(report_path, 'w', encoding='utf-8', newline='\n'),
              ensure_ascii=False, indent=1)
    print('報告：%s' % report_path)
    if errors:
        print('\n!!! ERRORS %d' % len(errors))
        for e in errors[:100]:
            print('  !', e)
        return dict(ok=False, errors=errors, warnings=warnings, touched=len(touched),
                    blocks=len(blocks), report_path=report_path)

    # ---------------- 寫回 ----------------
    if not apply:
        print('\n（dry-run，未寫檔）')
        return dict(ok=True, errors=[], warnings=warnings, touched=len(touched),
                    blocks=len(blocks), report_path=report_path,
                    skipped_write=(len(touched) == 0))
    if not touched:
        print('\n無改動 row，略過寫回（不建備份）')
        return dict(ok=True, errors=[], warnings=warnings, touched=0,
                    blocks=len(blocks), report_path=report_path, skipped_write=True)

    for b in books:
        bk = os.path.join(B, '定稿', '_舊_%s_before_%s_%s.jsonl' % (b, tag, stamp))
        if os.path.exists(bk):
            errors.append('備份已存在（避免覆蓋）：%s' % bk)
            continue
        shutil.copy2(PATHS[b], bk)
        print('備份 → %s (%d B)' % (os.path.relpath(bk, B), os.path.getsize(bk)))
    if errors:
        print('\n備份檢查失敗，停止寫入')
        return dict(ok=False, errors=errors, warnings=warnings, touched=len(touched),
                    blocks=len(blocks), report_path=report_path)

    for b in books:
        dump_jsonl(PATHS[b], rows[b])
    print('已寫回：%s' % '、'.join(os.path.basename(PATHS[b]) for b in books))
    ok = True
    for b in books:
        path = PATHS[b]
        new_raw = {}
        with open(path, 'rb') as f:
            for raw in f:
                if raw.strip():
                    r = json.loads(raw.decode('utf-8'))
                    new_raw[r['key']] = raw.rstrip(b'\r\n')
        diff = [k for k in new_raw if raw0.get((path, k)) != new_raw[k]]
        expect = {c for c, bb, x in touched if bb == b}
        print('[寫檔後] %s 行級差異 %d（預期 %d）' % (b, len(diff), len(expect)))
        if set(diff) != expect:
            print('  !!! 差異 keys 不符：extra=%s missing=%s'
                  % (sorted(set(diff) - expect), sorted(expect - set(diff))))
            ok = False
    return dict(ok=ok, errors=errors, warnings=warnings, touched=len(touched),
                blocks=len(blocks), report_path=report_path)


def main(argv=None):
    ap = argparse.ArgumentParser(description='各篇txt 審閱回覆 → 定稿 標準套用器')
    ap.add_argument('--reply', required=True, help='回覆 txt 路徑')
    ap.add_argument('--book', default='hebian',
                    help='hebian|yeshu|jieshu|nicao|yichao|xingshichao|zhichi|beilan（預設 hebian）')
    ap.add_argument('--apply', action='store_true', help='實際寫回（預設 dry-run）')
    ap.add_argument('--tag', default=None, help='批次代號；預設取回覆檔名（如 xf4）')
    ap.add_argument('--out', default=None, help='報告輸出目錄；預設 _apply_log/<tag>_<時間>')
    args = ap.parse_args(argv)
    if args.book not in BOOKSETS:
        ap.error('未知 --book：%s（可用：%s）' % (args.book, '|'.join(BOOKSETS)))
    res = run(args.reply, books=BOOKSETS[args.book], apply=args.apply,
              tag=args.tag, out_dir=args.out)
    return 0 if res['ok'] and not res['errors'] else 1


if __name__ == '__main__':
    sys.exit(main())
