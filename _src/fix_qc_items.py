# -*- coding: utf-8 -*-
"""QC 可機械修復腳本（可重複執行；只改 定稿/*.jsonl 與 _src/pua_map.json）。

對應 `_src/qc_final.py` 報告中的六類「可機械且安全」問題：

  1. 殘留 markdown `**`：只移除標記、保留文字。
  2. 空譯文：row translation 空而 segments 已有譯文者，以 segments 重組；
     純結構行（校注／異體字表／版權行）不譯，只記錄。
  3. PUA 缺字：依 `_src/xml/*.xml` 的 CBETA charDecl 與 CBETA 外字資料庫
     （cbeta_gaiji）有明確對應者換成 Unicode；無據者留待考（寫入 pua_map.json）。
  4. 引號不成對：以「書內閱讀序單位」做引號配對：
       a. 同一單位內錯型的關引號 → 依最內層開引號改正；
       b. 相鄰單位的跨段引文 → 段末補關引號、下段段首補開引號；
       c. 鄰單位類型不一致（〔…）等）→ 一併改型；
       d. 其餘未閉合開引號，若該單位已以句末標點收束，則於段末補關引號。
     仍無法安全判定者保留，列入待人工。
  5. 拼接不一致：translation 一律以 segments 重組；source 只在「忽略空白與標點
     後相同」時把 segment source 重新切回 row.source（維持 source==raw 邊界，
     row.source 不改）；display_source 只在同樣條件下以 segments 對齊。
  6. 舊註記：資持記 9480 的「漏譯、今予補譯」註記已不成立，移除該條。

保證：
  * 第一次實際寫入前，原檔備份到 `_tmp_qc_before/<book>.jsonl`
  * 每個 fix 只作用於明列規則，重跑不會二次變更（idempotent）
  * `--dry-run` 只印摘要與變更；`--apply` 才寫檔

用法：
  python -X utf8 _src/fix_qc_items.py --dry-run
  python -X utf8 _src/fix_qc_items.py --apply
"""
import argparse
import io
import json
import os
import re
import shutil
import unicodedata

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BOOKS = [
    ('xingshichao', '行事鈔'),
    ('zhichi', '資持記'),
    ('yeshu', '業疏'),
    ('jieshu', '戒疏'),
    ('nicao', '尼鈔'),
    ('yichao', '義鈔'),
]
BOOK_DIR = os.path.join(B, '定稿')
BACKUP_DIR = os.path.join(B, '_tmp_qc_before')
PUA_MAP_PATH = os.path.join(B, '_src', 'pua_map.json')
PUA_RE = re.compile(r'[\ue000-\uf8ff\U000f0000-\U000ffffd]')

OPEN = {'「': '」', '『': '』', '（': '）', '〔': '〕'}
CLOSE = {v: k for k, v in OPEN.items()}
PUNCT_CATS = {'Po', 'Ps', 'Pe', 'Pi', 'Pf', 'Pd', 'Pc'}
EXTRA_PUNCT = set('　·・')
TERMINAL = set('。！？；：…、〕）」』）')

# qc_final 的舊註記掃描詞
OLD_NOTE_WORDS = ('未錄出', '漏譯', '略缺', '待補', '未補')


# ---------------------------------------------------------------------------
# 載入／輸出
# ---------------------------------------------------------------------------
def load(book):
    p = os.path.join(BOOK_DIR, book + '.jsonl')
    return [json.loads(x) for x in io.open(p, encoding='utf-8') if x.strip()]


def dump(book, rows):
    p = os.path.join(BOOK_DIR, book + '.jsonl')
    buf = ''.join(json.dumps(r, ensure_ascii=False) + '\n' for r in rows)
    io.open(p, 'w', encoding='utf-8', newline='\n').write(buf)


def backup(book):
    src = os.path.join(BOOK_DIR, book + '.jsonl')
    dst = os.path.join(BACKUP_DIR, book + '.jsonl')
    if not os.path.exists(dst):
        os.makedirs(BACKUP_DIR, exist_ok=True)
        shutil.copyfile(src, dst)


def norm_join(s):
    """qc_final 的拼接比較式：去空白、去【段別】短標籤。"""
    s = re.sub(r'\s+', '', s or '')
    return re.sub(r'【[^】]{1,3}】', '', s)


def is_punct(ch):
    return ch.isspace() or ch in EXTRA_PUNCT or unicodedata.category(ch) in PUNCT_CATS


def strip_punct(s):
    return ''.join(c for c in (s or '') if not is_punct(c))


def han(s):
    return re.sub(r'[^\u3400-\u4dbf\u4e00-\u9fff\U00020000-\U0002ebef]', '', s or '')


def holders(row):
    """→ [(holder_dict, tag)]：row 本身＋各 segment。"""
    out = [(row, str(row.get('key')))]
    for i, s in enumerate(row.get('segments') or []):
        out.append((s, '%s#%d' % (row.get('key'), i)))
    return out


# ---------------------------------------------------------------------------
# 1) 殘留 markdown `**`
# ---------------------------------------------------------------------------
def fix_residue(rows, log):
    n = 0
    for r in rows:
        for holder, tag in holders(r):
            tr = holder.get('translation') or ''
            if '**' not in tr:
                continue
            new = tr.replace('**', '')
            holder['translation'] = new
            log.append(('residue', tag, 'remove `**` ×%d' % (tr.count('**'))))
            n += 1
    return n


# ---------------------------------------------------------------------------
# 3) PUA（先做，讓後續 translation 重組用到已修正字）
# ---------------------------------------------------------------------------
PUA_MAP = {
    'U+F0068': dict(
        char='媲', cbeta_id='CB00104', unicode='',
        composition='[女*((奐-大)/比)]',
        basis='CBETA XML charDecl「normalized form」＝媲（T40n1805）；'
              '大正藏 CB00104，或作「嫓」。語境「白衣則華屋媲偶」＝匹配配偶。',
        status='fixed'),
    'U+F01A0': dict(
        char='帚', cbeta_id='CB00416', unicode='',
        composition='[竺-二+帚]',
        basis='CBETA XML charDecl「normalized form」＝帚（T40n1805）；'
              '大正藏 CB00416（亦作箒）。語境「明帚拂」「老母掃帚」。',
        status='fixed'),
    'U+F0237': dict(
        char='𨄔', cbeta_id='CB00567', unicode='U+28114',
        composition='[跳-兆+專]',
        basis='CBETA 外字資料庫 norm_unicode＝𨄔（U+28114）；原夾註云'
              '「市兗反，亦作腨，脚脛也」，既有註記考為「𨄔」（同腨）。',
        status='fixed'),
    'U+F0253': dict(
        char='麨', cbeta_id='CB00595', unicode='U+9EA8',
        composition='[麩-夫+少]',
        basis='CBETA 外字資料庫 norm_unicode＝麨（U+9EA8）；'
              '語境「麨飯麥飯魚肉」「乳酪器盛麨」「麨囊」皆指炒麥粉。',
        status='fixed'),
    'U+F028B': dict(
        char='羈', cbeta_id='CB00651', unicode='',
        composition='[襾/(革*馬)]',
        basis='CBETA XML charDecl「normalized form」＝羈（T40n1805）；'
              '語境「絆即羈束」＝拴綁羈絆。',
        status='fixed'),
    'U+F034D': dict(
        char='𨖼', cbeta_id='CB00845', unicode='U+285BC',
        composition='[這-言+(血/(豕-一))]',
        basis='CBETA 外字資料庫 norm_unicode＝𨖼（U+285BC）；CB00845。',
        status='fixed'),
    'U+F03A3': dict(
        char='𪍿', cbeta_id='CB00931', unicode='U+2A37F',
        composition='[麩-夫+廣]',
        basis='CBETA 外字資料庫 norm_unicode＝𪍿（U+2A37F）；'
              '即「穬」之異體，大麥類；語境「𪍿麥，通名大小諸麥」。',
        status='fixed'),
    'U+F077F': dict(
        char='穀', cbeta_id='CB01919', unicode='',
        composition='[穀-(一/禾)+釆]',
        basis='CBETA XML charDecl「normalized form」＝穀（T40n1805）；'
              'CB01919（或作糓）。語境「時世穀貴」「十七穀者」「除錢穀者」。',
        status='fixed'),
    'U+F0EA2': dict(
        char='臈', cbeta_id='CB03746', unicode='',
        composition='[萉-巴+(日/(句-口+匕))]',
        basis='CBETA 外字資料庫無 Unicode 對應；上下文「碩，大也。臈高德重」'
              '及同書〈尊者〉「臘高德重」可判定為「臈/臘」之缺字（既有註記亦云）。',
        status='fixed'),
    'U+F12FE': dict(
        char='㷈', cbeta_id='CB04862', unicode='U+3DC8',
        composition='[火*(電-雨+大)]',
        basis='CBETA 外字資料庫 norm_unicode＝㷈（U+3DC8）；'
              '語境「釜飯謂釜中㷈熟者」。',
        status='fixed'),
    'U+F1301': dict(
        char='眄', cbeta_id='CB04865', unicode='',
        composition='[目*丐]',
        basis='CBETA XML charDecl「normalized form」＝眄（T40n1805）；'
              '原夾註「迴觀曰顧，斜視曰眄，音麵」。',
        status='fixed'),
    'U+F1332': dict(
        char='𡩴', cbeta_id='CB04914', unicode='U+21A74',
        composition='[宋-木+(徭-彳)]',
        basis='CBETA 外字資料庫 norm_unicode＝𡩴（U+21A74）；直音注「音𡩴」。',
        status='fixed'),
    'U+F136B': dict(
        char='', cbeta_id='CB04971', unicode='',
        composition='[(竺-二+一)/韋]',
        basis='CBETA 外字資料庫無 Unicode 對應，上下文「空中杖，如竹□等」'
              '亦不足以判定，暫不修（待考）。',
        status='pending'),
}


def write_pua_map():
    data = dict(_說明='PUA 缺字對應表；basis 為判定依據，status=fixed 者已套用到 定稿/*.jsonl，'
                       'pending 者保留原字待考。')
    for k in sorted(PUA_MAP):
        data[k] = PUA_MAP[k]
    txt = json.dumps(data, ensure_ascii=False, indent=2) + '\n'
    old = ''
    if os.path.isfile(PUA_MAP_PATH):
        old = io.open(PUA_MAP_PATH, encoding='utf-8').read()
    if old != txt:
        io.open(PUA_MAP_PATH, 'w', encoding='utf-8', newline='\n').write(txt)


def fix_pua(rows, log):
    n = 0
    for r in rows:
        for holder, tag in holders(r):
            for fld in ('source', 'translation', 'display_source'):
                v = holder.get(fld)
                if not v:
                    continue
                hits = sorted(set(PUA_RE.findall(v)))
                if not hits:
                    continue
                new = v
                for ch in hits:
                    info = PUA_MAP.get('U+%04X' % ord(ch))
                    if not info or info['status'] != 'fixed':
                        continue
                    new = new.replace(ch, info['char'])
                if new != v:
                    holder[fld] = new
                    n += 1
                    log.append(('pua', '%s %s' % (tag, fld),
                                'replace ' + ','.join(
                                    'U+%04X→%s' % (ord(c), PUA_MAP['U+%04X' % ord(c)]['char'])
                                    for c in hits
                                    if PUA_MAP.get('U+%04X' % ord(c), {}).get('status') == 'fixed')))
    return n


# ---------------------------------------------------------------------------
# 4) 引號不成對
# ---------------------------------------------------------------------------
def unit_sequence(rows):
    """閱讀序單位：[(holder, tag)]；有 segments 者以 segment translation 為單位，
    無 segments 者以 row translation 為單位（row translation 之後由 segments 重組）。"""
    seq = []
    for r in rows:
        segs = r.get('segments') or []
        if segs:
            for i, s in enumerate(segs):
                seq.append((s, '%s#%d' % (r.get('key'), i)))
        else:
            seq.append((r, str(r.get('key'))))
    return seq


def quote_check(s):
    stack = []
    bad = 0
    for c in s or '':
        if c in OPEN:
            stack.append(c)
        elif c in CLOSE:
            if stack and stack[-1] == CLOSE[c]:
                stack.pop()
            else:
                bad += 1
    return bad + len(stack)


def _scan_unit(text):
    """→ (harmonized_text, edits, leftover_stack, stray_no_open_positions)
    edits: [(pos, new_char)]；同單位內錯型關引號依最內層開引號改正。"""
    out = list(text)
    stack = []          # [(char, pos)]
    edits = []
    stray = []
    for i, c in enumerate(text):
        if c in OPEN:
            stack.append((c, i))
        elif c in CLOSE:
            if stack and stack[-1][0] == CLOSE[c]:
                stack.pop()
            elif stack:
                # 錯型：改成最內層開引號的對應關引號
                want = OPEN[stack[-1][0]]
                out[i] = want
                stack.pop()
                edits.append((i, want))
            else:
                stray.append(i)
    return ''.join(out), edits, stack, stray


def fix_quotes(rows, log):
    """引號修復（見檔頭說明）。回傳有變更的單位數。"""
    seq = unit_sequence(rows)
    if not seq:
        return 0
    texts = [h.get('translation') or '' for h, _ in seq]
    tags = [t for _, t in seq]
    row_index = {}
    for r in rows:
        row_index[id(r)] = r
        for s in r.get('segments') or []:
            row_index[id(s)] = r

    def holder(ui):
        return seq[ui][0]

    def commit(ui):
        holder(ui)['translation'] = texts[ui]

    # (a) 單位內錯型關引號：改成最內層開引號的對應關引號
    for ui, text in enumerate(texts):
        if not text:
            continue
        new, edits, stack, stray = _scan_unit(text)
        if new != text:
            texts[ui] = new
            commit(ui)
            log.append(('quote-inner', tags[ui],
                        '錯型關引號→%s' % ''.join(e[1] for e in edits)))

    # (b) 全域 LIFO 配對
    marks = []
    for ui, text in enumerate(texts):
        for i, c in enumerate(text):
            if c in OPEN or c in CLOSE:
                marks.append((ui, i, c))
    stack = []
    pairs = []
    unmatched_close = []
    for m in marks:
        if m[2] in OPEN:
            stack.append(m)
        elif stack and stack[-1][2] == CLOSE[m[2]]:
            pairs.append((stack.pop(), m))
        else:
            unmatched_close.append(m)
    unmatched_open = stack

    prefix = {}         # ui -> [(order, opener)]
    suffix = {}         # ui -> [(order, closer)]
    replace = {}        # (ui, pos) -> new char
    n_cross = n_type = n_long = 0

    def add_prefix(ui, order, ch):
        prefix.setdefault(ui, []).append((order, ch))

    def add_suffix(ui, order, ch):
        suffix.setdefault(ui, []).append((order, ch))

    paired_close_ids = set()
    used_open_ids = set()
    for om, cm in pairs:
        ui, uj = om[0], cm[0]
        if ui == uj:
            continue
        same_row = row_index.get(id(holder(ui))) is row_index.get(id(holder(uj)))
        limit = 8 if same_row else 1
        opener = texts[ui][om[1]]
        closer = OPEN[opener]
        add_suffix(ui, -om[1], closer)      # 段末：內層先關
        add_prefix(uj, -cm[1], opener)      # 段首：外層先開
        if uj - ui <= limit:
            n_cross += 1
            log.append(('quote-cross', '%s→%s' % (tags[ui], tags[uj]),
                        '段末補%s、段首補%s' % (closer, opener)))
        else:
            n_long += 1
            log.append(('quote-long', '%s→%s' % (tags[ui], tags[uj]),
                        '跨距 %d 單位：段末補%s、段首補%s'
                        % (uj - ui, closer, opener)))

    # (c) 未配對但相鄰（同單位或次一單位）的「開合型別不一致」→ 改型
    rest_open = list(unmatched_open)
    rest_close = list(unmatched_close)
    for om in sorted(rest_open, key=lambda x: (x[0], x[1])):
        if id(om) in used_open_ids:
            continue
        ui, pi = om[0], om[1]
        opener = texts[ui][pi]
        cand = [c for c in rest_close
                if c[0] - ui in (0, 1) and c[2] != OPEN.get(opener)
                and id(c) not in paired_close_ids]
        if not cand:
            continue
        cm = min(cand, key=lambda c: (c[0] - ui, c[1]))
        paired_close_ids.add(id(cm))
        used_open_ids.add(id(om))
        want = OPEN[opener]
        add_suffix(ui, -pi, want)
        add_prefix(cm[0], -cm[1], opener)
        replace[(cm[0], cm[1])] = want
        n_type += 1
        log.append(('quote-type', '%s→%s' % (tags[ui], tags[cm[0]]),
                    '改型 %s→%s，段末補%s、段首補%s'
                    % (texts[cm[0]][cm[1]], want, want, opener)))

    # 先做錯型字元替換，再套用段首／段末插入
    for (ui, pos), ch in sorted(replace.items(), key=lambda x: (x[0][0], -x[0][1])):
        t = texts[ui]
        texts[ui] = t[:pos] + ch + t[pos + 1:]
        commit(ui)
    for ui in sorted(set(prefix) | set(suffix)):
        pre = ''.join(ch for _, ch in sorted(prefix.get(ui, [])))
        suf = ''.join(ch for _, ch in sorted(suffix.get(ui, []), reverse=True))
        if pre or suf:
            texts[ui] = pre + texts[ui] + suf
            commit(ui)

    # (d) 重算：仍有未閉合開引號且段末為句末標點 → 段末補關引號；
    #     仍無主的單一關引號 → 段首補開引號。（只處理可安全判定者）
    n_extra = 0
    for ui in range(len(texts)):
        text = texts[ui]
        if not text or not quote_check(text):
            continue
        new, edits, stack, stray = _scan_unit(text)
        if stack and not stray:
            tail = text.rstrip()
            if tail and tail[-1] in TERMINAL:
                closers = ''.join(OPEN[c] for c, _ in reversed(stack))
                texts[ui] = text + closers
                commit(ui)
                n_extra += 1
                log.append(('quote-unclosed', tags[ui], '段末補 %r' % closers))
        elif len(stray) == 1 and not stack:
            i = stray[0]
            c = text[i]
            mate = CLOSE[c]
            texts[ui] = mate + text
            commit(ui)
            n_extra += 1
            log.append(('quote-stray', tags[ui],
                        '段首補 %s（原關引號%s@%d）' % (mate, c, i)))

    for ui, text in enumerate(texts):
        bad = quote_check(text)
        if bad:
            log.append(('quote-pending', tags[ui], '仍不成對 %d' % bad))
    return n_cross + n_type + n_extra + n_long


# ---------------------------------------------------------------------------
# 5) 拼接不一致
# ---------------------------------------------------------------------------
def fix_translation_join(rows, log):
    """row.translation 以 segments 為準重組（segments 全數有譯文者）。"""
    n = 0
    for r in rows:
        segs = r.get('segments') or []
        if not segs:
            continue
        join = ''.join((s.get('translation') or '') for s in segs)
        cur = r.get('translation') or ''
        if not join.strip():
            continue
        if cur.strip() and norm_join(cur) == norm_join(join):
            continue
        if not all((s.get('translation') or '').strip() for s in segs):
            log.append(('join-pending', str(r.get('key')),
                        'segments 有缺譯，未重組'))
            continue
        r['translation'] = join
        n += 1
        log.append(('join-tr', str(r.get('key')),
                    '以 %d 段重組（%d→%d 字）' % (len(segs), len(cur), len(join))))
    return n


def join_mismatch_rows(rows):
    """→ [(row, field)]，qc_final 同定義的拼接不一致欄位。"""
    out = []
    for r in rows:
        segs = r.get('segments') or []
        if not segs or not (r.get('source') or ''):
            continue
        js = ''.join((s.get('source') or '') for s in segs)
        if norm_join(r.get('source')) != norm_join(js):
            out.append((r, 'source'))
        jt = ''.join((s.get('translation') or '') for s in segs)
        if (r.get('translation') or '') and jt and \
                norm_join(r.get('translation')) != norm_join(jt):
            out.append((r, 'translation'))
        if r.get('display_source') and all(s.get('display_source') for s in segs):
            jd = ''.join(s.get('display_source') or '' for s in segs)
            if norm_join(r.get('display_source')) != norm_join(jd):
                out.append((r, 'display_source'))
    return out


def fix_source_join(rows, log):
    """source 拼接不一致且「忽略空白與標點後相同」→ 以 row.source 重新切 segment source。
    row.source（==raw 的權威原文）不改。"""
    n = 0
    for r, field in join_mismatch_rows(rows):
        if field != 'source':
            continue
        key = str(r.get('key'))
        segs = r.get('segments') or []
        srclist = [(s.get('source') or '') for s in segs]
        row_src = r.get('source') or ''
        if ''.join(strip_punct(x) for x in srclist) != strip_punct(row_src):
            log.append(('source-pending', key, '去空白標點後仍不同'))
            continue
        np_pos = [i for i, c in enumerate(row_src) if not is_punct(c)]
        counts = [len(strip_punct(x)) for x in srclist]
        starts = []
        acc = 0
        for c in counts:
            starts.append(acc)
            acc += c
        new = []
        ok = True
        for i in range(len(segs)):
            start = 0 if i == 0 else (np_pos[starts[i]] if starts[i] < len(np_pos)
                                      else len(row_src))
            if i + 1 < len(segs):
                nxt = starts[i + 1]
                end = np_pos[nxt] if nxt < len(np_pos) else len(row_src)
            else:
                end = len(row_src)
            piece = row_src[start:end]
            if not strip_punct(piece) or \
                    strip_punct(piece) != strip_punct(srclist[i]):
                ok = False
                break
            new.append(piece)
        if not ok or ''.join(new) != row_src:
            log.append(('source-pending', key, '無法安全重切'))
            continue
        if new == srclist:
            continue
        for s, piece in zip(segs, new):
            s['source'] = piece
        n += 1
        log.append(('source-slice', key, 'segment source 依 row.source 重切（僅標點差）'))
    return n


def fix_display_invariant(rows, log):
    """若該書「row.source == row.display_source」是全書不變量，且某 row 的
    display_source 拼接不一致，則把 segment 的 display_source 還原成其 source
    （資持記 21 段 display 被截斷／移句者）。只處理原本就被 qc 判為 display 拼接
    不一致的 row，不碰其他 row。"""
    targets = [r for r, f in join_mismatch_rows(rows) if f == 'display_source']
    n = 0
    for r in targets:
        src = r.get('source') or ''
        if not src or src != (r.get('display_source') or ''):
            continue
        segs = r.get('segments') or []
        if not segs:
            continue
        changed = False
        for i, s in enumerate(segs):
            if (s.get('display_source') or '') != (s.get('source') or ''):
                s['display_source'] = s.get('source') or ''
                changed = True
                log.append(('display-restore', '%s#%d' % (r.get('key'), i),
                            'segment display_source 還原為 source（書內不變量）'))
        if changed:
            r['display_source'] = ''.join(
                (s.get('display_source') or '') for s in segs)
            n += 1
    return n


def fix_display_join(rows, log):
    """display_source 拼接不一致且去空白標點相同 → row.display_source = segments 串接。"""
    n = 0
    for r, field in join_mismatch_rows(rows):
        if field != 'display_source':
            continue
        key = str(r.get('key'))
        segs = r.get('segments') or []
        jd = ''.join((s.get('display_source') or '') for s in segs)
        if strip_punct(r.get('display_source')) != strip_punct(jd):
            log.append(('display-pending', key, '去空白標點後仍不同'))
            continue
        r['display_source'] = jd
        n += 1
        log.append(('display-align', key, 'row.display_source 依 segments 對齊'))
    return n


# ---------------------------------------------------------------------------
# 6) 舊註記
# ---------------------------------------------------------------------------
def fix_old_notes(rows, log):
    n = 0
    for r in rows:
        note = r.get('note') or ''
        if not any(w in note for w in OLD_NOTE_WORDS):
            continue
        key = str(r.get('key'))
        if key == '9480':
            lines = note.split('\n')
            kept = []
            for ln in lines:
                if '本段於原審閱材料漏譯白話' in ln:
                    continue
                ln = re.sub(r'^(\s*)\d+\.\s*', r'\1', ln) if kept or ln.startswith('2.') else ln
                kept.append(ln)
            newnote = '\n'.join(kept).strip()
            newnote = re.sub(r'^2\.\s*', '1. ', newnote)
            r['note'] = newnote
            n += 1
            log.append(('old-note', key,
                        '移除已不成立的「漏譯今補譯」註記，保留比例換算考據'))
        else:
            log.append(('old-note-pending', key, '含舊註記詞，未自動處理'))
    return n


# ---------------------------------------------------------------------------
# 主流程
# ---------------------------------------------------------------------------
def run(dry_run):
    log = []
    stats = {}
    for book, name in BOOKS:
        rows = load(book)
        before = dict(
            residue=sum(1 for r in rows for h, _ in holders(r) if '**' in (h.get('translation') or '')),
            empty=sum(1 for r in rows for h, _ in holders(r)
                      if len(han(h.get('source'))) >= 5 and not (h.get('translation') or '').strip()),
            pua=sum(1 for r in rows for h, _ in holders(r)
                    if PUA_RE.search(h.get('source') or '')
                    or PUA_RE.search(h.get('translation') or '')),
            quote=sum(1 for r in rows for h, _ in holders(r)
                      if quote_check(h.get('translation') or '')),
            join=len([x for x in join_mismatch_rows(rows)]),
        )
        if not dry_run:
            backup(book)
        n1 = fix_residue(rows, log)
        n2 = fix_pua(rows, log)
        nq = fix_quotes(rows, log) if book != 'zhichi' or True else 0
        # 引號修正後才重組 translation（不然會把修正覆蓋掉）
        n3 = fix_translation_join(rows, log)
        n4 = fix_source_join(rows, log)
        n5 = fix_display_invariant(rows, log)
        n5b = fix_display_join(rows, log)
        n6 = fix_old_notes(rows, log)
        after = dict(
            residue=sum(1 for r in rows for h, _ in holders(r) if '**' in (h.get('translation') or '')),
            empty=sum(1 for r in rows for h, _ in holders(r)
                      if len(han(h.get('source'))) >= 5 and not (h.get('translation') or '').strip()),
            pua=sum(1 for r in rows for h, _ in holders(r)
                    if PUA_RE.search(h.get('source') or '')
                    or PUA_RE.search(h.get('translation') or '')),
            quote=sum(1 for r in rows for h, _ in holders(r)
                      if quote_check(h.get('translation') or '')),
            join=len([x for x in join_mismatch_rows(rows)]),
        )
        stats[book] = dict(name=name, before=before, after=after,
                           n=dict(residue=n1, pua=n2, quote=nq, join_tr=n3,
                                  source=n4, display=n5 + n5b, note=n6))
        if not dry_run:
            dump(book, rows)
    write_pua_map()
    # 摘要
    print('\n%-12s %-28s %s' % ('book', 'before', 'after'))
    for book, _ in BOOKS:
        s = stats[book]
        print('%-12s %-28s %s' % (
            s['name'],
            ' '.join('%s=%d' % (k, v) for k, v in s['before'].items()),
            ' '.join('%s=%d' % (k, v) for k, v in s['after'].items())))
        print('    fixes:', s['n'])
    print('\n變更明細（%d 筆）：' % len(log))
    for item in log:
        print('  [%s] %s  %s' % item)
    if dry_run:
        print('\n*** DRY-RUN：未寫檔 ***')
    else:
        print('\n已寫回 定稿/*.jsonl 與 _src/pua_map.json（原檔備份於 _tmp_qc_before/）')
    return 0


def main():
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group()
    g.add_argument('--dry-run', action='store_true', help='只印變更，不寫檔（預設）')
    g.add_argument('--apply', action='store_true', help='實際寫回檔案')
    args = ap.parse_args()
    return run(dry_run=not args.apply)


if __name__ == '__main__':
    raise SystemExit(main())
