# -*- coding: utf-8 -*-
"""把鈔文 inline 夾註寫進「句級重編材料」的【鈔文】（供重翻材料用）。

來源：`_tmp_ju_materials_note_map.json`（row key → 夾註位置；`mk_chaonote_materials.py` 產生）
作法：材料檔 `### 鈔<key>` 段的【鈔文】文字，依漢字偏移插入 `（夾註）`；
      原檔先備份到 `_tmp_ju_materials_before_notes/`（不合版控）。
"""
import glob
import io
import json
import os
import re
import shutil

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D = os.path.join(B, '材料', '01_行事鈔資持記_句級重編')
MAP = os.path.join(B, '_tmp_ju_materials_note_map.json')
BACKUP = os.path.join(B, '_tmp_ju_materials_before_notes')
HAN = re.compile(r'[\u3400-\u4dbf\u4e00-\u9fff\U00020000-\U0002ebef]')
HEAD = re.compile(r'^### (.+?)\s*$', re.M)


def ishan(c):
    return bool(HAN.match(c))


def insert_notes(text, notes):
    """依 han 偏移（由後往前）插入（夾註）。"""
    hchars = [i for i, c in enumerate(text) if ishan(c)]
    for n in sorted(notes, key=lambda x: -x['han']):
        off = n['han']
        pos = hchars[off] if off < len(hchars) else len(text)
        text = text[:pos] + '（%s）' % n['note'] + text[pos:]
    return text


def main():
    nmap = json.load(io.open(MAP, encoding='utf-8'))
    os.makedirs(BACKUP, exist_ok=True)
    files = sorted(glob.glob(os.path.join(D, '第*篇_句級重編材料*.md')))
    hit_files = hit_notes = 0
    skipped = []
    for p in files:
        t = io.open(p, encoding='utf-8').read()
        heads = list(HEAD.finditer(t))
        changed = False
        new = []
        pos = 0
        for i, m in enumerate(heads):
            head = m.group(1).strip()
            km = re.match(r'^鈔(\S+)$', head)
            if not km:
                continue
            key = re.split(r'[（(｜|]', km.group(1))[0].strip()
            notes = nmap.get(key)
            if not notes:
                continue
            end = heads[i + 1].start() if i + 1 < len(heads) else len(t)
            body = t[m.end():end]
            bm = re.search(r'【鈔文】(.*)', body, re.S)
            if not bm:
                continue
            orig = bm.group(1).strip()
            notes = [n for n in notes if n['note'] not in orig]
            if not notes:
                continue
            new.append(t[pos:m.end()])
            fixed = insert_notes(orig, notes)
            trail = body[bm.end():]
            new.append(body[:bm.start(1)] + fixed + ('\n' if trail.strip() else '\n'))
            pos = end
            changed = True
            hit_notes += len(notes)
        if changed:
            new.append(t[pos:])
            shutil.copyfile(p, os.path.join(BACKUP, os.path.basename(p)))
            io.open(p, 'w', encoding='utf-8', newline='\n').write(''.join(new))
            hit_files += 1
    print('更新句級材料檔', hit_files, '/', len(files), '插入夾註', hit_notes)
    print('備份', BACKUP)


if __name__ == '__main__':
    main()
