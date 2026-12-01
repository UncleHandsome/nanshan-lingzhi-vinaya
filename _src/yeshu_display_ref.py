# -*- coding: utf-8 -*-
"""把材料／審閱檔中的 S 參考行，改用定稿的 display_source（句讀校定），
不用 source（CBETA 原字，通常無句讀）。

對位順序：
  1) 該 key 的某一段：漢字序列完全相等 → 直接用該段 display_source
  2) 該 key 全列（各段拼接，句末標點相接）的漢字序列包含該文字 → 依漢字位置
     切出 display_source 對應範圍（多段中間也能切）
  3) 都對不到 → 原樣保留，回報

用法（模組）：
    from yeshu_display_ref import load_display_map, fix_s_blocks
    mp = load_display_map(root, 'yeshu')
    new, stats = fix_s_blocks(text, mp)
"""
import io
import json
import os
import re

HAN = re.compile('[' + chr(0x3400) + '-' + chr(0x4dbf) + chr(0x4e00) + '-' + chr(0x9fff) + ']')
S_HEAD = re.compile(r'(?m)^- (S\d{4})｜`([^`]+)`｜')
STOP = re.compile(r'(?m)^(?:## |【[^】]+】|\*\*【|- S\d{4}｜)')


def han(s):
    return ''.join(HAN.findall(s or ''))


def _disp_index(disp):
    """display 字串 → 每個漢字在 display 中的索引；另回傳漢字數。"""
    idx = []
    for i, ch in enumerate(disp):
        if HAN.match(ch):
            idx.append(i)
    return idx


def _slice_disp(disp, idx, a, b):
    """取 display 中第 a..b-1 個漢字（含其後標點）的片段。"""
    if a < 0 or b > len(idx) or a >= b:
        return None
    start = idx[a]
    end = idx[b] if b < len(idx) else len(disp)
    return disp[start:end].strip()


def load_display_map(root, book):
    """key → {'segs': [(han_src, display)], 'all': (han_all, display_all)}。"""
    rows = [json.loads(l) for l in io.open(
        os.path.join(root, '定稿', book + '.jsonl'), encoding='utf-8') if l.strip()]
    mp = {}
    for r in rows:
        key = str(r['key'])
        segs = []
        for s in r.get('segments') or []:
            hs = han(s.get('source'))
            if not hs:
                continue
            disp = (s.get('display_source') or s.get('source') or '').strip()
            if han(disp) != hs:
                disp = (s.get('source') or '').strip()
            segs.append((hs, disp))
        hs = han(r.get('source'))
        disp = (r.get('display_source') or r.get('source') or '').strip()
        if hs and han(disp) != hs:
            disp = (r.get('source') or '').strip()
        allh = ''.join(x[0] for x in segs)
        alld = '\n'.join(x[1] for x in segs)
        if han(alld) != allh:
            # 段落 display 彼此不相接時，退回 row source（無句讀）
            alld = (r.get('source') or '').strip()
        mp[key] = dict(segs=segs, allh=allh, alld=alld,
                       row=(hs, disp) if hs else None)
    return mp


def _match(mp, key, text):
    entry = mp.get(key)
    if not entry:
        return None
    hs = han(text)
    if not hs:
        return None
    for h, disp in entry['segs']:
        if h == hs:
            return disp
    if entry['row'] and entry['row'][0] == hs:
        return entry['row'][1]
    # 全列包含（唯一命中）
    allh = entry['allh']
    p = allh.find(hs)
    if p >= 0 and allh.find(hs, p + 1) < 0:
        idx = _disp_index(entry['alld'])
        if len(idx) == len(allh):
            return _slice_disp(entry['alld'], idx, p, p + len(hs))
    # 材料文字與現行定稿有少數用字／段落差異：序列比對後部分補標點
    return _partial_align(text, hs, entry) or _window_align(text, hs, entry)


def _emit_align(text, hs, tgt_h, tgt_disp, min_ratio=0.80):
    """把 text 對到 (tgt_h, tgt_disp)，相同段取 tgt_disp，其餘保留 text。"""
    import difflib
    didx = _disp_index(tgt_disp)
    if len(didx) != len(tgt_h):
        return None
    sm = difflib.SequenceMatcher(None, hs, tgt_h, autojunk=False)
    if sm.ratio() < min_ratio:
        return None
    hidx = [i for i, ch in enumerate(text) if HAN.match(ch)]
    out = []
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == 'equal':
            out.append(_slice_disp(tgt_disp, didx, j1, j2) or '')
        elif tag in ('replace', 'delete'):
            if i1 < i2:
                out.append(text[hidx[i1]:hidx[i2 - 1] + 1])
    d = ''.join(x for x in out if x).strip()
    return d if d and han(d) == hs else None


def _partial_align(text, hs, entry):
    return _emit_align(text, hs, entry['allh'], entry['alld'])


def _window_align(text, hs, entry):
    """只取 allh 中以 text 前 20 漢字錨定的視窗來對（材料只截取一段時）。"""
    if not hs:
        return None
    anchor = hs[:min(20, len(hs))]
    p = entry['allh'].find(anchor)
    if p < 0:
        return None
    if entry['allh'].find(anchor, p + 1) >= 0:
        return None
    idx = _disp_index(entry['alld'])
    if len(idx) != len(entry['allh']):
        return None
    end = min(len(entry['allh']), p + len(hs) + 40)
    start_c = idx[p]
    end_c = idx[end] if end < len(idx) else len(entry['alld'])
    win_disp = entry['alld'][start_c:end_c]
    win_h = entry['allh'][p:end]
    return _emit_align(text, hs, win_h, win_disp, min_ratio=0.5)




def fix_s_blocks(text, mp):
    """就地替換所有 `- Sxxxx｜`key`｜<原文>` 區塊的原文為 display_source。"""
    heads = list(S_HEAD.finditer(text))
    if not heads:
        return text, dict(lines=0, fixed=0, miss=0)
    out = []
    last = 0
    fixed = miss = 0
    for i, m in enumerate(heads):
        start = m.end()
        cut = len(text)
        if i + 1 < len(heads):
            cut = heads[i + 1].start()
        stop = STOP.search(text, start)
        if stop and stop.start() < cut:
            cut = stop.start()
        block = text[start:cut]
        core = block.strip('\n')
        disp = _match(mp, m.group(2), core)
        if disp is None:
            miss += 1
            repl = core
        else:
            fixed += 1
            repl = disp
        out.append(text[last:start])
        out.append(repl + block[len(core):])
        last = cut
    out.append(text[last:])
    return ''.join(out), dict(lines=len(heads), fixed=fixed, miss=miss)
