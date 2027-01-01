# -*- coding: utf-8 -*-
"""篇→卷下載連結的共用邏輯（下載頁與篇頁產生器共用，避免兩邊算法漂移）。"""
import html
import io
import json
import os
import re

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOCS = os.path.join(B, 'docs')
MAP = os.path.join(DOCS, 'pian_volume_map.json')
MANIFEST = os.path.join(DOCS, 'download_manifest.json')

SLUG2BK = {
    'xingshichao': '行事鈔', 'jieshu': '戒本疏', 'yeshu': '業疏',
    'nicao': '尼鈔', 'yichao': '義鈔', 'zhichi': '資持記', 'hebian': '合編',
    'beilan': '備覽', 't1895': '量處輕重儀',
}

# 四顆按鈕的固定順序與標籤：單欄 Word／單欄 PDF／雙欄 Word／雙欄 PDF
_BTNS = (('單欄', 'docx', 'Word'), ('單欄', 'pdf', 'PDF'),
         ('雙欄', 'docx', 'Word'), ('雙欄', 'pdf', 'PDF'))

_manifest_cache = None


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


def _file_index():
    """(bk, vol, layout, kind) → (url, size, filename)；由 download_manifest.json 建。"""
    global _manifest_cache
    if _manifest_cache is not None:
        return _manifest_cache
    idx = {}
    if os.path.isfile(MANIFEST):
        try:
            man = json.load(io.open(MANIFEST, encoding='utf-8'))
        except Exception:
            man = {}
        # 延遲匯入：沿用下載頁同一套 asset → (書, 卷) 解析，避免兩邊漂移
        import build_download_page as BDP
        for f in man.get('files', []):
            if f.get('kind') not in ('docx', 'pdf'):
                continue
            bk, vol = BDP.split_asset(f.get('asset', ''), f['name'])
            idx[(bk, vol, f.get('layout'), f['kind'])] = (
                f.get('url') or '', f.get('size') or 0, f['name'])
    _manifest_cache = idx
    return idx


def _fmt_size(n):
    if n >= 1048576:
        return '%.1f MB' % (n / 1048576)
    return '%.0f KB' % (n / 1024)


def download_button(book, label, prefix='../'):
    """篇頁右上「下載本篇」：四顆按鈕（單／雙欄 × Word／PDF），直接連 Release 檔。

    找不到 manifest（本機尚未同步）時退回連結到捲下載列錨點。
    """
    vols = find(book, label)
    if not vols:
        return ''
    bk = SLUG2BK.get(book, book)
    idx = _file_index()

    groups = []
    for v in vols:
        links = []
        for layout, kind, name in _BTNS:
            item = idx.get((bk, v, layout, kind))
            if not item:
                continue
            url, sz, fn = item
            tip = '%s %s：%s（%s）' % (layout, name, fn, _fmt_size(sz))
            links.append(
                '<a class="pian-dl-btn is-%s" href="%s" title="%s"'
                ' aria-label="%s %s %s">'
                '<span class="pl">%s</span><span class="pk">%s</span></a>'
                % (kind, html.escape(url, quote=True), html.escape(tip, quote=True),
                   html.escape(label), layout, name, layout, name))
        if len(links) == 4:
            if len(vols) > 1:
                groups.append('<span class="pian-dl-vol">%s</span>%s'
                              % (html.escape(v), ''.join(links)))
            else:
                groups.append(''.join(links))

    if not groups:
        # 退路：連到下載頁的卷錨點
        old = ['<a href="%sdownload.html#%s">%s</a>'
               % (prefix, vol_anchor(bk, v), html.escape(v)) for v in vols]
        return ('<div class="pian-dl"><span class="pian-dl-cap">下載本篇</span>'
                '<span class="pian-dl-vol">%s</span></div>' % '　'.join(old))

    return ('<div class="pian-dl" role="group" aria-label="下載本篇 Word／PDF">'
            '<span class="pian-dl-cap">下載本篇</span>%s</div>' % ''.join(groups))
