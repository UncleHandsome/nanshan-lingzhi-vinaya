# -*- coding: utf-8 -*-
"""重建不屬於六書／合編的靜態頁，並同步共用資源。

涵蓋：
* docs/index.html        目錄（由 nav.json 產生書卡，書名與 h1／nav 同源）
* docs/search.html       全文搜尋（七書全部納入、錯誤 role=alert）
* docs/appendix.html     附錄（只重包頁殼，表格補 caption／scope）
* docs/style.css、nav.js、search.js 由 _src 複製

用法：
    python -X utf8 _src/render_static.py
"""
import html
import io
import json
import os
import re
import shutil

import site_assets as SA

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = os.path.join(B, 'docs')
SRC = os.path.join(B, '_src')

# 書名／作者／順序一律取自 books.json（經 site_assets 載入）
BOOKS = [(k, SA.BOOK_TITLES[k], SA.BOOK_AUTHORS[k]) for k in SA.BOOK_ORDER if k in SA.BOOKS]
TITLES = SA.BOOK_TITLES
AUTHORS = SA.BOOK_AUTHORS


def rd(p):
    return io.open(p, encoding='utf-8').read()


def wr(p, s):
    io.open(p, 'w', encoding='utf-8', newline='\n').write(s)


def load_nav():
    return json.load(io.open(os.path.join(SITE, 'nav.json'), encoding='utf-8'))


def main_body(path):
    t = rd(path)
    m = re.search(r'<main\b[^>]*>(.*)</main>', t, re.S)
    if not m:
        raise SystemExit('找不到 <main>：' + path)
    body = m.group(1)
    body = re.sub(r'<nav class="pager".*?</nav>', '', body, flags=re.S)
    body = re.sub(r'<footer class="sitefoot">.*?</footer>', '', body, flags=re.S)
    return t, body


# ── 目錄 ────────────────────────────────────────────────────
def build_index(nav):
    parts = [
        '<section class="homehero">',
        '<div class="homehero-head">',
        '<h1>南山律典<span class="hh-sep">・</span>白話對照</h1>',
        '<p class="homehero-sub">南山律典（行事鈔資持記、戒疏、羯磨疏濟緣記、尼鈔、義鈔、在家備覽略編、量處輕重儀）的白話對照本，逐段原文與白話並列；'
        '原文採 CBETA 電子佛典（大正藏／卍續藏）。</p>',
        '</div>',
        '<div class="homehero-bar">',
        '<form class="homefind" action="search.html" method="get" role="search">'
        '<input type="search" name="q" placeholder="搜尋全站：羯磨、波羅夷、安居…" '
        'aria-label="全文搜尋">'
        '<button type="submit">全文搜尋</button></form>',
        '<a class="hero-btn primary" href="download.html">⬇ 下載 Word／PDF</a>',
        '<a class="hero-btn" href="appendix.html">附錄</a>',
        '<a class="hero-btn" href="prompt.html">提示詞</a>',
        '<span class="homehero-hint">站內全文 <code>Ctrl/⌘ K</code>；瀏覽器尋找 '
        '<code>Ctrl/⌘ F</code></span>',
        '</div>',
        '</section>',
        '<div class="ui-resume" id="ui-resume" hidden></div>',
    ]
    by_out = {}
    for b in nav.get('books', []):
        out, title = b.get('out'), b.get('title') or TITLES.get(b.get('out'), '')
        chs = b.get('chapters') or []
        vols = [v.get('v') for v in b.get('vols', []) if v.get('v')]
        if not out or not (chs or vols):
            continue
        author = AUTHORS.get(out, '')
        if chs:
            links = ''.join('<a href="%s/%s.html">%s</a>'
                            % (out, c[2], html.escape(c[1])) for c in chs)
            nunit = '%d 章節' % len(chs)
        else:
            links = ''.join('<a href="%s/%s.html">%s</a>'
                            % (out, v, html.escape(v)) for v in vols)
            nunit = '%d 卷' % len(vols)
        by = (html.escape(author) + '　·　' if author else '') + nunit
        # 書卡特設連結（如各科判 kepan.html）：由 nav.json specials 單一來源驅動，
        # 與 cardmeta 並列在 cardhead（不放進 <summary>，避免按鈕角色內嵌連結）
        specials = ''.join(
            '<a class="card-special" href="%s/%s.html" title="%s">%s ↗</a>'
            % (out, sp[1], html.escape(sp[0]), html.escape(sp[0]))
            for sp in (nav.get('specials') or {}).get(out, []) if len(sp) >= 2)
        by_out[out] = ('<section class="card">'
                       '<div class="cardhead"><h2><a href="%s/index.html">%s</a></h2>'
                       '<span class="cardmeta">%s</span>%s</div>'
                       '<details class="homechaps"><summary>章節（%d）</summary>'
                       '<div class="grp">%s</div></details></section>'
                       % (out, html.escape(title), by, specials,
                          len(chs) if chs else len(vols), links))
    left = ''.join(by_out[x] for x in ('hebian', 'jieshu', 'yeshu') if x in by_out)
    right = ''.join(by_out[x] for x in ('nicao', 'yichao', 'beilan', 't1895') if x in by_out)
    parts.append('<div class="home-grid"><div class="home-col">%s</div>'
                 '<div class="home-col">%s</div></div>' % (left, right))
    return SA.page('目錄', ''.join(parts), body_class='page-home',
                   book_short='目錄', book_label='南山律典・白話對照',
                   description='南山律典白話對照：行事鈔資持記、戒疏、羯磨疏濟緣記、尼鈔、義鈔、在家備覽略編、量處輕重儀。')


# ── 搜尋 ────────────────────────────────────────────────────
def build_search(nav):
    opts = ''.join('<option value="%s">%s</option>'
                   % (html.escape(b.get('out', '')), html.escape(b.get('title', '')))
                   for b in nav.get('books', []))
    body = ('<h1>全文搜尋</h1>'
            '<p class="byline">站內全文：<code>Ctrl/⌘ K</code>；瀏覽器尋找仍用 '
            '<code>Ctrl/⌘ F</code>。可用 ↑↓ 選擇結果、Enter 開啟。</p>'
            '<p class="hint searchnav">全站：<a href="index.html">目錄</a> · '
            '<a href="appendix.html">附錄</a> · '
            '<a href="download.html">下載</a> · '
            '<a href="prompt.html">提示詞</a></p>'
            '<div class="searchbar">'
            '<input id="q" type="search" placeholder="輸入關鍵字，例如：羯磨、波羅夷、安居" '
            'autocomplete="off" autofocus aria-label="全文搜尋">'
            '<select id="bookfilter" aria-label="限定書籍"><option value="">全部書籍</option>'
            + opts + '</select>'
            '<select id="fieldfilter" aria-label="限定欄位">'
            '<option value="">原文與白話</option>'
            '<option value="o">只搜原文</option>'
            '<option value="t">只搜白話</option>'
            '</select>'
            '<select id="labelfilter" aria-label="限定段別">'
            '<option value="">全部段別</option>'
            '<option value="s">疏文</option>'
            '<option value="j">記文</option>'
            '<option value="c">鈔文</option>'
            '<option value="lv">律文</option>'
            '<option value="z">註文</option>'
            '<option value="x">序文</option>'
            '<option value="jm">羯磨文</option>'
            '</select></div>'
            '<p class="byline" id="count"></p>'
            '<p id="searchstatus" class="sr-only" role="status" aria-live="polite"></p>'
            '<div id="searcherror" role="alert" hidden></div>'
            '<div id="quickhits" hidden></div>'
            '<div id="hits"></div>')
    return SA.page('搜尋', body, extra_scripts=['search/manifest.js', 'search.js'],
                   book_short='全文搜尋', book_label='全站全文搜尋',
                   body_class='page-search',
                   description='全站全文搜尋：經文原文與白話逐段比對。')


# ── 附錄 ────────────────────────────────────────────────────
def add_table_a11y(body):
    """表格補 <caption>（取最近 h2／h3）與 <th scope="col">。"""
    out, last = [], 0
    h2 = h3 = ''
    for m in re.finditer(r'<h2\b[^>]*>(.*?)</h2>|<h3\b[^>]*>(.*?)</h3>|<table\b[^>]*>', body, re.S):
        tag = m.group(0)
        if tag.startswith('<h2'):
            h2 = re.sub(r'<[^>]+>', '', m.group(1)).strip()
            h3 = ''
            continue
        if tag.startswith('<h3'):
            h3 = re.sub(r'<[^>]+>', '', m.group(2)).strip()
            continue
        end = body.find('</table>', m.end())
        if end < 0:
            continue
        end += len('</table>')
        block = body[m.start():end]
        # 可重複執行：先移除舊 caption／scope 再補一次
        block = re.sub(r'<caption>.*?</caption>', '', block, flags=re.S)
        cap = '　'.join(x for x in (h2, h3) if x)
        block = re.sub(r'<table\b[^>]*>',
                       lambda mm: mm.group(0) + ('<caption>%s</caption>' % html.escape(cap) if cap else ''),
                       block, count=1)
        block = re.sub(r'\s+scope="col"', '', block)
        block = re.sub(r'<th(?=[\s>])', '<th scope="col"', block)
        # 3～4 欄表在手機需橫向捲動，包 .scroll（可重複執行不双层包裹）
        if '<div class="scroll">' not in body[max(0, m.start() - 24):m.start()]:
            block = '<div class="scroll">' + block + '</div>'
        out.append(body[last:m.start()])
        out.append(block)
        last = end
    out.append(body[last:])
    return ''.join(out)


def build_appendix():
    # 附錄內文以 _src/appendix_body.html 為唯一來源；docs/appendix.html 純為產出，禁止回讀手改
    path = os.path.join(SRC, 'appendix_body.html')
    body = rd(path).strip()
    body = add_table_a11y(body)
    return SA.page('附錄：名相、音注與度量衡', body,
                   book_short='附錄', book_label='附錄：名相、音注與度量衡',
                   description='南山律典白話對照本附錄：名相、音注與度量衡換算。')


# ── 共用資源 ────────────────────────────────────────────────
def copy_assets():
    for name in ('site.css', 'nav.js', 'search.js', 'ui.js'):
        dst = 'style.css' if name == 'site.css' else name
        shutil.copyfile(os.path.join(SRC, name), os.path.join(SITE, dst))
        print('copied %s -> %s' % (name, dst))
    # 附檔名 .txt 讓靜態伺服器以 text/plain 直接顯示，避免無副檔名 LICENSE 被觸發下載
    shutil.copyfile(os.path.join(B, 'LICENSE'), os.path.join(SITE, 'LICENSE.txt'))
    print('copied LICENSE -> LICENSE.txt')


def main():
    import sys
    nav = load_nav()
    wr(os.path.join(SITE, 'index.html'), build_index(nav))
    print('index.html')
    if '--index-only' in sys.argv:
        return
    wr(os.path.join(SITE, 'search.html'), build_search(nav))
    print('search.html')
    copy_assets()
    wr(os.path.join(SITE, 'appendix.html'), build_appendix())
    print('appendix.html')
    import render_prompt_page
    render_prompt_page.build()


if __name__ == '__main__':
    main()
