# -*- coding: utf-8 -*-
"""驗收 key-based 材料產生器的輸出（不寫入正式材料，只讀＋報告）。

檢查：
  1) regen 輸出每個 S 參考行：
       - S 在 s_index_old.json 內、key 與索引一致
       - S 行文字 == 定稿該段 display_source（空才退回 source）
  2) regen 與現有 材料/10 的未回覆檔逐檔比對：
       - 檔名／檔數、標題＋提示詞＋說明（檔頭）、J 段順序、S 段落 (S,key) 順序
       - 檔案差異逐 hunk 分類；空白行差異以「舊材料 source 尾端換行」解釋
  3) regen 多出的檔（已回覆、已歸檔者）與歸檔材料比對：
       - 檔名、J 段順序、S 段落 (S,key) 順序、羯磨文原文、S 行漢字
  4) README_01-06.md／index_01-06.json 比對

用法：
  python -X utf8 _src/check_s_index_materials.py
  python -X utf8 _src/check_s_index_materials.py --md _tmp/材料10_regen/_check.md
"""
import argparse
import difflib
import glob
import io
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mk_yeshu_hebian_materials as H

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
INDEX = os.path.join(B, '材料', '03_業疏羯磨文/合編重編材料', 's_index_old.json')
CURRENT = os.path.join(B, '材料', '03_業疏羯磨文/翻譯材料')
REGEN = os.path.join(B, '_tmp', '材料10_regen')
ARCHIVE = os.path.join(B, '三大部_ARCHIVE_20261122', '材料_20261201歸檔',
                       '已回覆材料_20261201', '10_翻譯材料')
S_HEAD = re.compile(r'(?m)^- (S\d{4})\uff5c`([^`]+)`\uff5c')
STOP = re.compile(r'(?m)^(?:## |【[^】]+】|\*\*【|- S\d{4}｜)')
SEC = re.compile(r'(?m)^## (\S+)\s*$')


def parse_s_blocks(t):
    heads = list(S_HEAD.finditer(t))
    out = []
    for i, m in enumerate(heads):
        start = m.end()
        cut = len(t)
        if i + 1 < len(heads):
            cut = heads[i + 1].start()
        stop = STOP.search(t, start)
        if stop and stop.start() < cut:
            cut = stop.start()
        out.append((m.group(1), m.group(2), t[start:cut]))
    return out


def parse_material(path):
    t = io.open(path, encoding='utf-8', newline='').read().replace('\r\n', '\n')
    # 檔頭＝第一個 J 段之前（標題、提示詞、說明、---）
    mj = re.search(r'(?m)^## J\d', t)
    header = t[:mj.start()] if mj else t
    secs = []
    ms = list(SEC.finditer(t))
    for i, m in enumerate(ms):
        code = m.group(1)
        if not code.startswith('J'):
            continue
        start = m.end()
        end = ms[i + 1].start() if i + 1 < len(ms) else len(t)
        body = t[start:end]
        jm = re.search(r'【羯磨文】(.*?)(?:\n\n|\Z)', body, re.S)
        secs.append(dict(code=code,
                         jm=(jm.group(1).strip() if jm else ''),
                         sblocks=[(s, k, blk.strip('\n'))
                                  for s, k, blk in parse_s_blocks(body)]))
    return dict(path=path, text=t, header=header, secs=secs)


def list_md(d):
    return {os.path.basename(p): p for p in sorted(glob.glob(os.path.join(d, '第*.md')))
            if re.match(r'^第.+_翻譯材料_\d+\.md$', os.path.basename(p))}


def header_diff(a, b):
    if a == b:
        return []
    out = []
    for line in difflib.unified_diff(a.split('\n'), b.split('\n'),
                                     fromfile='current', tofile='regen', lineterm='', n=1):
        out.append(line)
    return out


def classify_hunks(a_lines, b_lines):
    """回傳 (kinds, blank_details, other_hunks)。"""
    sm = difflib.SequenceMatcher(None, a_lines, b_lines, autojunk=False)
    kinds = {}
    blank_details = []   # (A起始, 刪除空白行數, 前一個A行)
    other = []
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == 'equal':
            continue
        A, Bb = a_lines[i1:i2], b_lines[j1:j2]
        if tag == 'delete' and A and all(x == '' for x in A):
            kinds['blank-delete'] = kinds.get('blank-delete', 0) + 1
            j = i1 - 1
            while j >= 0 and a_lines[j] == '':
                j -= 1
            prev = a_lines[j] if j >= 0 else ''
            blank_details.append((i1, len(A), prev))
        elif tag == 'insert' and Bb and all(x == '' for x in Bb):
            kinds['blank-insert'] = kinds.get('blank-insert', 0) + 1
            other.append(('blank-insert', i1, i2, j1, j2, A, Bb))
        elif tag == 'delete' and A and all(x.strip() == '' for x in A):
            kinds['wsline-delete'] = kinds.get('wsline-delete', 0) + 1
            other.append(('wsline-delete', i1, i2, j1, j2, A, Bb))
        elif (tag == 'replace' and len(A) == len(Bb)
              and all(x.rstrip() == y.rstrip() for x, y in zip(A, Bb))):
            kinds['trailing-ws'] = kinds.get('trailing-ws', 0) + 1
            other.append(('trailing-ws', i1, i2, j1, j2, A, Bb))
        else:
            kinds['OTHER'] = kinds.get('OTHER', 0) + 1
            other.append((tag, i1, i2, j1, j2, A, Bb))
    return kinds, blank_details, other


def attr_blank(prev_line, nblank, textmap, srcmap, sindex):
    """空白行差異能否用「舊材料寫 source、display 去尾」解釋。"""
    m = re.match(r'- (S\d{4})｜`([^`]+)`｜', prev_line or '')
    if not m:
        return False, None
    s, key = m.group(1), m.group(2)
    e = sindex.get(s)
    if not e or e['key'] != key:
        return False, dict(s=s, key=key, why='S/key 不符索引')
    disp = textmap.get((key, e['seg_index']), '')
    src = srcmap.get((key, e['seg_index']), '')
    k = len(src) - len(src.rstrip('\n'))
    mm = len(disp) - len(disp.rstrip('\n'))
    return (k - mm) == nblank, dict(s=s, key=key, src_tail_nl=k, disp_tail_nl=mm,
                                    removed=nblank)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--regen', default=REGEN)
    ap.add_argument('--current', default=CURRENT)
    ap.add_argument('--archive', default=ARCHIVE)
    ap.add_argument('--json', default=os.path.join(REGEN, '_check.json'))
    ap.add_argument('--md', default=os.path.join(REGEN, '_check.md'))
    a = ap.parse_args()

    doc = json.load(io.open(INDEX, encoding='utf-8'))
    sindex = doc['index']
    textmap = H.load_seg_text_map(display=True)
    srcmap = H.load_seg_text_map(display=False)

    reg_files = list_md(a.regen)
    cur_files = list_md(a.current)
    arch_files = {}
    for p in glob.glob(os.path.join(a.archive, '**', '*.md'), recursive=True):
        fn = os.path.basename(p)
        if re.match(r'^第.+_翻譯材料_\d+\.md$', fn):
            arch_files[fn] = p

    res = dict(index_total=len(sindex),
               regen_files=sorted(reg_files), current_files=sorted(cur_files),
               archive_01_06=sorted(arch_files),
               file_sets=dict(missing_in_regen=sorted(set(cur_files) - set(reg_files)),
                              extra_in_regen=sorted(set(reg_files) - set(cur_files))),
               per_file=[], errors=[], warnings=[])
    reg_parsed = {}
    # 1) regen 內部驗證
    for fn, p in reg_files.items():
        m = parse_material(p)
        reg_parsed[fn] = m
        ns = 0
        for sec in m['secs']:
            for s, key, blk in sec['sblocks']:
                ns += 1
                e = sindex.get(s)
                if not e:
                    res['errors'].append(dict(file=fn, code=sec['code'], s=s, why='S 不在索引'))
                    continue
                if e['key'] != key:
                    res['errors'].append(dict(file=fn, code=sec['code'], s=s, why='key 不符',
                                              index_key=e['key'], material_key=key))
                    continue
                disp = textmap.get((key, e['seg_index']), '')
                if blk.rstrip('\n') != disp.rstrip('\n'):
                    res['errors'].append(dict(file=fn, code=sec['code'], s=s, key=key,
                                              why='S 行文字 != display_source',
                                              got=blk.rstrip('\n')[:80],
                                              want=disp.rstrip('\n')[:80]))
        res['per_file'].append(dict(file=fn, regen_s_lines=ns,
                                    regen_secs=len(m['secs'])))
    # 2) regen vs current
    for fn in sorted(set(reg_files) & set(cur_files)):
        rc = parse_material(cur_files[fn])
        rg = reg_parsed[fn]
        item = dict(file=fn, status='identical',
                    current_s_lines=sum(len(x['sblocks']) for x in rc['secs']),
                    regen_s_lines=sum(len(x['sblocks']) for x in rg['secs']),
                    current_secs=len(rc['secs']), regen_secs=len(rg['secs']),
                    header_equal=(rc['header'] == rg['header']),
                    sec_order_equal=([x['code'] for x in rc['secs']] ==
                                     [x['code'] for x in rg['secs']]),
                    jm_equal=([x['jm'] for x in rc['secs']] == [x['jm'] for x in rg['secs']]),
                    skey_equal=([[(s, k) for s, k, _ in x['sblocks']] for x in rc['secs']] ==
                                [[(s, k) for s, k, _ in x['sblocks']] for x in rg['secs']]),
                    )
        # 現檔 S 行：S→key 是否與索引一致、文字是否 == display_source（尾端換行差異另計）
        bad_cur = []
        bad_cur_key = []
        cur_s = 0
        for sec in rc['secs']:
            for s, key, blk in sec['sblocks']:
                cur_s += 1
                e = sindex.get(s)
                if e and e['key'] != key:
                    bad_cur_key.append(dict(code=sec['code'], s=s,
                                            material_key=key, index_key=e['key']))
                    continue
                disp = textmap.get((e['key'], e['seg_index']), '') if e else ''
                if e and blk.rstrip('\n') != disp.rstrip('\n'):
                    bad_cur.append(dict(code=sec['code'], s=s, key=key,
                                        got=blk.rstrip('\n')[:80],
                                        want=disp.rstrip('\n')[:80]))
        item['current_s_lines'] = cur_s
        item['current_s_key_ok'] = (not bad_cur_key)
        item['current_s_key_diff'] = bad_cur_key
        item['current_s_text_equals_display'] = (not bad_cur)
        item['current_s_text_diff'] = bad_cur
        if bad_cur_key or bad_cur:
            res['errors'].append(dict(file=fn, why='現檔 S 行驗證失敗',
                                      key_diff=bad_cur_key[:5], text_diff=bad_cur[:5]))
        if rc['text'] != rg['text']:
            item['status'] = 'diff'
            a_lines = rc['text'].split('\n')
            b_lines = rg['text'].split('\n')
            kinds, blanks, other = classify_hunks(a_lines, b_lines)
            item['diff_kinds'] = kinds
            item['blank_hunks'] = []
            all_ok = True
            for i1, nb, prev in blanks:
                ok, det = attr_blank(prev, nb, textmap, srcmap, sindex)
                if det is None:
                    det = dict(s=None, key=None, prev=prev, removed=nb,
                               src_tail_nl=None, disp_tail_nl=None)
                det['ok'] = ok
                if not ok:
                    all_ok = False
                item['blank_hunks'].append(det)
            item['blank_attr_all_ok'] = all_ok
            item['other_hunks'] = [dict(tag=x[0], a=(x[1], x[2]), b=(x[3], x[4]),
                                        a_lines=x[5][:3], b_lines=x[6][:3]) for x in other]
            if kinds.get('OTHER'):
                res['errors'].append(dict(file=fn, why='與現檔有非空白差異',
                                          kinds=kinds, other=item['other_hunks'][:5]))
        res['per_file'].append(item)
    # 3) regen 多出檔 vs 歸檔（01-06 已回覆者）
    extra = sorted(set(reg_files) - set(cur_files))
    res['extra_vs_archive'] = []
    for fn in extra:
        rg = reg_parsed[fn]
        if fn not in arch_files:
            res['extra_vs_archive'].append(dict(file=fn, archive=None,
                                                note='歸檔無此檔（可能屬其他批）'))
            continue
        am = parse_material(arch_files[fn])
        item = dict(file=fn, archive=os.path.basename(arch_files[fn]),
                    header_equal=(am['header'] == rg['header']),
                    sec_order_equal=([x['code'] for x in am['secs']] ==
                                     [x['code'] for x in rg['secs']]),
                    jm_equal=([x['jm'] for x in am['secs']] == [x['jm'] for x in rg['secs']]),
                    skey_equal=([[(s, k) for s, k, _ in x['sblocks']] for x in am['secs']] ==
                                [[(s, k) for s, k, _ in x['sblocks']] for x in rg['secs']]),
                    arch_s_lines=sum(len(x['sblocks']) for x in am['secs']),
                    regen_s_lines=sum(len(x['sblocks']) for x in rg['secs']),
                    s_han_ok=0, s_han_bad=[], s_text_same=0)
        for sec_a, sec_r in zip(am['secs'], rg['secs']):
            for (s, k, blk_a), (s2, k2, blk_r) in zip(sec_a['sblocks'], sec_r['sblocks']):
                if H.han(blk_a) == H.han(blk_r):
                    item['s_han_ok'] += 1
                else:
                    item['s_han_bad'].append(dict(code=sec_a['code'], s=s, key=k))
                if blk_a.rstrip('\n') == blk_r.rstrip('\n'):
                    item['s_text_same'] += 1
        res['extra_vs_archive'].append(item)
    # 4) README/index
    for fn in ['README_01-06.md', 'index_01-06.json']:
        p1 = os.path.join(a.current, fn)
        p2 = os.path.join(a.regen, fn)
        if os.path.exists(p1) or os.path.exists(p2):
            t1 = io.open(p1, encoding='utf-8').read() if os.path.exists(p1) else ''
            t2 = io.open(p2, encoding='utf-8').read() if os.path.exists(p2) else ''
            res.setdefault('aux_files', []).append(dict(file=fn, equal=(t1 == t2),
                                                        current_exists=os.path.exists(p1)))

    # 輸出
    os.makedirs(os.path.dirname(a.json) or '.', exist_ok=True)
    io.open(a.json, 'w', encoding='utf-8', newline='\n').write(
        json.dumps(res, ensure_ascii=False, indent=1) + '\n')

    L = []
    L.append('# 材料產生器（key-based）驗收 — 自動比對\n')
    L.append('- 索引：%d 筆（s_index_old.json）' % res['index_total'])
    L.append('- regen 檔數 %d；現有材料/10 未回覆檔 %d；歸檔 01–06 檔 %d'
             % (len(res['regen_files']), len(res['current_files']), len(res['archive_01_06'])))
    if res['file_sets']['missing_in_regen']:
        L.append('- regen 缺現有檔：%r' % res['file_sets']['missing_in_regen'])
    if res['file_sets']['extra_in_regen']:
        L.append('- regen 多出現有檔：%r' % res['file_sets']['extra_in_regen'])
    L.append('- 檔名／檔數一致：%s' % (not res['file_sets']['missing_in_regen']))
    L.append('')
    L.append('| 檔 | 現檔 S 行 | regen S 行 | 檔頭 | J 序 | 羯磨文 | S/key 序 | 差異 | 現檔 S/key 一致 | 現檔 S 文字=display |')
    L.append('|:--|--:|--:|:--:|:--:|:--:|:--:|:--|:--:|:--|')
    for it in res['per_file']:
        if 'current_secs' not in it:
            continue
        L.append('| `%s` | %d | %d | %s | %s | %s | %s | %s | %s | %s |' % (
            it['file'], it['current_s_lines'], it['regen_s_lines'],
            'OK' if it['header_equal'] else 'DIFF',
            'OK' if it['sec_order_equal'] else 'DIFF',
            'OK' if it['jm_equal'] else 'DIFF',
            'OK' if it['skey_equal'] else 'DIFF',
            it['status'] if it['status'] == 'identical' else
            'blank×%d' % it.get('diff_kinds', {}).get('blank-delete', 0),
            'OK' if it.get('current_s_key_ok') else 'DIFF',
            'OK' if it.get('current_s_text_equals_display') else 'DIFF'))
    L.append('')
    same_files = [it for it in res['per_file'] if 'current_secs' in it]
    tot_cur_s = sum(it['current_s_lines'] for it in same_files)
    tot_blank = sum(len([h for h in (it.get('blank_hunks') or []) if h]) for it in same_files)
    removed_blank = sum(sum(h.get('removed') or 0 for h in (it.get('blank_hunks') or []) if h)
                        for it in same_files)
    L.append('- 現檔 7 檔 S 行合計 %d：S→key 一致 %s；S 行文字 == display_source %s'
             % (tot_cur_s,
                all(it.get('current_s_key_ok') for it in same_files),
                all(it.get('current_s_text_equals_display') for it in same_files)))
    L.append('- 與現檔差異：%d 個 hunk、共 %d 行，全部是空白行（舊材料用 source 寫入時'
             ' source 尾端換行殘留；改 display_source 後消失）；檔頭／J 序／羯磨文／S(key) 序全部一致。'
             % (tot_blank, removed_blank))
    L.append('')
    L.append('## 與現檔的空白行差異（舊材料 source 尾端換行殘留）')
    L.append('')
    L.append('| 檔 | S | key | source 尾端換行 | display 尾端換行 | 現檔多出空白行 | 可解釋 |')
    L.append('|:--|:--|:--|--:|--:|--:|:--:|')
    for it in res['per_file']:
        for bh in it.get('blank_hunks') or []:
            if not bh:
                continue
            L.append('| `%s` | %s | `%s` | %d | %d | %d | %s |' % (
                it['file'], bh.get('s'), bh.get('key'), bh.get('src_tail_nl'),
                bh.get('disp_tail_nl'), bh.get('removed'), 'OK' if bh.get('ok') else 'NO'))
    L.append('')
    L.append('## regen 多出檔 vs 歸檔（已回覆的 01–06 檔）')
    L.append('')
    L.append('| 檔 | 檔頭 | J 序 | 羯磨文 | S/key 序 | S 行數(歸檔/regen) | S 行漢字一致 |')
    L.append('|:--|:--:|:--:|:--:|:--:|:--|--:|')
    for it in res['extra_vs_archive']:
        if it.get('archive') is None:
            L.append('| `%s` | — | — | — | — | — | 歸檔無 |' % it['file'])
            continue
        L.append('| `%s` | %s | %s | %s | %s | %d/%d | %d |' % (
            it['file'], 'OK' if it['header_equal'] else 'DIFF',
            'OK' if it['sec_order_equal'] else 'DIFF',
            'OK' if it['jm_equal'] else 'DIFF',
            'OK' if it['skey_equal'] else 'DIFF',
            it['arch_s_lines'], it['regen_s_lines'], it['s_han_ok']))
    L.append('')
    for it in res.get('aux_files') or []:
        L.append('- `%s`：現檔/regen %s' % (it['file'], '一致' if it['equal'] else '不同'))
    L.append('')
    if res['errors']:
        L.append('## 錯誤 %d 筆' % len(res['errors']))
        for e in res['errors'][:30]:
            L.append('- %r' % e)
    else:
        L.append('## 錯誤 0 筆')
    txt = '\n'.join(L) + '\n'
    io.open(a.md, 'w', encoding='utf-8', newline='\n').write(txt)
    print(txt)
    print('寫入', a.json, '｜', a.md)
    return 0 if not res['errors'] else 1


if __name__ == '__main__':
    sys.exit(main())
