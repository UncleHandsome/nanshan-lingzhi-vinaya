# -*- coding: utf-8 -*-
"""依 ss.txt（使用者產生的句級分段＋鈔記對位）產生「合編本」翻譯材料。

- 輸入：材料/03_業疏_自恣法篇第七/ss.txt（多個 JSON 物件串接）
  {"scope": "...", "segs": {鈔key: [句,...]}, "units": [{"chao":["362-1"],"ji":["P685"],"note":""}]}
- 記文：定稿/zhichi_cbeta.jsonl（P<n> → key n）
- 輸出：材料/03_業疏_自恣法篇第七/合編材料/合編_第XX篇_NNN.md（每檔 ≤2000 漢字）
- 一個單元＝該單元的鈔句（新分段）＋其記文段，交錯照錄。
"""
import io
import json
import os
import re

B = '.'
SS = os.path.join(B, '材料', '03_業疏_自恣法篇第七', 'ss.txt')
CB = os.path.join(B, '定稿', 'zhichi_cbeta.jsonl')
OUT = os.path.join(B, '材料', '03_業疏_自恣法篇第七', '合編材料')
LIMIT = 2000
HAN = re.compile(r'[\u4e00-\u9fff]')
PROMPT = '''## 提示詞

翻成白話文　沒把握的地方去查母本經律與南山宗疏記

原文不可改、標籤照錄。
'''
TITLES = {8: '受戒緣集', 9: '師資相攝', 12: '自恣宗要', 16: '懺六聚法', 17: '二衣總別'}


def han(s):
    return len(HAN.findall(s or ''))


def load_objs(path):
    dec = json.JSONDecoder()
    txt = io.open(path, encoding='utf-8').read().lstrip('\ufeff')
    i, out = 0, []
    while i < len(txt):
        while i < len(txt) and txt[i] in ' \t\r\n':
            i += 1
        if i >= len(txt):
            break
        o, j = dec.raw_decode(txt, i)
        out.append(o)
        i = j
    return out


def scope_no(scope):
    m = re.match(r'^第(\d+)篇', scope)
    if not m:
        raise SystemExit('scope 無法解析：%s' % scope)
    return int(m.group(1))


def main():
    objs = load_objs(SS)
    by_no = {}
    for o in objs:
        no = scope_no(o['scope'])
        rank = 1 if '2／2' in o['scope'] else 0
        by_no.setdefault(no, []).append((rank, o))
    cb = {}
    for l in io.open(CB, encoding='utf-8'):
        if l.strip():
            u = json.loads(l)
            cb[str(u['key'])] = u

    os.makedirs(OUT, exist_ok=True)
    for fn in os.listdir(OUT):
        if fn.endswith('.md'):
            os.remove(os.path.join(OUT, fn))

    readme = ['# 業疏第七～十篇 相關・合編本翻譯材料（鈔文＋記文）', '',
              '- 來源分段：`材料/03_業疏_自恣法篇第七/ss.txt`（句級重編結果：segs 為鈔文新分段，units 為鈔句↔記文段對位）',
              '- 記文：`定稿/zhichi_cbeta.jsonl`（CBETA 段，整段照錄）',
              '- 每檔 ≤2000 漢字；每段 `## 鈔<key>-<句>`／`## P<n>` ＋【鈔文】／【記文】原文',
              '- 產生器：`_src/mk_hebian_ss_materials.py`', '']
    total = 0
    for no in sorted(by_no):
        parts = [o for _r, o in sorted(by_no[no], key=lambda x: x[0])]
        secs = []   # (kind, key, text, note)
        for o in parts:
            segs = o['segs']
            for u in o['units']:
                note = (u.get('note') or '').strip()
                first = True
                for code in u['chao']:
                    base, _, idx = str(code).rpartition('-')
                    arr = segs.get(base) or []
                    try:
                        text = arr[int(idx) - 1]
                    except Exception:
                        raise SystemExit('鈔句取不到：%s（%s）' % (code, o['scope']))
                    secs.append(('鈔', str(code), text, note if first else ''))
                    first = False
                for p in u['ji']:
                    key = str(p).lstrip('P')
                    ent = cb.get(key)
                    if ent is None:
                        raise SystemExit('缺記文 P%s（%s）' % (p, o['scope']))
                    secs.append(('記', 'P' + key, (ent.get('source') or '').strip(),
                                 note if first else ''))
                    first = False

        files, cur, curh = [], [], 0
        for kind, key, text, note in secs:
            h = han(text)
            if cur and curh + h > LIMIT:
                files.append(cur)
                cur, curh = [], 0
            cur.append((kind, key, text, note))
            curh += h
        if cur:
            files.append(cur)
        names = []
        title = '第%02d篇 %s' % (no, TITLES[no])
        for i, blk in enumerate(files, 1):
            lines = ['# 合編・%s 翻譯材料（%02d／%02d）' % (title, i, len(files)), '',
                     PROMPT, '---', '']
            for kind, key, text, note in blk:
                head = '## %s%s' % (key, '（%s）' % note if note else '')
                lines += [head, '', ('【鈔文】' if kind == '鈔' else '【記文】') + text, '']
            fn = '合編_第%02d篇_%03d.md' % (no, i)
            io.open(os.path.join(OUT, fn), 'w', encoding='utf-8',
                    newline='\n').write('\n'.join(lines).rstrip() + '\n')
            names.append((fn, len(blk)))
        h = sum(han(t) for _k, _key, t, _n in secs)
        total += h
        readme.append('- %s：%d units、%d 段、%d 檔、漢字 %d'
                      % (title, sum(len(o['units']) for o in parts), len(secs),
                         len(files), h))
        for fn, n in names:
            readme.append('  - `%s`（%d 段）' % (fn, n))
        print('pian %02d units %d segs %d files %d han %d'
              % (no, sum(len(o['units']) for o in parts), len(secs), len(files), h))
    readme += ['', '- 合計漢字 %d' % total]
    io.open(os.path.join(OUT, 'README.md'), 'w', encoding='utf-8',
            newline='\n').write('\n'.join(readme) + '\n')
    print('total han', total)


if __name__ == '__main__':
    main()
