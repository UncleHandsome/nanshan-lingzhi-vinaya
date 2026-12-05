# -*- coding: utf-8 -*-
"""行事鈔「鈔文夾註」補譯材料。

背景：`TXT/01_四分律刪繁補闕行事鈔.txt` 是早期由 CBETA XML 轉出的純文字，
轉檔時把 `<note place="inline">`（道宣律師雙行夾註）全部濾掉，所以定稿鈔文、
合編網站、重翻材料都沒有夾註。原始 `_src/xml/T40n1804.xml` 仍有 1,885 條。

本程式不改定稿，只產「」的材料：
* 以 XML 正文字元（跳過 note／rdg，app 取 lem）→ 漢字序列 M
* 與 TXT 漢字序列 A 對齊（difflib）→ 取得每條夾註在 TXT 的位置
* 再與定稿鈔文（依 jsonl 順序串接的 segments display_source 漢字）對齊 → 定位到 row／段／字元
* 每條輸出：所屬 row、含「〔夾註〕」標記的鈔文原文、夾註原文、該段現行白話
* 每檔原文 ≤2000 漢字；同一 row 的夾註標「（夾註N）」

輸出：材料/05_鈔文夾註補譯材料_20261130/鈔註_001.md …
      ＋ README.md（統計與對位率）
"""
import difflib
import io
import json
import os
import re

from lxml import etree

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
XML = os.path.join(B, '_src', 'xml', 'T40n1804.xml')
TXT = os.path.join(B, 'TXT', '01_四分律刪繁補闕行事鈔.txt')
XS = os.path.join(B, '定稿', 'xingshichao.jsonl')
OUT = os.path.join(B, '材料', '05_鈔文夾註補譯材料_20261130')
PROMPT = '翻成白話文　沒把握的地方去查母本經律與南山宗疏記'
LIMIT = 2000
HAN = re.compile(r'[\u3400-\u4dbf\u4e00-\u9fff\U00020000-\U0002ebef]')


def ishan(c):
    return bool(HAN.match(c))


def parse_xml():
    """→ (main_han_str, [(han_pos, note_text)])"""
    root = etree.parse(XML).getroot()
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
            tag = etree.QName(ch).localname
            if tag in ('note', 'rdg'):
                if tag == 'note':
                    ntext = re.sub(r'\s+', '', ch.text or '')
                    if ntext:
                        notes.append((len(main), ntext))
            elif tag == 'app':
                lem = None
                for sub in ch:
                    if etree.QName(sub).localname == 'lem':
                        lem = sub
                        break
                walk(lem if lem is not None else ch)
            else:
                walk(ch)
            add(ch.tail)

    walk(root)
    return ''.join(main), notes


def equal_map(ops, direction):
    """direction='b2a'：b 位置 → a 位置；'a2b'：a 位置 → b 位置。"""
    import bisect
    starts_a, starts_b, lens = [], [], []
    for tag, i1, i2, j1, j2 in ops:
        if tag == 'equal' and i2 > i1:
            starts_a.append(i1)
            starts_b.append(j1)
            lens.append(i2 - i1)
    if direction == 'b2a':
        src, dst = starts_b, starts_a
    else:
        src, dst = starts_a, starts_b

    def conv(pos):
        k = bisect.bisect_right(src, pos) - 1
        if k < 0:
            return dst[0] if dst else None
        off = min(pos - src[k], lens[k])
        return dst[k] + off

    return conv


def build_rows():
    """→ rows（jsonl 順序），每 row 建立 (display text, han 位置→字元位置)"""
    rows = [json.loads(l) for l in io.open(XS, encoding='utf-8') if l.strip()]
    return rows


def main():
    print('解析 XML …', flush=True)
    M, notes = parse_xml()
    print('XML 正文漢字', len(M), '夾註', len(notes), flush=True)

    A = ''.join(c for c in io.open(TXT, encoding='utf-8').read() if ishan(c))
    ops = difflib.SequenceMatcher(None, A, M, autojunk=False).get_opcodes()
    m2a = equal_map(ops, 'b2a')
    print('A vs M ops', len(ops), flush=True)

    rows = build_rows()
    # 定稿鈔文串接
    segs = []          # (row_idx, seg_idx, text, row, seg)
    D = []
    for ri, r in enumerate(rows):
        sl = r.get('segments') or []
        if not sl:
            sl = [dict(label=r.get('label') or '鈔文',
                       display_source=r.get('display_source') or r.get('source') or '',
                       translation=r.get('translation') or '')]
        for si, s in enumerate(sl):
            text = s.get('display_source') or s.get('source') or ''
            hchars = [c for c in text if ishan(c)]
            segs.append(dict(ri=ri, si=si, text=text, row=r, seg=s,
                             start=len(D), n=len(hchars)))
            D.extend(hchars)
    D = ''.join(D)
    print('定稿鈔文漢字', len(D), flush=True)
    ops2 = difflib.SequenceMatcher(None, A, D, autojunk=False).get_opcodes()
    a2d = equal_map(ops2, 'a2b')
    print('A vs D ops', len(ops2), flush=True)

    import bisect
    seg_starts = [s['start'] for s in segs]

    def dpos_to_seg(pos):
        k = bisect.bisect_right(seg_starts, pos) - 1
        if k < 0:
            return None
        s = segs[k]
        if pos >= s['start'] + s['n']:
            # 邊界：落在下一段開頭
            if k + 1 < len(segs):
                s = segs[k + 1]
            else:
                return None
        return s, pos - s['start']

    def char_offset(text, han_off):
        """段內第 han_off 個漢字之前的字元位置（han_off==n → 段末）。"""
        if han_off <= 0:
            return 0
        cnt = 0
        for i, c in enumerate(text):
            if ishan(c):
                cnt += 1
                if cnt == han_off:
                    return i
        return len(text)

    entries = []
    dup_skip = 0
    miss = 0
    miss_stage = [0, 0, 0]
    for pos, ntext in notes:
        ap = m2a(pos)
        if ap is None:
            miss += 1
            miss_stage[0] += 1
            continue
        dp = a2d(ap)
        if dp is None:
            miss += 1
            miss_stage[1] += 1
            continue
        got = dpos_to_seg(dp)
        if not got:
            miss += 1
            miss_stage[2] += 1
            if miss_stage[2] <= 5:
                print('DBG fail dp', dp, 'lenD', len(D), 'lastseg', segs[-1]['start'], segs[-1]['n'])
            continue
        s, hoff = got
        if ntext in (s['text'] or '') or ntext in D:
            dup_skip += 1
            continue
        co = char_offset(s['text'], hoff)
        mark = s['text'][:co] + '〔夾註：%s〕' % ntext + s['text'][co:]
        entries.append(dict(
            key=str(s['row'].get('key')),
            ri=s['ri'], si=s['si'],
            mark=mark, note=ntext,
            white=(s['seg'].get('translation') or '').strip(),
            han=len([c for c in s['text'] if ishan(c)]) + len([c for c in ntext if ishan(c)]),
            has_tag='〔' in s['text'],
        ))
    print('可補夾註', len(entries), '已在文內略過', dup_skip, '對位失敗', miss,
          '階段', miss_stage, 'D', len(D), flush=True)

    # 同 row 多夾註編號
    from collections import Counter
    cnt = Counter(e['ri'] for e in entries)
    seq = Counter()
    for e in entries:
        if cnt[e['ri']] > 1:
            seq[e['ri']] += 1
            e['sub'] = seq[e['ri']]
        else:
            e['sub'] = 0

    # 分檔
    os.makedirs(OUT, exist_ok=True)
    for f in os.listdir(OUT):
        if f.endswith('.md') and f != 'README.md':
            os.remove(os.path.join(OUT, f))
    files = []
    cur, cur_han = [], 0
    for e in entries:
        if cur and cur_han + e['han'] > LIMIT:
            files.append(cur)
            cur, cur_han = [], 0
        cur.append(e)
        cur_han += e['han']
    if cur:
        files.append(cur)
    rows_out = []
    for fi, group in enumerate(files, 1):
        name = '鈔註_%03d.md' % fi
        lines = ['# 行事鈔 鈔文夾註補譯材料（%03d／%03d）' % (fi, len(files)), '',
                 '## 提示詞', '', PROMPT, '',
                 '說明：本批只補譯【夾註】；【鈔文】與【白話】皆已定稿，請勿改動。', '', '---', '']
        for e in group:
            head = '## %s' % e['key']
            if e['sub']:
                head += '（夾註%d）' % e['sub']
            lines += [head, '', '【鈔文】' + e['mark'], '',
                      '【夾註】' + e['note'], '']
            if e['white']:
                lines += ['【現行白話】' + e['white'], '']
        data = '\n'.join(lines).rstrip() + '\n'
        io.open(os.path.join(OUT, name), 'w', encoding='utf-8', newline='\n').write(data)
        files[fi - 1] = (name, len(group), sum(e['han'] for e in group))
    tot = sum(f[1] for f in files)
    tot_han = sum(f[2] for f in files)
    print('產出檔', len(files), '夾註', tot, '漢字', tot_han, flush=True)

    # README
    lines = ['# 行事鈔 鈔文夾註補譯材料', '',
             '- 用途：鈔文白話已定稿，缺的是道宣律師原有的**雙行夾註**（`<note place="inline">`）；',
             '  本批只，供直接校閱。',
             '- 來源：`_src/xml/T40n1804.xml`（CBETA 大正藏）抽 1,885 條夾註，',
             '  以漢字序列對齊 `TXT/01_…行事鈔.txt`（原轉檔時夾註被濾掉）再對到定稿鈔文段。',
             '- 格式：`## <rowkey>`（同段多註加（夾註N））＋`【鈔文】`（在夾註位置插了〔夾註：…〕標記）',
             '  ＋`【夾註】`原文＋`【現行白話】`（該段既有定稿白話，供對照，勿改）。',
             '- 每檔原文（段文＋夾註）≤%d 漢字。' % LIMIT, '',
             '| 檔 | 夾註數 | 漢字 |', '|:--|--:|--:|']
    for name, n, h in files:
        lines.append('| `%s` | %d | %d |' % (name, n, h))
    lines += ['| **合計** | **%d** | **%d** |' % (tot, tot_han), '',
              '- XML 夾註 1,885；已在現行鈔文文內者 %d（略過）；對位失敗 %d。'
              % (dup_skip, miss)]
    io.open(os.path.join(OUT, 'README.md'), 'w', encoding='utf-8',
            newline='\n').write('\n'.join(lines) + '\n')


if __name__ == '__main__':
    main()
