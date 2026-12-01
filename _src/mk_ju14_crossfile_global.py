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
OUT = os.path.join(B, '材料', '05_第14篇_跨檔配對材料_已併入定稿')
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

    # 合檔：每檔同時含鈔文與記文（依序比例分組）
    def combined_block(i, k, keys, ps):
        prompt = ('本檔同時包含【鈔文】與【記文】兩邊，直接在本檔配對成 unit，不要要求另一檔。'
                  '只輸出 JSON：{"scope":"第14篇跨檔(%d/%d)","segs":{…},"units":[{"chao":["鈔563-1"],'
                  '"ji":["P1396"],"note":"…"}]}。鈔文可依記文換段處切段（代號 鈔<key>-<n>），'
                  'segs 列出各段原文（串接＝原鈔文）；無對應者在 note 說明並留空。'
                  '若某段的主要對應在相鄰檔，note 寫「跨檔」即可。') % (i, k)
        fmt = '{"scope":"第14篇跨檔(%d/%d)","segs":{},"units":[{"chao":["…"],"ji":["P…"],"note":"…"}]}' % (i, k)
        L = ['# 第14篇 跨檔配對材料（%d／%d）' % (i, k), '',
             '## 提示詞', '', prompt, '',
             '> 本檔鈔文 %d 個 key、記文 %d 個 P；兩邊順序大致對應。' % (len(keys), len(ps)), '',
             '---', '', '## 一、鈔文（%d 個 key）' % len(keys), '']
        for key in keys:
            L += ['## 鈔%s' % key, '', '【鈔文】%s' % chao_text(key), '']
        L += ['## 二、記文（%d 個 P）' % len(ps), '']
        for pp in ps:
            L += ['## P%s' % pp, '', '【記文】%s' % ji.get(pp, ''), '']
        L += ['## 回覆格式（只輸出 JSON）', '', '```json', fmt, '```', '']
        return '\n'.join(L)

    for f in os.listdir(OUT):
        if re.match(r'14篇_跨檔未配_', f):
            os.remove(os.path.join(OUT, f))
    k = 1
    while True:
        files = []
        for i in range(k):
            ks = uc[len(uc) * i // k: len(uc) * (i + 1) // k]
            ps = up[len(up) * i // k: len(up) * (i + 1) // k]
            files.append(combined_block(i + 1, k, ks, ps))
        if max(len(x.encode()) for x in files) <= LIMIT or k >= 8:
            break
        k += 1
    for i, data in enumerate(files, 1):
        pth = os.path.join(OUT, '14篇_跨檔配對_%d.md' % i)
        io.open(pth, 'w', encoding='utf-8', newline='\n').write(data)
        print('14篇_跨檔配對_%d.md' % i, os.path.getsize(pth), 'k', k)

    readme = ['# 第14篇 跨檔配對材料（合檔版）', '',
              '- 母集：全篇 **%d 鈔 key／%d 記 P**（s4＋r21 已全部覆蓋）。' % (len(allkeys), len(allP)),
              '- 全域檢查後，跨檔未成對：**%d 鈔 key／%d P**。' % (len(uc), len(up)),
              '- 每檔**同時含鈔文與記文**，可直接在單檔內配對，不需要另一檔。',
              '- 回覆 JSON：`{"scope":"第14篇跨檔(i/k)","segs":{…},"units":[{"chao":[…],"ji":[…],"note":…}]}`。',
              '- 主要對應在相鄰檔者，note 寫「跨檔」即可；真無對應者留空並說明。', '',
              '| 檔 | bytes | 鈔 | P |', '|:--|--:|--:|--:|']
    for i, data in enumerate(files, 1):
        ks = uc[len(uc) * (i - 1) // len(files): len(uc) * i // len(files)]
        ps = up[len(up) * (i - 1) // len(files): len(up) * i // len(files)]
        readme.append('| `14篇_跨檔配對_%d.md` | %d | %d | %d |' % (i, len(data.encode()), len(ks), len(ps)))
    io.open(os.path.join(OUT, 'README.md'), 'w', encoding='utf-8',
            newline='\n').write('\n'.join(readme) + '\n')
    print('DONE')


if __name__ == '__main__':
    main()
