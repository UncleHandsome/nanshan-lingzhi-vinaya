# -*- coding: utf-8 -*-
"""第14篇跨檔配對材料（按原始 6 個句級材料檔分區，每檔同時含鈔文與記文）。

之前把鈔/記拆成不同檔案，AI 收到單檔時無法配對；本版改為：
  依 `第14篇_句級重編材料_1..6.md` 的原始分區，把各區「全域未配」的鈔 key 與 P
  放在同一檔，AI 可在單檔內完成配對。
"""
import io
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mk_ju_unproduced_materials as U

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(B, '材料', '01_行事鈔資持記_句級重編')
OUT = os.path.join(B, '材料', '22_行事鈔資持記_第14篇_跨檔配對材料')
LIMIT = 49000
PROMPT = ('本檔同時包含【鈔文】與【記文】兩邊，直接在本檔配對成 unit，不要要求另一檔。'
          '只輸出 JSON：{"scope":"第14篇_part{N}","segs":{…},'
          '"units":[{"chao":["鈔563-1"],"ji":["P1396"],"note":"…"}]}。'
          '鈔文可依記文換段處切段（代號 鈔<key>-<n>），segs 列出各段原文（串接＝原鈔文）；'
          '無對應者在 note 說明並留空。')


def parse_vals(path):
    t = io.open(path, encoding='utf-8').read()
    vals = []
    depth = 0
    start = None
    instr = esc = False
    for i, ch in enumerate(t):
        if instr:
            if esc:
                esc = False
            elif ch == '\\':
                esc = True
            elif ch == '"':
                instr = False
            continue
        if ch == '"':
            instr = True
            continue
        if ch in '[{':
            if depth == 0:
                start = i
            depth += 1
        elif ch in ']}':
            depth -= 1
            if depth == 0 and start is not None:
                try:
                    vals.append(json.loads(t[start:i + 1]))
                except Exception:
                    pass
                start = None
    out = []
    for v in vals:
        for o in (v if isinstance(v, list) else [v]):
            if isinstance(o, dict) and o.get('scope'):
                out.append(o)
    return out


def main():
    chao, ji = U.parse_material(14)
    allkeys = set(chao)
    allP = set(ji)
    scopes = parse_vals(os.path.join(SRC, 's4.txt'))
    scopes += parse_vals(os.path.join(B, '材料', '21_行事鈔資持記_第14篇_重編材料_50K',
                                      'r21.txt'))
    s14 = [o for o in scopes if '第14篇' in (o.get('scope') or '')]
    keysegs = {}
    for o in s14:
        for k, arr in (o.get('segs') or {}).items():
            keysegs.setdefault(k, arr)
    pc, pp = set(), set()
    for o in s14:
        for u in o.get('units') or []:
            c, j = u.get('chao') or [], u.get('ji') or []
            if c and j:
                pc |= {str(x).rsplit('-', 1)[0] for x in c}
                pp |= {str(y).lstrip('P') for y in j}
    uc = allkeys - pc
    up = allP - pp

    def chao_text(k):
        arr = keysegs.get(k)
        if arr:
            try:
                det = U.build_annotated_segs(k, arr, chao)
                return ''.join(U.compose_segs(det, []))
            except BaseException:
                pass
        return chao.get(k, '')

    # 各原始材料檔的 key/P 順序
    parts = {}
    for n in range(1, 7):
        t = io.open(os.path.join(SRC, '第14篇_句級重編材料_%d.md' % n),
                    encoding='utf-8').read()
        ks = [m.group(1) for m in re.finditer(r'(?m)^###\s+鈔([^\s（(]+)', t)]
        ps = [m.group(1) for m in re.finditer(r'(?m)^###\s+P(\d+)', t)]
        parts[n] = (ks, ps)

    os.makedirs(OUT, exist_ok=True)
    for f in os.listdir(OUT):
        if f.endswith('.md'):
            os.remove(os.path.join(OUT, f))

    stats = []
    # 各區未配
    part_uk = {}
    part_uP = {}
    for n, (ks, ps) in parts.items():
        part_uk[n] = [k for k in ks if k in uc]
        part_uP[n] = [p for p in ps if p in up]

    def base_block(header, uk, uP, extra_note=''):
        body = [header, '', '## 提示詞', '', PROMPT.replace('{N}', str(n)), '',
                '> 本檔同時含鈔文與記文兩邊，直接在本檔配對。' + extra_note, '',
                '---', '', '## 一、鈔文（%d 個 key）' % len(uk), '']
        for k in uk:
            body += ['## 鈔%s' % k, '', '【鈔文】%s' % chao_text(k), '']
        body += ['## 二、記文（%d 個 P）' % len(uP), '']
        for pp in uP:
            body += ['## P%s' % pp, '', '【記文】%s' % ji.get(pp, ''), '']
        return body

    # part1 / part3：額外附上 part2 的 14 個跨批鈔（記文可能在相鄰區）
    for n in (1, 3):
        uk = list(part_uk[n]) + [k for k in part_uk.get(2, []) if k not in part_uk[n]]
        uP = part_uP[n]
        body = base_block('# 第14篇 跨檔配對材料 — 原第 %d 區（%d／6）' % (n, n), uk, uP,
                          '（另附原第2區跨批鈔 %d 個，其記文可能在本檔或相鄰檔）' % len(part_uk.get(2, [])))
        fmt = '{"scope":"第14篇_part%d","segs":{},"units":[{"chao":["…"],"ji":["P…"],"note":"…"}]}' % n
        body += ['## 回覆格式（只輸出 JSON）', '', '```json', fmt, '```', '']
        data = '\n'.join(body)
        pth = os.path.join(OUT, '14篇_跨檔配對_part%d.md' % n)
        io.open(pth, 'w', encoding='utf-8', newline='\n').write(data)
        stats.append((n, len(uk), len(uP), os.path.getsize(pth)))
        print('part%d' % n, 'keys', len(uk), 'P', len(uP), 'bytes', os.path.getsize(pth))

    # part4（兩邊都有）
    n = 4
    body = base_block('# 第14篇 跨檔配對材料 — 原第4區（4／6）', part_uk[n], part_uP[n])
    fmt = '{"scope":"第14篇_part4","segs":{},"units":[{"chao":["…"],"ji":["P…"],"note":"…"}]}'
    body += ['## 回覆格式（只輸出 JSON）', '', '```json', fmt, '```', '']
    io.open(os.path.join(OUT, '14篇_跨檔配對_part4.md'), 'w', encoding='utf-8',
            newline='\n').write('\n'.join(body))
    stats.append((4, len(part_uk[n]), len(part_uP[n]), os.path.getsize(os.path.join(OUT, '14篇_跨檔配對_part4.md'))))
    print('part4 keys', len(part_uk[n]), 'P', len(part_uP[n]))

    # part5＋part6：part6 只有 93 P，拆兩半，各檔附 part5 的全部未配鈔（兩邊都有）
    n = 5
    uk5 = part_uk[5]
    p6 = part_uP.get(6, [])
    for i in (1, 2):
        ps = p6[len(p6) * (i - 1) // 2: len(p6) * i // 2]
        body = base_block('# 第14篇 跨檔配對材料 — 原第5區跨第6區（%d／2）' % i, uk5, ps,
                          '（本檔＝原第5區鈔文＋原第6區記文；請直接配對）')
        fmt = '{"scope":"第14篇_part5-6(%d/2)","segs":{},"units":[{"chao":["…"],"ji":["P…"],"note":"…"}]}' % i
        body += ['## 回覆格式（只輸出 JSON）', '', '```json', fmt, '```', '']
        pth = os.path.join(OUT, '14篇_跨檔配對_part5-6_%d.md' % i)
        io.open(pth, 'w', encoding='utf-8', newline='\n').write('\n'.join(body))
        stats.append(('5-6_%d' % i, len(uk5), len(ps), os.path.getsize(pth)))
        print('part5-6_%d' % i, 'keys', len(uk5), 'P', len(ps), 'bytes', os.path.getsize(pth))

    readme = ['# 第14篇 跨檔配對材料（每檔同時含鈔＋記）', '',
              '- 母集：全篇 **%d 鈔 key／%d 記 P**；全域未成對 **%d 鈔／%d P**。' % (len(allkeys), len(allP), len(uc), len(up)),
              '- 只輸出**兩邊都有**的區；原第2區只有 14 鈔（其記文在相鄰區），已附在 part1/part3；'
              '原第6區只有 93 P（其鈔在原第5區），已與 part5 鈔合成 part5-6 兩檔。',
              '- 每檔都同時含鈔文與記文，單檔即可配對。', '',
              '| 檔 | 鈔 | P | bytes |', '|:--|--:|--:|--:|']
    for x in stats:
        readme.append('| `14篇_跨檔配對_%s.md` | %d | %d | %d |' % (x[0], x[1], x[2], x[3]))
    io.open(os.path.join(OUT, 'README.md'), 'w', encoding='utf-8',
            newline='\n').write('\n'.join(readme) + '\n')
    print('DONE')


if __name__ == '__main__':
    main()
