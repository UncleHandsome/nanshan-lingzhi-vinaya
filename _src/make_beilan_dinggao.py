# -*- coding: utf-8 -*-
"""《南山律在家備覽略編》定稿產生器（整本，新書接入管線）。v2：原書段落切段。

來源（權威有標點本）：
  CBETA 原始 XML（標點內嵌於文字）：cbeta-org/xml-p5 倉庫 G104n2250.xml
  驗證基準：Kanripo editions/G 五冊 yaml（KR6k0265_* -G.yaml，漢字序逐字核對）。
快取放在系統暫存目錄 beilan_cache/（不存在時自動下載），不進版控。

切段規則（2026-12-23 v2，依使用者確認「只能切到段」）：
  段界＝原書段落界（XML <p>／條目結束處）與句號界的交集，段必以句號結尾、
  絕不在句中切斷；<head> 併入後續段落開頭；書末助印名單依條目（元／部）切分。
  圖表段（<p>＋<lb> 逐行）以全形空白（U+3000）保留對齊，display_source 逐行顯示。
抽取排除：mulu（綱目導覽）、rdg（異文）、juan（卷首題字塊）、
  note[type=add] 與 div[type=add-notes]（CBETA 新增校注）；文末校注彙列截斷至
  G 版末字；<head>／<item> 邊界補句號（不增刪漢字）；書末補收尾句號。
譯文沿用：若定稿已存在，先備份，再以句子級對映沿用既有譯文——舊段譯文與
  原文句數相等者，依句序對映到新段；對不齊或圖表段留空，並寫入
  _src/REPORT_beilan段落重切對映_20261223.md 清單。
產出：
  定稿/beilan.jsonl          每段一列（vol 統一「全書」）
  TXT_句讀校定/beilan.txt    有標點底本（漢字座標與定稿 raw_* 對應）

用法：
  python -X utf8 _src/make_beilan_dinggao.py
"""
import io, json, os, re, shutil, sys, tempfile, urllib.request
import xml.etree.ElementTree as ET

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CACHE = os.path.join(tempfile.gettempdir(), 'beilan_cache')
GDIR = os.path.join(CACHE, 'g_edition')
XML_PATH = os.path.join(CACHE, 'G104n2250.xml')
XML_URL = 'https://raw.githubusercontent.com/cbeta-org/xml-p5/master/G/G104/G104n2250.xml'
G_BASE = 'https://raw.githubusercontent.com/bkkbooks/KR6k0265/main/editions/G'
HAN = re.compile(r'[\u4e00-\u9fff]')
BOXCHARS = '┌┐└┘│├┤┬┴┼'
CLOSE = '」』））”’'
VOL_NAMES = ['全書']  # 全書一冊（2026-12-23），不依 CBETA 掃描冊界分卷

def local(tag):
    return tag.rsplit('}', 1)[-1] if '}' in tag else tag

def hanzi(s):
    return ''.join(HAN.findall(s or ''))

def fetch(url, path):
    if not os.path.exists(path):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
        io.open(path, 'wb').write(urllib.request.urlopen(req, timeout=180).read())
        print('downloaded:', url)
    return path

def parse_yaml_body(text):
    lines = text.splitlines()
    in_body, body = False, None
    for i, ln in enumerate(lines):
        if ln.strip() == 'body:':
            in_body = True
            continue
        if in_body and re.match(r'^\s+text:\s?', ln):
            val = ln.split('text:', 1)[1].strip()
            j = i + 1
            while j < len(lines) and re.match(r'^(\s{4,}|\s{2}\S)', lines[j]) and not re.match(r'^\s+(hash|markers|front|metadata):', lines[j]):
                if lines[j].strip() and not lines[j].strip().startswith('- '):
                    val += lines[j].strip()
                    j += 1
                else:
                    break
            if len(val) >= 2 and val[0] == "'" and val[-1] == "'":
                val = val[1:-1].replace("''", "'")
            body = val
            break
    return body

# ---------- 1. G 版底本漢字序 + 綱目標題 ----------
g_bodies, g_parts = [], []
for seq in range(5):
    fn = f'KR6k0265_{seq:03d}-G.yaml'
    p = fetch(f'{G_BASE}/{fn}', os.path.join(GDIR, fn))
    body = parse_yaml_body(io.open(p, encoding='utf-8').read())
    assert body, fn
    g_bodies.append(body)
    g_parts.append(hanzi(body))
canon = ''.join(g_parts)
vol_ends, acc = [], 0
for part in g_parts:
    acc += len(part)
    vol_ends.append(acc)
print('G canon hanzi:', len(canon))

titles, pos = [], 0
for seq, body in enumerate(g_bodies):
    ytext = io.open(os.path.join(GDIR, f'KR6k0265_{seq:03d}-G.yaml'), encoding='utf-8').read()
    for ln in ytext.splitlines():
        if 'offset:' not in ln or 'level:' not in ln or 'content:' not in ln:
            continue
        m_off = re.search(r'offset:\s*(\d+)', ln)
        m_con = re.search(r'content:\s*(.+?),\s*id:', ln)
        m_lv = re.search(r"level:\s*'(\d+)'", ln)
        if m_off and m_con and m_lv and int(m_lv.group(1)) <= 3:
            tpos = pos + len(hanzi(body[:int(m_off.group(1))]))
            titles.append((tpos, re.sub(r'\s+', '', m_con.group(1).strip().strip("'\""))))
    pos += len(g_parts[seq])
titles.sort(key=lambda x: x[0])
print('outline titles:', len(titles))

def chunk_at(p):
    ch = '卷首'
    for tpos, t in titles:
        if tpos <= p:
            ch = t
        else:
            break
    return ch

def vol_at(p):
    # 全書一冊：vol 統一為「全書」
    return '全書'

# ---------- 2. CBETA XML 抽有標點正文 ----------
fetch(XML_URL, XML_PATH)
root = ET.parse(XML_PATH).getroot()
text_el = next(e for e in root.iter() if local(e.tag) == 'text')
out = []
head_han = set()  # <head> 科判標題的漢字序列（非鈔文，標【說明】）
editor_notes = set()  # <note place="inline"> 的漢字序列（弘一律師編者按語／小註）
def walk(el):
    ln = local(el.tag)
    if ln in ('mulu', 'rdg', 'juan'):
        return
    if ln == 'div' and el.get('type') == 'add-notes':
        return
    if ln == 'note' and el.get('type') == 'add':
        return
    if ln == 'p':
        # 獨立編者按語段：<p> 內僅含一個 <note place="inline">（無其他正文），
        # 如「三品者、見後歸戒儀軌五戒中依境發心文。」——標【說明】，非【鈔文】。
        _kids = [c for c in list(el) if local(c.tag) != 'lb']
        if not (el.text or '').strip() and len(_kids) == 1 \
                and local(_kids[0].tag) == 'note' and _kids[0].get('place') == 'inline':
            _nh = hanzi(''.join(_kids[0].itertext()))
            if _nh:
                editor_notes.add(_nh)
    if ln == 'item':
        def collect_item(el2):
            l2 = local(el2.tag)
            if l2 in ('mulu', 'rdg'):
                return ''
            if l2 == 'note' and el2.get('type') == 'add':
                return ''
            if l2 == 'div' and el2.get('type') == 'add-notes':
                return ''
            p2 = []
            if el2.text:
                p2.append(el2.text)
            for ch in list(el2):
                if local(ch.tag) in ('list', 'item'):
                    # 父 item 直屬文字（含 inline 頁碼 note）到此收句，不與第一個子條目黏合
                    cur = re.sub(r'\s+', '', ''.join(p2))
                    if cur and not cur.endswith(('。', '！', '？')):
                        p2.append('。')
                if local(ch.tag) == 'item':
                    t2 = re.sub(r'\s+', '', collect_item(ch))
                    if t2:
                        if not t2.endswith(('。', '！', '？')):
                            t2 += '。'
                        p2.append(t2)
                else:
                    p2.append(collect_item(ch))
                if ch.tail:
                    p2.append(ch.tail)
            return ''.join(p2)
        t = re.sub(r'\s+', '', collect_item(el))
        if t:
            if not t.endswith(('。', '！', '？')):
                t += '。'
            out.append(t)
        return
    if ln == 'head':
        t = re.sub(r'\s+', '', ''.join(el.itertext()))
        if t:
            head_han.add(hanzi(t))  # 科判標題：<head> 非鈔文，標【說明】
            out.append(t + '。')
        return
    if el.text:
        out.append(el.text)
    for ch in list(el):
        walk(ch)
        if ch.tail:
            out.append(ch.tail)
walk(text_el)
punct = re.sub(r'\s+', '', ''.join(out))

xh = hanzi(punct)
assert xh[:len(canon)] == canon, 'XML hanzi prefix != G canon'
if len(xh) > len(canon):
    cnt, cut = 0, len(punct)
    for j, ch in enumerate(punct):
        if HAN.match(ch):
            cnt += 1
            if cnt == len(canon):
                cut = j + 1
                break
    print(f'trimmed trailing non-G apparatus hanzi: {len(xh) - len(canon)}')
    punct = punct[:cut]
if punct and punct[-1] not in '。！？」』））”’':
    punct += '。'
assert hanzi(punct) == canon
print('hanzi sequence identical to G edition: OK')

# ---------- 3. 圖表段落逐行重建（<p>＋<lb>，全形空白保留） ----------
def collect_diagram_p(p_el):
    lines, cur = [], []
    def w(el):
        ln = local(el.tag)
        if ln in ('mulu', 'rdg', 'juan'):
            return
        if ln == 'note' and el.get('type') == 'add':
            return
        if ln == 'lb':
            lines.append(''.join(cur))
            cur.clear()
            return
        if el.text:
            cur.append(el.text)
        for ch in list(el):
            w(ch)
            if ch.tail:
                cur.append(ch.tail)
    w(p_el)
    lines.append(''.join(cur))
    cleaned = [ln.rstrip() for ln in lines]
    while cleaned and not cleaned[0].strip():
        cleaned.pop(0)
    while cleaned and not cleaned[-1].strip():
        cleaned.pop()
    return '\n'.join(cleaned)

diagrams = []
def walk_p(el):
    ln = local(el.tag)
    if ln in ('mulu', 'rdg', 'juan'):
        return
    if ln == 'div' and el.get('type') == 'add-notes':
        return
    if ln == 'p':
        t = collect_diagram_p(el)
        if t and any(c in t for c in BOXCHARS):
            diagrams.append((hanzi(t), t))
        return
    for ch in list(el):
        walk_p(ch)
walk_p(text_el)
print('diagram paragraphs:', len(diagrams))

# ---------- 4. 段界：段落界（<p>/條目結束）∩ 句號界；書末名單依條目切 ----------
_total = [0]
_bounds = {0}
_last = ['']

def _emit(text):
    if not text:
        return
    _total[0] += len(hanzi(text))
    _last[0] = text[-1]

def _collect_item_bounds(el):
    def rec(el2, is_top=False):
        l2 = local(el2.tag)
        if l2 in ('mulu', 'rdg'):
            return
        if l2 == 'note' and el2.get('type') == 'add':
            return
        if l2 == 'div' and el2.get('type') == 'add-notes':
            return
        if l2 == 'item' and not is_top:
            if el2.text:
                _emit(el2.text)
            for ch in list(el2):
                if local(ch.tag) in ('list', 'item'):
                    if _last[0] not in ('。', '！', '？'):
                        _emit('。')
                    _bounds.add(_total[0])
                rec(ch)
                if ch.tail:
                    _emit(ch.tail)
            if _last[0] not in ('。', '！', '？'):
                _emit('。')
            _bounds.add(_total[0])
            return
        if el2.text:
            _emit(el2.text)
        for ch in list(el2):
            if local(ch.tag) in ('list', 'item'):
                if _last[0] not in ('。', '！', '？'):
                    _emit('。')
                _bounds.add(_total[0])
            rec(ch)
            if ch.tail:
                _emit(ch.tail)
    has_child = any(local(c.tag) == 'item' for c in list(el))
    rec(el, is_top=True)
    if not has_child:
        if _last[0] not in ('。', '！', '？'):
            _emit('。')
        _bounds.add(_total[0])

pre_bounds = set()  # 圖表 <p cb:type="pre"> 的段尾（無句號，須無條件獨立成段）

def _walk_bounds(el):
    ln = local(el.tag)
    if ln in ('mulu', 'rdg', 'juan'):
        return
    if ln == 'div' and el.get('type') == 'add-notes':
        return
    if ln == 'note' and el.get('type') == 'add':
        return
    if ln == 'item':
        _collect_item_bounds(el)
        return
    if ln == 'head':
        t = re.sub(r'\s+', '', ''.join(el.itertext()))
        if t:
            _emit(t + '。')
            _bounds.add(_total[0])  # 科判標題尾：與後段圖表／正文分開
        return
    if ln == 'p':
        # CBETA 每個 <p> 都是獨立區塊（含 cb:type="pre" 圖表、cb:place="inline"
        # 會本插入的注釋散文段）；散文尾常為 』＋出處 inline note、非句號結尾，
        # 若只認句號界就會把散文黏上下一個 <p>。故所有 <p> 尾無條件切段。
        # 真正內嵌夾注是 <note place="inline">，不是 <p>，已由上方 note 分支排除。
        if el.text:
            _emit(el.text)
        for ch in list(el):
            _walk_bounds(ch)
            if ch.tail:
                _emit(ch.tail)
        _bounds.add(_total[0])
        pre_bounds.add(_total[0])
        return
    if el.text:
        _emit(el.text)
    for ch in list(el):
        _walk_bounds(ch)
        if ch.tail:
            _emit(ch.tail)

_walk_bounds(text_el)
assert _total[0] >= len(canon), (_total[0], len(canon))

# 句號界（漢字累計）
sent_ends = set()
_c = 0
for _ch in punct:
    if HAN.match(_ch):
        _c += 1
    elif _ch in '。！？':
        sent_ends.add(_c)
sent_ends.add(_c)

han_pos = [j for j, ch in enumerate(punct) if HAN.match(ch)]
# 引文塊界：句斷處出現 ▲／△（新引文起點）一律切段——XML <p> 常跨引文塊（跨頁），
# 不切會把兩個不同出處的引文併成一段（如資持釋云段併入 ▲羯磨註云段）。
marker_bounds = set()
_c2 = 0
for _j2, _ch2 in enumerate(punct):
    if HAN.match(_ch2):
        _c2 += 1
    elif _ch2 in '▲△' and _c2 > 0:
        _k = _j2 - 1
        while _k >= 0 and punct[_k] in CLOSE:
            _k -= 1
        if _k >= 0 and punct[_k] in '。！？':
            marker_bounds.add(_c2)
        elif re.match(r'[一-鿿]{1,6}?云『', punct[_j2 + 1:_j2 + 12]):
            # 出處行尾（如「見事鈔記卷三十九▲業疏云』」）無句號，仍是新引文塊起點；
            # 例言「冠以▲者」等符號說明不合此型，不切。
            marker_bounds.add(_c2)
print('marker (▲/△) bounds at sentence ends:', len(marker_bounds))
bounds2 = sorted(set([0, len(canon)])
                 | {b for b in _bounds if b in sent_ends and 0 <= b <= len(canon)}
                 | {b for b in pre_bounds if 0 < b < len(canon)}
                 | marker_bounds)
seg_ranges = [(bounds2[i], bounds2[i + 1]) for i in range(len(bounds2) - 1) if bounds2[i + 1] > bounds2[i]]

# 書末助印名單：附文之後的長段依條目（元／部）切分再併組至 >=45 漢字
donor_ranges = set()
expanded = []
for (a, b) in seg_ranges:
    seg_text = punct[han_pos[a]:han_pos[b - 1] + 1] if b > a else ''
    if a >= 114579 and (b - a) > 300 and seg_text.count('元') >= 3 and seg_text.count('部') >= 3:
        cuts = [a]
        for hp in range(a, b):
            if punct[han_pos[hp]] in '元部' and hp + 1 < b:
                cuts.append(hp + 1)
        cuts.append(b)
        pieces = [(cuts[k], cuts[k + 1]) for k in range(len(cuts) - 1) if cuts[k + 1] > cuts[k]]
        cur_a, cur_b = pieces[0]
        for (pa, pb) in pieces[1:]:
            if pb - cur_a >= 45:
                expanded.append((cur_a, cur_b))
                donor_ranges.add((cur_a, cur_b))
                cur_a = pa
            cur_b = pb
        expanded.append((cur_a, cur_b))
        donor_ranges.add((cur_a, cur_b))
        print(f'donor seg @{a} split into pieces, grouped.')
    else:
        expanded.append((a, b))
seg_ranges = expanded

segments, seg_han = [], []
_cur = 0
for (a, b) in seg_ranges:
    if b > a:
        _j = han_pos[b - 1] + 1
        _limit = han_pos[b] if b < len(han_pos) else len(punct)
        _has_box = any(c in BOXCHARS for c in punct[_cur:_j])
        while _j < _limit and (punct[_j] in '。！？」』））”’〇'
                                 or (_has_box and punct[_j] in BOXCHARS + '─')):
            _j += 1
        t = punct[_cur:_j]
        _cur = _j
    else:
        t = ''
    if (a, b) in donor_ranges and t and not t.endswith(('。', '！', '？')):
        t += '。'
    segments.append(t)
    seg_han.append(b - a)
assert ''.join(hanzi(s) for s in segments) == canon
# 段尾允許：句號結尾、出處行尾接 ▲／△ 引文塊、圖表框線尾，
# 或正落在 CBETA 原書 <p>／<head> 區塊尾（散文常以 』＋出處 inline note 收尾，無句號）
bad = []
for i, s in enumerate(segments):
    if s.rstrip().rstrip(CLOSE).endswith(('。', '！', '？')):
        continue
    nxt = segments[i + 1].lstrip() if i + 1 < len(segments) else ''
    if nxt[:1] in ('▲', '△'):
        continue
    if any(c in BOXCHARS for c in s):
        continue  # 圖表段段尾為框線／圖表列文字，不必以句號結尾
    if seg_ranges[i][1] in pre_bounds:
        continue  # CBETA 原書 <p> 尾，完整段落界
    bad.append(i + 1)
print('segments:', len(segments), ' bad ends count:', len(bad), ' max seg hanzi:', max(seg_han))
for _bi in bad[:12]:
    print(' BADSEG', _bi, 'hanzi=', seg_han[_bi - 1], repr(segments[_bi - 1][-36:]))
assert not bad

# ---------- 5. 圖表置入 display_source（完整/跨段統一：依涵蓋範圍切入逐行原文） ----------
disp = list(segments)
seg_starts, _p = [], 0
for _h in seg_han:
    seg_starts.append(_p)
    _p += _h
assigned = spanned = 0
unmatched = []
diagram_ranges = []
pointer = 0
for dh, dtext in diagrams:
    if not dh:
        continue
    gs = canon.find(dh, pointer)
    if gs < 0:
        unmatched.append(dh[:40])
        continue
    ge = gs + len(dh)
    pointer = ge
    diagram_ranges.append((gs, ge))
    dh_pos = [ci for ci, ch in enumerate(dtext) if HAN.match(ch)]
    _first = max(k for k, s0 in enumerate(seg_starts) if s0 <= gs)
    if ge > seg_starts[_first] + seg_han[_first]:
        spanned += 1
    for si, s0 in enumerate(seg_starts):
        s1 = s0 + seg_han[si]
        if s1 <= gs or s0 >= ge:
            continue
        a = max(s0, gs) - gs
        b = min(s1, ge) - gs
        if b <= a:
            continue
        slice_text = dtext[dh_pos[a]:dh_pos[b - 1] + 1]
        cur_s = disp[si]
        pos_list = [ci for ci, ch in enumerate(cur_s) if HAN.match(ch)]
        la, lb = (gs + a) - s0, (gs + b) - s0
        ca, cb = pos_list[la], pos_list[lb - 1] + 1
        # 圖表段落前後各佔物理行：前接標題／散文、後接續文時強制換行，
        # 並還原圖表首行行首全形縮排——否則標題黏上首行，└ 對不齊上行 ┬。
        head = cur_s[:ca]
        if a == 0:
            slice_text = dtext[:dh_pos[0]] + slice_text
            if not HAN.search(head):
                # 段首僅框線／空白（source 的 ┌─ 在首個漢字前）：由 dtext 完整首行取代，
                # 避免「┌─」孤立成行又與緊接的「　　┌─…」重複。
                head = ''
            elif ca > 0 and cur_s[ca - 1] != '\n':
                slice_text = '\n' + slice_text
        if b == len(dh) and lb < seg_han[si]:
            slice_text += '\n'
        disp[si] = head + slice_text + cur_s[cb:]
        assigned += 1
print(f'diagrams assigned: {assigned}/{len(diagrams)} (spanned-split {spanned}) unmatched: {len(unmatched)}')
for u in unmatched[:10]:
    print('  UNMATCHED:', u)
assert not unmatched, 'diagram paragraphs not matched into segments'

# ---------- 6. 譯文沿用（句子級對映）＋寫定稿與底本 ----------
def split_sents(s):
    out_s, cur = [], []
    i = 0
    while i < len(s):
        cur.append(s[i])
        if s[i] in '。！？':
            j = i + 1
            while j < len(s) and s[j] in CLOSE:
                cur.append(s[j])
                j += 1
            out_s.append(''.join(cur))
            cur = []
            i = j
            continue
        i += 1
    if ''.join(cur).strip():
        out_s.append(''.join(cur))
    return out_s

def sent_ranges_of(text):
    ranges, c, start = [], 0, 0
    i = 0
    while i < len(text):
        if HAN.match(text[i]):
            c += 1
        if text[i] in '。！？':
            j = i + 1
            while j < len(text) and text[j] in CLOSE:
                j += 1
            ranges.append((start, c))
            start = c
            i = j
            continue
        i += 1
    if c > start:
        ranges.append((start, c))
    return ranges

out_path = os.path.join(B, '定稿', 'beilan.jsonl')
old_rows = []
if os.path.exists(out_path):
    bak_path = os.path.join(B, '定稿', '_舊_beilan_before_paragraphreseg_20261223.jsonl')
    shutil.copyfile(out_path, bak_path)
    print('backup existing dinggao ->', bak_path)
    old_rows = [json.loads(ln) for ln in io.open(out_path, encoding='utf-8') if ln.strip()]

# 全域句子表
all_sents = sent_ranges_of(punct)
sent_by_start = {a: k for k, (a, _b) in enumerate(all_sents)}
mapped = {}
whole_map = {}  # 舊段 source 漢字 -> 整段譯文（句子對不齊時 fallback，防重切丟譯）
translated_end = 0
for r in old_rows:
    tr = (r.get('translation') or '').strip()
    if not tr:
        continue
    seg = (r.get('segments') or [{}])[0]
    src = seg.get('source') or ''
    so, st = split_sents(src), split_sents(tr)
    translated_end = max(translated_end, r.get('raw_end', 0))
    if hanzi(src):
        whole_map[hanzi(src)] = tr
    if len(so) != len(st):
        continue
    for (a, _b), ts in zip(sent_ranges_of(src), st):
        mapped[r['raw_start'] + a] = ts

transl_list = []
report_unmapped = []
n_inherited = n_diagram_skip = 0
BOXSET = set(BOXCHARS)
def _has_long_prose_line(disp_text):
    # 混合段：圖表行不翻，但同段無框線的長散文行（如濟緣釋云引文）必須翻譯；
    # 純圖表段（僅短標題行＋圖表行）才整段不譯。門檻：任一行無框線且漢字 >=20。
    return any(len(hanzi(ln)) >= 20 for ln in (disp_text or '').split('\n')
               if not any(c in BOXSET for c in ln))

for i, (a, b) in enumerate(seg_ranges):
    if (any(not (ge <= a or gs >= b) for (gs, ge) in diagram_ranges)
            and not _has_long_prose_line(disp[i])):
        # 純圖表段：若舊段已有譯文（圖表也要翻譯），整段沿用，不可清空
        _dh = hanzi(segments[i])
        if _dh in whole_map:
            transl_list.append(whole_map[_dh])
            n_inherited += 1
        else:
            transl_list.append('')
            n_diagram_skip += 1
        continue
    # 整段優先：新段 source 漢字與舊有譯段完全相同時，直接沿用整段譯文，
    # 100% 保真（譯者合句／改寫的譯文不被句子級重組拆壞）。
    # 只有整段 source 真的變動（切段改變）時，才退化到句子級對映。
    if hanzi(segments[i]) in whole_map:
        transl_list.append(whole_map[hanzi(segments[i])])
        n_inherited += 1
    else:
        ks = [s for (s, e) in all_sents if s >= a and e <= b]
        if ks and all(s in mapped for s in ks):
            transl_list.append(''.join(mapped[s] for s in ks))
            n_inherited += 1
        else:
            transl_list.append('')
            if a < translated_end:
                report_unmapped.append((f'BL{i + 1:04d}', a, b, segments[i][:24]))

def seg_label(s):
    t = s.lstrip().lstrip('▲△')
    if re.match(r'^(業疏|濟緣|戒疏|行宗)', t):
        return '疏文'
    if re.match(r'^(資持|鈔記|事鈔記)', t):
        return '記文'
    if re.match(r'^(事鈔|鈔云|行事鈔)', t):
        return '鈔文'
    if t.startswith('羯磨'):
        return '羯磨文'
    if re.match(r'^(例言|目表|功德題名)', t) or '年譜' in t[:14]:
        return '說明'
    return '鈔文'

rows, raw_pos = [], 0
n_editor_note = n_head = 0
for i, (s, d, h) in enumerate(zip(segments, disp, seg_han), 1):
    lab = seg_label(s)
    ch = chunk_at(raw_pos)
    if hanzi(s) in editor_notes:
        lab = '說明'  # CBETA <note place="inline"> 編者按語，非鈔文／疏文／記文
        n_editor_note += 1
    elif hanzi(s) in head_han or ch == '目表':
        # CBETA <head> 科判標題（如「第二章歸戒儀軌。」）與目表條目皆非鈔文
        lab = '說明'
        n_head += 1
    tr = transl_list[i - 1]
    rows.append({
        'book': '備覽略編', 'book_id': 'beilan', 'key': f'BL{i:04d}',
        'label': lab, 'source': s, 'translation': tr, 'revised': False,
        'segments': [{'label': lab, 'source': s, 'translation': tr, 'display_source': d}],
        'raw_start': raw_pos, 'raw_end': raw_pos + h,
        'vol': vol_at(raw_pos), 'chunk': ch,
        'display_source': d, 'note': '',
    })
    raw_pos += h
assert len(rows) == len(segments) and raw_pos == len(canon)
with io.open(out_path, 'w', encoding='utf-8', newline='\n') as f:
    for r in rows:
        f.write(json.dumps(r, ensure_ascii=False) + '\n')
print('wrote', out_path, len(rows), 'rows; inherited translations:', n_inherited, 'diagram-skip:', n_diagram_skip, 'unmapped in translated range:', len(report_unmapped))

# 底本：有標點全文，於各冊界加換行（漢字座標不變）
cuts, cnt, bounds = [], 0, set(vol_ends[:-1])
parts, last = [], 0
for j, ch in enumerate(punct):
    if HAN.match(ch):
        cnt += 1
        if cnt in bounds:
            parts.append(punct[last:j + 1])
            last = j + 1
parts.append(punct[last:])
base_path = os.path.join(B, 'TXT_句讀校定', 'beilan.txt')
os.makedirs(os.path.dirname(base_path), exist_ok=True)
io.open(base_path, 'w', encoding='utf-8', newline='\n').write('\n'.join(parts) + '\n')
print('wrote', base_path)

# 對映報告
rep_path = os.path.join(B, '_src', 'REPORT_beilan段落重切對映_20261223.md')
with io.open(rep_path, 'w', encoding='utf-8', newline='\n') as f:
    f.write('# 備覽略編段落重切對映報告（2026-12-23）\n\n')
    f.write(f'- 新段數：{len(rows)}（原書段落界∩句號界）\n')
    f.write(f'- 沿用譯文段數：{n_inherited}\n- 圖表段不譯（用原文）：{n_diagram_skip}\n')
    f.write(f'- 原 bl1 已譯範圍內未對映、需補譯段數：{len(report_unmapped)}\n\n')
    f.write('## 未對映清單（新代號 / 漢字起訖 / 段首）\n\n')
    for code, a, b, head in report_unmapped:
        f.write(f'- {code} @{a}-{b} {head}\n')
print('report:', rep_path)
print('DONE beilan rows:', len(rows))
