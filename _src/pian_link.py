# -*- coding: utf-8 -*-
"""篇→卷下載連結的共用邏輯（下載頁與篇頁產生器共用，避免兩邊算法漂移）。"""
import io
import json
import os
import re

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOCS = os.path.join(B, 'docs')
MAP = os.path.join(DOCS, 'pian_volume_map.json')

SLUG2BK = {
    'xingshichao': '行事鈔', 'jieshu': '戒本疏', 'yeshu': '業疏',
    'nicao': '尼鈔', 'yichao': '義鈔', 'zhichi': '資持記', 'hebian': '合編',
}


def vol_anchor(bk, vol):
    """卷下載行的穩定錨點 id，與 build_download_page.vol_anchor 完全一致。"""
    return 'dl-' + re.sub(r'[^0-9A-Za-z\u4e00-\u9fff]+', '-', bk + '-' + vol).strip('-')


def load_map():
    if os.path.isfile(MAP):
        return json.load(io.open(MAP, encoding='utf-8'))
    return {}


def find(book, label):
    """依 (book slug, 章節 label) 找篇的卷清單。"""
    pmap = load_map()
    for it in pmap.get(book, []):
        if it['label'] == label:
            return it.get('vols') or []
    return []


def download_button(book, label, prefix='../'):
    """篇頁「下載本篇」按鈕 HTML；跨卷篇列多個卷連結。"""
    vols = find(book, label)
    if not vols:
        return ''
    bk = SLUG2BK.get(book, book)
    links = []
    for v in vols:
        links.append('<a href="%sdownload.html#%s">%s</a>'
                     % (prefix, vol_anchor(bk, v), v))
    return ('<p class="pian-dl">⬇ 下載本篇：<span class="pian-dl-vol">%s</span></p>'
            % '　'.join(links))
