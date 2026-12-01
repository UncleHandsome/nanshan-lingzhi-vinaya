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
    for n, (ks, ps) in parts.items():
        uk = [k for k in ks if k in uc]
        uP = [p for p in ps if p in up]
        if not uk and not uP:
            continue
        body = ['# 第14篇 跨檔配對材料 — 原第 %d 區（%d／6）' % (n, n), '',
                '## 提示詞', '', PROMPT.replace('{N}', str(n)), '',
                '> 本檔＝原 `第14篇_句級重編材料_%d.md` 的未配片段：鈔 %d 個 key、記 %d 個 P，'
                '兩邊都在本檔。' % (n, len(uk), len(uP)), '',
                '---', '', '## 一、鈔文（%d 個 key）' % len(uk), '']
        for k in uk:
            body += ['## 鈔%s' % k, '', '【鈔文】%s' % chao_text(k), '']
        body += ['## 二、記文（%d 個 P）' % len(uP), '']
        for p in uP:
            body += ['## P%s' % p, '', '【記文】%s' % ji.get(p, ''), '']
        fmt = ('{"scope":"第14篇_part%d","segs":{},"units":'
               '[{"chao":["…"],"ji":["P…"],"note":"…"}]}' % n)
        body += ['## 回覆格式（只輸出 JSON）', '', '```json', fmt, '```', '']
        data = '\n'.join(body)
        pth = os.path.join(OUT, '14篇_跨檔配對_part%d.md' % n)
        io.open(pth, 'w', encoding='utf-8', newline='\n').write(data)
        stats.append((n, len(uk), len(uP), os.path.getsize(pth)))
        print('part%d' % n, 'keys', len(uk), 'P', len(uP), 'bytes', os.path.getsize(pth))

    readme = ['# 第14篇 跨檔配對材料（按原始 6 區，每檔同時含鈔＋記）', '',
              '- 母集：全篇 **%d 鈔 key／%d 記 P**（s4＋r21 已全部覆蓋）。' % (len(allkeys), len(allP)),
              '- 全域檢查後未成對：**%d 鈔 key／%d P**。' % (len(uc), len(up)),
              '- 本版依原 `第14篇_句級重編材料_1..6.md` 的分區，把同區的鈔與記放在**同一檔**，'
              '單檔即可配對，不需再要另一檔。',
              '- 某區若只有鈔或只有記（例如第2區只有鈔、第6區只有記），請在 note 說明「無對應」。',
              '- 回覆 JSON：`{"scope":"第14篇_partN","segs":{…},"units":[{"chao":[…],"ji":[…],"note":…}]}`。', '',
              '| 檔 | 鈔 | P | bytes |', '|:--|--:|--:|--:|']
    for n, nk, np_, sz in stats:
        readme.append('| `14篇_跨檔配對_part%d.md` | %d | %d | %d |' % (n, nk, np_, sz))
    io.open(os.path.join(OUT, 'README.md'), 'w', encoding='utf-8',
            newline='\n').write('\n'.join(readme) + '\n')
    print('DONE')


if __name__ == '__main__':
    main()
