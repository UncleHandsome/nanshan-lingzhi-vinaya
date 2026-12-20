# -*- coding: utf-8 -*-
"""yf87：守門follow-up：全書 〈眾網〉→〈僧綱〉（行事鈔、資持記）。"""
import io
import json
import os

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for book in ('xingshichao', 'zhichi'):
    p = os.path.join(B, '定稿', book + '.jsonl')
    rows = [json.loads(x) for x in io.open(p, encoding='utf-8') if x.strip()]
    n = 0
    for r in rows:
        for f in ('source', 'display_source', 'translation'):
            v = r.get(f) or ''
            if '〈眾網〉' in v:
                r[f] = v.replace('〈眾網〉', '〈僧綱〉')
                n += 1
        for s in (r.get('segments') or []):
            for f in ('source', 'display_source', 'translation'):
                v = s.get(f) or ''
                if '〈眾網〉' in v:
                    s[f] = v.replace('〈眾網〉', '〈僧綱〉')
                    n += 1
    with io.open(p, 'w', encoding='utf-8', newline='\n') as fp:
        for r in rows:
            fp.write(json.dumps(r, ensure_ascii=False, sort_keys=False) + '\n')
    print(book, '〈眾網〉→〈僧綱〉', n, '處')
