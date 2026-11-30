# -*- coding: utf-8 -*-
"""把 GAP 行的 row 級 display_source 補到其唯一 segment（segments 的 display_source 原本為空，
材料產生器會退回 source → 無句讀）。"""
import io
import json

DJ = '定稿/yeshu.jsonl'
rows = [json.loads(l) for l in io.open(DJ, encoding='utf-8') if l.strip()]
n = 0
for r in rows:
    ds = (r.get('display_source') or '').strip()
    segs = r.get('segments') or []
    if not ds or len(segs) != 1:
        continue
    sg = segs[0]
    if (sg.get('display_source') or '').strip():
        continue
    sg['display_source'] = ds
    n += 1
io.open(DJ, 'w', encoding='utf-8', newline='\n').write(
    '\n'.join(json.dumps(r, ensure_ascii=False) for r in rows) + '\n')
print('補 segment display_source', n)
