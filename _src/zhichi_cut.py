# -*- coding: utf-8 -*-
"""把「han 索引切點」轉成字元位置：標點歸屬修正（開引號/括號/數字符號歸下一段）。"""

OPEN = '「『（《【〔〈“‘'


def boundary_pos(source, k, pos):
    n = len(pos)
    if k <= 0:
        return 0
    if k >= n:
        return len(source)
    s = pos[k]
    while s > 0:
        ch = source[s - 1]
        if ch in OPEN or ch.isspace() or ch.isdigit():
            s -= 1
        else:
            break
    return s


def cut_source(source, k1, k2):
    pos = [i for i, ch in enumerate(source) if '\u4e00' <= ch <= '\u9fff']
    s = boundary_pos(source, k1, pos)
    e = boundary_pos(source, k2, pos)
    return source[s:e]
