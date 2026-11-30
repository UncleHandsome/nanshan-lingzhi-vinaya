# -*- coding: utf-8 -*-
"""把已補好的句讀套進定稿中仍有「無句讀長段」的 display_source（GAP 行等）。

比對來源：套用前的 01_句讀 備份 + ju.txt（找出 110 段各自的補句讀結果），
再逐 row 的 display_source 掃同樣的舊分段字串，命中就換成補好句讀的版本。
"""
import difflib
import io
import json
import os
import re

CJK = re.compile(r'[\u3400-\u4dbf\u4e00-\u9fff\U00020000-\U0002ebef]')
RUN_OLD = re.compile(r'[\u4e00-\u9fff]{80,}')
RUN_NEW = re.compile(r'[\u3400-\u4dbf\u4e00-\u9fff\U00020000-\U0002ebef]{80,}')

YS_BK = '_tmp/yeshu_before_punct_20261130.txt'
JU = '材料/04_業疏_補標點材料_20261130/ju.txt'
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


def build_map():
    t = io.open(YS_BK, encoding='utf-8', errors='ignore').read()
    ju = {}
    for m in re.finditer(r'## 段(\d+)\s*\n(.*?)(?=^## |\Z)',
                         io.open(JU, encoding='utf-8').read(), re.M | re.S):
        ju[int(m.group(1))] = re.sub(r'（疑）\s*$', '', m.group(2).strip()).rstrip()
    mp = {}
    for i, m in enumerate(RUN_OLD.finditer(t), 1):
        run = m.group()
        al = align(run, ju[i])
        if han(al) != run:
            raise SystemExit('段%03d 對齊失敗' % i)
        mp[run] = al
    return mp


def main():
    mp = build_map()
    rows = [json.loads(l) for l in io.open(DJ, encoding='utf-8') if l.strip()]
    changed = []
    for r in rows:
        segs = r.get('segments') or []
        targets = segs if segs else [r]
        for sg in targets:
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

    # 驗證
    rows2 = [json.loads(l) for l in io.open(DJ, encoding='utf-8') if l.strip()]
    for a, b in zip(rows, rows2):
        sa = han(str(a.get('source')))
        sb = han(str(b.get('source')))
        if sa != sb:
            raise SystemExit('source 漢字改變 %s' % a.get('key'))
    left = []
    for r in rows2:
        for sg in (r.get('segments') or [r]):
            ds = sg.get('display_source') or ''
            for m in RUN_NEW.finditer(ds):
                left.append((r.get('key'), len(m.group()), m.group()[:20]))
    print('改動 row', len(changed), changed[:30])
    print('定稿剩餘無句讀長段', len(left), left[:5])


if __name__ == '__main__':
    main()
