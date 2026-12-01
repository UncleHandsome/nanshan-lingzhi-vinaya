# -*- coding: utf-8 -*-
"""第14篇跨檔未配對材料：把 r21/s4 回覆中「鈔文有、記文無」與「記文有、鈔文無」的
跨檔片段重新整理成配對材料（≤50K bytes/檔）。

輸出：材料/22_行事鈔資持記_第14篇_跨檔配對材料/
"""
import io
import json
import os
import re
import sys
from collections import defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mk_ju_unproduced_materials as U

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(B, '材料', '22_行事鈔資持記_第14篇_跨檔配對材料')
LIMIT = 49000
PROMPT = ('把下列跨檔未配的【鈔文】與【記文】重新配成 unit（連續鈔段群＋連續記文群，依書序）。'
          '只輸出 JSON：{"scope":"第14篇跨檔","segs":{…},"units":[{"chao":["鈔563-1"],'
          '"ji":["P1396"],"note":"…"}]}。鈔文可依記文換段處切段（代號 鈔<key>-<n>），'
          'segs 列出各段原文（串接＝原鈔文）；真的無對應者在 note 說明並留空。')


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
    scopes = parse_vals(os.path.join(B, '材料', '01_行事鈔資持記_句級重編', 's4.txt'))
    scopes += parse_vals(os.path.join(B, '材料', '21_行事鈔資持記_第14篇_重編材料_50K',
                                      'r21.txt'))
    s14 = [o for o in scopes if '第14篇' in (o.get('scope') or '')]
    keysegs = {}
    for o in s14:
        for k, arr in (o.get('segs') or {}).items():
            keysegs.setdefault(k, arr)

    KEYWORDS = ('跨檔', '待配', '待前後', '未配')
    unch = []          # (scope, key, annotated 原文)
    seen_c = set()
    unji = []          # (scope, P, 記文)
    seen_p = set()
    for o in s14:
        for u in o.get('units') or []:
            note = u.get('note') or ''
            if not any(k in note for k in KEYWORDS):
                continue
            if u.get('chao') and not u.get('ji'):
                for c in u['chao']:
                    base = str(c).rsplit('-', 1)[0]
                    if base in seen_c:
                        continue
                    seen_c.add(base)
                    arr = keysegs.get(base) or [chao.get(base, '')]
                    try:
                        det = U.build_annotated_segs(base, arr, chao)
                        txt = ''.join(U.compose_segs(det, []))
                    except BaseException:
                        txt = chao.get(base, '')
                    unch.append((o['scope'], base, txt, note))
            if u.get('ji') and not u.get('chao'):
                for p in u['ji']:
                    p = str(p).lstrip('P')
                    if p in seen_p:
                        continue
                    seen_p.add(p)
                    unji.append((o['scope'], p, ji.get(p, ''), note))
    unch.sort(key=lambda x: (0, int(x[1])) if str(x[1]).isdigit() else (1, str(x[1])))
    unji.sort(key=lambda x: int(x[1]) if x[1].isdigit() else 0)

    os.makedirs(OUT, exist_ok=True)
    # 鈔檔（若超過 LIMIT 再切）
    def chao_block(items):
        L = ['# 第14篇 跨檔未配：鈔文', '', '## 提示詞', '', PROMPT, '',
             '> 本檔是「有鈔文、缺記文」的跨檔片段；請配合對應的記檔一起配對。', '',
             '---', '']
        for scope, key, txt, note in items:
            L += ['## 鈔%s' % key, '', '【鈔文】%s' % txt, '',
                  '> 來源：%s；%s' % (scope, note[:120]), '']
        L += ['## 回覆格式（只輸出 JSON）', '',
              '```json', '{"scope":"第14篇跨檔","segs":{},"units":[{"chao":["…"],"ji":["P…"],"note":"…"}]}',
              '```', '']
        return '\n'.join(L)

    # 分鈔檔
    chunks, cur = [], []
    for it in unch:
        trial = cur + [it]
        if cur and len(chao_block(trial).encode('utf-8')) > LIMIT:
            chunks.append(cur)
            cur = [it]
        else:
            cur = trial
    if cur:
        chunks.append(cur)
    for i, ch in enumerate(chunks, 1):
        p = os.path.join(OUT, '14篇_跨檔未配_鈔_%d.md' % i)
        io.open(p, 'w', encoding='utf-8', newline='\n').write(chao_block(ch))
        print(p, os.path.getsize(p), '鈔', len(ch))

    # 記文分兩檔（依 P 群平衡）
    groups = []
    for scope, p, txt, note in unji:
        n = int(p) if p.isdigit() else 0
        if groups and n == groups[-1]['end'] + 1:
            groups[-1]['items'].append((scope, p, txt, note))
            groups[-1]['end'] = n
        else:
            groups.append(dict(start=n, end=n, items=[(scope, p, txt, note)]))

    def ji_block(gs):
        L = ['# 第14篇 跨檔未配：記文', '', '## 提示詞', '', PROMPT, '',
             '> 本檔是「有記文、缺鈔文」的跨檔片段；請配合鈔檔一起配對。', '',
             '---', '']
        for g in gs:
            L += ['## 記文群 P%d–P%d' % (g['start'], g['end']), '']
            for scope, p, txt, note in g['items']:
                L += ['### P%s' % p, '', '【記文】%s' % txt, '']
            L += ['> 來源：%s；%s' % (g['items'][0][0], g['items'][0][3][:140]), '']
        L += ['## 回覆格式（只輸出 JSON）', '',
              '```json', '{"scope":"第14篇跨檔","segs":{},"units":[{"chao":["…"],"ji":["P…"],"note":"…"}]}',
              '```', '']
        return '\n'.join(L)

    # 平衡切成 2 檔
    best = None
    for cut in range(1, len(groups)):
        a, b = ji_block(groups[:cut]), ji_block(groups[cut:])
        score = max(len(a.encode()), len(b.encode()))
        if best is None or score < best[0]:
            best = (score, cut, a, b)
    _, cut, a, b = best
    io.open(os.path.join(OUT, '14篇_跨檔未配_記_1.md'), 'w', encoding='utf-8',
            newline='\n').write(a)
    io.open(os.path.join(OUT, '14篇_跨檔未配_記_2.md'), 'w', encoding='utf-8',
            newline='\n').write(b)
    print('記1', len(a.encode()), '記2', len(b.encode()), 'cut', cut)

    readme = ['# 第14篇 跨檔未配對材料', '',
              '- 來源：s4.txt＋r21.txt 的第14篇回覆；全篇 491 鈔 key、1348 記 P 都已有回覆。',
              '- 但分檔回覆中仍有跨檔未配：**%d 個鈔 key／%d 個 P**。' % (len(unch), len(unji)),
              '- 本目錄把「有鈔缺記」與「有記缺鈔」分開列出，請 AI 依文意配成 unit（chao/ji）。',
              '- 回覆 JSON：`{"scope":"第14篇跨檔","segs":{…},"units":[{"chao":[…],"ji":[…],"note":…}]}`。',
              '- 鈔文採定稿含〔夾註〕原文；記文用 CBETA 原文。', '',
              '| 檔 | 內容 | bytes |', '|:--|:--|--:|']
    for f in sorted(os.listdir(OUT)):
        if f.endswith('.md'):
            readme.append('| `%s` | | %d |' % (f, os.path.getsize(os.path.join(OUT, f))))
    io.open(os.path.join(OUT, 'README.md'), 'w', encoding='utf-8',
            newline='\n').write('\n'.join(readme) + '\n')
    print('DONE', len(unch), '鈔', len(unji), 'P')


def _k(s):
    return str(s)


if __name__ == '__main__':
    main()
