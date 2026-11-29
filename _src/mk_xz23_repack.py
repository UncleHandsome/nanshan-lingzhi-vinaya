# -*- coding: utf-8 -*-
"""重新打包 xz23.txt（以 AAA 分隔的多段 AI 回覆）：
1) xz23_送審材料.txt：提示詞＋合併排序後的全部段落（給 AI 審核校閱）
2) xz23_併註版.txt：白話＋把考證/備註併成 > **補註**
"""
import io
import json
import os
import re

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D = os.path.join(B, '行事鈔資持記_翻譯材料_卷首_第03篇_20261129')
SRC = os.path.join(D, 'xz23.txt')
MAT = os.path.join(B, '行事鈔資持記_原文重編材料_第02_03篇_20261129', '材料對照.json')

PROMPT = '''審核校閱 把備註併回各段後直接照此格式輸出：

## 代號

白話譯文

> **補註**：只留必要考證或存疑處（無則略）
'''

NOTE_LABELS = '母本與疏記考證|母本補注|補註|按語|考證|註'
NOTE_RE = re.compile(r'\n\s*(?:>\s*)*\*\*\s*【(?:' + NOTE_LABELS + r')】\s*\*\*')
PLAIN_LABELS = ('白話翻譯', '白話')


def expected_keys():
    mat = json.load(io.open(MAT, encoding='utf-8'))
    keys = []
    for no in (2, 3):
        ch = [c for c in mat['chapters'] if c['no'] == no][0]
        keys += ['鈔' + r['key'] for r in ch['chao']]
        keys += ['P' + u['p'] for u in ch['ji']]
    return keys


def parse_sections(text):
    """回傳 {key: body}；多個 AAA 區塊合併，重複 key 以最後出現者為準。"""
    secs = {}
    for block in re.split(r'^AAA\s*$', text, flags=re.M):
        parts = re.split(r'^## (\S+)\s*$', block, flags=re.M)
        for i in range(1, len(parts), 2):
            key = parts[i].strip()
            body = parts[i + 1]
            body = re.sub(r'^#\s.*$', '', body, flags=re.M)          # 區塊大標題
            body = re.sub(r'^---+$\s*$', '', body, flags=re.M)       # 分隔線
            body = re.sub(r'\n{3,}', '\n\n', body).strip()
            if body:
                secs[key] = body
    return secs


def clean_translation(body):
    tr = body
    for lab in PLAIN_LABELS:
        tr = tr.replace('**【%s】**' % lab, '')
        tr = tr.replace('【%s】' % lab, '')
    tr = tr.replace('**', '')
    tr = re.sub(r'^---+$\s*$', '', tr, flags=re.M)
    tr = re.sub(r'\n{3,}', '\n\n', tr).strip()
    return tr


def split_note(body):
    """切出（白話, 註解）；註解為 body 末尾的 > **【考證】** 區塊。"""
    m = NOTE_RE.search(body)
    if not m:
        return body, ''
    note = body[m.end():]
    note = re.sub(r'^\s*>\s?', '', note, flags=re.M)
    note = note.replace('**', '')
    note = re.sub(r'^---+$\s*$', '', note, flags=re.M)
    note = re.sub(r'\s*\n\s*', ' ', note)
    note = re.sub(r'\s+', ' ', note).strip()
    return body[:m.start()], note


def main():
    t = io.open(SRC, encoding='utf-8').read()
    secs = parse_sections(t)
    order = [k for k in expected_keys() if k in secs]
    missing = [k for k in expected_keys() if k not in secs]
    extra = [k for k in secs if k not in set(order)]

    # 1) 送審材料：提示詞＋全部段落（照對位順序）
    chunks = []
    for k in order:
        chunks.append('## %s\n\n%s\n' % (k, secs[k]))
    mat = PROMPT + '\n---\n\n' + '\n\n---\n\n'.join(chunks)
    io.open(os.path.join(D, 'xz23_送審材料.txt'), 'w', encoding='utf-8',
            newline='\n').write(mat)

    # 2) 併註版
    out, n_note = [], 0
    for k in order:
        tr, note = split_note(secs[k])
        tr = clean_translation(tr)
        if not tr:
            continue
        out.append('## %s\n\n%s\n' % (k, tr))
        if note:
            out.append('> **補註**：%s\n' % note)
            n_note += 1
    merged = PROMPT + '\n---\n\n' + '\n'.join(out)
    io.open(os.path.join(D, 'xz23_併註版.txt'), 'w', encoding='utf-8',
            newline='\n').write(merged)

    print('段落', len(order), '缺', len(missing), missing)
    print('多出', extra)
    print('併註段數', n_note, '→ xz23_送審材料.txt / xz23_併註版.txt')


if __name__ == '__main__':
    main()
