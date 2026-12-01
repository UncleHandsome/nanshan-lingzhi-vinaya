# -*- coding: utf-8 -*-
"""r22 跨 part 未配對：產 4-5、5-6 追加配對材料。"""
import io
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mk_ju_unproduced_materials as U

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
R22 = os.path.join(B, '材料', '22_行事鈔資持記_第14篇_跨檔配對材料', 'r22.txt')
OUT = os.path.join(B, '材料', '22_行事鈔資持記_第14篇_跨檔配對材料', '追加跨part材料')
PROMPT = ('本檔同時含【鈔文】與【記文】兩邊（跨區未配片段），請直接配成 unit。'
          '只輸出 JSON：{"scope":"{scope}","segs":{…},'
          '"units":[{"chao":["鈔755-1"],"ji":["P2519"],"note":"…"}]}。'
          '鈔文可依記文換段處切段（代號 鈔<key>-<n>），segs 列出各段原文（串接＝原鈔文）；'
          '真的無對應者在 note 說明並留空。')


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
    objs = parse_vals(R22)
    by = {int(re.search(r'part(\d+)', o['scope']).group(1)): o for o in objs}
    os.makedirs(OUT, exist_ok=True)
    for f in os.listdir(OUT):
        if f.endswith('.md'):
            os.remove(os.path.join(OUT, f))

    # part4 鈔-only + part5 P-only
    c45, p45 = [], []
    for u in by[4]['units']:
        if (u.get('chao') or []) and not (u.get('ji') or []):
            c45 += [str(x) for x in u['chao']]
    for u in by[5]['units']:
        if (u.get('ji') or []) and not (u.get('chao') or []):
            p45 += [str(x) for x in u['ji']]
    # part5 鈔-only + part6 P-only
    c56, p56 = [], []
    for u in by[5]['units']:
        if (u.get('chao') or []) and not (u.get('ji') or []):
            c56 += [str(x) for x in u['chao']]
    for u in by[6]['units']:
        if (u.get('ji') or []) and not (u.get('chao') or []):
            p56 += [str(x) for x in u['ji']]

    def write(name, scope, codes, ps, override_text=None):
        L = ['# 第14篇 跨 part 追加配對 — %s' % scope, '',
             '## 提示詞', '', PROMPT.replace('{scope}', scope), '',
             '---', '', '## 一、鈔文（%d 段）' % len(codes), '']
        for c in codes:
            base = re.match(r'鈔(.+?)-(\d+)$', c)
            key = base.group(1) if base else c.replace('鈔', '')
            txt = (override_text or {}).get(c)
            if txt is None:
                # 取原鈔文；若已切段代號，暫給整段
                txt = chao.get(key, '')
            L += ['## %s' % c, '', '【鈔文】%s' % txt, '']
        L += ['## 二、記文（%d 段）' % len(ps), '']
        for p in ps:
            pp = str(p).lstrip('P')
            L += ['## P%s' % pp, '', '【記文】%s' % ji.get(pp, ''), '']
        L += ['## 回覆格式（只輸出 JSON）', '', '```json',
              '{"scope":"%s","segs":{},"units":[{"chao":["…"],"ji":["P…"],"note":"…"}]}' % scope,
              '```', '']
        path = os.path.join(OUT, name)
        io.open(path, 'w', encoding='utf-8', newline='\n').write('\n'.join(L) + '\n')
        print(name, 'chao', len(codes), 'P', len(ps), 'bytes', os.path.getsize(path))

    write('跨part_4-5.md', '第14篇跨part(4-5)', c45, p45)
    write('跨part_5-6.md', '第14篇跨part(5-6)', c56, p56)
    readme = ['# 第14篇 跨 part 追加配對材料', '',
              '- r22 的 part4/5/6 邊界有跨區未配；本目錄把兩邊放在同檔。',
              '- `跨part_4-5.md`：part4 鈔-only（鈔695-4、鈔696-1）＋part5 P-only（P2294–P2297）。',
              '- `跨part_5-6.md`：part5 鈔-only（鈔752-1…鈔771-1）＋part6 P-only（P2519 起）。',
              '- 另：part1 P1613–P1619 需 part2 鈔；part4 P2070 起需 part3 鈔，等 part2/part3 回覆。', '',
              '| 檔 | bytes |', '|:--|--:|']
    for f in sorted(os.listdir(OUT)):
        if f.endswith('.md'):
            readme.append('| `%s` | %d |' % (f, os.path.getsize(os.path.join(OUT, f))))
    io.open(os.path.join(OUT, 'README.md'), 'w', encoding='utf-8',
            newline='\n').write('\n'.join(readme) + '\n')
    print('DONE')


if __name__ == '__main__':
    main()
