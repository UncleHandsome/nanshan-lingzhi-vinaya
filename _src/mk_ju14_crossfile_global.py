# -*- coding: utf-8 -*-
"""第14篇跨檔未配對材料（全域版）：合併 s4＋r21 全部第14篇 replies，
以「全篇 491 鈔 key／1348 P」為母集，找出從未在任何 unit 成對的鈔與 P，
重新產配對材料（≤50K bytes/檔）。"""
import io
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mk_ju_unproduced_materials as U

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(B, '材料', '22_行事鈔資持記_第14篇_跨檔配對材料')
LIMIT = 49000
PROMPT = ('把下列【鈔文】與【記文】重新配成 unit（連續鈔段群＋連續記文群，依書序）。'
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


def sortkey(s):
    return (0, int(s)) if str(s).isdigit() else (1, str(s))


def main():
    chao, ji = U.parse_material(14)
    allkeys = set(chao)
    allP = set(ji)
    scopes = parse_vals(os.path.join(B, '材料', '01_行事鈔資持記_句級重編', 's4.txt'))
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
                pp |= {str(p).lstrip('P') for p in j}
    uc = sorted(allkeys - pc, key=sortkey)
    up = sorted(allP - pp, key=sortkey)
    print('全篇', len(allkeys), '鈔／', len(allP), 'P；未配 鈔', len(uc), '／P', len(up))

    os.makedirs(OUT, exist_ok=True)
    for f in os.listdir(OUT):
        if f.endswith('.md'):
            os.remove(os.path.join(OUT, f))

    def chao_text(k):
        arr = keysegs.get(k)
        if arr:
            try:
                det = U.build_annotated_segs(k, arr, chao)
                return ''.join(U.compose_segs(det, []))
            except BaseException:
                pass
        return chao.get(k, '')

    def chao_block(items):
        L = ['# 第14篇 跨檔未配：鈔文（%d 個 key）' % len(items), '',
             '## 提示詞', '', PROMPT, '',
             '> 本檔是「有鈔文、缺記文」的全域未配片段；請配合記檔一起配對。', '',
             '---', '']
        for k in items:
            L += ['## 鈔%s' % k, '', '【鈔文】%s' % chao_text(k), '']
        L += ['## 回覆格式（只輸出 JSON）', '',
              '```json', '{"scope":"第14篇跨檔","segs":{},"units":[{"chao":["…"],"ji":["P…"],"note":"…"}]}',
              '```', '']
        return '\n'.join(L)

    chunks, cur = [], []
    for k in uc:
        if cur and len(chao_block(cur + [k]).encode('utf-8')) > LIMIT:
            chunks.append(cur)
            cur = [k]
        else:
            cur = cur + [k]
    if cur:
        chunks.append(cur)
    for i, ch in enumerate(chunks, 1):
        p = os.path.join(OUT, '14篇_跨檔未配_鈔_%d.md' % i)
        io.open(p, 'w', encoding='utf-8', newline='\n').write(chao_block(ch))
        print(os.path.basename(p), os.path.getsize(p), 'keys', len(ch))

    def ji_block(items):
        L = ['# 第14篇 跨檔未配：記文（%d 個 P）' % len(items), '',
             '## 提示詞', '', PROMPT, '',
             '> 本檔是「有記文、缺鈔文」的全域未配片段；請配合鈔檔一起配對。', '',
             '---', '']
        for p in items:
            L += ['## P%s' % p, '', '【記文】%s' % ji.get(p, ''), '']
        L += ['## 回覆格式（只輸出 JSON）', '',
              '```json', '{"scope":"第14篇跨檔","segs":{},"units":[{"chao":["…"],"ji":["P…"],"note":"…"}]}',
              '```', '']
        return '\n'.join(L)

    chunks, cur = [], []
    for p in up:
        if cur and len(ji_block(cur + [p]).encode('utf-8')) > LIMIT:
            chunks.append(cur)
            cur = [p]
        else:
            cur = cur + [p]
    if cur:
        chunks.append(cur)
    for i, ch in enumerate(chunks, 1):
        p = os.path.join(OUT, '14篇_跨檔未配_記_%d.md' % i)
        io.open(p, 'w', encoding='utf-8', newline='\n').write(ji_block(ch))
        print(os.path.basename(p), os.path.getsize(p), 'P', len(ch))

    readme = ['# 第14篇 跨檔未配對材料（全域）', '',
              '- 母集：全篇 **%d 鈔 key／%d 記 P**（已由 s4＋r21 回覆全部覆蓋）。' % (len(allkeys), len(allP)),
              '- 但回覆分檔中仍有 **%d 個鈔 key、%d 個 P** 從未在任何 unit 成對。' % (len(uc), len(up)),
              '- 本目錄把「有鈔缺記」與「有記缺鈔」分開列出；請 AI 依文意配成 chao/ji units。',
              '- 記文 P1396 等篇頭／科文若確無鈔文，回覆時 note 說明即可。',
              '- 回覆 JSON：`{"scope":"第14篇跨檔","segs":{…},"units":[{"chao":[…],"ji":[…],"note":…}]}`。', '',
              '| 檔 | bytes |', '|:--|--:|']
    for f in sorted(os.listdir(OUT)):
        if f.endswith('.md'):
            readme.append('| `%s` | %d |' % (f, os.path.getsize(os.path.join(OUT, f))))
    io.open(os.path.join(OUT, 'README.md'), 'w', encoding='utf-8',
            newline='\n').write('\n'.join(readme) + '\n')
    print('DONE')


if __name__ == '__main__':
    main()
