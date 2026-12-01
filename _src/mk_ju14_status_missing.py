# -*- coding: utf-8 -*-
"""第14篇：用「之前所有回覆」（s4+r21+r22）盤點未成對，產 1-2、2-3、3-4 跨區配對材料。"""
import io
import json
import os
import re
import sys
from collections import defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mk_ju_unproduced_materials as U

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
M22 = os.path.join(B, '材料', '22_行事鈔資持記_第14篇_跨檔配對材料')
OUT = os.path.join(M22, '追加跨part材料')
PROMPT = ('本檔含跨區未配的【鈔文】與【記文】兩邊，請直接配成 unit。'
          '只輸出 JSON：{"scope":"{scope}","segs":{…},'
          '"units":[{"chao":["鈔626-1"],"ji":["P…"],"note":"…"}]}。'
          '鈔文可依記文換段處切段；無對應者在 note 說明並留空。')
FILES = [
    '材料/01_行事鈔資持記_句級重編/s4.txt',
    '三大部_ARCHIVE_20261122/材料_20261201歸檔/業疏羯磨_J對S_已完成/21_行事鈔資持記_第14篇_重編材料_50K/r21.txt',
    '材料/22_行事鈔資持記_第14篇_跨檔配對材料/r22.txt',
]


def parse_vals(path):
    t = io.open(path, encoding='utf-8').read()
    out = []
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
                    out.append(json.loads(t[start:i + 1]))
                except Exception:
                    pass
                start = None
    res = []
    for v in out:
        for o in (v if isinstance(v, list) else [v]):
            if isinstance(o, dict) and o.get('scope'):
                res.append(o)
    return res


def main():
    chao, ji = U.parse_material(14)
    partkeys, partP = {}, {}
    for n in range(1, 7):
        t = io.open(os.path.join(B, '材料', '01_行事鈔資持記_句級重編',
                                 '第14篇_句級重編材料_%d.md' % n), encoding='utf-8').read()
        partkeys[n] = set(m.group(1) for m in re.finditer(r'(?m)^###\s+鈔([^\s（(]+)', t))
        partP[n] = set(m.group(1) for m in re.finditer(r'(?m)^###\s+P(\d+)', t))
    units = []
    for p in FILES:
        for o in parse_vals(p):
            if '第14篇' in (o.get('scope') or ''):
                units += o.get('units') or []
    pairedK, pairedP = set(), set()
    chao_only, P_only = [], []
    for u in units:
        c = [str(x) for x in (u.get('chao') or [])]
        j = [str(x).lstrip('P') for x in (u.get('ji') or [])]
        keys = {x.rsplit('-', 1)[0] for x in c}
        note = u.get('note') or ''
        if c and j:
            pairedK |= keys
            pairedP |= set(j)
        elif c and not j:
            chao_only.append((keys, note))
        elif j and not c:
            P_only.append((set(j), note))

    def pick(keys, pattern):
        return [k for k in sorted(keys) if re.search(pattern, k)]

    os.makedirs(OUT, exist_ok=True)

    def write(name, scope, keys, ps, notes=''):
        L = ['# 第14篇 跨區追加配對 — %s' % scope, '',
             '## 提示詞', '', PROMPT.replace('{scope}', scope), '',
             '---', '', '## 一、鈔文（%d 段）' % len(keys), '']
        for k in keys:
            L += ['## 鈔%s' % k, '', '【鈔文】%s' % chao.get(k, ''), '']
        L += ['## 二、記文（%d 段）' % len(ps), '']
        for p in ps:
            L += ['## P%s' % p, '', '【記文】%s' % ji.get(p, ''), '']
        if notes:
            L += ['## 備註', '', notes, '']
        L += ['## 回覆格式（只輸出 JSON）', '', '```json',
              '{"scope":"%s","segs":{},"units":[{"chao":["…"],"ji":["P…"],"note":"…"}]}' % scope,
              '```', '']
        path = os.path.join(OUT, name)
        io.open(path, 'w', encoding='utf-8', newline='\n').write('\n'.join(L) + '\n')
        print(name, 'keys', len(keys), 'P', len(ps), 'bytes', os.path.getsize(path))

    all_chao_only_keys = set()
    for keys, note in chao_only:
        all_chao_only_keys |= keys
    all_P_only = set()
    for ps, note in P_only:
        all_P_only |= ps

    # 1-2：part2 的「記文屬前批」鈔 + part1 未配 P
    ks12 = {k for k in (partkeys[2] - pairedK) & all_chao_only_keys
            for _keys, note in chao_only if k in _keys and ('前批' in note or '第4/4' in note)}
    ks12 |= {k for k in (partkeys[1] - pairedK) & all_chao_only_keys
             for _keys, note in chao_only
             if k in _keys and ('跨檔' in note or '第4/4' in note)}
    ps12 = (partP[1] - pairedP) & all_P_only
    write('跨part_1-2.md', '第14篇跨part(1-2)',
          sorted(ks12, key=lambda x: (int(x) if x.isdigit() else 10**9, x)),
          sorted(ps12, key=int),
          'part2 的 GAP30-12～17 等註記「記文屬前批」；part1 未配 P1613–19 等。')

    # 2-3：part2 的「記文屬後批」鈔 + part3 未配 P
    ks23 = {k for k in (partkeys[2] - pairedK) & all_chao_only_keys
            for _keys, note in chao_only if k in _keys and '後批' in note}
    ps23 = (partP[3] - pairedP) & all_P_only
    write('跨part_2-3.md', '第14篇跨part(2-3)',
          sorted(ks23, key=lambda x: (int(x) if x.isdigit() else 10**9, x)),
          sorted(ps23, key=int),
          'part2 的 626–632 等註記「記文屬後批」；part3 未配記文。')

    # 3-4：part3 未配鈔 + part4 未配 P
    ks34 = (partkeys[3] - pairedK) & all_chao_only_keys
    ps34 = (partP[4] - pairedP) & all_P_only
    write('跨part_3-4.md', '第14篇跨part(3-4)',
          sorted(ks34, key=lambda x: (int(x) if x.isdigit() else 10**9, x)),
          sorted(ps34, key=int),
          'part3 未配鈔（含 GAP45/GAP46 等註記「記文屬後批」）；part4 未配記文。')

    # 狀態報告
    L = ['# 第14篇 全篇處理狀態（含之前回覆）', '',
         '母集：491 鈔 key、1,348 記 P。', '',
         '| 區 | key 已配 | key 未配 | P 已配 | P 未配 |', '|:--|--:|--:|--:|--:|']
    pk = {}
    pp = {}
    for u in units:
        c = [str(x) for x in (u.get('chao') or [])]
        j = [str(x).lstrip('P') for x in (u.get('ji') or [])]
        keys = {x.rsplit('-', 1)[0] for x in c}
        if c and j:
            for k in keys:
                pk[k] = 1
            for p in j:
                pp[p] = 1
    for n in range(1, 7):
        t = io.open(os.path.join(B, '材料', '01_行事鈔資持記_句級重編',
                                 '第14篇_句級重編材料_%d.md' % n), encoding='utf-8').read()
        ks = [m.group(1) for m in re.finditer(r'(?m)^###\s+鈔([^\s（(]+)', t)]
        ps = [m.group(1) for m in re.finditer(r'(?m)^###\s+P(\d+)', t)]
        L.append('| part%d | %d | %d | %d | %d |' % (
            n, len([k for k in ks if k in pk]), len([k for k in ks if k not in pk]),
            len([p for p in ps if p in pp]), len([p for p in ps if p not in pp])))
    L += ['', '## 已產跨區材料', '',
          '- `跨part_4-5.md`、`跨part_5-6.md`（先前）',
          '- `跨part_1-2.md`、`跨part_2-3.md`、`跨part_3-4.md`（本次）', '',
          '## 真無對應（結構/疏略，不配）', '',
          '- 例：鈔563 篇名、鈔564 題名、鈔567 科文、鈔779-6/782-2/795-1「記文無釋」等；',
          '  這些在 note 已寫「記文無釋／科文」，不需硬配。', '']
    io.open(os.path.join(M22, '第14篇處理狀態.md'), 'w', encoding='utf-8',
            newline='\n').write('\n'.join(L) + '\n')
    print('DONE')


if __name__ == '__main__':
    main()
