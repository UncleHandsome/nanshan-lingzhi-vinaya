# -*- coding: utf-8 -*-
"""把 ju.txt 的補句讀結果套回 業疏句讀與定稿 GAP 行。

規則：以 01_句讀/yeshu.txt 原段漢字為底本，ju 回覆只取標點（書名號等非漢字），
ju 與底本字異處一律取底本字（不改字、不增刪）。套用後驗證全檔漢字序列不變；
定稿裡 source 與該段漢字相同的 GAP 行，同步補 display_source（原為空）。
"""
import difflib
import io
import json
import os
import re
import shutil

B = '.'
YS = os.path.join(B, '原文材料', '01_句讀', 'yeshu.txt')
JU = os.path.join(B, '材料', '04_業疏_補標點材料_20261130', 'ju.txt')
DJ = os.path.join(B, '定稿', 'yeshu.jsonl')

CJK = re.compile(r'[\u3400-\u4dbf\u4e00-\u9fff\U00020000-\U0002ebef]')
RUN_OLD = re.compile(r'[\u4e00-\u9fff]{80,}')          # ju.txt 對應的舊分段（不含 Ext-A）
RUN_NEW = re.compile(r'[\u3400-\u4dbf\u4e00-\u9fff\U00020000-\U0002ebef]{80,}')


def han(s):
    return ''.join(CJK.findall(s or ''))


def align(run, ju):
    """底本字 + ju 標點。ju 多出的漢字丟棄，改字處取底本字。"""
    sm = difflib.SequenceMatcher(None, run, ju, autojunk=False)
    out = []
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == 'equal':
            out.append(ju[j1:j2])
        elif tag == 'insert':
            out.append(''.join(ch for ch in ju[j1:j2] if not CJK.match(ch)))
        elif tag == 'delete':
            out.append(run[i1:i2])
        else:  # replace
            out.append(run[i1:i2])
    return ''.join(out)


def main():
    t = io.open(YS, encoding='utf-8', errors='ignore').read()
    old_t = t
    runs = [(m.start(), m.end(), m.group()) for m in RUN_OLD.finditer(t)]

    ju = {}
    for m in re.finditer(r'## 段(\d+)\s*\n(.*?)(?=^## |\Z)',
                         io.open(JU, encoding='utf-8').read(), re.M | re.S):
        body = re.sub(r'（疑）\s*$', '', m.group(2).strip()).rstrip()
        ju[int(m.group(1))] = body

    if len(runs) != len(ju):
        raise SystemExit('段數不符 runs=%d ju=%d' % (len(runs), len(ju)))

    aligned = []
    charfix = []
    for i, (_s, _e, run) in enumerate(runs, 1):
        body = ju.get(i, '')
        if not han(body):
            raise SystemExit('段%03d 回覆無漢字' % i)
        al = align(run, body)
        if han(al) != run:
            raise SystemExit('段%03d 對齊後漢字不符' % i)
        if body != al:
            charfix.append(i)
        aligned.append(al)

    for (s, e, _run), al in reversed(list(zip(runs, aligned))):
        t = t[:s] + al + t[e:]
    if han(t) != han(old_t):
        raise SystemExit('套用後全檔漢字序列改變')

    os.makedirs('_tmp', exist_ok=True)
    shutil.copyfile(YS, os.path.join('_tmp', 'yeshu_before_punct_20261130.txt'))
    io.open(YS, 'w', encoding='utf-8', newline='\n').write(t)

    # 定稿 GAP 行 display_source
    rows = [json.loads(l) for l in io.open(DJ, encoding='utf-8') if l.strip()]
    shutil.copyfile(DJ, os.path.join('定稿', '_舊_yeshu_before_gappunct_20261130.jsonl'))
    run_han = [x[2] for x in runs]
    gap = []
    for r in rows:
        if not str(r.get('key', '')).startswith(('YE-G', '業疏-G')):
            continue
        hs = han(r.get('source') or '')
        for i, run in enumerate(run_han, 1):
            if hs == run:
                r['display_source'] = aligned[i - 1]
                gap.append((r.get('key'), i))
                break
    io.open(DJ, 'w', encoding='utf-8', newline='\n').write(
        '\n'.join(json.dumps(r, ensure_ascii=False) for r in rows) + '\n')

    remain = RUN_NEW.findall(t)
    print('套用段數', len(aligned), '字異取底本', charfix)
    print('GAP 行', gap)
    print('剩餘 >=80 無句讀段', len(remain), [len(x) for x in remain])


if __name__ == '__main__':
    main()
