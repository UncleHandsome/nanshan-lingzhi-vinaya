# -*- coding: utf-8 -*-
"""輸出簡單 txt（原文＋白話，含段號）：
  1. 行事鈔資持記 第17篇 二衣總別（合編 units）
  2. 業疏 第08篇 諸分衣法（含新加入的羯磨文段）
"""
import io
import json
import os
import re

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT1 = os.path.join(B, '行事鈔資持記_第17篇_二衣總別_1.txt')
OUT1B = os.path.join(B, '行事鈔資持記_第17篇_二衣總別_2.txt')
OUT2 = os.path.join(B, '業疏_第08篇_諸分衣法.txt')


def load(p):
    return [json.loads(l) for l in io.open(os.path.join(B, p), encoding='utf-8') if l.strip()]


def clean(s):
    s = (s or '').replace('\r\n', '\n')
    s = re.sub(r'\n{3,}', '\n\n', s)
    return s.strip()


def main():
    idx = json.load(io.open(os.path.join(B, '定稿', '對位結果_20261125', 'pairs_v2_index.json'),
                            encoding='utf-8'))
    xs = {str(r['key']): r for r in load('定稿/xingshichao.jsonl')}
    zc = {str(r['key']): r for r in load('定稿/zhichi.jsonl')}

    # ── 1) 行事鈔資持記第17篇 ─────────────────────────────
    units = list(idx['units']['第17篇'])
    # 依鈔文在定稿檔中的順序重排 units（原 index 清單非書序）
    pos = {}
    for i, r in enumerate(load('定稿/xingshichao.jsonl')):
        pos[str(r['key'])] = i
    ordered = []
    last = 0.0
    for ui, u in enumerate(units):
        ps = [pos[str(c).rpartition('-')[0]]
              for c in (u.get('chao') or []) if str(c).rpartition('-')[0] in pos]
        if ps:
            order = float(min(ps))
            last = order
        else:
            order = last + 0.25
            last = order
        ordered.append((order, ui, u))
    ordered.sort(key=lambda x: (x[0], x[1]))
    units = [u for _o, _i, u in ordered]
    # 先算每 unit 段數，於 unit 邊界切成兩檔
    rows = []
    total = 0
    for u in units:
        n_u = 0
        for code in u.get('chao') or []:
            n_u += 1
        for j in u.get('ji') or []:
            r = zc.get(str(j))
            segs = (r or {}).get('segments') or []
            n_u += max(1, len(segs))
        rows.append((u, n_u))
        total += n_u
    half = total // 2
    acc = 0
    cut = 0
    for i, (_u, n_u) in enumerate(rows):
        if acc + n_u > half and i > 0:
            cut = i
            break
        acc += n_u
    if cut == 0:
        cut = len(rows) // 2

    def count_segs(chunk):
        t = 0
        for u in chunk:
            t += len(u.get('chao') or [])
            for j in u.get('ji') or []:
                r = zc.get(str(j))
                segs = (r or {}).get('segments') or []
                t += max(1, len(segs))
        return t

    def write_part(chunk, part, start_no, fname):
        end_no = start_no + count_segs(chunk) - 1
        head = ['行事鈔資持記　第17篇　二衣總別（%s）' % part,
                '（段號 %d–%d；依原文段序）' % (start_no, end_no), '']
        out = list(head)
        n = start_no - 1
        c1 = c2 = 0
        for u in chunk:
            note = (u.get('note') or '').strip()
            if note:
                out.append('（%s）' % note)
            for code in u.get('chao') or []:
                base, _, i = str(code).rpartition('-')
                r = xs.get(base)
                segs = (r or {}).get('segments') or []
                si = int(i) - 1 if i.isdigit() else -1
                if not r or not (0 <= si < len(segs)):
                    out.append('（缺鈔段：%s）' % code)
                    continue
                s2 = segs[si]
                src = (s2.get('display_source') or s2.get('source') or '').strip()
                tr = clean(s2.get('translation'))
                n += 1
                out.append('%d. 【鈔文】%s' % (n, src))
                if tr:
                    out.append('白話：' + tr)
                note2 = clean(s2.get('note'))
                if note2:
                    out.append('補註：' + note2)
                out.append('')
                c1 += 1
            for j in u.get('ji') or []:
                r = zc.get(str(j))
                if not r:
                    out.append('（缺記文：P%s）' % j)
                    continue
                segs = r.get('segments') or []
                items = segs if segs else [dict(source=r.get('source'),
                                                display_source=r.get('display_source'),
                                                translation=r.get('translation'),
                                                note=r.get('note'))]
                for s2 in items:
                    src = (s2.get('display_source') or s2.get('source') or '').strip()
                    tr = clean(s2.get('translation'))
                    n += 1
                    out.append('%d. 【記文】%s' % (n, src))
                    if tr:
                        out.append('白話：' + tr)
                    note2 = clean(s2.get('note'))
                    if note2:
                        out.append('補註：' + note2)
                    out.append('')
                    c2 += 1
        io.open(fname, 'w', encoding='utf-8', newline='\n').write('\n'.join(out).rstrip() + '\n')
        print(fname, '段', n - start_no + 1, '（鈔', c1, '記', c2, '）')
        return n

    part_units = [u for u, _n in rows]
    last = write_part(part_units[:cut], '一', 1, OUT1)
    write_part(part_units[cut:], '二', last + 1, OUT1B)

    # ── 2) 業疏第08篇 ────────────────────────────────────
    ys = load('定稿/yeshu.jsonl')
    start = end = None
    for i, r in enumerate(ys):
        src = ''.join((s.get('source') or '') for s in (r.get('segments') or []))
        if start is None and '諸分衣法篇第八' in src:
            start = i
        if start is not None and ('釋懺六聚篇' in src or '懺六聚法篇第九' in src):
            end = i
            break
    if start is None or end is None:
        raise SystemExit('找不到業疏第8篇範圍')
    lines = ['業疏　第08篇　諸分衣法', '（段號依原文段序）', '']
    n = 0
    for r in ys[start:end]:
        for s in r.get('segments') or []:
            lab = (s.get('label') or r.get('label') or '').strip()
            src = (s.get('display_source') or s.get('source') or '').strip()
            tr = clean(s.get('translation'))
            n += 1
            lines.append('%d. 【%s】%s' % (n, lab, src))
            if tr:
                lines.append('白話：' + tr)
            note = clean(s.get('note'))
            if note:
                lines.append('補註：' + note)
            lines.append('')
    io.open(OUT2, 'w', encoding='utf-8', newline='\n').write('\n'.join(lines).rstrip() + '\n')
    print(OUT2, 'rows', end - start, '段', n)


if __name__ == '__main__':
    main()
