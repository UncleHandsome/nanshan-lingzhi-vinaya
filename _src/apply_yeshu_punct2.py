# -*- coding: utf-8 -*-
"""套用第二輪補句讀（ju2.txt，2 段）：只補標點、底本字不動，套回 01_句讀/yeshu.txt。

並檢查定稿是否仍有同樣的無句讀長段（若在 GAP 行 display_source，一併補）。
"""
import difflib
import io
import json
import os
import re
import shutil

CJK = re.compile(r'[\u3400-\u4dbf\u4e00-\u9fff\U00020000-\U0002ebef]')
RUN = re.compile(r'[\u3400-\u4dbf\u4e00-\u9fff\U00020000-\U0002ebef]{80,}')
YS = '原文材料/01_句讀/yeshu.txt'
JU2 = '材料/04_業疏_補標點材料_20261130/ju2.txt'
DJ = '定稿/yeshu.jsonl'


def han(s):
    return ''.join(CJK.findall(s or ''))


def align(run, ju):
    sm = difflib.SequenceMatcher(None, run, ju, autojunk=False)
    out = []
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == 'equal':
            out.append(ju[j1:j2])
        elif tag == 'insert':
            out.append(''.join(ch for ch in ju[j1:j2] if not CJK.match(ch)))
        elif tag == 'delete':
            out.append(run[i1:i2])
        else:
            out.append(run[i1:i2])
    return ''.join(out)


def main():
    t = io.open(YS, encoding='utf-8', errors='ignore').read()
    old = t
    runs = [m for m in RUN.finditer(t)]
    ju = {}
    for m in re.finditer(r'## 段(\d+)\s*\n(.*?)(?=^## |\Z)',
                         io.open(JU2, encoding='utf-8').read(), re.M | re.S):
        ju[int(m.group(1))] = m.group(2).strip()
    print('待補段', len(runs), '回覆', len(ju))
    if len(runs) != len(ju):
        raise SystemExit('段數不符')

    reps = []
    for i, m in enumerate(runs, 1):
        run = m.group()
        body = ju[i]
        al = align(run, body)
        if han(al) != run:
            raise SystemExit('段%03d 對齊後漢字不符' % i)
        reps.append((m.start(), m.end(), al))
    for s, e, al in reversed(reps):
        t = t[:s] + al + t[e:]
    if han(t) != han(old):
        raise SystemExit('套用後全檔漢字改變')
    shutil.copyfile(YS, '_tmp/yeshu_before_punct2_20261130.txt')
    io.open(YS, 'w', encoding='utf-8', newline='\n').write(t)
    print('01_句讀 套用完成；剩餘 >=80 無句讀段', len(RUN.findall(t)))

    # 定稿：把同樣的無句讀字串換成補好句讀版（若有）
    mp = {}
    for (s, e, al), m in zip(reps, runs):
        mp[m.group()] = al
    rows = [json.loads(l) for l in io.open(DJ, encoding='utf-8') if l.strip()]
    shutil.copyfile(DJ, '定稿/_舊_yeshu_before_gappunct2_20261130.jsonl')
    changed = []
    for r in rows:
        segs = r.get('segments') or [r]
        for sg in segs:
            ds = sg.get('display_source') or ''
            if not ds:
                continue
            orig = ds
            for run, al in mp.items():
                if run in ds:
                    ds = ds.replace(run, al)
            if ds != orig:
                sg['display_source'] = ds
                changed.append(r.get('key'))
    io.open(DJ, 'w', encoding='utf-8', newline='\n').write(
        '\n'.join(json.dumps(r, ensure_ascii=False) for r in rows) + '\n')
    left = 0
    for r in rows:
        for sg in (r.get('segments') or [r]):
            left += len(RUN.findall(sg.get('display_source') or ''))
    print('定稿改動', changed, '；定稿剩餘 >=80 無句讀段', left)


if __name__ == '__main__':
    main()
