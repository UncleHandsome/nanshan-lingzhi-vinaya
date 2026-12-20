# -*- coding: utf-8 -*-
"""yf56：本輪 REVIEW 修正後最終全面掃描（只讀，不修改）。"""
import json, os, re

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
books = ['jieshu', 'yeshu', 'xingshichao', 'zhichi', 'nicao', 'yichao']
checks = {
    '工作紀錄外洩': ['以下為逐條', 'CBETA 大正藏', 'GAP72', '1104-', '第 633 條', '第 62 則', '本段註釋', '全表詳見', '合併還原圖表'],
    '內部ID': [r'第\s*\d+\s*則', r'(?<![0-9])1[0-9]{4}(?![0-9])', r'\d{2}[a-z]_[上中下]'],
    '格式殘留': ['GAP72-', '```', 'commit d65ce2b', '定稿 d65ce2b'],
    # 註：《資行鈔》（大正藏 No.2248，照遠撰）確有其書，非誤植；
    #    「標懺儀」（標明懺儀）語義合法，均不列入錯字。
    '已知錯字': ['近護（末田地）', '尼說太僧', '四大大部洲', '垃入', '大藏藏',
                 '牸」同「牸', '古點反', '今署成', '護蹲', '器樸', '履屢'],
}
tot = 0
for b in books:
    rs = [json.loads(x) for x in open(os.path.join(B, '定稿', b + '.jsonl'), encoding='utf-8')]
    for cat, pats in checks.items():
        for p in pats:
            for r in rs:
                blob = ' '.join([
                    r.get('source') or '', r.get('display_source') or '', r.get('translation') or '',
                    ' '.join(s.get('translation') or '' for s in (r.get('segments') or [])),
                ])
                hit = re.search(p, blob) if cat == '內部ID' else (p in blob)
                if hit:
                    print(b, cat, repr(p), r['key'])
                    tot += 1
print('總命中', tot)
print('=== 私用區 U+F3CF2 ===')
for b in books:
    txt = open(os.path.join(B, '定稿', b + '.jsonl'), encoding='utf-8').read()
    if '\U000f3cf2' in txt:
        print(b, txt.count('\U000f3cf2'))
print('=== g 列 chunk 仍誤標卷一上之一（vol 非卷一/卷首）===')
rs = [json.loads(x) for x in open(os.path.join(B, '定稿', 'jieshu.jsonl'), encoding='utf-8')]
bad = 0
for r in rs:
    if re.search(r'-g\d+', r.get('key', '')) and (r.get('chunk') or '') == '卷一上之一' \
       and r.get('vol') not in ('卷一', '卷首'):
        print(' ', r['key'], r.get('vol'))
        bad += 1
print('仍誤標', bad)
