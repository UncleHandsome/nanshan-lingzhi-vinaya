# -*- coding: utf-8 -*-
"""REPORT_15 定稿夾註版：把六書定稿 source / display_source 換成「含夾註」版。

唯一夾註來源
------------
`原文/加註/<book>.txt`：TXT 原文 + 〔…〕夾註（把〔…〕拿掉後與 TXT 逐字元相同）。
本檔只把母本里的夾註原文插回 `定稿/<book>.jsonl` 的 `source` 與
`display_source`（含 segments 內同名欄位），不改任何其他欄位、不改白話。

位置換算（不用相似度猜）
------------------------
1. 母本解析：逐一字元掃描，`〔…〕` 內為夾註；記錄每條夾註前面已有幾個
   「母本本文漢字」= 全域本文漢字位置 p（0-based）。母本漢字序即 TXT 序。
2. 定稿逐列精確對位（只接受完全相等，不做模糊比對）：
   a) 先用 raw_start/raw_end 換算到母本本文座標（五書 raw 即 TXT 漢字流；
      《資持記》raw 是含註漢字流，需扣掉註內漢字），整段漢字序必須
      與母本該區間逐字元相等。
   b) 否則在母本全書本文漢字流中找「全書唯一」的完全相等片段（唯一才接受）。
   c) 再否則列人工清單，該列不改。
   對位成功且 display_source／segments 漢字序一致者，才把落在該列本文區間
   內的夾註依 p 換算成「段內第 k 個本文漢字之前」插入。
3. 已在：夾註原文（去空白）已出現在該段 source/display 者跳過（視為已在）。
   《資持記》因 source 本來就取自含〔〕的 TXT，改以「全書 source 已含」
   判定已在，避免重複插入；另排除卷末校勘（校注／異文表）列。
4. 插入驗證：把新文字中「本次插入的連續片段」精確移除後，必須與舊文字
   逐字元完全相同；且去掉所有〔…〕後本文漢字序不變。

用法
----
  python -X utf8 _src/apply_annotated_source.py --dry-run
  python -X utf8 _src/apply_annotated_source.py --apply
  python -X utf8 _src/apply_annotated_source.py --dry-run --book xingshichao
  python -X utf8 _src/apply_annotated_source.py --apply --book xingshichao,zhichi

--dry-run 只統計並寫 REPORT，不動 jsonl；--apply 先備份到
`_備份_定稿夾註版_20261201/`（該資料夾自帶 .gitignore，不入版控），再原子替換。
"""
import argparse
import bisect
import difflib
import io
import json
import os
import re
import shutil
import sys

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BOOKS = ('xingshichao', 'zhichi', 'yeshu', 'jieshu', 'nicao', 'yichao')
BOOK_NAME = {
    'xingshichao': '行事鈔', 'zhichi': '資持記', 'yeshu': '業疏',
    'jieshu': '戒疏', 'nicao': '尼鈔', 'yichao': '義鈔',
}
# 五書 raw_start/raw_end 以 TXT_句讀校定 的漢字流計；資持記無可靠底本，
# raw 位移是 TXT/資持記 的「含註漢字流」。
RAW_FILES = {
    'xingshichao': 'TXT_句讀校定/xingshichao.txt',
    'yeshu': 'TXT_句讀校定/yeshu.txt',
    'jieshu': 'TXT_句讀校定/jieshu.txt',
    'nicao': 'TXT_句讀校定/nicao.txt',
    'yichao': 'TXT_句讀校定/yichao.txt',
}
MOTHER = os.path.join(B, '原文', '加註')
DING = os.path.join(B, '定稿')
BACKUP = os.path.join(B, '_備份_定稿夾註版_20261201')
REPORT = os.path.join(B, '_src', 'REPORT_15_定稿夾註版.md')
# 《資持記》source 本來就由含〔〕的 TXT/資持記 建成（已含 2,654 條既存夾註），
# 依「若整書 source 已含〔〕，原則上不需要再插」的規則，本輪不插；
# 母本有而 source 無同文者列入人工清單（多為校勘變體／重複內容）。
NO_INSERT_BOOKS = {'zhichi': 'source 已由含〔〕的 TXT/資持記 建成，不再插入（避免重複）'}
HAN = re.compile(r'[\u4e00-\u9fff]')
# 戒疏等書原文里的科判標記【疏】【記】【律】【註】：定稿 source 多半已去掉，
# 對位時兩邊都視為非本文（只影響位置換算，不改文字）。
LBL = re.compile(r'【(疏|記|律|註)】')


def rd(p):
    return io.open(p, encoding='utf-8').read()


def wr(p, s):
    d = os.path.dirname(p)
    if d and not os.path.isdir(d):
        os.makedirs(d)
    io.open(p, 'w', encoding='utf-8', newline='\n').write(s)


def is_han(c):
    return bool(HAN.match(c))


def han(s):
    return ''.join(HAN.findall(s or ''))


def norm(s):
    return re.sub(r'\s+', '', s or '')


def strip_notes_text(s):
    """去掉所有〔…〕（支援巢狀），回傳本文文字。"""
    out = []
    depth = 0
    for c in s or '':
        if c == '〔':
            depth += 1
        elif c == '〕':
            if depth > 0:
                depth -= 1
        elif depth == 0:
            out.append(c)
    return ''.join(out)


def strip_notes_map(s):
    """同 strip_notes_text，另回傳每個本文 char 在原字串中的 index。"""
    out = []
    pos = []
    depth = 0
    for i, c in enumerate(s or ''):
        if c == '〔':
            depth += 1
        elif c == '〕':
            if depth > 0:
                depth -= 1
        elif depth == 0:
            out.append(c)
            pos.append(i)
    return ''.join(out), pos


def body_info(s):
    """本文漢字序 + 每個本文漢字在原字串中的 char index。

    本文＝去掉〔…〕夾註、再去掉科判標記【疏】【記】【律】【註】後的文字。
    回傳的 index 是「原字串 s」的位置，供插入用。
    """
    t, tpos = strip_notes_map(s)
    lab_pos = set()
    for m in LBL.finditer(t):
        for j in range(m.start(), m.end()):
            lab_pos.add(j)
    out = []
    idx = []
    for j, c in enumerate(t):
        if j in lab_pos:
            continue
        if is_han(c):
            out.append(c)
            idx.append(tpos[j])
    return ''.join(out), idx


# PUA 缺字對照（母本保留 PUA；定稿 source 有些已換成對應字，判定「已在」時視為同字）
def _load_pua():
    m = {}
    for fn in ('pua_map.json', 'pua_map_extra.json'):
        p = os.path.join(B, '_src', fn)
        if not os.path.exists(p):
            continue
        d = json.load(io.open(p, encoding='utf-8'))
        for k, v in d.items():
            if not k.startswith('U+'):
                continue
            ch = (v or {}).get('char') or ''
            if ch:
                m[chr(int(k[2:], 16))] = ch
    return m


_PUA = _load_pua()


def trans_pua(s):
    if not _PUA:
        return s or ''
    return ''.join(_PUA.get(c, c) for c in (s or ''))


def norm_for_present(s):
    """判定「夾註已在」用的正規化：PUA 對照 + 去空白。"""
    return re.sub(r'\s+', '', trans_pua(s))


# ---------------------------------------------------------------- 母本解析
def parse_mother(book):
    t = rd(os.path.join(MOTHER, book + '.txt'))
    body = []
    notes = []
    depth = 0
    note_start = None
    note_buf = []
    for ch in t:
        if ch == '〔':
            if depth == 0:
                note_start = len(body)
                note_buf = []
            else:
                note_buf.append(ch)
            depth += 1
        elif ch == '〕':
            if depth == 0:
                body.append(ch)
            else:
                depth -= 1
                if depth == 0:
                    notes.append((note_start, ''.join(note_buf)))
                else:
                    note_buf.append(ch)
        else:
            if depth == 0:
                body.append(ch)
            else:
                note_buf.append(ch)
    ptext = ''.join(body)
    lab_char = [False] * len(ptext)
    for m in LBL.finditer(ptext):
        for j in range(m.start(), m.end()):
            lab_char[j] = True
    m_char = [i for i, c in enumerate(ptext) if is_han(c)]
    M_all = ''.join(ptext[i] for i in m_char)   # 母本本文漢字（含科判標記字）
    lab = [lab_char[i] for i in m_char]
    M_body = ''.join(M_all[i] for i, x in enumerate(lab) if not x)
    ub = [0] * (len(M_all) + 1)                 # M_all 位置 → M_body 位置
    j = 0
    for i, x in enumerate(lab):
        ub[i] = j
        if not x:
            j += 1
    ub[len(M_all)] = j
    notes2 = []
    for cp, nt in notes:
        p_all = bisect.bisect_left(m_char, cp)
        notes2.append({'p_all': p_all, 'p_body': ub[p_all], 'note': nt})
    # raw 位移 → M_body 位移換算表
    if book in RAW_FILES:
        conv = ub                              # raw 漢字流 == M_all
    else:
        conv = [0]                             # raw 漢字流是含註漢字流
        depth = 0
        for ch in t:
            if ch == '〔':
                depth += 1
            elif ch == '〕':
                depth -= 1
            elif is_han(ch):
                conv.append(conv[-1] + (0 if depth > 0 else 1))
    return {'ptext': ptext, 'notes': notes2, 'M_all': M_all, 'lab': lab,
            'M_body': M_body, 'ub': ub, 'conv': conv}


# ---------------------------------------------------------------- 定稿對位
def load_rows(book):
    p = os.path.join(DING, book + '.jsonl')
    return [json.loads(x) for x in io.open(p, encoding='utf-8') if x.strip()]


def match_rows(book, mth):
    """回傳 (rows, out)。out 每項 {row, bh, pos, how}；pos=None 表無法精確對位。"""
    M = mth['M_body']
    conv = mth['conv']
    rows = load_rows(book)
    out = []
    for r in rows:
        bh, _ = body_info(r.get('source') or '')
        a = int(r.get('raw_start', -1) or -1)
        e = int(r.get('raw_end', -1) or -1)
        pos = None
        how = ''
        if 0 <= a < e < len(conv):
            sb, eb = conv[a], conv[e]
            if M[sb:eb] == bh:
                pos, how = sb, 'raw'
        out.append({'row': r, 'bh': bh, 'pos': pos, 'how': how})
    # 全域唯一完全相等補位
    for x in out:
        if x['pos'] is not None or not x['bh']:
            continue
        q = M.find(x['bh'])
        if q >= 0 and M.find(x['bh'], q + 1) < 0:
            x['pos'], x['how'] = q, 'global'
    # 重疊衝突：衝突雙方都視為不可用（區間可能重疊，位置不可信）
    placed = [x for x in out if x['pos'] is not None]
    placed.sort(key=lambda x: (x['pos'], -len(x['bh'])))
    bad_ids = set()
    end = -1
    endrow = None
    for x in placed:
        if x['pos'] < end:
            bad_ids.add(id(x))
            if endrow is not None:
                bad_ids.add(id(endrow))
        if x['pos'] + len(x['bh']) > end:
            end = x['pos'] + len(x['bh'])
            endrow = x
    blocked = []
    for x in placed:
        if id(x) in bad_ids:
            blocked.append({'row': x['row'], 'start': x['pos'],
                            'end': x['pos'] + len(x['bh']), 'how': x['how']})
            x['pos'] = None
            x['how'] = 'overlap'
    placed = [x for x in out if x['pos'] is not None]
    placed.sort(key=lambda x: x['pos'])
    return rows, out, placed, blocked


def row_field_check(row):
    """檢查 display/segment 的漢字序是否與 source 一致；回傳 (ok, reason)。"""
    src_body, _ = body_info(row.get('source') or '')
    if row.get('display_source') is not None:
        d, _ = body_info(row.get('display_source') or '')
        if d != src_body:
            return False, 'row.display_source 漢字序 != row.source'
    segs = row.get('segments') or []
    if segs:
        cat = ''
        for i, s in enumerate(segs):
            b, _ = body_info(s.get('source') or '')
            cat += b
            if s.get('display_source') is not None:
                d, _ = body_info(s.get('display_source') or '')
                if d != b:
                    return False, 'segments[%d].display_source 漢字序 != source' % i
        if cat != src_body:
            return False, 'segments source 漢字串接 != row.source'
    return True, ''


# ---------------------------------------------------------------- 插入
def apply_insert(text, body_idx, inserts):
    """在 text 第 k 個本文漢字前插入〔note〕；inserts=[{k, note}]（k 可重複）。

    回傳 (new_text, spans)：spans 是本次插入的 (char_start, char_end, 文字)，
    供驗證「移除插入片段後 == 舊文字」。
    """
    groups = {}
    order = []
    for it in inserts:
        k = it['k']
        if k not in groups:
            groups[k] = []
            order.append(k)
        groups[k].append(it['note'])
    order.sort()
    parts = []
    spans = []
    cur = 0
    total = 0
    for k in order:
        pos = body_idx[k]
        seg = text[cur:pos]
        parts.append(seg)
        total += len(seg)
        for nt in groups[k]:
            s = '〔%s〕' % nt
            parts.append(s)
            spans.append((total, total + len(s), s))
            total += len(s)
        cur = pos
    tail = text[cur:]
    parts.append(tail)
    return ''.join(parts), spans


def segment_bounds(row):
    """回傳 segments 各段本文漢字起迄（累加），並驗證串接 == row.source 本文。"""
    seg_bodies = []
    cum = [0]
    for s in row.get('segments') or []:
        b, _ = body_info(s.get('source') or '')
        seg_bodies.append(b)
        cum.append(cum[-1] + len(b))
    return seg_bodies, cum


# ---------------------------------------------------------------- 逐書處理
def process_book(book):
    mth = parse_mother(book)
    M = mth['M_body']
    rows, out, placed, blocked = match_rows(book, mth)
    notes = mth['notes']
    starts = [x['pos'] for x in placed]

    # 全書 source/display 連結文字（《資持記》用以判定「已在全書」）
    alltext_parts = []
    for r in rows:
        for f in ('source', 'display_source'):
            alltext_parts.append(r.get(f) or '')
        for s in r.get('segments') or []:
            for f in ('source', 'display_source'):
                alltext_parts.append(s.get(f) or '')
    alltext = norm_for_present(''.join(alltext_parts))

    # ---- 逐列欄位檢查
    eligible = {}
    row_fail = []
    for x in out:
        if x['pos'] is None:
            continue
        ok, why = row_field_check(x['row'])
        if ok:
            eligible[id(x['row'])] = x
        else:
            row_fail.append({'row': x['row'], 'reason': why, 'how': x['how']})

    # ---- 夾註分配與「已在」判定
    note_stat = {'assigned': 0, 'insert': 0, 'already_row': 0, 'already_book': 0,
                 'ineligible': 0, 'collation': 0, 'unassigned': 0,
                 'policy_skip': 0}
    plan = {}          # id(row) -> [{k, note, p}]
    inserted_notes = []
    policy_skipped = []
    unassigned = []
    for n in notes:
        p = n['p_body']
        nn = norm_for_present(n['note'])
        if not norm(n['note']):
            note_stat['unassigned'] += 1
            unassigned.append({'note': n, 'why': '空白夾註'})
            continue
        i = bisect.bisect_right(starts, p) - 1
        x = None
        if i >= 0 and placed[i]['pos'] <= p < placed[i]['pos'] + len(placed[i]['bh']):
            x = placed[i]
        if x is None:
            note_stat['unassigned'] += 1
            unassigned.append({'note': n, 'why': '夾註位置在未覆蓋區間（母本有字，定稿該處無列）'})
            continue
        note_stat['assigned'] += 1
        row = x['row']
        if id(row) not in eligible:
            note_stat['ineligible'] += 1
            unassigned.append({'note': n, 'why': '所在列未通過精確對位或欄位檢查',
                               'key': row.get('key')})
            continue
        if row.get('collation'):
            note_stat['collation'] += 1
            unassigned.append({'note': n, 'why': '落在卷末校勘（collation）列，不入 source',
                               'key': row.get('key')})
            continue
        # 該段是否已有此夾註（PUA 對照後、去空白比對）
        cand_texts = [row.get('source') or '', row.get('display_source') or '']
        for s in row.get('segments') or []:
            cand_texts.append(s.get('source') or '')
            cand_texts.append(s.get('display_source') or '')
        if any(nn in norm_for_present(t) for t in cand_texts):
            note_stat['already_row'] += 1
            continue
        if book in NO_INSERT_BOOKS:
            # 《資持記》：本段沒有，但全書 source 已有者視為已在；其餘政策上不插
            if nn in alltext:
                note_stat['already_book'] += 1
            else:
                note_stat['policy_skip'] += 1
                policy_skipped.append({'note': n, 'key': row.get('key'),
                                       'why': NO_INSERT_BOOKS[book]})
            continue
        if book == 'zhichi' and nn in alltext:
            # 資持記 source 本來就取自含〔〕的 TXT；全書已存在即視為已在
            note_stat['already_book'] += 1
            continue
        k = p - x['pos']
        plan.setdefault(id(row), []).append({'k': k, 'note': n['note'], 'p': p})
        note_stat['insert'] += 1
        inserted_notes.append({'row': row, 'k': k, 'p': p, 'note': n['note']})

    # ---- 執行插入 + 逐欄驗證
    new_rows = []
    field_stat = {'row.source': 0, 'row.display_source': 0,
                  'seg.source': 0, 'seg.display_source': 0}
    errors = []
    changed_rows = 0
    for r in rows:
        ins = plan.get(id(r))
        if not ins:
            new_rows.append(r)
            continue
        changed_rows += 1
        old = r
        new = dict(r)
        # row.source
        src_body, src_idx = body_info(old.get('source') or '')
        if not src_body:
            errors.append((old.get('key'), 'source 本文空白卻有夾註待插'))
            new_rows.append(r)
            continue
        if any(it['k'] >= len(src_idx) for it in ins):
            errors.append((old.get('key'), '夾註 k 超出 source 本文長度'))
            new_rows.append(r)
            continue
        try:
            ns, ns_spans = apply_insert(old['source'], src_idx, ins)
            check_remove_spans(ns, old['source'], ns_spans, None)
            check_body_equal(ns, old['source'], None, None)
        except AssertionError as e:
            errors.append((old.get('key'), 'source 插入驗證失敗：%s' % e))
            new_rows.append(r)
            continue
        new['source'] = ns
        field_stat['row.source'] += 1
        # row.display_source
        if old.get('display_source') is not None:
            db, didx = body_info(old['display_source'])
            if db != src_body:
                errors.append((old.get('key'), 'display_source 漢字序 != source（前檢漏）'))
                new['source'] = old['source']
                new_rows.append(new)
                continue
            try:
                nd, nd_spans = apply_insert(old['display_source'], didx, ins)
                check_remove_spans(nd, old['display_source'], nd_spans, None)
                check_body_equal(nd, old['display_source'], None, None)
            except AssertionError as e:
                errors.append((old.get('key'), 'display_source 插入驗證失敗：%s' % e))
                new['source'] = old['source']
                new_rows.append(new)
                continue
            new['display_source'] = nd
            field_stat['row.display_source'] += 1
        # segments
        segs = old.get('segments') or []
        if segs:
            seg_bodies, cum = segment_bounds(old)
            if ''.join(seg_bodies) != src_body:
                errors.append((old.get('key'), 'segments 串接 != row source'))
                new['source'] = old['source']
                if 'display_source' in new:
                    new['display_source'] = old['display_source']
                new_rows.append(new)
                continue
            new_segs = []
            for si, s in enumerate(segs):
                sb = seg_bodies[si]
                s0, s1 = cum[si], cum[si + 1]
                myins = [{'k': it['k'] - s0, 'note': it['note']}
                         for it in ins if s0 <= it['k'] < s1]
                ns_seg = dict(s)
                if not myins:
                    new_segs.append(ns_seg)
                    continue
                seg_body, seg_idx = body_info(s.get('source') or '')
                if any(it['k'] >= len(seg_idx) for it in myins):
                    errors.append((old.get('key'), 'segment %d 夾註 k 超出長度' % si))
                else:
                    try:
                        ns2, ns2_spans = apply_insert(s['source'], seg_idx, myins)
                        check_remove_spans(ns2, s['source'], ns2_spans, None)
                        check_body_equal(ns2, s['source'], None, None)
                    except AssertionError as e:
                        errors.append((old.get('key'), 'segment %d source 驗證失敗：%s'
                                       % (si, e)))
                    else:
                        ns_seg['source'] = ns2
                        field_stat['seg.source'] += 1
                if s.get('display_source') is not None and ns_seg.get('source') != s.get('source'):
                    dseg, didx = body_info(s['display_source'])
                    if dseg != sb:
                        errors.append((old.get('key'),
                                       'segment %d display 漢字序 != source' % si))
                    elif any(it['k'] >= len(didx) for it in myins):
                        errors.append((old.get('key'),
                                       'segment %d display k 超出長度' % si))
                    else:
                        try:
                            nsd, nsd_spans = apply_insert(s['display_source'], didx,
                                                          myins)
                            check_remove_spans(nsd, s['display_source'], nsd_spans, None)
                            check_body_equal(nsd, s['display_source'], None, None)
                        except AssertionError as e:
                            errors.append((old.get('key'),
                                           'segment %d display 驗證失敗：%s' % (si, e)))
                        else:
                            ns_seg['display_source'] = nsd
                            field_stat['seg.display_source'] += 1
                new_segs.append(ns_seg)
            new['segments'] = new_segs
        new_rows.append(new)

    # ---- 全域驗證（只改 source/display_source 欄位；其他欄位不變）
    changed_ids = {id(r) for r in rows if id(r) in plan}
    verify = verify_book(book, rows, new_rows, inserted_notes, changed_ids)
    return {
        'book': book, 'mth': mth, 'rows': rows, 'out': out, 'placed': placed,
        'blocked': blocked, 'eligible': eligible, 'row_fail': row_fail,
        'note_stat': note_stat, 'inserted_notes': inserted_notes,
        'policy_skipped': policy_skipped,
        'unassigned': unassigned, 'field_stat': field_stat,
        'errors': errors, 'changed_rows': changed_rows, 'new_rows': new_rows,
        'verify': verify,
    }


# ---------------------------------------------------------------- 驗證
def check_remove_spans(new_text, old_text, spans, _ctx):
    """移除本次插入片段後必須與舊文字逐字元相同。"""
    out = []
    cur = 0
    for a, b, s in spans:
        assert new_text[a:b] == s, '插入片段文字不符 %r != %r' % (new_text[a:b], s)
        out.append(new_text[cur:a])
        cur = b
    out.append(new_text[cur:])
    assert ''.join(out) == old_text, '移除插入片段後與舊文字不同'


def check_body_equal(new_text, old_text, _a, _b):
    """去掉所有〔…〕後，本文必須完全相同（只多了夾註，不動其他字）。"""
    assert strip_notes_text(new_text) == strip_notes_text(old_text), '去掉夾註後本文改變'


def _other_fields_equal(o, n):
    """除 source/display_source（含 segments 內）外，所有欄位必須相同。"""
    for k in set(o) | set(n):
        if k in ('source', 'display_source', 'segments'):
            continue
        if o.get(k) != n.get(k):
            return False, k
    os_ = o.get('segments') or []
    ns_ = n.get('segments') or []
    if len(os_) != len(ns_):
        return False, 'segments 長度'
    for i, (a, b) in enumerate(zip(os_, ns_)):
        for k in set(a) | set(b):
            if k in ('source', 'display_source'):
                continue
            if a.get(k) != b.get(k):
                return False, 'segments[%d].%s' % (i, k)
    return True, ''


def verify_book(book, old_rows, new_rows, inserted_notes, changed_ids):
    """回傳 {status, checks:[(名稱, ok, 說明)], stats}。"""
    checks = []

    def add(name, ok, detail=''):
        checks.append({'name': name, 'ok': bool(ok), 'detail': detail})

    add('列數不變', len(old_rows) == len(new_rows), '%d/%d' % (len(old_rows), len(new_rows)))
    bad_fields = []
    for o, n in zip(old_rows, new_rows):
        ok, k = _other_fields_equal(o, n)
        if not ok:
            bad_fields.append((o.get('key'), k))
    add('只改 source/display_source（其他欄位不變）', not bad_fields,
        '；'.join('%s:%s' % (k, v) for k, v in bad_fields[:6]))
    # 未改動列必須與舊檔完全相同（object identity）
    bad_untouched = [o.get('key') for o, n in zip(old_rows, new_rows)
                     if id(o) not in changed_ids and o is not n]
    add('未改動列原樣保留', not bad_untouched,
        '、'.join(str(k) for k in bad_untouched[:6]))
    # 改動列的本文一致性（新 source/display；segments 串接）
    bad_body = []
    bad_seg = []
    old_bad = set()
    for o, n in zip(old_rows, new_rows):
        ido = id(o)
        if ido not in changed_ids:
            # 舊檔既有不一致（本步不修）不計入
            continue
        src_body, _ = body_info(n.get('source') or '')
        if n.get('display_source') is not None:
            db, _ = body_info(n['display_source'])
            if db != src_body:
                bad_body.append((n.get('key'), 'display'))
        segs = n.get('segments') or []
        if segs:
            cat = ''
            for s in segs:
                b, _ = body_info(s.get('source') or '')
                cat += b
                if s.get('display_source') is not None:
                    db, _ = body_info(s['display_source'])
                    if db != b:
                        bad_body.append((n.get('key'), 'seg.display'))
            if cat != src_body:
                bad_seg.append(n.get('key'))
    add('改動列新 source == display 本文序', not bad_body,
        '；'.join('%s:%s' % x for x in bad_body[:6]))
    add('改動列新 segments 串接 == row source 本文序', not bad_seg,
        '、'.join(str(x) for x in bad_seg[:6]))
    # 插入內容核對：每條插入的夾註文字 == 母本原文（非空、原文照錄）
    bad_note = []
    for it in inserted_notes:
        n = it['note']
        if not n or norm(n) == '':
            bad_note.append((it['row'].get('key'), '空白'))
    add('插入夾註文字非空', not bad_note,
        '；'.join('%s:%s' % x for x in bad_note[:6]))
    return {'status': 'PASS' if all(c['ok'] for c in checks) else 'FAIL',
            'checks': checks}


# ---------------------------------------------------------------- 報告
def fmt_pct(a, b):
    return '%.2f%%' % (100.0 * a / b) if b else 'n/a'


def diff_sample(book, x, mth, limit=3):
    """對位失敗列的差異樣本（用 difflib 在該列漢字序上找差異區間）。"""
    r = x['row']
    exp = ''
    a = int(r.get('raw_start', -1) or -1)
    e = int(r.get('raw_end', -1) or -1)
    conv = mth['conv']
    if 0 <= a < e < len(conv):
        exp = mth['M_body'][conv[a]:conv[e]]
    bh = x['bh']
    if not exp:
        # 用全書唯一搜尋失敗：列出前 12 字
        return '（母本該 raw 區間不可用；source 前 12 字「%s」在母本找不到完全相等片段）' \
            % bh[:12]
    sm = difflib.SequenceMatcher(None, exp, bh, autojunk=False)
    ops = [o for o in sm.get_opcodes() if o[0] != 'equal']
    if not ops:
        return '（完全相等，不應列失敗）'
    out = []
    for tag, i1, i2, j1, j2 in ops[:limit]:
        mseg = exp[max(0, i1 - 4):i2 + 4]
        sseg = bh[max(0, j1 - 4):j2 + 4]
        out.append('%s：母本「%s」／定稿「%s」' % (tag, mseg, sseg))
    return '；'.join(out)


def build_report(results, mode):
    L = []
    L.append('# REPORT_15　定稿夾註版（source／display_source 加入〔…〕夾註）')
    L.append('')
    L.append('- 執行模式：**%s**（`python -X utf8 _src/apply_annotated_source.py --%s`）'
             % (mode, 'dry-run' if mode == 'dry-run' else 'apply'))
    L.append('- 唯一夾註來源：`原文/加註/<book>.txt`（TXT + 〔夾註〕；去〔〕後與 TXT 逐字元相同）。')
    L.append('- 修改範圍：`定稿/<book>.jsonl` 的 `source`、`display_source`'
             '（含 `segments[]` 內同名欄位），只插入〔…〕夾註；其他欄位、白話、docs 均未動。')
    L.append('- 位置換算只接受「母本本文漢字序 vs 定稿 source 本文漢字序」完全相等；'
             '不做前綴命中、不用相似度猜位置。無法完全相等者整列跳過並列清單。')
    L.append('')
    L.append('## 一、總表')
    L.append('')
    L.append('| 書 | 列數 | 母本夾註 | 已可精確對位列 | 插入列 | 插入夾註 | 已在（本段/全書） | '
             '不可對位列 | 夾註未定位 | 政策不插 | 其他排除 | 驗證 |')
    L.append('|:--|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|:--|')
    tot = []
    for res in results:
        ns = res['note_stat']
        n_tot = len(res['mth']['notes'])
        other = ns['collation'] + ns['ineligible']
        L.append('| %s | %d | %d | %d | %d | %d | %d/%d | %d | %d | %d | %d | %s |' % (
            BOOK_NAME[res['book']], len(res['rows']), n_tot, len(res['placed']),
            res['changed_rows'], ns['insert'], ns['already_row'], ns['already_book'],
            sum(1 for x in res['out'] if x['pos'] is None), ns['unassigned'],
            ns['policy_skip'], other,
            'PASS' if res['verify']['status'] == 'PASS' else 'FAIL'))
        tot.append(res)
    L.append('')
    L.append('> 「不可對位列」含 raw 區間與母本不完全相等、且母本全書無唯一完全相等片段者；'
             '重疊衝突列也計入。'
             '「夾註未定位」＝夾註位置落在母本有字但定稿無列覆蓋的區間（或該列不可對位）。'
             '「政策不插」目前只有《資持記》：source 本來就含〔〕，不再插入；'
             '「其他排除」＝落在卷末校勘列或所在列欄位檢查不通過。')
    L.append('')
    L.append('### 插入欄位次數')
    L.append('')
    L.append('| 書 | row.source | row.display_source | seg.source | seg.display_source |')
    L.append('|:--|--:|--:|--:|--:|')
    for res in results:
        f = res['field_stat']
        L.append('| %s | %d | %d | %d | %d |' % (
            BOOK_NAME[res['book']], f['row.source'], f['row.display_source'],
            f['seg.source'], f['seg.display_source']))
    L.append('')
    L.append('## 二、全書對位情形（母本 vs 定稿）')
    L.append('')
    L.append('| 書 | 母本本文漢字 | 定稿 source 串接漢字 | 全書逐字元相同 | 已精確對位列覆蓋漢字 | '
             '覆蓋率 | 未覆蓋缺口數 | 未覆蓋缺口漢字 |')
    L.append('|:--|--:|--:|:--|--:|--:|--:|--:|')
    gap_info = {}
    for res in results:
        M = res['mth']['M_body']
        S = ''.join(han(r.get('source') or '') for r in res['rows'])
        same = (S == M)
        if same:
            cmp_txt = '是'
        else:
            n = min(len(S), len(M))
            pre = 0
            while pre < n and S[pre] == M[pre]:
                pre += 1
            cmp_txt = '否（首差 @%d：母本「%s」／定稿「%s」）' % (
                pre, M[pre:pre + 12], S[pre:pre + 12])
        placed = res['placed']
        covered = sum(len(x['bh']) for x in placed)
        ends = sorted((x['pos'], x['pos'] + len(x['bh'])) for x in placed)
        gaps = []
        cur = 0
        for a, b in ends:
            if a > cur:
                gaps.append((cur, a, a - cur))
            cur = max(cur, b)
        if cur < len(M):
            gaps.append((cur, len(M), len(M) - cur))
        gap_info[res['book']] = gaps
        L.append('| %s | %d | %d | %s | %d | %s | %d | %d |' % (
            BOOK_NAME[res['book']], len(M), len(S), cmp_txt, covered,
            fmt_pct(covered, len(M)), len(gaps), sum(g[2] for g in gaps)))
    L.append('')
    L.append('> 「定稿 source 串接漢字」＝照檔案順序把所有列 `source` 的漢字接起來（含既存夾註／'
             '科判標記字）。全書逐字元相同＝否，代表母本本文與定稿 source 之間有'
             '「卷首書名／底本行／目錄結構行（母本有、定稿無列）」、'
             '「校改字／增補字（定稿有、母本無）」或「未覆蓋段」；'
             '本步只處理逐列可完全精確對位的段，其餘列不改並列人工清單。')
    L.append('')
    L.append('> 未覆蓋缺口＝母本有本文、定稿沒有列覆蓋的區間（卷首書名／底本行／目錄題、'
             '或該段 source 與母本不完全相等）。各列差異樣本見下方人工清單。')
    L.append('')
    L.append('## 三、逐書結果')
    for res in results:
        book = res['book']
        ns = res['note_stat']
        alltext_norm = norm(''.join(
            [(r.get('source') or '') + (r.get('display_source') or '')
             for r in res['rows']] +
            [x for r in res['rows'] for s in (r.get('segments') or [])
             for x in ((s.get('source') or '') + (s.get('display_source') or ''))]))
        L.append('')
        L.append('### %s（%s）' % (BOOK_NAME[book], book))
        L.append('')
        L.append('- 母本夾註 %d 條；插入 %d 條（%d 列）；已在 %d 條（本段 %d、全書 %d）；'
                 '未定位 %d 條；落在校勘列 %d 條；所在列不可對位 %d 條；政策不插 %d 條。' % (
                     len(res['mth']['notes']), ns['insert'], res['changed_rows'],
                     ns['already_row'] + ns['already_book'], ns['already_row'],
                     ns['already_book'], ns['unassigned'], ns['collation'],
                     ns['ineligible'], ns['policy_skip']))
        L.append('- 對位方式：raw 區間 %d 列、母本全書唯一完全相等 %d 列、'
                 '不可對位 %d 列；重疊衝突 %d 列。' % (
                     sum(1 for x in res['out'] if x['how'] == 'raw'),
                     sum(1 for x in res['out'] if x['how'] == 'global'),
                     sum(1 for x in res['out'] if x['pos'] is None),
                     len(res['blocked'])))
        pua_n = sum(1 for it in res['inserted_notes']
                    if re.search(r'[\ue000-\uf8ff\U000f0000-\U000ffffd]', it['note']))
        nl_n = sum(1 for it in res['inserted_notes'] if '\n' in it['note'])
        if pua_n or nl_n:
            L.append('- 插入夾註中含 PUA 缺字者 %d 條（母本原文照錄，未代換）；'
                     '含換行者 %d 條。' % (pua_n, nl_n))
        # 舊檔既有 display/segments 不一致（本步不動，僅列出）
        old_bad_disp = []
        old_bad_seg = []
        for x in res['out']:
            r = x['row']
            sb, _ = body_info(r.get('source') or '')
            if r.get('display_source') is not None:
                db, _ = body_info(r['display_source'])
                if db != sb:
                    old_bad_disp.append(r.get('key'))
            segs = r.get('segments') or []
            if segs:
                cat = ''
                for s in segs:
                    b, _ = body_info(s.get('source') or '')
                    cat += b
                if cat != sb:
                    old_bad_seg.append(r.get('key'))
        L.append('- 舊檔既有不一致（本步不動、僅報告）：display 本文序 != source %d 列、'
                 'segments 串接 != row source %d 列。%s' % (
                     len(old_bad_disp), len(old_bad_seg),
                     ('例：' + '、'.join('`%s`' % k for k in
                                        (old_bad_disp + old_bad_seg)[:8]))
                     if (old_bad_disp or old_bad_seg) else ''))
        vs = res['verify']
        L.append('- 驗證：**%s**' % vs['status'])
        for c in vs['checks']:
            L.append('  - %s：%s%s' % (c['name'], 'OK' if c['ok'] else 'FAIL',
                                       ('（%s）' % c['detail']) if c['detail'] and not c['ok']
                                       else ''))
        # 插入清單（每列 key + k + 夾註前 40 字）
        ins_by_row = {}
        for it in res['inserted_notes']:
            ins_by_row.setdefault(it['row'].get('key'), []).append(it)
        L.append('')
        L.append('#### 已插入夾註（%d 條／%d 列）' % (ns['insert'], res['changed_rows']))
        L.append('')
        if not ins_by_row:
            L.append('（無）')
        else:
            shown = 0
            for key, its in ins_by_row.items():
                for it in its:
                    if shown >= 60:
                        break
                    L.append('- `%s` k=%d：%s' % (
                        key, it['k'], it['note'].replace('\n', '\\n')[:60]))
                    shown += 1
                if shown >= 60:
                    break
            if ns['insert'] > shown:
                L.append('- …其餘 %d 條略（本報告只列前 60 條；'
                         '可用 `--dry-run` 重跑到 console 看總數，'
                         '或按下方規則自行核對）。' % (ns['insert'] - shown))
        # 人工清單：不可對位列
        failed = [x for x in res['out'] if x['pos'] is None]
        L.append('')
        L.append('#### 人工清單 A：不可精確對位的列（%d 列，未改動）' % len(failed))
        L.append('')
        if not failed:
            L.append('（無）')
        else:
            n_over = sum(1 for x in failed if x['how'] == 'overlap')
            n_diff = 0
            n_noloc = 0
            for x in failed:
                if x['how'] == 'overlap':
                    continue
                a = int(x['row'].get('raw_start', -1) or -1)
                e = int(x['row'].get('raw_end', -1) or -1)
                if 0 <= a < e < len(res['mth']['conv']):
                    n_diff += 1
                else:
                    n_noloc += 1
            L.append('原因：source 本文漢字序與母本同區間不完全相等，或母本全書沒有'
                     '唯一完全相等的片段；依規則整列跳過，不硬插夾註。'
                     '（raw 區間文字差異 %d 列、全書無唯一相等 %d 列、'
                     '與其他列對位區間重疊衝突 %d 列）' % (n_diff, n_noloc, n_over))
            L.append('')
            L.append('keys：' + '、'.join('`%s`' % x['row'].get('key') for x in failed))
            L.append('')
            sample = failed[:5]
            if len(failed) > 8:
                sample = failed[:4] + failed[-4:]
            seen = set()
            for x in sample:
                if id(x) in seen:
                    continue
                seen.add(id(x))
                if x['how'] == 'overlap':
                    L.append('- `%s`：與其他列的精確對位區間重疊，為避免位置誤插整列跳過'
                             '（該列文字本身與母本 raw 區間相同）。' % x['row'].get('key'))
                else:
                    L.append('- `%s`：%s' % (x['row'].get('key'),
                                            diff_sample(book, x, res['mth'])))
            if len(failed) > len(seen):
                L.append('- …其餘 %d 列差異樣本略（完整 keys 見上）。'
                         % (len(failed) - len(seen)))
        # 人工清單 B：欄位檢查失敗
        rf = res['row_fail']
        L.append('')
        L.append('#### 人工清單 B：display/segments 漢字序不一致（%d 列，未改動）' % len(rf))
        L.append('')
        if not rf:
            L.append('（無）')
        else:
            for x in rf:
                L.append('- `%s`：%s' % (x['row'].get('key'), x['reason']))
        # 人工清單 C：未定位夾註
        L.append('')
        L.append('#### 人工清單 C：未插入的夾註（%d 條：未定位／校勘列／所在列不可對位）'
                 % len(res['unassigned']))
        L.append('')
        if not res['unassigned']:
            L.append('（無）')
        elif len(res['unassigned']) > 150:
            # 大量未插入（資持記卷末目錄／校勘區）：分類統計，不全列
            ua = res['unassigned']
            coll = [u for u in ua if '校勘' in u['why'] or '不可對位' in u['why']]
            coll_ids = {id(u) for u in coll}
            rest = [u for u in ua if id(u) not in coll_ids]
            app = [u for u in rest if u['note']['p_body'] >= 380000]
            not_app = [u for u in rest if u['note']['p_body'] < 380000]
            present = [u for u in not_app
                       if norm_for_present(u['note']['note']) in alltext_norm]
            really = [u for u in not_app
                      if norm_for_present(u['note']['note']) not in alltext_norm]
            L.append('未插入 %d 條，數量過多，分類統計如下（完整內容由母本原文可查）：'
                     % len(ua))
            L.append('')
            L.append('| 類別 | 條數 | 說明 |')
            L.append('|:--|--:|:--|')
            L.append('| 落在卷末校勘列／所在列不可對位 | %d | 依建檔規則不入 source |'
                     % len(coll))
            L.append('| 卷末校注/異文表區未覆蓋（p>=380000） | %d | 校勘 apparatus，不入 source |'
                     % len(app))
            L.append('| 其他未覆蓋區且全書 source 已有同文 | %d | 不重複插入 |' % len(present))
            L.append('| 其他未覆蓋區且全書 source 沒有 | %d | 多為卷首目錄／卷題／未收錄結構行 |'
                     % len(really))
            L.append('')
            L.append('前 10 條樣本：')
            L.append('')
            for u in ua[:10]:
                L.append('- p=%d：%s　（%s）' % (
                    u['note']['p_body'],
                    u['note']['note'].replace('\n', '\\n')[:50], u['why']))
        else:
            L.append('| # | 母本本文位置 p | 夾註原文（前 60 字） | 原因 |')
            L.append('|--:|--:|:--|:--|')
            for i, u in enumerate(res['unassigned'], 1):
                L.append('| %d | %d | %s | %s |' % (
                    i, u['note']['p_body'],
                    u['note']['note'].replace('\n', '\\n').replace('|', '\\|')[:60],
                    u['why'] + (('（key %s）' % u['key']) if u.get('key') else '')))
        # 人工清單 D：政策上不插（資持記）
        ps = res.get('policy_skipped') or []
        L.append('')
        L.append('#### 人工清單 D：政策上不插（%d 條）' % len(ps))
        L.append('')
        if not ps:
            L.append('（無）')
        else:
            L.append('原因：%s。以下為母本有、該段 source 無同文、但全書 source 也找不到'
                     '完全同文者（多為校勘異文／重複內容／PUA 缺字變體），本輪不插入，'
                     '留人工判斷。' % ps[0]['why'])
            L.append('')
            L.append('| # | 列 key | 夾註原文（前 70 字） |')
            L.append('|--:|:--|:--|')
            for i, u in enumerate(ps, 1):
                L.append('| %d | `%s` | %s |' % (
                    i, u.get('key'), u['note']['note'].replace('\n', '\\n')
                    .replace('|', '\\|')[:70]))
        # 錯誤
        if res['errors']:
            L.append('')
            L.append('#### 插入時錯誤（%d）' % len(res['errors']))
            L.append('')
            for k, m in res['errors'][:20]:
                L.append('- `%s`：%s' % (k, m))
    # 資持記特別說明
    zc = next((r for r in results if r['book'] == 'zhichi'), None)
    if zc is not None:
        ns = zc['note_stat']
        apparatus = sum(1 for u in zc['unassigned']
                        if u['note']['p_body'] >= 380000)
        body_miss = [u for u in zc['unassigned']
                     if u['note']['p_body'] < 380000
                     and u['note']['p_body'] >= 0]
        # 真正全書都沒有的、且位置在正文區者
        alltext = norm_for_present(''.join(
            [t for r in zc['rows'] for t in
             ([r.get('source') or '', r.get('display_source') or ''] +
              [x for s in (r.get('segments') or []) for x in
               (s.get('source') or '', s.get('display_source') or '')])]))
        really_missing = [u for u in zc['unassigned']
                          if norm_for_present(u['note']['note']) not in alltext]
        L.append('')
        L.append('### 《資持記》特別說明（TXT 本來就含〔〕）')
        L.append('')
        L.append('- 原始 `定稿/zhichi.jsonl` 的 source 是由含〔〕的 `TXT/資持記` 建成，'
                 '本來就含 2,654 條既存夾註；依「整書 source 已含〔〕原則上不再插」'
                 '的規則，本輪**不插任何夾註、不改 zhichi.jsonl**。')
        L.append('- 母本 5,107 條夾註中：本段/全書已在 %d 條；落在卷末校勘（校注異文表）'
                 '列 %d 條（屬校勘 apparatus，依既有建檔規則不入 source）；'
                 '位置未覆蓋 %d 條（多為目錄/卷末校勘區）；'
                 '本段無、全書也找不到同文者 %d 條（政策上不插，見人工清單 D；'
                 '多為校勘異文／重複內容／PUA 變體）。' % (
                     ns['already_row'] + ns['already_book'], ns['collation'],
                     ns['unassigned'], ns['policy_skip']))
        L.append('- 未定位者中，p>=380000（卷末校注/異文表區）約 %d 條；'
                 '其餘為卷首目錄區或 gap。' % apparatus)
        if body_miss:
            L.append('- 未定位但在正文區（p<380000）者 %d 條，前 10 條：' % len(body_miss))
            for u in body_miss[:10]:
                L.append('  - p=%d：%s' % (u['note']['p_body'],
                                          u['note']['note'].replace('\n', '\\n')[:50]))
    L.append('')
    L.append('## 四、驗證作業（每次 --dry-run／--apply 都執行）')
    L.append('')
    L.append('1. 逐欄：移除本次插入的連續片段後，必須與舊字串逐字元完全相同。')
    L.append('2. 逐欄：新字串去掉所有〔…〕後，必須與舊字串去〔…〕後逐字元相同'
             '（只有夾註增、本文一字未改）。')
    L.append('3. 逐列：`source`／`display_source`／`segments` 的本文漢字序仍必須一致；'
             'segments 串接仍等於 row source 本文序。')
    L.append('4. 逐列：除 source／display_source 外，所有欄位（含 segments 內其他欄位）'
             '必須與舊檔完全相同。')
    L.append('5. 插入夾註文字取自母本原文，一字不改；同一位置多條照母本順序插入。')
    L.append('6. 全書：本報告「驗證」欄 PASS 表示該書上述全數通過。')
    L.append('')
    L.append('## 五、回復方法')
    L.append('')
    L.append('`--apply` 前已把六書備份到 `_備份_定稿夾註版_20261201/`（該資料夾自帶 '
             '`.gitignore`，不入版控）。要回復原狀：')
    L.append('')
    L.append('```powershell')
    L.append("Copy-Item '_備份_定稿夾註版_20261201\\<book>.jsonl' '定稿\\<book>.jsonl' -Force")
    L.append('```')
    L.append('')
    L.append('或重跑本腳本 `--dry-run` 只做統計、不寫檔。')
    L.append('')
    L.append('## 六、後續工作（本步不做）')
    L.append('')
    L.append('- 網站／材料／txt 的原文抽取路徑之後只讀 `定稿/*.jsonl` 的 source／'
             'display_source；`定稿/_夾註` 索引僅留作核對，不再當插入來源。')
    L.append('- QC 不變量改為「去〔〕後 == TXT raw」（source 現已含夾註，'
             '舊的 `source == raw[raw_start:raw_end]` 檢查需同步調整）。')
    L.append('- `check_final_merge.py` 第 1 項（source==raw）對含夾註 source 需改比對'
             '「去〔〕後漢字序 == raw 區間」，否則會誤報。')
    L.append('- 人工清單 A/B/C/D 內條目後續由人工或 AI 判斷補插；《資持記》卷末校勘註'
             '原则上維持不插入。')
    L.append('')
    return '\n'.join(L) + '\n'


# ---------------------------------------------------------------- 主流程
def main(argv=None):
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group()
    g.add_argument('--dry-run', action='store_true', help='只統計並寫 REPORT，不改 jsonl')
    g.add_argument('--apply', action='store_true', help='備份後寫入定稿 jsonl')
    ap.add_argument('--book', default='',
                    help='只處理指定書（逗號分隔；預設六書全做）')
    args = ap.parse_args(argv)
    mode = 'apply' if args.apply else 'dry-run'
    books = BOOKS
    if args.book.strip():
        want = [x.strip() for x in args.book.split(',') if x.strip()]
        bad = [x for x in want if x not in BOOKS]
        if bad:
            raise SystemExit('未知書名：%s（可用：%s）' % (','.join(bad), ','.join(BOOKS)))
        books = tuple(x for x in BOOKS if x in want)
    results = []
    fail = False
    for book in books:
        res = process_book(book)
        results.append(res)
        ns = res['note_stat']
        print('[%s] rows=%d insert_notes=%d insert_rows=%d already=%d/%d '
              'unassigned=%d row_fail=%d errors=%d verify=%s' % (
                  book, len(res['rows']), ns['insert'], res['changed_rows'],
                  ns['already_row'], ns['already_book'], ns['unassigned'],
                  sum(1 for x in res['out'] if x['pos'] is None),
                  len(res['errors']), res['verify']['status']))
        if res['verify']['status'] != 'PASS' or res['errors']:
            fail = True
    # 寫 REPORT
    wr(REPORT, build_report(results, mode))
    print('report → %s' % os.path.relpath(REPORT, B))
    if mode == 'apply':
        if fail:
            print('驗證未全綠：不寫入任何定稿檔。', file=sys.stderr)
            return 2
        # 備份
        if not os.path.isdir(BACKUP):
            os.makedirs(BACKUP)
        wr(os.path.join(BACKUP, '.gitignore'), '*\n')
        wr(os.path.join(BACKUP, 'README.md'),
           '# 定稿夾註版備份（2026-12-01）\n\n'
           '`apply_annotated_source.py --apply` 寫入前的六書定稿原檔備份。\n'
           '回復：把本資料夾的 `<book>.jsonl` 複製回 `定稿/` 對應檔名。\n')
        for res in results:
            book = res['book']
            src = os.path.join(DING, book + '.jsonl')
            dst = os.path.join(BACKUP, book + '.jsonl')
            if not os.path.exists(dst):
                shutil.copy2(src, dst)
        # 寫檔（先 .new 再原子替換）；未改動的書不重寫
        changed = []
        for res in results:
            book = res['book']
            if not res['changed_rows']:
                print('[%s] 無夾註可插／政策不插，定稿檔未改動。' % book)
                continue
            path = os.path.join(DING, book + '.jsonl')
            lines = [json.dumps(r, ensure_ascii=False) + '\n' for r in res['new_rows']]
            tmp = path + '.new'
            wr(tmp, ''.join(lines))
            os.replace(tmp, path)
            changed.append(book)
        print('已寫入：%s' % ('、'.join(changed) if changed else '（無）'))
        # 重讀驗證（套用後再驗一次：磁碟內容必須 == 規劃結果；未改書 == 備份原檔）
        print('套用後重驗：')
        for res in results:
            book = res['book']
            rows2 = load_rows(book)
            ok = True
            why = ''
            if len(rows2) != len(res['new_rows']):
                ok, why = False, '列數改變'
            elif book in changed:
                for a, b in zip(res['new_rows'], rows2):
                    if a != b:
                        ok, why = False, '磁碟內容 != 規劃結果（%s）' % a.get('key')
                        break
                if ok:
                    old_map = {r.get('key'): r for r in res['rows']}
                    for b in rows2:
                        old = old_map.get(b.get('key'))
                        if old is None:
                            continue
                        # 本文不變、只多夾註
                        sb_old, _ = body_info(old.get('source') or '')
                        sb_new, _ = body_info(b.get('source') or '')
                        if sb_old != sb_new:
                            ok, why = False, 'source 本文序改變（%s）' % b.get('key')
                            break
            else:
                # 未寫入：磁碟 == 備份原檔
                bak = os.path.join(BACKUP, book + '.jsonl')
                old_bytes = io.open(bak, 'rb').read() if os.path.exists(bak) else b''
                new_bytes = io.open(os.path.join(DING, book + '.jsonl'), 'rb').read()
                if old_bytes != new_bytes:
                    ok, why = False, '未改書卻與備份不同'
            print('  %s：%s%s' % (book, 'OK' if ok else 'FAIL',
                                  ('（%s）' % why) if why else ''))
            if not ok:
                fail = True
        if fail:
            return 2
    else:
        print('dry-run：未寫入任何定稿檔。')
    return 0 if not fail else 2


if __name__ == '__main__':
    sys.exit(main())
