# -*- coding: utf-8 -*-
"""驗證 `原文/加註/<book>.txt`（第 4 項交付：含夾註、PUA 對照原文母本）。

驗證項目（每書全綠才回報成功）
============================
A. 檔案存在、UTF-8、無 CR（只有 LF）。
B. 漢字序列 == `TXT/<對應原檔>.txt`：
   - 五書（行事鈔／戒疏／業疏／尼鈔／義鈔）：TXT 原無夾註，
     把母本 `〔…〕` 全部去掉後，必須與 TXT **逐字元完全相同**。
   - 資持記：TXT 已是 CBETA 純文字版（夾註原已在〔〕內），母本必須
     與 TXT **逐字元完全相同**（不另加字）。
C. 夾註收錄：
   - 從 XML 重抽 `<note place="inline">`（排除 cf1–cf4／mod；不含
     `<back>` 卷末 apparatus），依序與母本最外層 `〔…〕` 內容比對。
   - 每一條「正文夾註」都必須在母本中（不得漏）；只有
     卷題 jhead／目次 mulu／卷末 div type=w 的結構性夾註允許不在母本
     （輸出時已列 skipped；本驗證只接受這些例外）。
   - 資持記：全部 2,675 條都必須可在 TXT 既有〔〕內容中找到（依序）。
D. 位置：每條已收錄夾註，以 XML 原文流 S 的前後各 8 字與 TXT 對照；
   前文或後文（取較長可對上者）需相符（PUA 缺字視為萬用字元，
   允許 1 字異體差）。回報通過率與不符清單。
E. PUA：母本中 TXT 原有的 PUA 必須全數保留（去〔〕後與 TXT 相同已保證）；
   統計各書 PUA 數與 `_src/pua_map_extra.json` 覆蓋／未解清單。

用法：
    python -X utf8 _src/verify_annotated_raw.py            # 六書驗證
    python -X utf8 _src/verify_annotated_raw.py --book nicao
    python -X utf8 _src/verify_annotated_raw.py --json _tmp_verify.json
"""
import argparse
import io
import json
import os
import re
import sys

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(B, '_src'))

import mk_annotated_raw as GEN  # noqa: E402  （重用純 XML 解析／字元集定義）

OUTDIR = os.path.join(B, '原文', '加註')
OPEN = GEN.OPEN
CLOSE = GEN.CLOSE
PUA_RE = GEN.PUA

# 允許「不在母本」的結構性夾註（依 XML 祖先）
ALLOW_MISSING_ANC = {'jhead', 'mulu', 'div:w'}


def read_text(path):
    return io.open(path, encoding='utf-8').read()


def read_base(book):
    T = ''.join(read_text(os.path.join(B, p)) for p in GEN.BOOKS[book]['txt'])
    idx = [i for i, c in enumerate(T) if GEN.istext(c)]
    N = ''.join(T[i] for i in idx)
    return T, N, idx


def scan_brackets(T, inclusive_stream=False):
    """→ [(open_char_off, close_char_off, content, stream_pos, balanced)]

    stream_pos = 夾註起點前已出現的字元流字元數。
    inclusive_stream=False：內容字元不計（= 去掉夾註後底本的位置；
                            用於「去〔〕後 == TXT」的五書）。
    inclusive_stream=True ：內容字元照計（= TXT 原文流位置；
                            用於資持記 TXT 本身已含夾註的書）。
    """
    out = []
    i = 0
    n = len(T)
    stream = 0
    while i < n:
        c = T[i]
        if c == OPEN:
            depth = 1
            j = i + 1
            while j < n and depth > 0:
                if T[j] == OPEN:
                    depth += 1
                elif T[j] == CLOSE:
                    depth -= 1
                j += 1
            if depth != 0:
                out.append((i, n, T[i + 1:], stream, False))
                break
            content = T[i + 1:j - 1]
            out.append((i, j - 1, content, stream, True))
            if inclusive_stream:
                stream += sum(1 for x in content if GEN.istext(x))
            i = j
            continue
        if c == CLOSE:
            out.append((i, i, '', stream, False))
            i += 1
            continue
        if GEN.istext(c):
            stream += 1
        i += 1
    return out


def strip_brackets(T):
    buf = []
    depth = 0
    for c in T:
        if c == OPEN:
            depth += 1
            continue
        if c == CLOSE and depth > 0:
            depth -= 1
            continue
        if depth == 0:
            buf.append(c)
    return ''.join(buf)


def loose_eq(a, b, wild, tol=1):
    return GEN._loose_ok(a, b, tol=tol, wild=wild)


def verify_book(book, pua_norm):
    res = dict(book=book, ok=False, checks={}, errors=[], notes={})
    cfg = GEN.BOOKS[book]
    out_path = os.path.join(OUTDIR, book + '.txt')
    if not os.path.isfile(out_path):
        res['errors'].append('缺少輸出檔：%s' % out_path)
        return res
    raw = read_text(out_path)
    base, N, idx = read_base(book)
    # A. UTF-8 / LF
    checks = res['checks']
    checks['lf_only'] = ('\r' not in raw)
    if not checks['lf_only']:
        res['errors'].append('輸出含 CR（應為純 LF）')
    # B. 漢字序列 == TXT
    brs = scan_brackets(raw, inclusive_stream=(book == 'zhichi'))
    unbalanced = [b for b in brs if not b[4]]
    checks['brackets_balanced'] = not unbalanced
    if unbalanced:
        res['errors'].append('括號不成對 %d 處' % len(unbalanced))
    if book == 'zhichi':
        checks['text_equals_txt'] = (raw == base)
    else:
        checks['text_equals_txt'] = (strip_brackets(raw) == base)
    if not checks['text_equals_txt']:
        st = strip_brackets(raw)
        pos = next((k for k in range(min(len(st), len(base)))
                    if st[k] != base[k]), min(len(st), len(base)))
        res['errors'].append(
            '去夾註後與 TXT 不同（first diff @%d，輸出長度 %d／TXT %d）'
            % (pos, len(st), len(base)))
    # 只有內容型的〔〕（不含孤立）參與 C/D
    groups = [b for b in brs if b[4]]
    gstream = [GEN.norm_stream(GEN.stream_chars(b[2]), pua_norm) for b in groups]
    # wild set（PUA 正規化後字元視為萬用）
    S, notes = GEN.parse_book(book)
    wild = set()
    for ch in S:
        if PUA_RE.match(ch):
            wild.add(GEN.norm_stream(ch, pua_norm))
    Nn = GEN.norm_stream(N, pua_norm)
    Sn = GEN.norm_stream(S, pua_norm)
    # 依模式決定比對方式：
    #  - zhichi（TXT 已含夾註）：母本夾註群 = 夾註在 TXT 的位置，與 XML 夾註依序
    #    以「搜尋」配對（TXT 內另有校勘〔〕穿插）。
    #  - 其餘五書（夾註為本程式補入）：插入順序 == XML 夾註順序，因此以
    #    「嚴格依序」配對；不允許跳過夾註群。
    in_source_mode = (raw == base)
    # C. 夾註收錄
    missing_body = []
    allowed_missing = []
    matched = []          # (note, group_index)
    extra_groups = 0
    if in_source_mode:
        gi = 0
        for nt in notes:
            nsn = GEN.norm_stream(nt['ns'], pua_norm)
            found = -1
            for j in range(gi, len(gstream)):
                if len(gstream[j]) == len(nsn) and loose_eq(nsn, gstream[j], wild, tol=1):
                    found = j
                    break
            if found >= 0:
                matched.append((nt, found))
                gi = found + 1
            elif nt['anc'] in ALLOW_MISSING_ANC:
                allowed_missing.append(nt)
            else:
                missing_body.append(nt)
        extra_groups = len(gstream) - len(matched)
    else:
        gi = 0
        for nt in notes:
            nsn = GEN.norm_stream(nt['ns'], pua_norm)
            match = (gi < len(gstream) and len(gstream[gi]) == len(nsn)
                     and loose_eq(nsn, gstream[gi], wild, tol=1))
            if match:
                matched.append((nt, gi))
                gi += 1
            elif nt['anc'] in ALLOW_MISSING_ANC:
                allowed_missing.append(nt)
            else:
                missing_body.append(nt)
        extra_groups = len(gstream) - gi
    checks['notes_total'] = len(notes)
    checks['notes_in_output'] = len(matched)
    checks['notes_allowed_missing'] = len(allowed_missing)
    checks['notes_missing_body'] = len(missing_body)
    # 允許例外再分類：TXT 已含（in_source）vs TXT 本身未收（結構性）
    allowed_in_src = 0
    allowed_struct = []
    for nt in allowed_missing:
        nsn = GEN.norm_stream(nt['ns'], pua_norm)
        if nsn and nsn in Nn:
            allowed_in_src += 1
        else:
            allowed_struct.append(nt)
    checks['allowed_in_source'] = allowed_in_src
    checks['allowed_structural'] = len(allowed_struct)
    res['notes']['allowed_structural'] = [
        dict(note=n['raw'][:40], anc=n['anc'], fun=n['fun'])
        for n in allowed_struct[:30]]
    if book == 'zhichi':
        # 資持記：全部夾註都必須在 TXT 既有〔〕內
        checks['all_notes_present'] = (len(matched) == len(notes))
    else:
        checks['all_notes_present'] = (len(missing_body) == 0)
    if not checks['all_notes_present']:
        res['errors'].append('正文夾註未收入 %d 條' % len(missing_body))
        res['notes']['missing_body'] = [n['raw'][:40] for n in missing_body[:20]]
    # D. 位置（前後文對照）
    pos_ok = pos_bad = pos_skip_diagram = 0
    bad_ex = []
    if in_source_mode:
        # 資持記：夾註原已在 TXT 內，直接在 N 中依序找夾註文字，驗前後文
        prev_end = 0
        for nt in notes:
            if nt.get('diagram'):
                pos_skip_diagram += 1
                continue
            nsn = GEN.norm_stream(nt['ns'], pua_norm)
            p = nt['pos']
            found = -1
            # 先以「前文＋夾註」整串找（避免同一夾註文字在科判圖區重複出現干擾）
            for w in (8, 6, 4, 2):
                L = Sn[max(0, p - w):p]
                if len(L) < w:
                    continue
                key = L + nsn
                j = Nn.find(key, prev_end)
                if j < 0:
                    continue
                R = Sn[p:p + 6]
                k2 = j + len(L)
                if loose_eq(R, Nn[k2 + len(nsn):k2 + len(nsn) + len(R)],
                             wild, tol=1):
                    found = k2
                    break
            start = prev_end
            for _attempt in range(60):
                if found >= 0:
                    break
                k = Nn.find(nsn, start)
                if k < 0:
                    break
                good = False
                for w in (8, 6, 4, 2):
                    L = Sn[max(0, p - w):p]
                    R = Sn[p:p + w]
                    if w and k >= len(L) \
                            and loose_eq(L, Nn[k - len(L):k], wild, tol=1) \
                            and loose_eq(R, Nn[k + len(nsn):k + len(nsn) + len(R)],
                                         wild, tol=1):
                        good = True
                        break
                if good:
                    found = k
                    break
                start = k + 1
            if found >= 0:
                pos_ok += 1
                prev_end = found + len(nsn)
            else:
                pos_bad += 1
                if len(bad_ex) < 20:
                    bad_ex.append(dict(pos=p, note=nt['raw'][:30], stream=None,
                                       in_txt=True,
                                       want_L=S[max(0, p - 8):p],
                                       want_R=S[p:p + 8]))
    else:
        for nt, j in matched:
            if nt.get('diagram'):
                pos_skip_diagram += 1
                continue
            p = nt['pos']
            nsn = GEN.norm_stream(nt['ns'], pua_norm)
            gpos = groups[j][3]      # 底本字元流位置（插入點）
            rpos = gpos              # 五書：夾註是插入的，後文從插入點起
            good = False
            for w in (8, 6, 4, 2):
                L = Sn[max(0, p - w):p]
                R = Sn[p:p + w]
                if w and gpos >= len(L) \
                        and loose_eq(L, Nn[gpos - len(L):gpos], wild, tol=1) \
                        and loose_eq(R, Nn[rpos:rpos + len(R)], wild, tol=1):
                    good = True
                    break
            if good:
                pos_ok += 1
            else:
                pos_bad += 1
                if len(bad_ex) < 20:
                    bad_ex.append(dict(pos=p, note=nt['raw'][:30], stream=gpos,
                                       in_txt=False,
                                       want_L=S[max(0, p - 8):p],
                                       got_L=N[max(0, gpos - 8):gpos],
                                       want_R=S[p:p + 8],
                                       got_R=N[rpos:rpos + 8]))
    checks['pos_ok'] = pos_ok
    checks['pos_bad'] = pos_bad
    checks['pos_skip_diagram'] = pos_skip_diagram
    if pos_bad:
        res['notes']['pos_bad'] = bad_ex
        res['errors'].append('位置前後文不符 %d 條' % pos_bad)
    # E. PUA
    base_pua = PUA_RE.findall(base)
    out_pua = PUA_RE.findall(raw)
    checks['pua_base'] = len(base_pua)
    checks['pua_out'] = len(out_pua)
    # 非資持記：母本 PUA 應只來自原 TXT；插入夾註的 PUA 另計
    checks['pua_inserted_only'] = (len(out_pua) >= len(base_pua))
    checks['extra_bracket_groups'] = extra_groups
    if extra_groups and not in_source_mode:
        res['errors'].append('母本多出無法對應的〔〕群 %d 處' % extra_groups)
    # PUA 對照表覆蓋
    pua_map = {}
    for p in (GEN.PUA_MAP, GEN.PUA_MAP_EXTRA):
        if os.path.isfile(p):
            pua_map.update(json.load(io.open(p, encoding='utf-8')))
    distinct = sorted({'U+%04X' % ord(c) for c in out_pua})
    resolved = [k for k in distinct if k in pua_map and pua_map[k].get('char')]
    unresolved = [k for k in distinct if k in pua_map and not pua_map[k].get('char')]
    not_in_map = [k for k in distinct if k not in pua_map]
    checks['pua_distinct_out'] = len(distinct)
    checks['pua_resolved'] = len(resolved)
    checks['pua_unresolved'] = unresolved
    checks['pua_not_in_map'] = not_in_map
    res['notes']['total'] = len(notes)
    res['notes']['in_source_or_skipped_structural'] = len(allowed_missing)
    res['ok'] = (not res['errors'])
    return res


def verify_pua_map():
    """PUA 增補表自檢：不得改既有 key；統計 fixed/pending。"""
    path = GEN.PUA_MAP_EXTRA
    info = dict(ok=False, entries=0, fixed=0, pending=0, pending_list=[],
                base_keys=0, overlap=[])
    if not os.path.isfile(path):
        info['errors'] = ['缺少 %s' % path]
        return info
    base = json.load(io.open(GEN.PUA_MAP, encoding='utf-8')) if os.path.isfile(GEN.PUA_MAP) else {}
    extra = json.load(io.open(path, encoding='utf-8'))
    base_keys = [k for k in base if k.startswith('U+')]
    info['base_keys'] = len(base_keys)
    for k, v in extra.items():
        if not k.startswith('U+'):
            continue
        info['entries'] += 1
        if k in base_keys:
            info['overlap'].append(k)
        if v.get('status') == 'fixed' and v.get('char'):
            info['fixed'] += 1
        else:
            info['pending'] += 1
            info['pending_list'].append(k)
    info['ok'] = (not info['overlap'])
    return info


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--book', action='append', default=None)
    ap.add_argument('--json', default='')
    args = ap.parse_args()
    pua_norm = GEN.load_pua_norm(GEN.build_pua_extra(write=False)[0])
    books = args.book or list(GEN.BOOKS)
    results = []
    all_ok = True
    print('%-12s %-6s %-6s %-8s %-8s %-8s %-8s' % (
        'book', 'TXT==', '括號', '夾註總', '已收錄', '正文缺', '位置OK/敗'))
    for book in books:
        r = verify_book(book, pua_norm)
        c = r['checks']
        results.append(r)
        all_ok = all_ok and r['ok']
        print('%-12s %-6s %-6s %-8s %-8s %-8s %-8s' % (
            book,
            'OK' if c.get('text_equals_txt') else 'FAIL',
            'OK' if c.get('brackets_balanced') else 'FAIL',
            c.get('notes_total', '-'),
            c.get('notes_in_output', '-'),
            c.get('notes_missing_body', '-'),
            '%s/%s' % (c.get('pos_ok', '-'), c.get('pos_bad', '-'))), flush=True)
        for e in r['errors']:
            print('   ✗ %s' % e, flush=True)
    pua_info = verify_pua_map()
    print()
    print('[PUA] pua_map_extra.json：entries=%d fixed=%d pending=%d 未重複既有=%s' % (
        pua_info['entries'], pua_info['fixed'], pua_info['pending'],
        'OK' if not pua_info['overlap'] else 'FAIL'))
    if pua_info['pending_list']:
        print('   pending：' + '、'.join(pua_info['pending_list']))
    all_ok = all_ok and pua_info['ok']
    print()
    print('== 驗收：%s ==' % ('全綠 PASS' if all_ok else 'FAIL'))
    if args.json:
        payload = dict(ok=all_ok, books=results, pua=pua_info)
        io.open(os.path.join(B, args.json), 'w', encoding='utf-8',
                newline='\n').write(json.dumps(payload, ensure_ascii=False,
                                               indent=1) + '\n')
        print('→', os.path.join(B, args.json))
    sys.exit(0 if all_ok else 1)


if __name__ == '__main__':
    main()
