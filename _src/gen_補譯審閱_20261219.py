# -*- coding: utf-8 -*-
"""重生 _src/補譯審閱_20261219.md 第二部分：按語逐條附上所在段原文（從定稿即時取）。"""
import io
import json
import os
import re

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(B, '_src', '補譯審閱_20261219.md')
Y = [json.loads(x) for x in io.open(os.path.join(B, '定稿', 'yeshu.jsonl'), encoding='utf-8') if x.strip()]
J = [json.loads(x) for x in io.open(os.path.join(B, '定稿', 'jieshu.jsonl'), encoding='utf-8') if x.strip()]

md = io.open(P, encoding='utf-8').read()
head = md.split('## 二、AI 新增的校註按語')[0].rstrip() + '\n'

notes = []
for fn in ('yf10_fix_20261219.py', 'yf11_fix_20261219.py', 'yf12_fix_20261219.py'):
    txt = io.open(os.path.join(B, '_src', fn), encoding='utf-8').read()
    for m in re.finditer(r"note\((?:r|rs\[0\]),\s*'((?:[^'\\]|\\.)*)'", txt):
        s = m.group(1)
        if '\\u' in s:
            s = s.encode('utf-8').decode('unicode_escape').encode('latin-1').decode('utf-8')
        else:
            s = s.replace('\\n', '\n')
        notes.append(s)
seen = set()
uniq = []
for s in notes:
    if s not in seen:
        seen.add(s)
        uniq.append(s)


def locate(note):
    core = note[3:23]
    for rows in (Y, J):
        for r in rows:
            for i, s in enumerate(r['segments']):
                if core in (s.get('translation') or ''):
                    return r, i, s
    return None


out = [head]
out.append('\n## 二、AI 新增的校註按語（「按：…」）\n')
out.append('以下按語皆為 AI 依原典／辭書查證後所加。每條附上該按語所在段落的**原文**（底本漢字）與**段別**，按語已寫入該段譯文末尾，請逐條複核。\n')
bad = []
n = 0
for note in uniq:
    h = locate(note)
    if not h:
        bad.append(note[:30])
        continue
    r, i, s = h
    n += 1
    src = (s.get('source') or '').strip().replace('\n', '\n  ')
    out.append(f'### {n}. `{r["key"]}`（{s.get("label", "")}）\n')
    out.append(f'- 原文：{src}\n')
    out.append(f'- 按語：{note}\n')
out.append('')
s = '\n'.join(out)
io.open(P, 'w', encoding='utf-8', newline='\n').write(s)
print('notes', n, 'bad', bad, 'len', len(s))
