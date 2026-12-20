# -*- coding: utf-8 -*-
"""yf106：把前面 REVIEW 的明確錯字只對照「顯示層／譯文」，避開受保護 source 與合法詞誤報。"""
import ast
import io
import json
import os
import re

B = r'C:\Users\lionc\OneDrive\桌面\XW\三大部'
OUT = os.path.join(B, '_src', 'yf106_display_residual_out.txt')
BOOKS = ['jieshu', 'yeshu', 'xingshichao', 'zhichi', 'nicao', 'yichao']

rows_by_book = {}
for b in BOOKS:
    p = os.path.join(B, '定稿', b + '.jsonl')
    rows_by_book[b] = [json.loads(x) for x in io.open(p, encoding='utf-8') if x.strip()]


def visible_fields(r):
    out = [(r.get('display_source') or ''), (r.get('translation') or '')]
    for s in (r.get('segments') or []):
        out.extend([s.get('display_source') or '', s.get('translation') or ''])
    return out


# 1) 取 yf58 的人工核對清單
pairs = []
src = io.open(os.path.join(B, '_src', 'yf58_audit_specific_typos.py'), encoding='utf-8').read()
for m in re.finditer(r"^\s*\('((?:[^'\\]|\\.)*)',\s*'((?:[^'\\]|\\.)*)',\s*'((?:[^'\\]|\\.)*)'\),", src, re.M):
    wrong, right, note = (ast.literal_eval("'" + m.group(i) + "'") for i in (1, 2, 3))
    if not wrong or note == 'skip' or '影子' in note:
        continue
    pairs.append((wrong, right, note))

# 2) 取 yf57 從 REVIEW 自動抽出的 X→Y
review_files = []
for d in ('_REVIEW_batch_*.txt', '_REVIEW_new_*.txt', '_REVIEW_hebian*.txt', '_REVIEW_zhichi*.txt'):
    import glob
    review_files.extend(glob.glob(os.path.join(B, '_src', d)))
for f in sorted(review_files):
    t = io.open(f, encoding='utf-8', errors='replace').read()
    for m in re.finditer(r'`([^`\n]{2,12})`\s*[→＞>]\s*`([^`\n]{2,12})`', t):
        x, y = m.group(1), m.group(2)
        if re.search(r'[\u4e00-\u9fff]', x):
            pairs.append((x, y, os.path.basename(f)))

# 去重
seen = set()
uniq = []
for p in pairs:
    if p[:2] in seen:
        continue
    seen.add(p[:2])
    uniq.append(p)

lines = []
for wrong, right, note in uniq:
    hits = []
    for b, rows in rows_by_book.items():
        for r in rows:
            for v in visible_fields(r):
                pos = v.find(wrong)
                if pos >= 0:
                    ctx = v[max(0, pos - 16):pos + len(wrong) + 18].replace('\n', ' ')
                    hits.append((b, r['key'], ctx))
                    break
    if hits:
        lines.append('【顯示／譯文仍見】%s → %s (%s)' % (wrong, right, note))
        for b, k, ctx in hits[:4]:
            lines.append('    %s %s :: %s' % (b, k, ctx))
        if len(hits) > 4:
            lines.append('    ...另 %d 處' % (len(hits) - 4))

with io.open(OUT, 'w', encoding='utf-8') as f:
    f.write('\n'.join(lines) + '\n')
print('寫出 %s；仍見種類 %d' % (OUT, len([l for l in lines if l.startswith('【')])))
