# -*- coding: utf-8 -*-
"""列印 CBETA diff 可疑列的 source/display/translation 供人工判定。"""
import io
import json
import os

B = r'C:\Users\lionc\OneDrive\桌面\XW\三大部'
P = os.path.join(B, '定稿', 'yichao.jsonl')
KEYS = {'GAP06-18', 'GAP13-5', 'GAP13-7', 'GAP13-12', 'GAP13-14-11',
        'GAP13-14-14', 'GAP14-1-17', 'GAP17-1', '69', 'GAP18', '72',
        '76', '80', '81', '82', '102', '191', '192', '193', '56'}

with io.open(P, encoding='utf-8') as f:
    rows = [json.loads(x) for x in f if x.strip()]

for r in rows:
    if r.get('key') not in KEYS:
        continue
    print('\n===== key %s / %s / %s =====' % (r.get('key'), r.get('vol'), r.get('label')))
    print('SOURCE:', r.get('source') or '')
    print('DISPLAY:', r.get('display_source') or '')
    print('TRANS:', r.get('translation') or '')
