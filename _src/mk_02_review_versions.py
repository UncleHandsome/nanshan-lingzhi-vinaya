# -*- coding: utf-8 -*-
"""四書重翻材料（尼鈔、義鈔）的 tr1 回覆 → 審閱材料。

* 回覆檔：`材料/02_四書_重翻材料/tr1.txt`（AAA 分段；14 本混合）
  段格式：`## <key>` ＋（可選 `### 白話翻譯`／`### 【白話翻譯】`／`### 白話文翻譯`、
  以及 `### 【查考註釋】`／`### 經律與疏記參照說明` 等補註小節）
* 材料：`材料/02_四書_重翻材料/<書>/<書>_NNN.md`（`## <key>` ＋ 原文）
* 產出：`材料/02_四書_重翻材料/審閱版/<書>_NNN.md`（原文後接白話；檔頭提示詞換審閱提示詞）
* 有回覆的材料移入 `材料/02_四書_重翻材料/已回覆/`
"""
import argparse
import glob
import io
import os
import re
import shutil

B = '.'
D = os.path.join(B, '材料', '02_四書_重翻材料')
OUT = os.path.join(D, '審閱版')
DONE = os.path.join(D, '已回覆')
TR = os.path.join(D, 'tr1.txt')
PROMPT = '''審核校閱 把備註併回各段後直接照此格式輸出：

## 代號

白話譯文

**補註**：只留必要考證或存疑處（無則略）'''
OLD_PROMPT = '翻成白話文　沒把握的地方去查母本經律與南山宗疏記'
HEAD = re.compile(r'^#{2,3} (.+?)\s*$', re.M)
KEY_RE = re.compile(r'^(?:\d+|GAP[0-9]+[A-Za-z]*(?:-\d+)*)$')
KEY_HEAD = re.compile(r'^(?:(\d+|GAP[0-9]+[A-Za-z]*(?:-\d+)*))')
WHITE_HEAD = ('白話', '譯文', '翻譯')
NOTE_HEAD = ('查考', '註釋', '校註', '參照', '說明', '補註', '附註')


def clean(s):
    s = re.sub(r'(?m)^\s*-{3,}\s*$', '', s)
    s = re.sub(r'\n{3,}', '\n\n', s)
    return s.strip()


def mat_keys(txt):
    return [h.strip() for h in HEAD.findall(txt) if KEY_RE.match(h.strip())]


def split_white_note(body):
    """回覆段 → (白話, 補註)。支援 ### 白話…／### 查考… 小節。"""
    ms = list(re.finditer(r'(?m)^### (.+?)\s*$', body))
    if not ms:
        return clean(body), ''
    parts = []
    if ms[0].start() > 0:
        parts.append(('', body[:ms[0].start()]))
    for i, m in enumerate(ms):
        end = ms[i + 1].start() if i + 1 < len(ms) else len(body)
        parts.append((m.group(1).strip(), body[m.end():end]))
    whites, notes = [], []
    for label, text in parts:
        text = clean(text)
        if not text:
            continue
        if any(k in label for k in NOTE_HEAD) and not any(k in label for k in WHITE_HEAD):
            notes.append(text)
        elif any(k in label for k in WHITE_HEAD) or not label:
            whites.append(text)
        else:
            notes.append(text)
    return '\n\n'.join(whites).strip(), '\n\n'.join(notes).strip()


def parse_blocks(path):
    """→ [(book_hint, [(keys, body)])]"""
    t = io.open(path, encoding='utf-8').read()
    blocks = [b for b in re.split(r'(?m)^AAA[ \t]*$', t) if b.strip()]
    out = []
    for b in blocks:
        head_txt = b[:400]
        if '義鈔' in head_txt or '拾毗尼義鈔' in head_txt:
            hint = '義鈔'
        elif '尼鈔' in head_txt or '比丘尼鈔' in head_txt:
            hint = '尼鈔'
        else:
            hint = ''
        ks = []          # [(start, end_of_head, keys)]
        for m in HEAD.finditer(b):
            head = m.group(1).strip()
            m2 = re.match(r'^(\d+)\s*[～~]\s*(\d+)', head)
            if m2:
                keys = [m2.group(1), m2.group(2)]
            else:
                keys = []
                for part in re.split(r'[/｜|：:（(]', head):
                    part = part.strip()
                    m3 = KEY_HEAD.match(part)
                    if m3 and m3.group(1) not in keys:
                        keys.append(m3.group(1))
                if not keys:
                    continue
            ks.append((m.start(), m.end(), keys))
        secs = []
        for i, (st, en, keys) in enumerate(ks):
            end = ks[i + 1][0] if i + 1 < len(ks) else len(b)
            secs.append((keys, b[en:end].strip()))
        out.append((hint, secs))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--dry-run', action='store_true')
    args = ap.parse_args()

    blocks = parse_blocks(TR)
    print('回覆區塊', len(blocks), '段', sum(len(s) for _h, s in blocks))

    books = ('義鈔', '尼鈔')
    files = {b: sorted(glob.glob(os.path.join(D, b, b + '_*.md'))) for b in books}
    seq = {}
    pos = {}
    for b in books:
        ks = []
        for p in files[b]:
            ks += mat_keys(io.open(p, encoding='utf-8').read())
        seq[b] = ks
        pos[b] = {}
        for i, k in enumerate(ks):
            pos[b].setdefault(k, []).append(i)
    print({b: (len(files[b]), len(seq[b])) for b in books})

    keyset = {b: set(seq[b]) for b in books}
    reps = []
    unmatched = []
    cur = ''
    seen_rep = set()
    for hint, secs in blocks:
        if hint:
            cur = hint
        for keys, body in secs:
            w, n = split_white_note(body)
            if not w:
                continue
            key = keys[0]
            cands = []
            if hint:
                cands = [hint]
            else:
                order2 = ([cur] if cur else []) + [b for b in books if b != cur]
                for b in order2:
                    if key in keyset[b]:
                        cands.append(b)
            hit = None
            for b in cands:
                if key in keyset[b]:
                    hit = b
                    break
            if hit is None:
                unmatched.append(key)
                continue
            if (hit, key) not in seen_rep:
                seen_rep.add((hit, key))
                reps.append((hit, key, w, n))
            for k2 in keys[1:]:
                if k2 in keyset[hit] and (hit, k2) not in seen_rep:
                    seen_rep.add((hit, k2))
                    reps.append((hit, k2, w, n))

    cnt = {b: sum(1 for r in reps if r[0] == b) for b in books}
    got = {b: {r[1] for r in reps if r[0] == b} for b in books}
    print('分書結果', cnt, '未對上', len(unmatched), unmatched[:8])
    for b in books:
        miss = [k for k in seq[b] if k not in got[b]]
        print(' ', b, '材料', len(seq[b]), '有回', len(got[b]), '缺', len(miss), miss[:8])

    rep_by = {}
    for b, key, w, n in reps:
        rep_by.setdefault((b, key), {'white': [], 'note': []})
        if w:
            rep_by[(b, key)]['white'].append(w)
        if n:
            rep_by[(b, key)]['note'].append(n)

    rows = []
    for b in books:
        for p in files[b]:
            t = io.open(p, encoding='utf-8').read()
            if OLD_PROMPT not in t:
                print('SKIP 無提示詞', p)
                continue
            t = t.replace(OLD_PROMPT, PROMPT, 1)
            t = re.sub(r'^(# .+?)重翻材料', r'\1審閱材料', t, count=1, flags=re.M)
            heads = list(HEAD.finditer(t))
            res, nseg, nfill = [], 0, 0
            for i, m in enumerate(heads):
                head = m.group(1).strip()
                if not KEY_RE.match(head):
                    continue
                nseg += 1
                end = heads[i + 1].start() if i + 1 < len(heads) else len(t)
                sec = t[m.end():end].rstrip()
                v = rep_by.get((b, head))
                if v and v['white']:
                    white = '\n\n'.join(v['white'])
                    note = '\n\n'.join(v['note'])
                    add = '\n\n**【白話】**\n' + white
                    if note:
                        add += '\n\n**【補註】**\n' + note
                    sec = sec + add
                    nfill += 1
                res.append((m.start(), m.end(), end, sec))
            if nfill == 0:
                continue
            new, posi = [], 0
            for s0, e0, end2, sec2 in res:
                new.append(t[posi:e0])
                new.append(sec2 + '\n\n')
                posi = end2
            new.append(t[posi:])
            new = re.sub(r'\n{3,}', '\n\n', ''.join(new)).rstrip() + '\n'
            name = os.path.basename(p)
            rows.append((b, name, nseg, nfill))
            if not args.dry_run:
                os.makedirs(OUT, exist_ok=True)
                io.open(os.path.join(OUT, name), 'w', encoding='utf-8',
                        newline='\n').write(new)
                os.makedirs(DONE, exist_ok=True)
                shutil.move(p, os.path.join(DONE, name))
    print('審閱檔', len(rows))
    for b in books:
        rs = [r for r in rows if r[0] == b]
        print(' ', b, '檔', len(rs), '段', sum(r[2] for r in rs), '已回', sum(r[3] for r in rs))
    if args.dry_run:
        print('DRY-RUN：未寫檔')


if __name__ == '__main__':
    main()
