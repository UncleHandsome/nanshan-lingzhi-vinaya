# -*- coding: utf-8 -*-
"""《南山律在家備覽略編》定稿產生器（整本，新書接入管線）。

來源（權威有標點本）：
  CBETA 原始 XML（標點內嵌於文字）：cbeta-org/xml-p5 倉庫 G104n2250.xml
  驗證基準：Kanripo editions/G 五冊 yaml（KR6k0265_* -G.yaml，漢字序逐字核對）。
快取放在系統暫存目錄 beilan_cache/（不存在時自動下載），不進版控。

抽取規則（與全書翻譯材料 build_beilan_whole 相同，段落與 BL 代號一致）：
  排除 mulu（綱目導覽）、rdg（異文）、juan（卷首題字塊）、
  note[type=add] 與 div[type=add-notes]（CBETA 新增校注）；
  文末校注彙列（G 版不收）截斷；<head> 與 <item> 邊界補句號（不增刪漢字）；
  書末助印名單按條目（元）切分並以句號收尾。
產出：
  定稿/beilan.jsonl          每段一列，白話留空（整本尚未翻譯的既定政策）
  TXT_句讀校定/beilan.txt    有標點底本（漢字座標與定稿 raw_* 對應）
圖表（科判樹形圖）：display_source 依 XML <p>＋<lb> 逐行重建（ASCII 空格對齊），
  source 仍為單行原文；網站以 .pair.diagram 保留逐行，Word 以等寬字體跨欄排版。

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
def walk(el):
    ln = local(el.tag)
    if ln in ('mulu', 'rdg', 'juan'):
        return
    if ln == 'div' and el.get('type') == 'add-notes':
        return
    if ln == 'note' and el.get('type') == 'add':
        return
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

# ---------- 3. 圖表段落逐行重建（<p>＋<lb>） ----------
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
    cleaned = [ln.replace('\u3000', '  ').rstrip() for ln in lines]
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

# ---------- 4. 切句 -> 組段（>=45 漢字收一段） ----------
sentences, start = [], 0
for i, ch in enumerate(punct):
    if ch in '。！？':
        j = i + 1
        while j < len(punct) and punct[j] in CLOSE:
            j += 1
        sentences.append(punct[start:j])
        start = j
if start < len(punct):
    sentences.append(punct[start:])
if sentences:
    _last = sentences[-1]
    if len(HAN.findall(_last)) > 300 and _last.count('元') >= 3:
        _pieces, _start = [], 0
        for _i, _ch in enumerate(_last):
            if _ch in '元部':
                _p = _last[_start:_i + 1]
                if not _p.endswith('。'):
                    _p += '。'
                _pieces.append(_p)
                _start = _i + 1
        _rem = _last[_start:]
        if _rem.strip() not in ('', '。'):
            _pieces.append(_rem if _rem.endswith('。') else _rem + '。')
        sentences = sentences[:-1] + _pieces
        print('tail donor-list split into', len(_pieces), 'entries')
assert hanzi(''.join(sentences)) == canon

segments, cur, cur_han = [], '', 0
for s in sentences:
    cur += s
    cur_han += len(HAN.findall(s))
    if cur_han >= 45:
        segments.append(cur)
        cur, cur_han = '', 0
if cur:
    segments.append(cur)
seg_han = [len(HAN.findall(s)) for s in segments]
assert ''.join(hanzi(s) for s in segments) == canon
bad = [i + 1 for i, s in enumerate(segments) if not s.rstrip().rstrip(CLOSE).endswith(('。', '！', '？'))]
print('segments:', len(segments), ' bad ends:', bad, ' max seg hanzi:', max(seg_han))
assert not bad

# ---------- 5. 圖表置入 display_source（完整含入者整段置換；跨段者逐行插入換行） ----------
disp = list(segments)
seg_starts, _p = [], 0
for _h in seg_han:
    seg_starts.append(_p)
    _p += _h
assigned = spanned = 0
unmatched = []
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
    si = max(k for k, s0 in enumerate(seg_starts) if s0 <= gs)
    s0, s1 = seg_starts[si], seg_starts[si] + seg_han[si]
    if ge <= s1:
        cur_s = disp[si]
        a = gs - s0
        pos_list = [ci for ci, ch in enumerate(cur_s) if HAN.match(ch)]
        ca, cb = pos_list[a], pos_list[a + len(dh) - 1] + 1
        disp[si] = cur_s[:ca] + dtext + cur_s[cb:]
        assigned += 1
    else:
        spanned += 1
        _off, _starts = 0, []
        _lines = dtext.split('\n')
        for _ln in _lines:
            _starts.append(_off)
            _off += len(hanzi(_ln))
        for _li in range(1, len(_lines)):
            _gpos = gs + _starts[_li]
            if _gpos <= s0 or _gpos >= s1:
                continue
            _indent = _lines[_li][:len(_lines[_li]) - len(_lines[_li].lstrip(' '))]
            cur_s = disp[si]
            pos_list = [ci for ci, ch in enumerate(cur_s) if HAN.match(ch)]
            _local = _gpos - s0
            if 0 < _local < len(pos_list):
                _ca = pos_list[_local]
                disp[si] = cur_s[:_ca] + '\n' + _indent + cur_s[_ca:]
        assigned += 1
print(f'diagrams assigned: {assigned}/{len(diagrams)} (spanned-split {spanned}) unmatched: {len(unmatched)}')
for u in unmatched[:10]:
    print('  UNMATCHED:', u)
assert not unmatched, 'diagram paragraphs not matched into segments'

# ---------- 6. 寫定稿與底本 ----------
def seg_label(s):
    t = s.lstrip()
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

out_path = os.path.join(B, '定稿', 'beilan.jsonl')
if os.path.exists(out_path):
    shutil.copyfile(out_path, out_path + '.bak')
    print('backup existing ->', out_path + '.bak')
rows, raw_pos = [], 0
for i, (s, d, h) in enumerate(zip(segments, disp, seg_han), 1):
    lab = seg_label(s)
    rows.append({
        'book': '備覽略編', 'book_id': 'beilan', 'key': f'BL{i:04d}',
        'label': lab, 'source': s, 'translation': '', 'revised': False,
        'segments': [{'label': lab, 'source': s, 'translation': '', 'display_source': d}],
        'raw_start': raw_pos, 'raw_end': raw_pos + h,
        'vol': vol_at(raw_pos), 'chunk': chunk_at(raw_pos),
        'display_source': d, 'note': '',
    })
    raw_pos += h
assert len(rows) == len(segments) and raw_pos == len(canon)
with io.open(out_path, 'w', encoding='utf-8', newline='\n') as f:
    for r in rows:
        f.write(json.dumps(r, ensure_ascii=False) + '\n')
print('wrote', out_path, len(rows), 'rows')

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
print('DONE beilan rows:', len(rows))
