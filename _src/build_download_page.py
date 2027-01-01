# -*- coding: utf-8 -*-
"""產生「下載」頁：把六部白話對照本（單欄／雙欄、DOCX／PDF）整理成表，
並附《量處輕重儀》線上閱讀入口（該書只進網站，不出 Word／PDF）。

流程：
  1. 掃 白話對照本/標楷_{單欄,雙欄}_{DOCX,PDF}/
  2. 複製到 docs/download/（若檔案已存在且大小相同就跳過）
  3. 產生 docs/download.html

執行：python -X utf8 _src/build_download_page.py
"""
import glob
import html
import io
import json
import os
import re
import shutil
import urllib.parse

import site_assets as SA

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOCS = os.path.join(B, 'docs')
DL = os.path.join(DOCS, 'download')
SRC = {
    ('單欄', 'DOCX'): os.path.join(B, '白話對照本', '標楷_單欄_DOCX'),
    ('單欄', 'PDF'): os.path.join(B, '白話對照本', '標楷_單欄_PDF'),
    ('雙欄', 'DOCX'): os.path.join(B, '白話對照本', '標楷_雙欄_DOCX'),
    ('雙欄', 'PDF'): os.path.join(B, '白話對照本', '標楷_雙欄_PDF'),
}
# 行事鈔／資持記單本已停止出書，下載頁列四書＋合編＋備覽（六部 Word／PDF）
BOOK_ORDER = ['戒本疏', '業疏', '尼鈔', '義鈔', '合編', '備覽']
BOOK_LABEL = {
    '戒本疏': SA.BOOK_TITLES['jieshu'],
    '業疏': SA.BOOK_TITLES['yeshu'],
    '尼鈔': SA.BOOK_TITLES['nicao'],
    '義鈔': SA.BOOK_TITLES['yichao'],
    '合編': '四分律行事鈔資持記・句級合編',
    '備覽': SA.BOOK_TITLES['beilan'],
}
# 只進網站、無 Word／PDF 資產的書：仍列入「按篇找」，直接連網站篇頁
WEBSITE_ONLY = ['t1895']


def book_of(fn):
    if '合編' in fn:
        return '合編'
    if '備覽' in fn:
        return '備覽'
    for k in ['戒本疏', '業疏', '尼鈔', '義鈔']:
        if k in fn:
            return k
    return '其他'


def vol_of(fn):
    m = re.search(r'_(卷[^_]+)_白話對照本', fn)
    return m.group(1) if m else ''


SLUG2BOOK = {'xingshichao': '行事鈔', 'jieshu': '戒本疏', 'yeshu': '業疏',
             'nicao': '尼鈔', 'yichao': '義鈔', 'zhichi': '資持記', 'hebian': '合編',
             'beilan': '備覽', 't1895': '量處輕重儀'}
SLUG2VOL = {'quanshu': '全書', 'shang': '卷上', 'zhong': '卷中', 'xia': '卷下', 'shou': '卷首',
            '01': '卷一', '02': '卷二', '03': '卷三', '04': '卷四',
            '05': '卷五', '06': '卷六',
            'shang-1': '卷上之一', 'shang-2': '卷上之二', 'shang-3': '卷上之三', 'shang-4': '卷上之四',
            'zhong-1': '卷中之一', 'zhong-2': '卷中之二', 'zhong-3': '卷中之三', 'zhong-4': '卷中之四',
            'xia-1': '卷下之一', 'xia-2': '卷下之二', 'xia-3': '卷下之三', 'xia-4': '卷下之四'}


def split_asset(asset, fallback_name=''):
    """xingshichao-shang-single.pdf → ('行事鈔','卷上')；hebian-shang-1-single.pdf → ('合編','卷上之一')"""
    parts = (asset or '').rsplit('.', 1)[0].split('-')
    bk = SLUG2BOOK.get(parts[0]) if parts else None
    if parts and parts[0] == 'hebian' and len(parts) > 2:
        vol = SLUG2VOL.get(parts[1] + '-' + parts[2])
    else:
        vol = SLUG2VOL.get(parts[1]) if len(parts) > 1 else None
    if not bk or not vol:
        f = fallback_name
        bk = bk or book_of(f)
        vol = vol or vol_of(f)
    return bk, vol



def load_manifest():
    p = os.path.join(DOCS, 'download_manifest.json')
    if os.path.exists(p):
        return json.load(io.open(p, encoding='utf-8'))
    return None


def load_pian_map():
    """篇→卷映射（build_pian_volume_map.py 產生）。"""
    p = os.path.join(DOCS, 'pian_volume_map.json')
    if os.path.exists(p):
        return json.load(io.open(p, encoding='utf-8'))
    return {}


def load_photo_index():
    """影印版索引（冊數、最大頁數），由 export_photocopy_books.py 產生。"""
    p = os.path.join(B, '白話對照本', '影印版_index.json')
    if os.path.exists(p):
        return json.load(io.open(p, encoding='utf-8'))
    return {}


def vol_anchor(bk, vol):
    """卷下載行的穩定錨點 id，與篇頁「下載本篇」共用。"""
    return 'dl-' + re.sub(r'[^0-9A-Za-z\u4e00-\u9fff]+', '-', bk + '-' + vol).strip('-')


_CN_NUM = {'一': 1, '二': 2, '三': 3, '四': 4, '五': 5,
           '六': 6, '七': 7, '八': 8, '九': 9, '十': 10}
_UPDOWN = {'上': 0, '中': 1, '下': 2}


def volkey(v):
    """卷序：卷首 → 上/中/下（含之N）→ 一～十（含之N）。

    不可直接用字串排序：Unicode 碼位「下(U+4E0B) < 中(U+4E2D)」、
    「三(U+4E09) < 二(U+4E8C)」，會把卷下排在卷中前、卷三排在卷二前。
    """
    v = v or ''
    if v == '卷首':
        return (0, 0, 0, 0)
    m = re.search(r'卷([上中下])(?:之([一二三四五六七八九十]))?', v)
    if m:
        return (1, _UPDOWN[m.group(1)],
                _CN_NUM.get(m.group(2), 0) if m.group(2) else 0, 0)
    m = re.search(r'卷([一二三四五六七八九十])(?:之([一二三四五六七八九十]))?', v)
    if m:
        return (2, _CN_NUM.get(m.group(1), 99),
                _CN_NUM.get(m.group(2), 0) if m.group(2) else 0, 0)
    return (3, 0, 0, v)


# 偵測要先認合編、資持記（「資持記」檔名也含「行事鈔」）
FILE_BOOK_DETECT = ['備覽', '合編', '資持記', '行事鈔', '戒本疏', '業疏', '尼鈔', '義鈔']
FILE_BOOK_ORDER = ['行事鈔', '資持記', '合編', '戒本疏', '業疏', '尼鈔', '義鈔', '備覽', '其他']


def filekey(fn):
    """輸出檔名排序：依書→卷（上中下／一～十）→單雙欄→DOCX/PDF。"""
    fn = os.path.basename(fn or '')
    bk = next((k for k in FILE_BOOK_DETECT if k in fn), '其他')
    layout = '單欄' if '單欄' in fn else ('雙欄' if '雙欄' in fn else '')
    kind = 'DOCX' if fn.lower().endswith('.docx') else (
        'PDF' if fn.lower().endswith('.pdf') else '')
    return (FILE_BOOK_ORDER.index(bk), volkey(vol_of(fn)),
            layout, kind, fn)


# 「按篇找」額外檢索詞：常見簡稱、別名與書名異體，與 data-k 一併比對
EXTRA_K = {
    'jieshu': '戒疏 戒本疏行宗記',
    'yeshu': '業疏 羯磨疏 濟緣記',
    'nicao': '尼鈔 比丘尼鈔',
    'yichao': '義鈔 拾毗尼義鈔 拾毘尼義鈔',
    'hebian': '鈔記 行事鈔 資持記 句級合編',
    'beilan': '備覽略編',
    't1895': '輕重儀',
}


def pian_find_html(pmap, groups=None):
    """「按篇找」：預設只佔一行（搜尋框＋書籤），有輸入或選書才展開結果，不浪費版面。"""
    if not pmap:
        return ''
    slug_of_bk = {v: k for k, v in SLUG2BOOK.items()}
    order = [slug_of_bk[bk] for bk in BOOK_ORDER if slug_of_bk.get(bk) in pmap]
    order += [s for s in WEBSITE_ONLY if s in pmap]
    tabs = ['<button type="button" class="pf-tab is-on" data-book="all">全部</button>']
    rows = []
    covered = set()
    total = 0
    for slug in order:
        items = pmap.get(slug) or []
        if not items:
            continue
        bk = SLUG2BOOK.get(slug, slug)
        short = SA.BOOK_SHORTS.get(slug, bk)  # 與 nav.js 簡稱同源
        title = BOOK_LABEL.get(bk, SA.BOOK_TITLES.get(slug, bk))
        tabs.append('<button type="button" class="pf-tab" data-book="%s">%s</button>'
                    % (slug, html.escape(short)))
        online = slug in WEBSITE_ONLY
        extra_k = EXTRA_K.get(slug, '')
        for it in items:
            label = it['label']
            vols = it.get('vols') or []
            if not online and not vols:
                continue
            total += 1
            vtags = ('' if online else
                     ''.join('<span class="pf-vol">%s</span>' % html.escape(v) for v in vols))
            if online:
                vtags = '<span class="pf-vol pf-online">線上</span>'
                href = slug + '/' + it['stem'] + '.html'
                key = ' '.join([label, bk, title, short, extra_k, '線上'])
            else:
                anchor = vol_anchor(bk, vols[0])
                covered.add(anchor)
                href = '#' + anchor
                key = ' '.join([label, ' '.join(vols), bk, short, title, extra_k])
            rows.append(
                '<a class="pf-row" href="%s" data-book="%s" data-k="%s">'
                '<span class="pf-b">%s</span><span class="pf-name">%s</span>'
                '<span class="pf-dots"></span>%s</a>'
                % (html.escape(href, quote=True), slug, html.escape(key, quote=True),
                   html.escape(short), html.escape(label), vtags))
    #  downloads 表格有、但沒有任何篇映射到的獨立卷（如《戒本疏》卷首）：補卷級檢索項
    for slug in order:
        if slug in WEBSITE_ONLY:
            continue
        bk = SLUG2BOOK.get(slug, slug)
        short = SA.BOOK_SHORTS.get(slug, bk)
        title = BOOK_LABEL.get(bk, SA.BOOK_TITLES.get(slug, bk))
        extra_k = EXTRA_K.get(slug, '')
        for vol in sorted((groups or {}).get(bk, {}), key=volkey):
            anchor = vol_anchor(bk, vol)
            if anchor in covered:
                continue
            covered.add(anchor)
            key = ' '.join([vol, bk, short, title, extra_k])
            rows.append(
                '<a class="pf-row" href="#%s" data-book="%s" data-k="%s">'
                '<span class="pf-b">%s</span><span class="pf-name">%s（整卷）</span>'
                '<span class="pf-dots"></span><span class="pf-vol">%s</span></a>'
                % (html.escape(anchor, quote=True), slug, html.escape(key, quote=True),
                   html.escape(short), html.escape(vol), html.escape(vol)))
    if not rows:
        return ''
    script = """<script>
(function () {
  var sec = document.getElementById('pianfind');
  if (!sec) return;
  var q = document.getElementById('pf-q');
  var res = document.getElementById('pf-res');
  var cnt = document.getElementById('pf-n');
  var empty = document.getElementById('pf-empty');
  var tabs = [].slice.call(sec.querySelectorAll('.pf-tab'));
  var rows = [].slice.call(sec.querySelectorAll('.pf-row'));
  var cur = 'all';
  function norm(s) { return (s || '').replace(/\\s+/g, '').toLowerCase().replace(/毘/g, '毗'); }
  function apply() {
    var terms = (q ? q.value : '').trim().split(/\\s+/).filter(Boolean).map(norm);
    var show = !!(terms.length || cur !== 'all');
    var n = 0;
    rows.forEach(function (r) {
      var hay = norm(r.getAttribute('data-k'));
      var ok = (cur === 'all' || r.getAttribute('data-book') === cur) &&
               terms.every(function (t) { return hay.indexOf(t) >= 0; });
      r.hidden = !ok;
      if (ok) n++;
    });
    if (res) res.hidden = !show;
    if (cnt) cnt.textContent = n;
    if (empty) empty.hidden = !(show && n === 0);
  }
  if (q) q.addEventListener('input', apply);
  tabs.forEach(function (t) {
    t.addEventListener('click', function () {
      cur = t.getAttribute('data-book');
      tabs.forEach(function (x) { x.classList.toggle('is-on', x === t); });
      apply();
    });
  });
})();
</script>"""
    return '\n'.join([
        '<section class="dl-pianfind" id="pianfind">',
        '<div class="pf-bar"><h2>按篇找</h2>'
        '<input class="pf-q" id="pf-q" type="search" '
        'placeholder="輸入篇名，例如：捨墮、隨戒釋相、卷三…" '
        'aria-label="搜尋篇名" autocomplete="off">'
        '<div class="pf-tabs" role="group" aria-label="依書篩選">%s</div></div>'
        % ''.join(tabs),
        '<div class="pf-res" id="pf-res" hidden>'
        '<div class="pf-res-head">符合 <b id="pf-n">0</b> 篇，點篇名前往線上閱讀或跳到該卷下載列：</div>'
        '<div class="pf-rows">%s</div></div>' % ''.join(rows),
        '<p class="pf-empty" id="pf-empty" hidden>找不到符合的篇名，請換個關鍵字。</p>',
        script,
        '</section>',
    ])


def offline_inline_html(man, zips):
    """網站離線版：與頁標題同一行、靠右的兩個小按鈕（單一 HTML／ZIP）。"""
    offline = next((f for f in man.get('files', []) if f.get('kind') == 'offline'), None)
    z = zips.get('南山律典網站離線版')
    if not offline and not z:
        return ''
    out = ['<span class="dl-oi"><span class="dl-oi-k">網站離線版</span>']
    if offline:
        out.append(
            '<a class="dl-zip dl-oi-html" href="%s" title="%s">'
            '<span class="dl-k">單一 HTML</span>'
            '<span class="dl-s">%s</span></a>'
            % (offline['url'], html.escape(offline['name'], quote=True),
               fmt_size(offline['size'])))
    if z:
        url, sz = z
        out.append(
            '<a class="dl-zip" href="%s" title="南山律典網站離線版.zip">'
            '<span class="dl-k">ZIP</span><span class="dl-s">%s</span></a>'
            % (url, fmt_size(sz)))
    out.append('</span>')
    return ''.join(out)


def main():
    man = load_manifest()
    if man:
        build_from_manifest(man)
        return
    print('尚無 download_manifest.json：請先跑 make_release.py 上傳到 Releases，'
          '本頁暫不產生（避免把 148 MB 檔案塞進 repo）。')
    return
    os.makedirs(DL, exist_ok=True)
    rows = {}   # (book, vol) -> {('單欄','DOCX'): filename, ...}
    copied = 0
    for key, d in SRC.items():
        if not os.path.isdir(d):
            continue
        for p in glob.glob(os.path.join(d, '*')):
            fn = os.path.basename(p)
            if not (fn.endswith('.docx') or fn.endswith('.pdf')):
                continue
            dst = os.path.join(DL, fn)
            if not (os.path.exists(dst) and os.path.getsize(dst) == os.path.getsize(p)):
                shutil.copyfile(p, dst)
                copied += 1
            rows.setdefault((book_of(fn), vol_of(fn)), {})[key] = (fn, os.path.getsize(p))

    groups = {}
    for (bk, vol), m in rows.items():
        groups.setdefault(bk, {})[vol] = m

    L = ['<h1>下載・六書白話對照本</h1>',
         '<p class="byline">標楷體 14pt、緊湊排版。單欄適合手機與平板閱讀，雙欄適合列印與對讀。'
         'DOCX 可再自行編輯；PDF 為排版完成版。</p>',
         '<p class="dl-note">檔案較大（PDF 每卷 2–4 MB），建議按需要下載單卷。</p>']

    for bk in BOOK_ORDER:
        if bk not in groups:
            continue
        L.append('<h2 class="sec" id="%s">%s</h2>' % (bk, BOOK_LABEL.get(bk, bk)))
        L.append('<table class="dl-table"><thead><tr>'
                 '<th>卷</th><th>單欄 DOCX</th><th>單欄 PDF</th><th>雙欄 DOCX</th><th>雙欄 PDF</th>'
                 '</tr></thead><tbody>')
        for vol, m in sorted(groups[bk].items(), key=lambda kv: volkey(kv[0])):
            cells = []
            for key in [('單欄', 'DOCX'), ('單欄', 'PDF'), ('雙欄', 'DOCX'), ('雙欄', 'PDF')]:
                item = m.get(key)
                if item:
                    fn, sz = item
                    cells.append('<a class="dl" href="download/%s" download>%s</a>'
                                 % (urllib.parse.quote(fn), fmt_size(sz)))
                else:
                    cells.append('—')
            L.append('<tr><td class="dl-vol">%s</td>%s</tr>'
                     % (vol or '全書', ''.join('<td>%s</td>' % c for c in cells)))
        L.append('</tbody></table>')

    tot = sum(os.path.getsize(os.path.join(DL, f)) for f in os.listdir(DL)) if os.path.isdir(DL) else 0
    L.append('<p class="dl-note">共 %d 個檔案、%s。全部下載請用右上「全選」或逐卷點選。</p>'
             % (len(os.listdir(DL)) if os.path.isdir(DL) else 0, fmt_size(tot)))

    out_html = SA.page('下載・六書白話對照本｜南山律典', '\n'.join(L), prefix='',
                       book_label='下載', book_short='下載',
                       description='六書白話對照本 Word 與 PDF 下載（單欄／雙欄）。')
    io.open(os.path.join(DOCS, 'download.html'), 'w', encoding='utf-8', newline='\n').write(out_html)
    print('複製 %d 檔，共 %s → docs/download/ 及 download.html' % (copied, fmt_size(tot)))


def build_from_manifest(man):
    rows = {}
    for f in man.get('files', []):
        if f.get('kind') == 'zip':
            continue
        fn = f['name']
        bk, vol = split_asset(f.get('asset', ''), fn)
        rows.setdefault((bk, vol), {})[(f['layout'], f['kind'].upper())] = (fn, f['size'], f['url'])

    groups = {}
    for (bk, vol), m in rows.items():
        groups.setdefault(bk, {})[vol] = m

    def chip(m, layout, kind):
        item = m.get((layout, kind))
        if not item:
            return '<span class="dl-na">—</span>'
        fn, sz, url = item
        return ('<a class="dl" href="%s" title="%s"><span class="dl-k">%s</span>'
                '<span class="dl-s">%s</span></a>'
                % (url, fn, kind, fmt_size(sz)))

    def cells(m):
        return ('<td class="dl-cell">%s%s</td><td class="dl-cell">%s%s</td>'
                % (chip(m, '單欄', 'DOCX'), chip(m, '單欄', 'PDF'),
                   chip(m, '雙欄', 'DOCX'), chip(m, '雙欄', 'PDF')))

    # ZIP 打包：一併放進大標題與各書卡標題列
    zips = {}
    for f in man.get('files', []):
        if f.get('kind') == 'zip':
            label = f['name'].replace('白話對照本_', '').replace('.zip', '')
            zips[label] = (f['url'], f['size'])

    def zip_chip(label, extra=''):
        item = zips.get(label)
        if not item:
            return ''
        url, sz = item
        return ('<a class="dl-zip%s" href="%s" title="%s ZIP"><span class="dl-k">ZIP</span>'
                '<span class="dl-s">%s</span></a>' % (extra, url, label, fmt_size(sz)))

    L = ['<div class="dl-title-row"><h1>下載・白話對照本</h1>'
         + zip_chip('全部', ' dl-zip-all') + offline_inline_html(man, zips) + '</div>',
         '<p class="dl-note">六部白話對照本，標楷體 14pt。單欄適合手機與平板，雙欄適合列印與對讀；'
         'DOCX 可自行編輯，PDF 為排版完成版。檔案存放於 GitHub Releases。'
         '《%s》只進網站，不提供 Word／PDF：<a href="t1895/index.html">線上閱讀</a>。<br>'
         '發行標籤：<b>%s</b>　定稿 commit <code>%s</code>　清單更新 %s（與發行時間可能不同）　'
         '<a href="%s" target="_blank" rel="noopener">在 GitHub 檢視此版本</a></p>'
         % (SA.BOOK_TITLES['t1895'], man.get('tag', ''), man.get('commit', ''),
            man.get('generated', ''), man.get('release_url', '#'))]

    # 按篇找：篇名 → 卷下載列錨點（解決「不知道第N篇在哪一卷」）
    L.append(pian_find_html(load_pian_map(), groups))

    # 黑白影印版：每冊 ≤400 頁、封面首頁、雙面裝訂邊
    pc_idx = load_photo_index()
    if pc_idx.get('items'):
        pc_links = []
        for label, key in [('全部', '影印版_全部')] + [
            (bk, '影印版_' + zlab) for bk, zlab in [
                ('戒疏', '戒疏'), ('業疏', '業疏'),
                ('尼鈔', '尼鈔'), ('義鈔', '義鈔'), ('合編', '合編本')]]:
            it = zips.get(key)
            if it:
                pc_links.append(
                    '<a class="dl-zip" href="%s" title="%s ZIP"><span class="dl-k">%s</span>'
                    '<span class="dl-s">%s</span></a>'
                    % (it[0], key, label, fmt_size(it[1])))
        if pc_links:
            L.append('<section class="dl-photo">'
                     '<div class="dl-head"><h2>黑白影印版</h2>'
                     '<span class="dl-meta">%d 冊・最多 %d 頁</span></div>'
                     '<p class="dl-note">篇章重新分配，每冊內文不超過 400 頁；封面＋目錄與內文各為獨立'
                     ' DOCX／PDF，便於分開印製；黑白印刷、雙面裝訂邊（奇頁左／偶頁右）。</p>'
                     '<div class="dl-photo-links">%s</div></section>'
                     % (len(pc_idx['items']),
                        max([x['pages'] for x in pc_idx['items']] or [0]),
                        ''.join(pc_links)))

    # ZIP 打包：一併放進大標題與各書卡標題列
    def card(bk, vols):
        L.append('<section class="dl-book">')
        zlab = '合編本' if bk == '合編' else ('戒疏' if bk == '戒本疏' else bk)
        L.append('<div class="dl-head"><h2>%s</h2><span class="dl-meta">共 %d 卷</span>%s</div>'
                 % (BOOK_LABEL.get(bk, bk), len(vols), zip_chip(zlab)))
        L.append('<div class="dl-tablewrap"><table class="dl-table"><thead><tr><th>卷</th>'
                 '<th>單欄</th><th>雙欄</th></tr></thead><tbody>')
        for vol, m in vols:
            anchor = vol_anchor(bk, vol)
            L.append('<tr id="%s"><td class="dl-vol">%s</td>%s</tr>'
                     % (anchor, vol or '全書', cells(m)))
        L.append('</tbody></table></div></section>')

    # 左右兩欄依卡片高度（標題＋表頭＋卷列）平衡：
    # 左欄 合編(12卷)＋戒疏(5卷) ≈ 右欄 業疏(4)＋尼鈔(3)＋義鈔(2)＋備覽(1)，兩欄高度近乎齊平
    left = ['合編', '戒本疏']
    right = ['業疏', '尼鈔', '義鈔', '備覽']
    extra = [bk for bk in BOOK_ORDER if bk in groups and bk not in left + right]
    left += extra
    L.append('<div class="dl-cols">')
    for col in (left, right):
        L.append('<div class="dl-col">')
        for bk in col:
            if bk not in groups:
                continue
            card(bk, sorted(groups[bk].items(), key=lambda kv: volkey(kv[0])))
        L.append('</div>')
    L.append('</div>')

    # 只進網站的書：沒有 Word／PDF 檔，仍以書卡形式給出線上入口，避免誤以為漏書
    for slug in WEBSITE_ONLY:
        L.append('<section class="dl-book dl-online-only"><div class="dl-head">'
                 '<h2>%s</h2><span class="dl-meta">僅網站線上</span></div>'
                 '<p class="dl-note">此書不入 Word／PDF 與黑白影印版，'
                 '<a href="%s/index.html">前往線上閱讀 →</a></p></section>'
                 % (html.escape(SA.BOOK_TITLES.get(slug, slug)), slug))

    # 統計只算 Word／PDF，網站離線版與 ZIP 另行列出（過往誤把 offline 計入 Word／PDF）
    docs_files = [f for f in man.get('files', []) if f.get('kind') in ('docx', 'pdf')]
    tot = sum(f['size'] for f in docs_files)
    offline_files = [f for f in man.get('files', []) if f.get('kind') == 'offline']
    off_note = ('；另有 %d 個網站離線版（%s）'
                % (len(offline_files), fmt_size(sum(f['size'] for f in offline_files)))
                if offline_files else '')
    L.append('<p class="dl-note">共 %d 個 Word／PDF、%s；另有 %d 個 ZIP 打包檔%s。'
             '下載位置為 GitHub Releases 資產。</p>'
             % (len(docs_files), fmt_size(tot), len(zips), off_note))
    out_html = SA.page('下載・白話對照本｜南山律典', '\n'.join(L), prefix='',
                       book_label='下載', book_short='下載', body_class='page-download',
                       description='六部白話對照本 Word 與 PDF 下載（單欄／雙欄、單本／全部打包），'
                                   '以及《量處輕重儀》線上閱讀入口。')
    io.open(os.path.join(DOCS, 'download.html'), 'w', encoding='utf-8', newline='\n').write(out_html)
    print('由 manifest 產生下載頁：%s，%d 檔' % (man.get('tag'), len(man.get('files', []))))


def fmt_size(n):
    if n >= 1048576:
        return '%.1f MB' % (n / 1048576)
    return '%.0f KB' % (n / 1024)


if __name__ == '__main__':
    main()
