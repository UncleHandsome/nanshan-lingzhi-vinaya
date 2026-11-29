# -*- coding: utf-8 -*-
"""把第三輪校閱的修訂（文句＋原文夾注／括號）寫進定稿資料，
讓網站與白話對照本 Word/PDF 都一致。"""
import importlib.util
import io
import json
import os

B = '.'
spec = importlib.util.spec_from_file_location(
    'docxfix', os.path.join(B, '_src', 'mk_pian23_docx_xz233.py'))
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)

CB = os.path.join(B, '定稿', 'zhichi_cbeta.jsonl')
XS = os.path.join(B, '定稿', 'xingshichao.jsonl')


def load(p):
    return [json.loads(l) for l in io.open(p, encoding='utf-8') if l.strip()]


def dump(rows, p):
    with io.open(p, 'w', encoding='utf-8', newline='\n') as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + '\n')


cb = load(CB)
n_cb = 0
for r in cb:
    k = int(r['key'])
    if 205 <= k <= 321:
        tr = m.strip_orig_notes(m.apply_fixes(r['translation']))
        if tr != r['translation']:
            r['translation'] = tr
        src = m.apply_source_fixes('P%d' % k, r['source'])
        if src != r['source']:
            r['source'] = src
            r['display_source'] = src
        n_cb += 1
dump(cb, CB)
print('cbeta units 套用修訂', n_cb)

xs = load(XS)
xs_fix_key = {'170': '鈔170', '172': '鈔172', '179': '鈔179'}
n_x = 0
for r in xs:
    k = str(r.get('key'))
    sk = xs_fix_key.get(k)
    if not sk:
        continue
    src = m.apply_source_fixes(sk, r['source'])
    if src != r['source']:
        r['source'] = src
        if r.get('display_source'):
            r['display_source'] = m.apply_source_fixes(sk, r['display_source'])
    r['translation'] = m.strip_orig_notes(m.apply_fixes(r['translation']))
    segs = r.get('segments') or []
    for seg in segs:
        if not isinstance(seg, dict):
            continue
        if seg.get('source'):
            seg['source'] = m.apply_source_fixes(sk, seg['source'])
        if seg.get('display_source'):
            seg['display_source'] = m.apply_source_fixes(sk, seg['display_source'])
        if seg.get('translation'):
            seg['translation'] = m.strip_orig_notes(m.apply_fixes(seg['translation']))
    n_x += 1
dump(xs, XS)
print('行事鈔 row 套用修訂', n_x)
