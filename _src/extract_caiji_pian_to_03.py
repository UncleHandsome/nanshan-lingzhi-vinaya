# -*- coding: utf-8 -*-
"""把 ss.txt 對應的五篇「行事鈔＋資持記」原文與句級重編材料收進 材料/03。

- 來源：`材料/03_業疏_自恣法篇第七/ss.txt`（第08/09/12/16/17篇的 segs＋units）
        `定稿/xingshichao.jsonl`（鈔文 display_source）、`定稿/zhichi_cbeta.jsonl`（記文）
        句級重編材料（從 材料/01 移入）
- 輸出：`材料/03_業疏_自恣法篇第七/鈔記_第XX篇_<title>/`
        鈔文.txt、記文.txt、對位_units.json、<重編材料>.md
"""
import io
import json
import os
import shutil

B = '.'
SS = os.path.join(B, '材料', '03_業疏_自恣法篇第七', 'ss.txt')
D03 = os.path.join(B, '材料', '03_業疏_自恣法篇第七')
D01 = os.path.join(B, '材料', '01_行事鈔資持記_句級重編')
XS = os.path.join(B, '定稿', 'xingshichao.jsonl')
CB = os.path.join(B, '定稿', 'zhichi_cbeta.jsonl')
TITLES = {8: '受戒緣集', 9: '師資相攝', 12: '自恣宗要', 16: '懺六聚法', 17: '二衣總別'}
MOVE = {
    8: ['第08篇_句級重編材料.md'],
    9: ['第09篇_句級重編材料.md'],
    12: ['第12篇_句級重編材料.md'],
    16: ['第16篇_句級重編材料.md'],
    17: ['第17篇_句級重編材料_1.md', '第17篇_句級重編材料_2.md'],
}


def load_objs(p):
    dec = json.JSONDecoder()
    txt = io.open(p, encoding='utf-8').read().lstrip('\ufeff')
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


def main():
    objs = load_objs(SS)
    by_no = {}
    for o in objs:
        scope = o['scope']
        no = int(''.join(ch for ch in scope[:5] if ch.isdigit()))
        rank = 1 if '2／2' in scope else 0
        by_no.setdefault(no, []).append((rank, o))
    xs = {}
    for l in io.open(XS, encoding='utf-8'):
        if l.strip():
            r = json.loads(l)
            xs[str(r['key'])] = r
    cb = {}
    for l in io.open(CB, encoding='utf-8'):
        if l.strip():
            r = json.loads(l)
            cb[str(r['key'])] = r

    for no in sorted(by_no):
        parts = [o for _r, o in sorted(by_no[no])]
        folder = os.path.join(D03, '鈔記_第%02d篇_%s' % (no, TITLES[no]))
        os.makedirs(folder, exist_ok=True)

        chao_keys, ji_keys = [], []
        units = []
        for o in parts:
            for k in o['segs']:
                if k not in chao_keys:
                    chao_keys.append(k)
            for u in o['units']:
                units.append({'chao': u.get('chao') or [], 'ji': u.get('ji') or [],
                              'note': u.get('note') or ''})
                for p in u.get('ji') or []:
                    p = str(p).lstrip('P')
                    if p not in ji_keys:
                        ji_keys.append(p)

        # 鈔文
        lines = ['# 行事鈔 第%02d篇 %s（鈔%s–%s）' % (no, TITLES[no], chao_keys[0], chao_keys[-1]), '',
                 '- 來源：定稿/xingshichao.jsonl 的 display_source；共 %d 筆' % len(chao_keys), '']
        for k in chao_keys:
            r = xs[k]
            txt = (r.get('display_source') or r.get('source') or '').strip()
            lines += ['### 鈔%s' % k, '', txt, '']
        io.open(os.path.join(folder, '鈔文.txt'), 'w', encoding='utf-8', newline='\n').write(
            '\n'.join(lines).rstrip() + '\n')

        # 記文
        lines = ['# 資持記 第%02d篇 %s（P%s–P%s）' % (no, TITLES[no], ji_keys[0], ji_keys[-1]), '',
                 '- 來源：定稿/zhichi_cbeta.jsonl；共 %d 段（整段照錄，不可切）' % len(ji_keys), '']
        for p in ji_keys:
            r = cb.get(p)
            if r is None:
                raise SystemExit('缺記文 P%s' % p)
            lines += ['### P%s' % p, '', (r.get('source') or '').strip(), '']
        io.open(os.path.join(folder, '記文.txt'), 'w', encoding='utf-8', newline='\n').write(
            '\n'.join(lines).rstrip() + '\n')

        # 對位
        io.open(os.path.join(folder, '對位_units.json'), 'w', encoding='utf-8', newline='\n').write(
            json.dumps({'scope': [o.get('scope') for o in parts], 'units': units},
                       ensure_ascii=False, indent=1) + '\n')

        # 移入句級重編材料
        moved = []
        for fn in MOVE.get(no, []):
            src = os.path.join(D01, fn)
            if os.path.isfile(src):
                shutil.move(src, os.path.join(folder, fn))
                moved.append(fn)
        print('第%02d篇 %s：鈔 %d、記 %d、units %d、移入 %s' % (
            no, TITLES[no], len(chao_keys), len(ji_keys), len(units), moved))


if __name__ == '__main__':
    main()
