# -*- coding: utf-8 -*-
"""鈔文「雙行夾註」對位工具（行事鈔 T40n1804 的 note place="inline"）。

產出：
1. `材料/05_鈔文夾註補譯材料_20261130/`：只含「這兩天翻好的鈔文」（卷首、第01/02/03/
   08/09/12/16/17篇）範圍內的夾註補譯材料，供校閱。
2. `_tmp_ju_materials_note_map.json`：句級重編材料要插入的夾註位置
   （供 `_src/augment_ju_materials_notes.py` 把夾註寫進重翻材料原文）。
"""
import difflib
import io
import json
import os
import re
from bisect import bisect_right

from lxml import etree

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
XML = os.path.join(B, '_src', 'xml', 'T40n1804.xml')
TXT = os.path.join(B, 'TXT', '01_四分律刪繁補闕行事鈔.txt')
XS = os.path.join(B, '定稿', 'xingshichao.jsonl')
PAIRS = os.path.join(B, '定稿', '對位結果_20261125', 'pairs_v2_index.json')
OUT = os.path.join(B, '材料', '05_鈔文夾註補譯材料_20261130')
MAP_OUT = os.path.join(B, '_tmp_ju_materials_note_map.json')
PROMPT = '翻成白話文　沒把握的地方去查母本經律與南山宗疏記'
LIMIT = 2000
HAN = re.compile(r'[\u3400-\u4dbf\u4e00-\u9fff\U00020000-\U0002ebef]')
RECENT_SCOPES = ['卷首', '第01篇', '第02篇', '第03篇',
                 '第08篇', '第09篇', '第12篇', '第16篇', '第17篇']


def ishan(c):
    return bool(HAN.match(c))


def hanlen(s):
    return sum(1 for c in s if ishan(c))


def parse_inline_notes():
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
            if not isinstance(ch.tag, str):
                continue
            tag = etree.QName(ch).localname
            if tag == 'note':
                place = ch.get('place') or ''
                if place == 'inline':
                    ntext = re.sub(r'\s+', '', ch.text or '')
                    if ntext:
                        notes.append((len(main), ntext))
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


def equal_blocks(ops):
    blocks = [(i1, i2, j1) for tag, i1, i2, j1, j2 in ops if tag == 'equal' and i2 > i1]
    return blocks


def make_conv(ops, direction):
    blocks = equal_blocks(ops)
    if not blocks:
        return lambda pos: None
    if direction == 'b2a':
        src = [j for (_a1, _a2, j) in blocks]
        dst = [i1 for (i1, _i2, _j) in blocks]
    else:
        src = [i1 for (i1, _i2, _j) in blocks]
        dst = [j for (_a1, _a2, j) in blocks]
    lens = [i2 - i1 for (i1, i2, _j) in blocks]

    def conv(pos):
        k = bisect_right(src, pos) - 1
        if k < 0:
            return dst[0]
        off = min(pos - src[k], lens[k])
        return dst[k] + off
    return conv


def main():
    print('解析 XML（place=inline）…', flush=True)
    M, notes = parse_inline_notes()
    print('正文漢字', len(M), 'inline 夾註', len(notes), flush=True)

    A = ''.join(c for c in io.open(TXT, encoding='utf-8').read() if ishan(c))
    ops = difflib.SequenceMatcher(None, A, M, autojunk=False).get_opcodes()
    m2a = make_conv(ops, 'b2a')
    print('A vs M ops', len(ops), flush=True)

    rows = [json.loads(l) for l in io.open(XS, encoding='utf-8') if l.strip()]
    row_texts = []
    D = []
    for r in rows:
        sl = r.get('segments') or []
        if sl:
            text = ''.join((s.get('display_source') or s.get('source') or '') for s in sl)
        else:
            text = r.get('display_source') or r.get('source') or ''
        row_texts.append(text)
        D.extend(c for c in text if ishan(c))
    D = ''.join(D)
    ops2 = difflib.SequenceMatcher(None, A, D, autojunk=False).get_opcodes()
    a2d = make_conv(ops2, 'a2b')
    print('A vs D ops', len(ops2), flush=True)

    starts = []
    acc = 0
    for t in row_texts:
        starts.append(acc)
        acc += hanlen(t)

    def dpos_to_row(dp):
        k = bisect_right(starts, dp) - 1
        if k < 0:
            return None
        return k, dp - starts[k]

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

    row_notes = {}     # row key → [(han_off, note, char_off)]
    all_notes = []
    miss_ctx = []
    for pos, ntext in notes:
        dp = None
        cands = []
        for w in (8, 6, 5, 4):
            a = max(0, pos - w)
            b = min(len(M), pos + w)
            ctx = M[a:b]
            if len(ctx) < 6:
                continue
            hits = []
            starti = 0
            while True:
                i = D.find(ctx, starti)
                if i < 0:
                    break
                hits.append(i)
                starti = i + 1
                if len(hits) > 1:
                    break
            if hits:
                cands = hits
                break
        if cands:
            if len(cands) == 1:
                dp = cands[0]
            else:
                # 多處：用全域估計挑最近的
                ap = m2a(pos)
                gd = a2d(ap) if ap is not None else None
                dp = min(cands, key=lambda x: abs(x - gd)) if gd is not None else cands[0]
        if dp is None:
            miss_ctx.append(ntext)
            continue
        got = dpos_to_row(dp)
        if not got:
            miss_ctx.append(ntext)
            continue
        ri, hoff = got
        text = row_texts[ri]
        if ntext in text:
            continue
        co = char_offset(text, hoff)
        key = str(rows[ri].get('key'))
        row_notes.setdefault(key, []).append(dict(han=hoff, note=ntext, char=co))
        all_notes.append((ri, key, hoff, ntext))
    print('對到 row 的夾註', len(all_notes), '無法定位', len(miss_ctx), flush=True)
    if miss_ctx:
        print('  未定位樣本', miss_ctx[:8], flush=True)

    # ── 這兩天翻好的鈔文範圍 ──────────────────────────────────
    idx = json.load(io.open(PAIRS, encoding='utf-8'))
    recent_keys = set()
    for scope in RECENT_SCOPES:
        for u in idx['units'].get(scope) or []:
            for c in u.get('chao') or []:
                base = str(c).rpartition('-')[0]
                recent_keys.add(base)
    print('近期已翻鈔文 rows', len(recent_keys), flush=True)

    # ── 1) 補夾註補譯材料（僅近期 rows）────────────────────────
    os.makedirs(OUT, exist_ok=True)
    for f in os.listdir(OUT):
        if f.endswith('.md') and f != 'README.md':
            os.remove(os.path.join(OUT, f))

    entries = []
    for ri, key, hoff, ntext in all_notes:
        if key not in recent_keys:
            continue
        r = rows[ri]
        sl = r.get('segments') or []
        # 找夾註落在哪個段
        acc = 0
        chosen = None
        for si, s in enumerate(sl):
            stext = s.get('display_source') or s.get('source') or ''
            n = hanlen(stext)
            if acc <= hoff <= acc + n:
                chosen = (si, s, stext, hoff - acc)
                break
            acc += n
        if chosen is None:
            stext = row_texts[ri]
            chosen = (0, dict(translation=r.get('translation') or '', label=r.get('label') or '鈔文'),
                      stext, hoff)
        si, seg, stext, soff = chosen
        co = char_offset(stext, soff)
        mark = stext[:co] + '〔夾註：%s〕' % ntext + stext[co:]
        entries.append(dict(key=key, sub=0, mark=mark, note=ntext,
                            white=(seg.get('translation') or '').strip(),
                            han=hanlen(stext) + hanlen(ntext)))

    from collections import Counter
    cnt = Counter(e['key'] for e in entries)
    seq = Counter()
    for e in entries:
        if cnt[e['key']] > 1:
            seq[e['key']] += 1
            e['sub'] = seq[e['key']]

    files = []
    cur, cur_han = [], 0
    for e in entries:
        if cur and cur_han + e['han'] > LIMIT:
            files.append((cur, cur_han)); cur, cur_han = [], 0
        cur.append(e)
        cur_han += e['han']
    if cur:
        files.append((cur, cur_han))
    rows_out = []
    for fi, (group, hsum) in enumerate(files, 1):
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
        io.open(os.path.join(OUT, name), 'w', encoding='utf-8',
                newline='\n').write('\n'.join(lines).rstrip() + '\n')
        rows_out.append((name, len(group), hsum))
    tot = sum(r[1] for r in rows_out)
    tothan = sum(r[2] for r in rows_out)
    print('補夾註材料：檔', len(rows_out), '夾註', tot, '漢字', tothan, flush=True)

    lines = ['# 行事鈔 鈔文夾註補譯材料（僅這兩天翻好的鈔文）', '',
             '- 範圍：卷首、第01/02/03/08/09/12/16/17篇（近期完成白話的鈔文 rows）。',
             '- 夾註來源：`_src/xml/T40n1804.xml` 的 `<note place="inline">`（%d 條）；'
             '原 TXT 轉檔時被濾掉，定稿鈔文沒有它。' % len(notes),
             '- 對位：XML 正文→TXT 漢字序列（difflib）→定稿 row／段／字元位置；'
             '該範圍可補 %d 條。' % tot,
             '- 格式：`## <rowkey>`（同段多註加（夾註N））＋`【鈔文】`（夾註位置以〔夾註：…〕標出）'
             '＋`【夾註】`原文＋`【現行白話】`（對照用，勿改）。',
             '- 每檔原文（段文＋夾註）≤%d 漢字。' % LIMIT, '',
             '| 檔 | 夾註 | 漢字 |', '|:--|--:|--:|']
    for name, n, h in rows_out:
        lines.append('| `%s` | %d | %d |' % (name, n, h))
    lines += ['| **合計** | **%d** | **%d** |' % (tot, tothan), '']
    if miss_ctx:
        lines += ['', '## 未能定位的夾註（未列入材料，供核對）', '']
        lines += ['- ' + x for x in miss_ctx]
    io.open(os.path.join(OUT, 'README.md'), 'w', encoding='utf-8',
            newline='\n').write('\n'.join(lines) + '\n')

    # ── 2) 供句級重編材料插註的 note map ──────────────────────
    io.open(MAP_OUT, 'w', encoding='utf-8', newline='\n').write(
        json.dumps(row_notes, ensure_ascii=False, indent=1) + '\n')
    print('note map rows', len(row_notes), '→', MAP_OUT, flush=True)


if __name__ == '__main__':
    main()
