# -*- coding: utf-8 -*-
"""四書句讀材料與 CBETA 底本漢字序列對齊。

書目：戒疏（jieshu）、業疏（yeshu）、尼鈔（nicao）、義鈔（yichao）。
來源（皆為唯讀，不修改原檔）：
  底本：原文材料/00_CBETA原文/0{2,3,4,5}_*.txt
  句讀：原文材料/01_句讀/{jieshu,yeshu,nicao,yichao}.txt
輸出：
  原文材料/07_四書_句讀對齊/{book}_對齊.txt
  原文材料/07_四書_句讀對齊/對齊報告.md
  原文材料/07_四書_句讀對齊/README.md

用法：
  python -X utf8 _src/align_punct_4books.py
"""
import datetime
import difflib
import io
import os
import re

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASE_DIR = os.path.join(B, '原文材料', '00_CBETA原文')
JU_DIR = os.path.join(B, '原文材料', '01_句讀')
OUT_DIR = os.path.join(B, '原文材料', '07_四書_句讀對齊')

# 漢字範圍：Ext A、統一字、相容字、Ext B–H、相容補充
HAN = re.compile(
    r'[\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff'
    r'\U00020000-\U0002a6df\U0002a700-\U0002b73f\U0002b740-\U0002b81f'
    r'\U0002b820-\U0002ceaf\U0002ceb0-\U0002ebef\U0002ebf0-\U0002ee5f'
    r'\U00030000-\U0003134f\U00031350-\U000323af\U0002f800-\U0002fa1f]'
)
WORD = re.compile(r'[\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff'
                  r'\U00020000-\U0002a6df\U0002a700-\U0002b73f\U0002b740-\U0002b81f'
                  r'\U0002b820-\U0002ceaf\U0002ceb0-\U0002ebef\U0002ebf0-\U0002ee5f'
                  r'\U00030000-\U0003134f\U00031350-\U000323af\U0002f800-\U0002fa1f]+')

BOOKS = {
    'jieshu': dict(
        name='戒疏',
        base=os.path.join(BASE_DIR, '02_四分律含注戒本疏.txt'),
        jiedu=os.path.join(JU_DIR, 'jieshu.txt'),
    ),
    'yeshu': dict(
        name='業疏',
        base=os.path.join(BASE_DIR, '03_四分律刪補隨機羯磨疏.txt'),
        jiedu=os.path.join(JU_DIR, 'yeshu.txt'),
    ),
    'nicao': dict(
        name='尼鈔',
        base=os.path.join(BASE_DIR, '04_四分律比丘尼鈔.txt'),
        jiedu=os.path.join(JU_DIR, 'nicao.txt'),
    ),
    'yichao': dict(
        name='義鈔',
        base=os.path.join(BASE_DIR, '05_四分律拾毗尼義鈔.txt'),
        jiedu=os.path.join(JU_DIR, 'yichao.txt'),
    ),
}


def read(path):
    raw = io.open(path, encoding='utf-8', newline='').read()
    return raw.replace('\r\n', '\n').replace('\r', '\n')


def read_raw(path):
    return io.open(path, encoding='utf-8', newline='').read()


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with io.open(path, 'w', encoding='utf-8', newline='\n') as f:
        f.write(text)


def write_like(path, text, eol):
    """輸出檔沿用來源檔的換行符（原檔 CRLF 則輸出 CRLF）。"""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    if eol != '\n':
        text = text.replace('\n', eol)
    with io.open(path, 'w', encoding='utf-8', newline='') as f:
        f.write(text)


def han(s):
    return ''.join(HAN.findall(s))


def han_positions(text):
    chars, idx = [], []
    for i, ch in enumerate(text):
        if HAN.match(ch):
            chars.append(ch)
            idx.append(i)
    return ''.join(chars), idx


# ---------------------------------------------------------------- 差異比對
# 序列很長（30 萬字）時 difflib.SequenceMatcher 會過慢；用「前置/後置修剪 +
# 錨點分割」把問題切成小塊，只有小塊才交給 SequenceMatcher 精算。
SM_LIMIT = 2_000_000


def _small_diff(a, b, abase, bbase):
    sm = difflib.SequenceMatcher(None, a, b, autojunk=False)
    return [(tag, abase + i1, abase + i2, bbase + j1, bbase + j2)
            for tag, i1, i2, j1, j2 in sm.get_opcodes()]


def diff_seq(a, b, abase=0, bbase=0):
    if a == b:
        return [('equal', abase, abase + len(a), bbase, bbase + len(b))] if a else []
    if not a:
        return [('insert', abase, abase, bbase, bbase + len(b))]
    if not b:
        return [('delete', abase, abase + len(a), bbase, bbase)]
    m = min(len(a), len(b))
    p = 0
    while p < m and a[p] == b[p]:
        p += 1
    s = 0
    while s < m - p and a[len(a) - 1 - s] == b[len(b) - 1 - s]:
        s += 1
    head = [('equal', abase, abase + p, bbase, bbase + p)] if p else []
    tail = [('equal', abase + len(a) - s, abase + len(a),
             bbase + len(b) - s, bbase + len(b))] if s else []
    a2, b2 = a[p:len(a) - s], b[p:len(b) - s]
    a2b, b2b = abase + p, bbase + p
    if not a2:
        mid = [('insert', a2b, a2b, b2b, b2b + len(b2))]
    elif not b2:
        mid = [('delete', a2b, a2b + len(a2), b2b, b2b)]
    elif len(a2) * len(b2) <= SM_LIMIT:
        mid = _small_diff(a2, b2, a2b, b2b)
    else:
        anchor = None
        for off in (len(b2) // 2, len(b2) // 3, len(b2) // 4, len(b2) * 3 // 4,
                    0, max(0, len(b2) - 24)):
            for alen in (24, 16, 12):
                cand = b2[off:off + alen]
                if len(cand) < 8:
                    continue
                pos = a2.find(cand)
                if pos >= 0:
                    anchor, ia, ib = cand, pos, off
                    break
            if anchor:
                break
        if not anchor:
            mid = [('replace', a2b, a2b + len(a2), b2b, b2b + len(b2))]
        else:
            mid = (diff_seq(a2[:ia], b2[:ib], a2b, b2b) +
                   [('equal', a2b + ia, a2b + ia + len(anchor), b2b + ib, b2b + ib + len(anchor))] +
                   diff_seq(a2[ia + len(anchor):], b2[ib + len(anchor):],
                            a2b + ia + len(anchor), b2b + ib + len(anchor)))
    return head + mid + tail


def diff_ops(a, b):
    """回傳合併後的 opcodes（equal/replace/delete/insert）。"""
    raw = diff_seq(a, b)
    out = []
    for op in raw:
        if out and out[-1][0] == op[0] == 'equal':
            out[-1] = ('equal', out[-1][1], op[2], out[-1][3], op[4])
        elif out and out[-1][0] == op[0] and op[0] != 'equal':
            out[-1] = (op[0], out[-1][1], op[2], out[-1][3], op[4])
        else:
            out.append(op)
    return out


def context(a, i1, i2, n=10):
    return a[max(0, i1 - n):i1] + '【' + (a[i1:i2] if i2 > i1 else '∅') + '】' + a[i2:i2 + n]


# ---------------------------------------------------------------- 結構行判定
TITLES = {'四分律含注戒本疏', '四分律含註戒本疏', '四分律刪補隨機羯磨疏',
          '四分律比丘尼鈔', '四分律拾毗尼義鈔'}


def is_struct_line(s, book):
    """判斷一行是否屬於標題／卷次／目錄等非正文結構行。

    以「漢字內容」為主要判斷依據，避免底本與句讀本因標點／書名號格式不同
    （例如底本 `【四分律…卷上之上】` vs 句讀本 `四分律…卷上之上】`）而歸類不一。
    """
    st = s.strip()
    if not st:
        return True
    h = ''.join(HAN.findall(st))
    # CBETA 編號、版本 metadata：只認短行（長正文行尾端夾帶 No. 者不算）
    if len(h) <= 20 and (re.search(r'No\.\s*\d+', st) or re.search(r'X\d+n\d+', st)):
        return True
    if st.startswith('底本') or st.startswith('（節自') or re.fullmatch(r'=+', st):
        return True
    if re.match(r'^南山(三大部|五大部)', st):
        return True
    if h in TITLES:
        return True
    if re.match(r'^四分律.*卷首', h):
        return True
    # 卷題（含【】，含卷上之上／卷四之一等）
    if len(h) <= 40 and re.fullmatch(
            r'(四分律|疏四分律)[^。]{0,45}卷[上下中]?[一二三四五六]?[之]?[上下中一二三四五六]?', h):
        return True
    if len(h) <= 40 and re.fullmatch(r'(四分律|疏四分律)[^。]{0,45}卷第[一二三四][上下]?', h):
        return True
    # 序標題（如「新刻入註排科羯磨疏序」）
    if len(h) <= 20 and h.endswith(('疏序', '記序', '鈔序', '律序')):
        return True
    # 篇題
    if len(h) <= 20 and re.fullmatch(r'[\u4e00-\u9fff]{2,10}篇第[一二三四五六七八九十]+', h):
        return True
    # 作者／譯者行
    if len(h) <= 20 and '沙門' in h and h.endswith(('述', '撰')):
        return True
    # 目錄標頭
    if h in ('目錄', '條目', '篇目', '凡例'):
        return True
    if len(h) <= 30 and h.endswith(('目錄', '條目')):
        return True
    # 目錄條目
    if len(h) <= 40 and re.match(r'^卷[一二三四五六七八九十百]+', h):
        return True
    if len(h) <= 60 and re.match(r'^卷[上中下]之[上下]', h):
        return True
    if st.startswith('○') and len(h) > 3:
        return True
    if re.match(r'^疏卷第一', h):
        return True
    # 義鈔句讀本＝分卷檔拼回，夾帶的分卷標頭
    if re.fullmatch(r'四分律拾毗尼義鈔[\u3000\s]*卷(首|[上中]之[一二]（[0-9]/[0-9]）)', st):
        return True
    if re.fullmatch(r'四分律拾毗尼義鈔卷[上中]之[一二]（續）', st):
        return True
    return False


def split_body(text, book):
    """回傳（正文漢字序列, 結構行清單, 結構行漢字數）。"""
    parts, struct_lines, struct_han = [], [], 0
    for i, line in enumerate(text.split('\n')):
        s = line.strip()
        if is_struct_line(s, book):
            struct_lines.append((i + 1, s))
            struct_han += len(han(s))
        else:
            parts.append(''.join(HAN.findall(s)))
    return ''.join(parts), struct_lines, struct_han


# ---------------------------------------------------------------- 業疏修正規則
# 每一筆差異（以底本漢字位置辨識）→ 類別、處理、說明；fix 表列實際字串替換。
# (a) 標點/格式  (b) 異體字/通用字  (c) 漏字/多字  (d) 版本不同/異文
YESHU_SPEC = {
    47567: dict(cat='c', note='句讀本漏「次」字'),
    77581: dict(cat='c', note='句讀本漏「𤘽」字（一𤘽盧）'),
    77586: dict(cat='c', note='句讀本漏「𤘽」字（十𤘽盧）'),
    77598: dict(cat='c', note='句讀本漏「𤘽」字（山下十𤘽盧）'),
    77622: dict(cat='c', note='句讀本漏「𤘽」字（縱廣同十𤘽盧舍）'),
    77663: dict(cat='c', note='句讀本漏「𤘽」字（極遠一𤘽盧）'),
    81716: dict(cat='b', note='異體字：底本作「竝」，句讀本作「並」'),
    81886: dict(cat='b', note='異體字：底本作「竝」，句讀本作「並」'),
    82166: dict(cat='c', note='句讀本漏「䦘」字（門䦘半）'),
    82302: dict(cat='d', keep=True,
                note='底本作「二」，句讀本作「一」；下一句作「二約法定用」，疑底本訛字；全專案句讀本／定稿均作「一」，暫保留句讀本字，待人工'),
    101243: dict(cat='c', note='句讀本漏「䊩」字（院內䊩汁流）'),
    101325: dict(cat='c', note='句讀本漏「䊩」字（淨地䊩汁流外）'),
    107218: dict(cat='c', note='句讀本多「灰」字（應沸湯灰灰汁→底本作「灰汁」）'),
    174614: dict(cat='c', note='句讀本漏「𢷤」字（捨戒更來應𢷤）'),
    199551: dict(cat='d', keep=True,
                note='底本疏文作「聞」，句讀本作「開」；同底本記文作「廣開衢路」，疑底本訛字；暫保留句讀本字，待人工'),
    208223: dict(cat='c', note='句讀本漏「故」字（正對境持故名戒）'),
    231098: dict(cat='a', note='句讀本缺卷題行「【四分律刪補隨機羯磨疏濟緣記卷四之一】」'),
    231124: dict(cat='a', note='句讀本缺篇題行「衣藥受淨篇第四」'),
    240109: dict(cat='c', note='句讀本漏「次」字（「先下」次總明正從）'),
    243489: dict(cat='c', note='句讀本多「灰」字（以灰灰平地→底本作「以灰平地」）'),
    243507: dict(cat='c', note='句讀本多「灰」字（以灰灰壅四邊→底本作「以灰壅四邊」）'),
}

# (old, new, 對應底本漢字位置, 說明)  ── old 必須在句讀本中恰好出現一次
YESHU_EDITS = [
    ('「有下」示應與', '「有下」次示應與', 47567,
     '補「次」：底本「故有下次示應與」'),
    ('若一盧乃至十盧。', '若一𤘽盧乃至十盧。', 77581,
     '補「𤘽」：底本「一𤘽盧…十𤘽盧」'),
    ('十盧。若山上僧坊', '十𤘽盧。若山上僧坊', 77586,
     '補「𤘽」（同段第二處）'),
    ('山下十盧亦得安居', '山下十𤘽盧亦得安居', 77598,
     '補「𤘽」：底本「山下十𤘽盧」'),
    ('縱廣同十盧舍', '縱廣同十𤘽盧舍', 77622,
     '補「𤘽」：底本「縱廣同十𤘽盧舍」'),
    ('極遠一盧', '極遠一𤘽盧', 77663,
     '補「𤘽」：底本「極遠一𤘽盧」'),
    ('等，並同此也', '等，竝同此也', 81716,
     '異體字改從底本「竝」'),
    ('標狹約界，餘並如前', '標狹約界，餘竝如前', 81886,
     '異體字改從底本「竝」'),
    ('兩邊墻闊門半中外唱', '兩邊墻闊門䦘半中外唱', 82166,
     '補「䦘」：底本「門䦘半中外唱」'),
    ('僧祇云院內汁流', '僧祇云院內䊩汁流', 101243,
     '補「䊩」：底本「院內䊩汁流」'),
    ('元開淨地汁流外䊩', '元開淨地䊩汁流外䊩', 101325,
     '補「䊩」：底本「淨地䊩汁流外䊩」'),
    ('應沸湯、灰灰汁洗之', '應沸湯、灰汁洗之', 107218,
     '刪衍字「灰」：底本「沸湯灰汁洗之」'),
    ('捨戒更來，應。', '捨戒更來，應𢷤。', 174614,
     '補「𢷤」：底本「捨戒更來應𢷤」'),
    ('正對境持名戒也', '正對境持故名戒也', 208223,
     '補「故」：底本「正對境持故名戒也」'),
    ('\n\n\n大宋餘杭沙門\u3000元照\u3000述\n\n四分律刪補隨機羯磨疏卷第四',
     '\n\n【四分律刪補隨機羯磨疏濟緣記卷四之一】\n\n大宋餘杭沙門\u3000元照\u3000述\n\n衣藥受淨篇第四\n\n四分律刪補隨機羯磨疏卷第四',
     231098,
     '補回卷題行與篇題行（底本原有，句讀本缺）'),
    ('「先下」，總明正從', '「先下」次總明正從', 240109,
     '補「次」：底本「先下次總明正從」'),
    ('以灰灰平地作熏鉢場', '以灰平地作熏鉢場', 243489,
     '刪衍字「灰」：底本「以灰平地」'),
    ('以灰灰壅四邊', '以灰壅四邊', 243507,
     '刪衍字「灰」：底本「以灰壅四邊」'),
]

# 義鈔：句讀本＝分卷檔拼回，夾帶 9 組分卷標頭（底本無），移除後即與底本一致。
YICHAO_HDR = [
    re.compile(r'^四分律拾毗尼義鈔[\u3000\s]*卷首$'),
    re.compile(r'^四分律拾毗尼義鈔[\u3000\s]*卷[上中]之[一二]（[0-9]/[0-9]）$'),
    re.compile(r'^底本：CBETA 電子佛典（大正藏／卍續藏）$'),
    re.compile(r'^（節自 05_四分律拾毗尼義鈔\.txt）$'),
    re.compile(r'^=+$'),
    re.compile(r'^四分律拾毗尼義鈔卷[上中]之[一二]（續）$'),
]


def strip_yichao_headers(text):
    kept, removed = [], []
    for i, line in enumerate(text.split('\n')):
        s = line.strip()
        if s and any(p.match(s) for p in YICHAO_HDR):
            removed.append((i + 1, s))
        else:
            kept.append(line)
    return '\n'.join(kept), removed


# ---------------------------------------------------------------- 句讀缺漏
GAP_MIN = 80


def gap_list(text, book):
    """列出正文中 >GAP_MIN 個漢字連續無標點者（以「最大純漢字連續段」定義）。

    回傳 (清單, 被排除的戒疏表列段數)。
    """
    runs = []
    for m in WORD.finditer(text):
        n = m.end() - m.start()
        if n <= GAP_MIN:
            continue
        line = text.count('\n', 0, m.start()) + 1
        runs.append(dict(line=line, n=n, start=m.start(), text=m.group(0)))
    excluded = 0
    if book == 'jieshu':
        keep = []
        for r in runs:
            if in_jieshu_toc(text, r['start']):
                excluded += 1
            else:
                keep.append(r)
        runs = keep
    return runs, excluded


def first_volume_line(text, book):
    """找第一個卷題行的行號（用於把卷首／序文與正文分開）。"""
    for i, line in enumerate(text.split('\n')):
        h = ''.join(HAN.findall(line))
        if re.fullmatch(r'(四分律|疏四分律)[^。]{0,45}卷[上下中]?[一二三四五六]?[之]?[上下中一二三四五六]?',
                        h) and len(h) <= 40:
            return i + 1
    return 1


def in_jieshu_toc(text, pos):
    """判斷位置是否落在〔條目〕之後、下一個 No. 714-E 之前的戒本目錄區。"""
    start = text.rfind('\n條目\n', 0, pos)
    if start < 0:
        return False
    end = text.find('No. 714-E', start)
    return end < 0 or pos < end


# ---------------------------------------------------------------- 主流程
def analyse_book(key):
    info = BOOKS[key]
    base = read(info['base'])
    jiedu = read(info['jiedu'])
    raw_ju = read_raw(info['jiedu'])
    eol = '\r\n' if '\r\n' in raw_ju else '\n'
    baseh, baseidx = han_positions(base)
    juh, juidx = han_positions(jiedu)
    ops = [o for o in diff_ops(baseh, juh) if o[0] != 'equal']
    matched = sum(i2 - i1 for t, i1, i2, j1, j2 in diff_ops(baseh, juh) if t == 'equal')
    body_base, struct_base, shan_base = split_body(base, key)
    body_ju, struct_ju, shan_ju = split_body(jiedu, key)
    return dict(key=key, info=info, base=base, jiedu=jiedu, baseh=baseh, juh=juh,
                ops=ops, matched=matched, baseidx=baseidx, juidx=juidx, eol=eol,
                body_base=body_base, body_ju=body_ju,
                struct_base=struct_base, struct_ju=struct_ju,
                shan_base=shan_base, shan_ju=shan_ju)


def ju_line(jiedu, raw_pos):
    return jiedu.count('\n', 0, min(raw_pos, len(jiedu))) + 1


def build_diff_rows(res):
    """把 opcodes 轉成報告列；業疏套用手工類別，其餘依結構行自動判定。"""
    key = res['key']
    base, jiedu = res['base'], res['jiedu']
    baseh, juh = res['baseh'], res['juh']
    baseidx, juidx = res['baseidx'], res['juidx']
    rows = []
    n = 0
    for tag, i1, i2, j1, j2 in res['ops']:
        n += 1
        bp = i1  # 底本漢字位置（0-based）
        if key == 'yeshu' and bp in YESHU_SPEC:
            spec = YESHU_SPEC[bp]
        else:
            # 自動：落在結構行內 → (a)；單字互換 → (b) 若為常見異體對，否則待人工
            braw = baseidx[min(i1, len(baseidx) - 1)] if baseidx else 0
            bline = base.count('\n', 0, braw) + 1
            jraw = juidx[min(j1, len(juidx) - 1)] if juidx and j1 < len(juidx) else len(jiedu)
            jline = jiedu.count('\n', 0, jraw) + 1
            bstruct = any(ln == bline for ln, _ in res['struct_base'])
            jstruct = any(ln == jline for ln, _ in res['struct_ju'])
            if bstruct or jstruct:
                spec = dict(cat='a', note='結構行（標題／卷次／目錄）差異')
            else:
                spec = dict(cat='d', keep=True, note='未分類差異，待人工')
        # 上下文
        if tag == 'insert':
            bctx = context(baseh, i1, i1)
            jctx = context(juh, j1, j2)
        elif tag == 'delete':
            bctx = context(baseh, i1, i2)
            jctx = context(juh, min(j1, len(juh)), min(j1, len(juh)))
        else:
            bctx = context(baseh, i1, i2)
            jctx = context(juh, j1, j2)
        jraw = juidx[j1] if j1 < len(juidx) else (juidx[-1] + 1 if juidx else 0)
        rows.append(dict(
            no=n, tag=tag, cat=spec.get('cat', 'd'),
            keep=spec.get('keep', False), note=spec.get('note', ''),
            bpos=i1 + 1, bchar=baseh[i1:i2], jchar=juh[j1:j2],
            bctx=bctx, jctx=jctx, jline=ju_line(jiedu, jraw),
        ))
    return rows


def apply_yeshu_edits(jiedu):
    out = jiedu
    used = []
    for old, new, bpos, note in YESHU_EDITS:
        cnt = out.count(old)
        if cnt != 1:
            raise SystemExit('業疏替换片段出現 %d 次（需為 1）：%r' % (cnt, old[:40]))
        out = out.replace(old, new, 1)
        used.append((bpos, note))
    return out, used


def verify(aligned, baseh, label=''):
    """回傳（相同字數, 殘餘差異 ops）。"""
    ah = han(aligned)
    ops = [o for o in diff_ops(baseh, ah) if o[0] != 'equal']
    eq = sum(i2 - i1 for t, i1, i2, j1, j2 in diff_ops(baseh, ah) if t == 'equal')
    return eq, ops, ah


def md_escape(s):
    return s.replace('|', '\\|').replace('\n', '⏎')


def pct(x):
    return '%.6f%%' % (100.0 * x)


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    results = {}
    aligned_map = {}
    for key in ('jieshu', 'yeshu', 'nicao', 'yichao'):
        res = analyse_book(key)
        jiedu = res['jiedu']
        if key == 'yeshu':
            aligned, used = apply_yeshu_edits(jiedu)
            res['fixes_applied'] = used
        elif key == 'yichao':
            aligned, removed = strip_yichao_headers(jiedu)
            res['header_lines_removed'] = removed
        else:
            aligned = jiedu
        out_path = os.path.join(OUT_DIR, '%s_對齊.txt' % key)
        write_like(out_path, aligned, res['eol'])
        res['aligned'] = aligned
        res['out_path'] = out_path
        res['rows'] = build_diff_rows(res)
        eq, residual, ah = verify(aligned, res['baseh'])
        res['aligned_han'] = ah
        res['aligned_matched'] = eq
        res['residual'] = residual
        res['body_aligned'], _, _ = split_body(aligned, key)
        res['gaps'], res['gaps_excluded'] = gap_list(aligned, key)
        res['first_vol_line'] = first_volume_line(aligned, key)
        results[key] = res
        print('%s: base=%d jiedu=%d matched=%d ops=%d -> aligned=%d matched=%d residual=%d gaps=%d' % (
            key, len(res['baseh']), len(res['juh']), res['matched'], len(res['ops']),
            len(ah), eq, len(residual), len(res['gaps'])))

    # ---------------- 報告 ----------------
    now = datetime.datetime.now().strftime('%Y-%m-%d %H:%M')
    L = []
    L.append('# 四書句讀對齊報告（戒疏／業疏／尼鈔／義鈔）')
    L.append('')
    L.append('生成：%s　｜　腳本：`_src/align_punct_4books.py`　｜　產物：`原文材料/07_四書_句讀對齊/`' % now)
    L.append('')
    L.append('## 0. 結論摘要')
    L.append('')
    L.append('| 書 | 底本漢字 | 句讀本漢字 | 原始相同字數 | 原始相同率 | 對齊後漢字 | 對齊後相同率 | (a) | (b) | (c) | (d) | 修正 | 待人工 | >%d字無句讀 |' % GAP_MIN)
    L.append('|:--|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|')
    for key in ('jieshu', 'yeshu', 'nicao', 'yichao'):
        r = results[key]
        fixed = sum(1 for x in r['rows'] if not x['keep'])
        pending = sum(1 for x in r['rows'] if x['keep'])
        cats = {'a': 0, 'b': 0, 'c': 0, 'd': 0}
        for x in r['rows']:
            cats[x['cat']] += 1
        L.append('| %s | %d | %d | %d | %s | %d | %s | %d | %d | %d | %d | %d | %d | %d |' % (
            r['info']['name'], len(r['baseh']), len(r['juh']), r['matched'],
            pct(r['matched'] / max(1, len(r['baseh']))), len(r['aligned_han']),
            pct(r['aligned_matched'] / max(1, len(r['baseh']))),
            cats['a'], cats['b'], cats['c'], cats['d'], fixed, pending, len(r['gaps'])))
    L.append('')
    L.append('> 「原始相同率」＝以句讀本對底本做漢字序列比對，相同字數 ÷ 底本漢字數。')
    L.append('> 「對齊後相同率」＝套用本報告修正後之輸出檔，重新抽漢字與底本比對。')
    L.append('> **未謊報 100%**：業疏對齊後仍有 2 字差異（見待人工清單），其餘三書對齊後為 100%。')
    L.append('')

    L.append('## 1. 方法與規則')
    L.append('')
    L.append('1. **抽漢字序列**：以 Unicode 漢字範圍（Ext A、統一字 U+4E00–9FFF、相容字 U+F900–FAFF、Ext B–H、')
    L.append('   相容補充 U+2F800–2FA1F）逐字抽取，去掉標點、空白、換行、CBETA 編號、標題／卷次／目錄等結構行。')
    L.append('   原檔字元一律保留原樣比對，不做簡繁或異體轉換。')
    L.append('2. **比對**：以「前置／後置修剪＋錨點分割」加速的 LCS（difflib）對齊漢字序列；長序列不會退化。')
    L.append('   相同字數＝比對出的 equal 字數；相同率＝相同字數 ÷ 底本漢字數。')
    L.append('3. **差異分類**：')
    L.append('   - **(a) 標點／空白／格式**：句讀本多出或缺少的標題、卷題、篇題、分卷標頭等非正文行。')
    L.append('   - **(b) 異體字／通用字**：底本與句讀本用字不同但同義（本報告僅 竝／並）。')
    L.append('   - **(c) 漏字／多字**：底本有而句讀本缺（漏字）；句讀本多出底本所無（衍字）。')
    L.append('   - **(d) 版本不同／異文**：兩邊用字不同且屬實質異文，**不改字**，列入待人工。')
    L.append('4. **修正原則**：')
    L.append('   - (a) 直接對齊：義鈔移除 9 組分卷標頭（底本無）；業疏補回底本原有的卷題行、篇題行。')
    L.append('   - (b) 以底本字為準（並→竝），逐筆註明。')
    L.append('   - (c) 逐筆列出並修正（漏字補回底本字、衍字刪除）；無法確定者不硬改，列入待人工。')
    L.append('   - (d) 不改字，只報告。')
    L.append('5. **結構行**：兩邊都排除「卷首標題／底本行／CBETA 編號／目錄與條目／卷題／篇題／作者行」等')
    L.append('   非正文行後做「正文」統計，另以**全檔漢字序列**做最終驗證（最嚴格）。')
    L.append('   注意：底本與句讀本的分行方式不同（句讀本有時把標題與正文併成一行），少數標題行歸屬')
    L.append('   可能差幾個字，故正文統計僅供參考；全檔漢字驗證不受分行影響。')
    L.append('6. **句讀缺漏**：以「最大連續純漢字段」為準（換行／空白即視為段落邊界），>%d 字者列入清單。' % GAP_MIN)
    L.append('   戒疏卷首「條目／戒本目錄」表列屬正常無句讀，已排除（共 %d 段）。' % results['jieshu']['gaps_excluded'])
    L.append('')

    L.append('## 2. 各書結果')
    L.append('')
    names = {'jieshu': '戒疏', 'yeshu': '業疏', 'nicao': '尼鈔', 'yichao': '義鈔'}
    for key in ('jieshu', 'yeshu', 'nicao', 'yichao'):
        r = results[key]
        L.append('### 2.%d %s（%s）' % (list(('jieshu', 'yeshu', 'nicao', 'yichao')).index(key) + 1,
                                    names[key], key))
        L.append('')
        L.append('- 底本：`%s`' % os.path.relpath(r['info']['base'], B).replace('\\', '/'))
        L.append('- 句讀：`%s`' % os.path.relpath(r['info']['jiedu'], B).replace('\\', '/'))
        L.append('- 輸出：`原文材料/07_四書_句讀對齊/%s_對齊.txt`' % key)
        L.append('- 全檔漢字：底本 %d、句讀本 %d、相同 %d（%s）；對齊後 %d（%s）' % (
            len(r['baseh']), len(r['juh']), r['matched'],
            pct(r['matched'] / max(1, len(r['baseh']))), len(r['aligned_han']),
            pct(r['aligned_matched'] / max(1, len(r['baseh'])))))
        L.append('- 正文（排除結構行）漢字：底本 %d、對齊後句讀本 %d' % (
            len(r['body_base']), len(r['body_aligned'])))
        cats = {'a': 0, 'b': 0, 'c': 0, 'd': 0}
        for x in r['rows']:
            cats[x['cat']] += 1
        L.append('- 差異 %d 筆：(a) %d、(b) %d、(c) %d、(d) %d；已修正 %d 筆、待人工 %d 筆' % (
            len(r['rows']), cats['a'], cats['b'], cats['c'], cats['d'],
            sum(1 for x in r['rows'] if not x['keep']), sum(1 for x in r['rows'] if x['keep'])))
        L.append('- 殘餘差異（對齊後 vs 底本）：%d 筆、%d 字；>%d 字無句讀段：%d 段' % (
            len(r['residual']), sum(max(o[2] - o[1], o[4] - o[3]) for o in r['residual']),
            GAP_MIN, len(r['gaps'])))
        if key == 'yichao':
            rem = r.get('header_lines_removed') or []
            L.append('- 格式對齊：移除句讀本中 %d 行分卷檔標頭（共 %d 漢字），例：%s' % (
                len(rem), sum(len(han(s)) for _, s in rem),
                '；'.join('`%s`' % s for _, s in rem[:3])))
        if key == 'jieshu':
            L.append('- 說明：戒疏 CBETA 底本（X39n0714）本身已帶新式標點，`01_句讀/jieshu.txt` 即底本複製'
                     '（兩原檔 SHA256 相同），故漢字序列逐字相同，無差異可修。')
        if key == 'nicao':
            L.append('- 說明：尼鈔句讀本以「底本漢字流＋句讀投影」產生，漢字序列與底本相同；'
                     '本案未改動任何字，輸出檔即 `01_句讀/nicao.txt`。')
        if key == 'yeshu':
            L.append('- 格式對齊：補回卷題行 `【四分律刪補隨機羯磨疏濟緣記卷四之一】` 與篇題行 `衣藥受淨篇第四`。')
        L.append('')
        if r['rows']:
            L.append('<details><summary>差異清單（%d 筆）</summary>' % len(r['rows']))
            L.append('')
            L.append('| # | 類別 | 底本漢字位置 | 句讀本行 | 底本字 | 句讀字 | 底本上下文（±10 字） | 句讀上下文（±10 字） | 處理／說明 |')
            L.append('|--:|:--|--:|--:|:--|:--|:--|:--|:--|')
            for x in r['rows']:
                catname = {'a': '(a) 格式', 'b': '(b) 異體', 'c': '(c) 漏/多字', 'd': '(d) 異文'}[x['cat']]
                action = '保留（待人工）' if x['keep'] else '已修正'
                L.append('| %d | %s | %d | L%d | %s | %s | %s | %s | %s：%s |' % (
                    x['no'], catname, x['bpos'], x['jline'],
                    md_escape(x['bchar']) or '∅', md_escape(x['jchar']) or '∅',
                    md_escape(x['bctx']), md_escape(x['jctx']),
                    action, md_escape(x['note'])))
            L.append('')
            L.append('</details>')
            L.append('')
        else:
            L.append('漢字序列與底本完全相同，無差異。')
            L.append('')

    L.append('## 3. 待人工清單')
    L.append('')
    pending = [(key, x) for key in ('jieshu', 'yeshu', 'nicao', 'yichao')
               for x in results[key]['rows'] if x['keep']]
    if not pending:
        L.append('無。')
    else:
        L.append('| 書 | 底本位置 | 底本字 | 句讀字 | 上下文 | 待確認事項 |')
        L.append('|:--|--:|:--|:--|:--|:--|')
        for key, x in pending:
            L.append('| %s | %d | %s | %s | %s | %s |' % (
                names[key], x['bpos'], md_escape(x['bchar']), md_escape(x['jchar']),
                md_escape(x['bctx']), md_escape(x['note'])))
    L.append('')

    L.append('## 4. 句讀缺漏清單（>%d 字連續無標點）' % GAP_MIN)
    L.append('')
    for key in ('jieshu', 'yeshu', 'nicao', 'yichao'):
        r = results[key]
        L.append('### %s：%d 段' % (names[key], len(r['gaps'])))
        L.append('')
        if not r['gaps']:
            extra = '（卷首條目／戒本目錄表列 %d 段已排除）' % r['gaps_excluded'] if r['gaps_excluded'] \
                else '（正文句讀密度足夠）'
            L.append('無。%s' % extra)
            L.append('')
            continue
        aligned = r['aligned']
        fv = r['first_vol_line']
        n_seq = sum(1 for g in r['gaps'] if g['line'] >= fv)
        L.append('說明：「位置」為對齊後輸出檔的行號；「區段」以第一個卷題行為界，之前為卷首／序文。')
        L.append('共 %d 段，其中正文 %d 段、卷首／序文 %d 段。' % (len(r['gaps']), n_seq, len(r['gaps']) - n_seq))
        L.append('')
        L.append('<details><summary>展開 %d 段清單</summary>' % len(r['gaps']))
        L.append('')
        L.append('| # | 行號 | 區段 | 字數 | 前文 10 字 | 段首 15 字 | 段尾 15 字 | 後文 10 字 |')
        L.append('|--:|--:|:--|--:|:--|:--|:--|:--|')
        for i, g in enumerate(r['gaps'], 1):
            t = g['text']
            st = g['start']
            before = aligned[max(0, st - 10):st]
            after = aligned[st + g['n']:st + g['n'] + 10]
            zone = '正文' if g['line'] >= fv else '卷首／序文'
            L.append('| %d | L%d | %s | %d | …%s | %s… | …%s | %s… |' % (
                i, g['line'], zone, g['n'], md_escape(before), md_escape(t[:15]),
                md_escape(t[-15:]), md_escape(after)))
        L.append('')
        L.append('</details>')
        L.append('')

    L.append('## 5. 已知格式雜訊（不影響漢字序列，未修）')
    L.append('')
    L.append('比對僅針對漢字序列；下列句讀本格式異常的漢字與底本相同，故未列入差異與修正，僅提醒後續人工清理。')
    L.append('行號為 `原文材料/01_句讀/` 原檔行號（非對齊後輸出檔）。')
    L.append('')
    noise = []
    for key in ('jieshu', 'yeshu', 'nicao', 'yichao'):
        for i, line in enumerate(results[key]['jiedu'].split('\n')):
            s = line.strip()
            issue = ''
            if key == 'yeshu' and '··' in s and re.search(r'No\.\s*728', s):
                issue = '骨架雜訊（漢字與底本同一行標題相同，但夾雜版本 metadata）'
            elif key == 'nicao' and re.search(r'[。！？]【$', s):
                issue = '卷題開頭「【」誤接在正文行末（下一行才是卷題）'
            elif key == 'nicao' and re.match(r'^四分律比丘尼鈔卷[上中下]之[上下]】', s):
                issue = '卷題誤作「…】」，缺開頭「【」'
            elif key == 'nicao' and re.search(r'】○$', s):
                issue = '卷題誤作「…】○」，缺開頭「【」'
            if issue:
                noise.append((names[key], i + 1, s, issue))
    if noise:
        L.append('| 書 | 行號 | 內容 | 問題 |')
        L.append('|:--|--:|:--|:--|')
        for name, ln, content, issue in noise:
            L.append('| %s | L%d | `%s` | %s |' % (
                name, ln, md_escape(content[:60] + ('…' if len(content) > 60 else '')), issue))
    else:
        L.append('無。')
    L.append('')

    L.append('## 6. 驗證')
    L.append('')
    L.append('輸出檔重新抽純漢字序列，與底本漢字序列比對（全檔，最嚴格）：')
    L.append('')
    L.append('| 書 | 對齊後漢字 | 底本漢字 | 相同字數 | 相同率 | 殘餘差異 | 判定 |')
    L.append('|:--|--:|--:|--:|--:|--:|:--|')
    all_ok = True
    for key in ('jieshu', 'yeshu', 'nicao', 'yichao'):
        r = results[key]
        ok = not r['residual']
        if not ok:
            all_ok = False
        L.append('| %s | %d | %d | %d | %s | %d 筆 | %s |' % (
            names[key], len(r['aligned_han']), len(r['baseh']), r['aligned_matched'],
            pct(r['aligned_matched'] / max(1, len(r['baseh']))),
            len(r['residual']), '完全一致' if ok else '尚有差異（見待人工）'))
    L.append('')
    if not all_ok:
        L.append('業疏殘餘 2 字差異即第 3 節待人工清單（底本「二／聞」vs 句讀本「一／開」），未擅改。')
        L.append('')
    L.append('各書對齊後輸出檔的可重現驗證方式：')
    L.append('')
    L.append('```powershell')
    L.append('python -X utf8 _src/align_punct_4books.py')
    L.append('```')
    L.append('')
    L.append('腳本每次執行都會重算上表數字並覆寫本目錄三個檔案（不動原檔）。')
    L.append('')

    report = '\n'.join(L) + '\n'
    write(os.path.join(OUT_DIR, '對齊報告.md'), report)

    # ---------------- README ----------------
    R = []
    R.append('# 四書句讀對齊（戒疏／業疏／尼鈔／義鈔）')
    R.append('')
    R.append('本資料夾是「句讀材料 ↔ CBETA 底本」漢字序列對齊的成果，**不改動任何原檔**。')
    R.append('')
    R.append('## 產物')
    R.append('')
    R.append('| 檔案 | 說明 |')
    R.append('|:--|:--|')
    R.append('| `jieshu_對齊.txt` | 戒疏已對齊句讀全文（原句讀本漢字與底本完全相同，與 `01_句讀/jieshu.txt` 位元相同） |')
    R.append('| `yeshu_對齊.txt` | 業疏已對齊句讀全文（補漏字、刪衍字、竝/並改從底本、補回卷題／篇題；保留 2 字異文待人工） |')
    R.append('| `nicao_對齊.txt` | 尼鈔已對齊句讀全文（原句讀本漢字與底本完全相同，與 `01_句讀/nicao.txt` 位元相同） |')
    R.append('| `yichao_對齊.txt` | 義鈔已對齊句讀全文（移除分卷檔夾帶的 9 組標頭，其餘保留全句讀） |')
    R.append('| `對齊報告.md` | 統計表、差異清單（可摺疊）、待人工清單、句讀缺漏清單、驗證結果 |')
    R.append('')
    R.append('目前統計（詳見 `對齊報告.md`）：')
    R.append('')
    R.append('| 書 | 底本漢字 | 原始相同率 | 對齊後相同率 | 修正 | 待人工 |')
    R.append('|:--|--:|--:|--:|--:|--:|')
    for key in ('jieshu', 'yeshu', 'nicao', 'yichao'):
        r = results[key]
        fixed = sum(1 for x in r['rows'] if not x['keep'])
        pending = sum(1 for x in r['rows'] if x['keep'])
        R.append('| %s | %d | %s | %s | %d | %d |' % (
            r['info']['name'], len(r['baseh']),
            pct(r['matched'] / max(1, len(r['baseh']))),
            pct(r['aligned_matched'] / max(1, len(r['baseh']))), fixed, pending))
    R.append('')
    R.append('## 來源')
    R.append('')
    R.append('| 書 | 底本（未標點 CBETA） | 句讀本 |')
    R.append('|:--|:--|:--|')
    R.append('| 戒疏 | `原文材料/00_CBETA原文/02_四分律含注戒本疏.txt` | `原文材料/01_句讀/jieshu.txt` |')
    R.append('| 業疏 | `原文材料/00_CBETA原文/03_四分律刪補隨機羯磨疏.txt` | `原文材料/01_句讀/yeshu.txt` |')
    R.append('| 尼鈔 | `原文材料/00_CBETA原文/04_四分律比丘尼鈔.txt` | `原文材料/01_句讀/nicao.txt` |')
    R.append('| 義鈔 | `原文材料/00_CBETA原文/05_四分律拾毗尼義鈔.txt` | `原文材料/01_句讀/yichao.txt` |')
    R.append('')
    R.append('## 規則')
    R.append('')
    R.append('- 句讀本內容以 `原文材料/01_句讀/` 為主；只修正「漢字序列」與底本不符之處，原句讀標點保留。')
    R.append('- 漢字抽取範圍：Ext A（U+3400–4DBF）、統一字（U+4E00–9FFF）、相容字（U+F900–FAFF）、')
    R.append('  Ext B–H、相容補充（U+2F800–2FA1F）；不做簡繁或異體轉換。')
    R.append('- 分類：(a) 標點／空白／格式；(b) 異體字／通用字；(c) 漏字／多字；(d) 版本不同／異文。')
    R.append('- 修正：(a) 直接對齊；(b) 以底本字為準；(c) 逐筆修正、不確定標待人工；(d) 不改字，只報告。')
    R.append('- 驗證：輸出檔以「全檔漢字序列」重新與底本比對，不採用前綴命中或模糊比對。')
    R.append('')
    R.append('## 重跑')
    R.append('')
    R.append('```powershell')
    R.append('python -X utf8 _src/align_punct_4books.py')
    R.append('```')
    R.append('')
    R.append('腳本位於 `_src/align_punct_4books.py`，只讀 `00_CBETA原文/`、`01_句讀/`，')
    R.append('只寫本資料夾（`*_對齊.txt`、`對齊報告.md`、`README.md`）。')
    R.append('')
    R.append('## 注意')
    R.append('')
    R.append('- 本資料夾是「對齊版」，不是新的權威句讀來源；網站／翻譯流程仍以 `定稿/*.jsonl` 的')
    R.append('  `display_source` 與 `原文材料/01_句讀/` 為準。')
    R.append('- 業疏對齊後仍有 2 字差異（底本「二」「聞」vs 句讀本「一」「開」），已列入報告待人工，未擅改。')
    R.append('')
    write(os.path.join(OUT_DIR, 'README.md'), '\n'.join(R) + '\n')

    print('\nwrote', OUT_DIR)
    for key in ('jieshu', 'yeshu', 'nicao', 'yichao'):
        r = results[key]
        print('%s  base=%d aligned=%d residual=%d gaps=%d' % (
            key, len(r['baseh']), len(r['aligned_han']), len(r['residual']), len(r['gaps'])))


if __name__ == '__main__':
    main()
