# -*- coding: utf-8 -*-
"""四書重翻材料（業疏、戒疏、尼鈔、義鈔）回覆 → 審閱材料。

回覆：`材料/02_四書_重翻材料/tr1.txt`、`tr2.txt`（AAA 分段；多書混合，依區塊內書名分辨）
材料：`材料/02_四書_重翻材料/<書>/<書>_NNN.md`（`## <key>` ＋ 原文）
產出：`材料/02_四書_重翻材料/審閱版/<書>_NNN.md`
      原文後接 `**【白話】**`（有考證接 `**【補註】**`）；檔頭提示詞換審閱提示詞。
      有回覆的材料移入 `已回覆/`；未回覆的留原資料夾。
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
REPLIES = [os.path.join(D, 'tr1.txt'), os.path.join(D, 'tr2.txt')]
BOOKS = ('業疏', '戒疏', '尼鈔', '義鈔')
BOOK_HINT = {
    '業疏': ('《四分律刪補隨機羯磨疏》', '業疏'),
    '戒疏': ('《四分律含注戒本疏》', '戒疏'),
    '尼鈔': ('比丘尼鈔', '尼鈔'),
    '義鈔': ('拾毗尼義鈔', '義鈔'),
}
PROMPT = '''審核校閱 把備註併回各段後直接照此格式輸出：

## 代號

白話譯文

**補註**：只留必要考證或存疑處（無則略）'''
OLD_PROMPT = '翻成白話文　沒把握的地方去查母本經律與南山宗疏記'
HEAD = re.compile(r'^#{2,3} (.+?)\s*$', re.M)
WHITE_HEAD = ('白話', '譯文', '翻譯')
NOTE_HEAD = ('查考', '註釋', '校註', '參照', '說明', '補註', '附註', '難詞', '文獻')


def clean(s):
    s = re.sub(r'(?m)^\s*-{3,}\s*$', '', s)
    s = re.sub(r'\n{3,}', '\n\n', s)
    return s.strip()


LABEL_HEAD = re.compile(r'^【(?:序文|疏文|記文|鈔文|註文|律文|原文)】\s*')


def split_white_note(body):
    ms = list(re.finditer(r'(?m)^### (.+?)\s*$', body))
    if not ms:
        return LABEL_HEAD.sub('', clean(body)), ''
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
            whites.append(LABEL_HEAD.sub('', text))
        else:
            notes.append(text)
    return '\n\n'.join(whites).strip(), '\n\n'.join(notes).strip()


def load_materials():
    """→ {book: [(path, [keys])]}"""
    out = {}
    for b in BOOKS:
        files = sorted(glob.glob(os.path.join(D, b, b + '_*.md'))) + \
            sorted(glob.glob(os.path.join(D, b, '已回覆', b + '_*.md'))) + \
            sorted(glob.glob(os.path.join(DONE, b + '_*.md')))
        rows = []
        for p in files:
            t = io.open(p, encoding='utf-8').read()
            ks = [h.strip() for h in HEAD.findall(t)
                  if h.strip() != '提示詞' and len(h.strip()) <= 40
                  and not re.match(r'^#', h.strip())]
            rows.append((p, ks))
        out[b] = rows
    return out


def cand_keys(head, keysets):
    """標題 → 可能是 key 的字串（含 529～530 這種範圍）。"""
    rng = re.match(r'^(\d+)\s*[～~]\s*(\d+)$', head)
    if rng:
        return [rng.group(1), rng.group(2)]
    toks = [x.strip() for x in re.split(r'[/｜|：:（(]', head)]
    out = []
    for tok in toks:
        if tok and any(tok in keysets[b] for b in BOOKS):
            out.append(tok)
    return out


def parse_blocks(keysets):
    """→ [(book_hint, [(keys, body)])]，body 到下一個「帶 key 的標題」為止。"""
    blocks = []
    for rp in REPLIES:
        if not os.path.isfile(rp):
            continue
        t = io.open(rp, encoding='utf-8').read()
        for b in re.split(r'(?m)^AAA[ \t]*$', t):
            if b.strip():
                blocks.append(b)
    out = []
    for b in blocks:
        # 以「最早出現的書名標記」判書（前言通常先寫本材料所屬書，其後才是參考書）
        best = None
        for bk, kws in BOOK_HINT.items():
            for k in kws:
                i = b.find(k)
                if i >= 0 and (best is None or i < best[0]):
                    best = (i, bk)
        hint = best[1] if best else ''
        keyed = []
        for m in HEAD.finditer(b):
            head = m.group(1).strip()
            ks = cand_keys(head, keysets)
            if ks:
                keyed.append((m.start(), m.end(), ks))
        secs = []
        for i, (st, en, ks) in enumerate(keyed):
            end = keyed[i + 1][0] if i + 1 < len(keyed) else len(b)
            secs.append((ks, b[en:end].strip()))
        strong = ''
        if '隨機羯磨' in b or '羯磨疏' in b:
            strong = '業疏'
        elif '含注戒本' in b:
            strong = '戒疏'
        out.append((hint, strong, secs))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--dry-run', action='store_true')
    args = ap.parse_args()

    mats = load_materials()
    keysets = {b: set(k for _p, ks in mats[b] for k in ks) for b in BOOKS}
    print('材料檔', {b: len(mats[b]) for b in BOOKS},
          '段', {b: len(keysets[b]) for b in BOOKS})
    blocks = parse_blocks(keysets)
    print('回覆區塊', len(blocks), '段', sum(len(s) for _h, _st, s in blocks))

    # 每書材料 key 順序（供數字 key 判書）
    seq = {}
    for b in BOOKS:
        ks = []
        for _p, klist in mats[b]:
            ks.extend(klist)
        seq[b] = ks
    pos = {b: {} for b in BOOKS}
    for b in BOOKS:
        for i, k in enumerate(seq[b]):
            pos[b].setdefault(k, []).append(i)
    ptr = {b: 0 for b in BOOKS}

    def take(book, key):
        lst = pos[book].get(key) or []
        if lst:
            ptr[book] = max(ptr[book], lst[0] + 1)

    reps = []
    cur = ''
    seen = set()
    for hint, strong, secs in blocks:
        if hint:
            cur = hint
        for keys, body in secs:
            w, n = split_white_note(body)
            if not w:
                continue
            for key in keys:
                here = [b for b in BOOKS if key in keysets[b]]
                if not here:
                    continue
                if len(here) > 1:
                    if set(here) == {'業疏', '戒疏'}:
                        book = (strong if strong in here else
                                (cur if cur in here else here[0]))
                    else:
                        # 數字 key：看哪本書的材料順序即將走到這個 key
                        near = [b for b in here
                                if key in seq[b][ptr[b]:ptr[b] + 6]]
                        if near:
                            book = near[0]
                        elif hint in here:
                            book = hint
                        elif cur in here:
                            book = cur
                        else:
                            book = here[0]
                else:
                    book = here[0]
                take(book, key)
                if (book, key) in seen:
                    continue
                seen.add((book, key))
                reps.append((book, key, w, n))

    got = {b: {r[1] for r in reps if r[0] == b} for b in BOOKS}
    for b in BOOKS:
        print(' %s：材料 %d 段、有回 %d、缺 %d'
              % (b, len(keysets[b]), len(got[b]), len(keysets[b] - got[b])))

    rep_by = {}
    for b, key, w, n in reps:
        rep_by.setdefault((b, key), {'white': [], 'note': []})
        if w:
            rep_by[(b, key)]['white'].append(w)
        if n:
            rep_by[(b, key)]['note'].append(n)

    rows = []
    for b in BOOKS:
        for p, ks in mats[b]:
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
                if head not in keysets[b]:
                    continue
                nseg += 1
                end = heads[i + 1].start() if i + 1 < len(heads) else len(t)
                sec = t[m.end():end].rstrip()
                v = rep_by.get((b, head))
                if v and v['white']:
                    white = '\n\n'.join(v['white'])
                    note = '\n\n'.join(v['note'])
                    sec = sec + '\n\n**【白話】**\n' + white
                    if note:
                        sec += '\n\n**【補註】**\n' + note
                    nfill += 1
                res.append((m.start(), m.end(), end, sec))
            if nfill == 0:
                continue
            new, pos = [], 0
            for s0, e0, end2, sec2 in res:
                new.append(t[pos:e0])
                new.append(sec2 + '\n\n')
                pos = end2
            new.append(t[pos:])
            new = re.sub(r'\n{3,}', '\n\n', ''.join(new)).rstrip() + '\n'
            name = os.path.basename(p)
            rows.append((b, name, nseg, nfill))
            if not args.dry_run:
                os.makedirs(OUT, exist_ok=True)
                io.open(os.path.join(OUT, name), 'w', encoding='utf-8',
                        newline='\n').write(new)
                os.makedirs(DONE, exist_ok=True)
                if os.path.dirname(p) != DONE:
                    shutil.move(p, os.path.join(DONE, name))
    print('審閱檔', len(rows))
    for b in BOOKS:
        rs = [r for r in rows if r[0] == b]
        print(' ', b, '檔', len(rs), '段', sum(r[2] for r in rs),
              '已回', sum(r[3] for r in rs))
    if args.dry_run:
        print('DRY-RUN：未寫檔')


if __name__ == '__main__':
    main()
