# -*- coding: utf-8 -*-
"""yf33：合編本源頭修正（只改定稿 xingshichao / zhichi，不產生任何交付物）。

處理：
  1. 清除譯文中的 Markdown 殘留：**、###、> 引用塊、- 條列符號、孤立 ）。
  2. 定點錯誤：季少→年少、欵，誠也→欵，誡也、瞻波揵度→呵責揵度
     （僅限「安羯磨比丘眼見耳不聞處」那段）。
  3. 其餘 REVIEW 所列系統性錯字（昆/毘、捷/揵、晱/睒、闇/闍、誰/誑、
     翰/䩺、鞦/䩛、墐/璭、篹橜/菤橛、禪褲/褌褲、蚊蛇/蚊虻、痰/瘊、
     二百二十六/一百二十六 等）經核對現行定稿已正確，不再改動。
"""
import io
import json
import os
import re
import shutil

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BOOKS = ('xingshichao', 'zhichi')
LABEL_LINES = {
    '**【記文】**', '**【記文白話】**', '### 【記文】白話', '【記文白話】',
}
QUOTE_BLOCK = re.compile(r'^\s*>')
DASH_LINE = re.compile(r'^-\s+')
LONE_PAREN = re.compile(r'^\s*）\s*$')


def clean_md(t):
    if not t:
        return t
    out = []
    for line in t.split('\n'):
        s = line.strip()
        if s in LABEL_LINES or QUOTE_BLOCK.match(line) or LONE_PAREN.match(line):
            continue
        s = DASH_LINE.sub('', s)
        s = s.replace('**', '')
        if s.startswith('### '):
            s = s[4:]
        out.append(s)
    # 收緊多餘空行（最多保留一個空行）
    res = []
    for line in out:
        if line == '' and res and res[-1] == '':
            continue
        res.append(line)
    return '\n'.join(res).strip()


def fix_book(book):
    p = os.path.join(B, '定稿', book + '.jsonl')
    bk = os.path.join(B, '定稿', '_舊_%s_before_yf33_20261220.jsonl' % book)
    if not os.path.exists(bk):
        shutil.copy2(p, bk)
    rows = [json.loads(x) for x in io.open(p, encoding='utf-8') if x.strip()]
    n_md = n_point = 0

    for r in rows:
        for field in ('translation',):
            old = r.get(field) or ''
            new = clean_md(old)
            if new != old:
                r[field] = new
                n_md += 1
        for s in (r.get('segments') or []):
            old = s.get('translation') or ''
            new = clean_md(old)
            if new != old:
                s['translation'] = new
                n_md += 1

    # 定點：季少 → 年少（上下文為「號季少也」「季少比丘」）
    for r in rows:
        t = r.get('translation') or ''
        if '季少' in t:
            r['translation'] = t.replace('季少', '年少')
            n_point += t.count('季少')
            for s in (r.get('segments') or []):
                if '季少' in (s.get('translation') or ''):
                    s['translation'] = s['translation'].replace('季少', '年少')

    # 定點：欵，誠也 → 欵，誡也（「示盡誠也」是正用，不改）
    for r in rows:
        t = r.get('translation') or ''
        if '欵，誠也' in t:
            r['translation'] = t.replace('欵，誠也', '欵，誡也')
            n_point += 1
            for s in (r.get('segments') or []):
                if '欵，誠也' in (s.get('translation') or ''):
                    s['translation'] = s['translation'].replace('欵，誠也', '欵，誡也')

    # 定點：瞻波揵度 → 呵責揵度（僅「安羯磨比丘著眼見耳不聞處」段）
    for r in rows:
        t = r.get('translation') or ''
        if '瞻波揵度' in t and ('眼見耳不聞' in t or '居士不肯接受懺悔' in t):
            r['translation'] = t.replace('瞻波揵度', '呵責揵度')
            n_point += 1
            for s in (r.get('segments') or []):
                st = s.get('translation') or ''
                if '瞻波揵度' in st and ('眼見耳不聞' in st or '居士不肯接受懺悔' in st):
                    s['translation'] = st.replace('瞻波揵度', '呵責揵度')

    with io.open(p, 'w', encoding='utf-8', newline='\n') as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + '\n')
    print('%s: markdown %d 欄、定點 %d 處' % (book, n_md, n_point))


for b in BOOKS:
    fix_book(b)
print('yf33 done')
