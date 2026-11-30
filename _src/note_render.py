# -*- coding: utf-8 -*-
"""補註區塊輸出：把「有標示位置的」補註標出位置（引號內詞句），沒有就照原文顯示。

規則：
- note 內以「1. 」「2. 」分項；每項若前面（前 25 字內）有「…」或『…』，視為該項標示的位置
  （如「背請戒」「知鐘」），輸出成「補註：1. 對「背請戒」：…」；沒有引號就不加。
- 沒有分項的單段，同樣規則處理。
- 輸出只保留純文字與 <br>（不用其他 HTML），方便 Word 匯出沿用。
"""
import html
import re

_QUOTE = re.compile(r'[「『]([^」』]{1,40})[」』]')
_NUM = re.compile(r'(?m)^\s*(\d+)[.、]\s*')
_SPLIT = re.compile(r'(?m)(?=^\s*\d+[.、]\s*)')


def _plain(s):
    s = html.escape(s or '', quote=False)
    return s.replace('\n', '<br>')


def note_html(note):
    note = (note or '').strip()
    if not note:
        return ''
    chunks = [c.strip() for c in _SPLIT.split(note) if c.strip()]
    out = []
    for c in chunks:
        m = _NUM.match(c)
        num = m.group(1) if m else ''
        body = c[m.end():] if m else c
        q = _QUOTE.search(body)
        anchor = q.group(1) if (q and q.start() <= 25) else ''
        head = '補註'
        if num:
            head += ' ' + num
        if anchor:
            head += '・對「%s」' % anchor
        out.append(head + '：' + _plain(body))
    return '<div class="note">%s</div>' % '<br>'.join(out)
