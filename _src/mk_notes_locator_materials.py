# -*- coding: utf-8 -*-
"""夾註「人工對位」材料：把 `定稿/_夾註/<book>.json` 的 unmapped 條目，
連同 XML 前後文與定稿候選位置，產成材料給 AI／人工挑位置。

輸出：材料/06_夾註人工對位材料/<書名>_001.md …
回覆放：材料/06_夾註人工對位材料/回覆/<書名>_001.md
"""
import io
import json
import os
import re
from bisect import bisect_right

from lxml import etree

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
IDX = os.path.join(B, '定稿', '_夾註')
OUT = os.path.join(B, '材料', '06_夾註人工對位材料')
NAMES = {'xingshichao': '行事鈔', 'zhichi': '資持記', 'yeshu': '業疏',
         'jieshu': '戒疏', 'nicao': '尼鈔', 'yichao': '義鈔'}
XML = {'xingshichao': ['T40n1804'], 'zhichi': ['T40n1805'],
       'yeshu': ['X41n0728'], 'jieshu': ['X39n0714', 'X40n0714'],
       'nicao': ['X40n0724'], 'yichao': ['X44n0747']}
JSONL = {k: '定稿/%s.jsonl' % k for k in NAMES}
HAN = re.compile(r'[\u3400-\u4dbf\u4e00-\u9fff\U00020000-\U0002ebef]')
LIMIT = 45   # 每檔條數


def ishan(c):
    return bool(HAN.match(c))


def parse_xml(fname):
    root = etree.parse(os.path.join(B, '_src', 'xml', fname + '.xml')).getroot()
    main = []
    notes = []

    def add(s):
        if not s:
            return
        for c in s:
            if ishan(c):
                main.append(c)

    def walk(el):
        add(el.text)
        for ch in el:
            if not isinstance(ch.tag, str):
                continue
            tag = etree.QName(ch).localname
            if tag == 'note':
                if (ch.get('place') or '') == 'inline' and (ch.get('type') or '') not in (
                        'cf1', 'cf2', 'cf3', 'cf4', 'mod'):
                    nt = re.sub(r'\s+', '', ch.text or '')
                    if nt:
                        notes.append((len(main), nt, '%s:%d' % (fname, len(notes) + 1)))
            elif tag == 'rdg':
                pass
            elif tag == 'app':
                lem = None
                for sub in ch:
                    if isinstance(sub.tag, str) and etree.QName(sub).localname == 'lem':
                        lem = sub
                        break
                walk(lem if lem is not None else ch)
            else:
                walk(ch)
            add(ch.tail)

    walk(root)
    return ''.join(main), notes


def build_doc(book):
    rows = [json.loads(l) for l in io.open(os.path.join(B, JSONL[book]), encoding='utf-8')
            if l.strip()]
    segs = []
    D = []
    for ri, r in enumerate(rows):
        sl = r.get('segments') or []
        if not sl:
            sl = [dict(label=r.get('label') or '', source=r.get('source') or '',
                       display_source='')]
        for si, s in enumerate(sl):
            text = s.get('display_source') or s.get('source') or ''
            hchars = [c for c in text if ishan(c)]
            segs.append(dict(ri=ri, si=si, text=text, row=r, seg=s,
                             start=len(D), n=len(hchars)))
            D.extend(hchars)
    return segs, ''.join(D)


def char_offset(text, han_off):
    if han_off <= 0:
        return 0
    cnt = 0
    for i, c in enumerate(text):
        if ishan(c):
            cnt += 1
            if cnt == han_off:
                return i
    return len(text)


def candidates(M, pos, D, segs, n=3):
    """回傳候選 [(score, dp, prev_len)]"""
    prev = M[max(0, pos - 30):pos]
    nxt = M[pos:pos + 30]
    out = []
    seen = set()
    for k in (12, 10, 8, 6, 5, 4):
        if len(prev) < k or len(nxt) < 4:
            continue
        key = prev[-k:]
        starti = 0
        while True:
            i = D.find(key, starti)
            if i < 0:
                break
            dp = i + k
            if dp not in seen:
                seen.add(dp)
                # 比對後文吻合長度
                sc = 0
                while sc < len(nxt) and dp + sc < len(D) and D[dp + sc] == nxt[sc]:
                    sc += 1
                out.append((sc, dp))
            starti = i + 1
            if len(out) > 40:
                break
    out.sort(key=lambda x: -x[0])
    return out[:n], prev, nxt


def seg_at(segs, dp):
    starts = [s['start'] for s in segs]
    k = bisect_right(starts, dp) - 1
    if k < 0:
        return None, 0
    s = segs[k]
    if dp > s['start'] + s['n'] and k + 1 < len(segs):
        s = segs[k + 1]
    return s, dp - s['start']


def main():
    os.makedirs(OUT, exist_ok=True)
    rdir = os.path.join(OUT, '回覆')
    os.makedirs(rdir, exist_ok=True)
    all_books = {}
    for book, name in NAMES.items():
        data = json.load(io.open(os.path.join(IDX, book + '.json'), encoding='utf-8'))
        un = [e for e in data['entries'] if e['status'] == 'unmapped']
        if not un:
            continue
        # 產生 main 與 note 位置（id → pos）
        M = ''
        notes = {}
        off = 0
        for xf in XML[book]:
            m, ns = parse_xml(xf)
            for p, nt, nid in ns:
                notes[nid] = p + off
            M += m
            off += len(m)
        segs, D = build_doc(book)
        recs = []
        for e in un:
            pos = notes.get(e['id'])
            if pos is None:
                continue
            cs, prev, nxt = candidates(M, pos, D, segs)
            cand_lines = []
            for sc, dp in cs:
                s, hoff = seg_at(segs, dp)
                if not s:
                    continue
                co = char_offset(s['text'], hoff)
                before = s['text'][max(0, co - 26):co]
                after = s['text'][co:co + 26]
                cand_lines.append('%d. `%s#%s` pos_han=%d｜…%s〔夾註〕%s…'
                                  % (len(cand_lines) + 1, s['row'].get('key'),
                                     s['si'], hoff, before, after))
            recs.append(dict(e=e, prev=prev, nxt=nxt, cands=cand_lines))
        # 分檔
        groups = [recs[i:i + LIMIT] for i in range(0, len(recs), LIMIT)]
        files = []
        for gi, g in enumerate(groups, 1):
            fn = '%s_%03d.md' % (name, gi)
            lines = ['# %s 夾註人工對位材料（%03d／%03d）' % (name, gi, len(groups)), '',
                     '## 提示詞', '',
                     '人工對位：在【候選位置】中選出這條夾註應插入的位置；皆不符就寫「未定位」。', '',
                     '## 回覆格式', '',
                     '```',
                     '## <id>',
                     '位置：<key>#<seg> pos_han=<數字>（或「未定位：原因」）',
                     '```', '', '---', '']
            for r in g:
                e = r['e']
                lines += ['## %s｜%s' % (e['id'], name), '',
                          '【夾註】' + e['note'], '',
                          '【XML 前文】' + r['prev'], '',
                          '【XML 後文】' + r['nxt'], '',
                          '【候選位置】' + ('（無）' if not r['cands'] else ''), '']
                lines += r['cands'] + ['']
            data_txt = '\n'.join(lines).rstrip() + '\n'
            io.open(os.path.join(OUT, fn), 'w', encoding='utf-8', newline='\n').write(data_txt)
            files.append((fn, len(g)))
        all_books[book] = (len(un), files)
        print('%-12s unmapped %4d → %d 檔' % (book, len(un), len(files)), flush=True)

    lines = ['# 夾註人工對位材料（06）', '',
             '來源：`定稿/_夾註/<book>.json` 的 `unmapped` 條目；由',
             '`_src/mk_notes_locator_materials.py` 產生。', '',
             '每條含：【夾註】原文、【XML 前文／後文】、定稿【候選位置】（key#seg pos_han 與前後文）。',
             '請在候選中挑出正確位置（`pos_han` = 該段第幾個漢字之前）；皆不符寫「未定位」。', '',
             '回覆請放 `回覆/` 同名檔，格式見各檔開頭。', '',
             '| 書 | unmapped | 檔 |', '|:--|--:|:--|']
    for book, (n, fs) in all_books.items():
        lines.append('| %s | %d | %s |' % (NAMES[book], n, '、'.join(f for f, _ in fs)))
    io.open(os.path.join(OUT, 'README.md'), 'w', encoding='utf-8',
            newline='\n').write('\n'.join(lines) + '\n')


if __name__ == '__main__':
    main()
