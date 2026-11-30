# -*- coding: utf-8 -*-
"""夾註索引讀取／插入公用函式。

用法：
    from inline_notes import load, notes_for, insert_notes
    data = load('xingshichao')
    ents = notes_for('xingshichao', status=('mapped',))     # 只取待插入者
    text2 = insert_notes(text, ents, key='705', seg=1)

`定稿/_夾註/<book>.json` 由 `_src/mk_inline_notes_index.py` 產生。
"""
import io
import json
import os
import re

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DIR = os.path.join(B, '定稿', '_夾註')
HAN = re.compile(r'[\u3400-\u4dbf\u4e00-\u9fff\U00020000-\U0002ebef]')
_CACHE = {}


def load(book):
    if book in _CACHE:
        return _CACHE[book]
    p = os.path.join(DIR, book + '.json')
    if not os.path.isfile(p):
        raise SystemExit('缺少夾註索引：%s（先跑 _src/mk_inline_notes_index.py）' % p)
    data = json.load(io.open(p, encoding='utf-8'))
    _CACHE[book] = data
    return data


def notes_for(book, status=('mapped', 'in_source')):
    data = load(book)
    st = set(status)
    return [e for e in data['entries'] if e['status'] in st]


def seg_notes(book, key, seg):
    """該段所有 mapped 夾註，依 pos_han 由大到小（方便直接插入）。"""
    out = [e for e in notes_for(book, status=('mapped',))
           if str(e.get('key')) == str(key) and e.get('seg') == seg]
    return sorted(out, key=lambda e: -e['pos_han'])


def ishan(c):
    return bool(HAN.match(c))


def insert_notes(text, entries):
    """entries 需含 note、pos_han；pos_han 以漢字計。"""
    hpos = [i for i, c in enumerate(text) if ishan(c)]
    for e in sorted(entries, key=lambda x: -x['pos_han']):
        off = e['pos_han']
        pos = hpos[off] if off < len(hpos) else len(text)
        text = text[:pos] + '（%s）' % e['note'] + text[pos:]
    return text


def apply_text(book, key, seg, text):
    """把該段 mapped 夾註插入 text（供材料／txt 產生器用）。"""
    ents = seg_notes(book, key, seg)
    if not ents:
        return text
    return insert_notes(text, ents)
