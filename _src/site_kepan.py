# -*- coding: utf-8 -*-
"""科判上線（義鈔／尼鈔共用）：逐科對位插入白話對照正文＋全科判總表。

輸入：
  定稿/<book>_kepan.json          X0746／X0723 科判全文樹（roots）
  定稿/<book>_kepan_align.json    align_kepan.py 的逐科對位結果
輸出：
  docs/<book>/pNNN.html           對應對照段前插入 <div class="kp-head"> 科名行（不增加 pair）
  docs/<book>/kepan.html          全科判總表，每條連到「原文｜白話」對應位置
  docs/<book>/index.html          全書篇目加科判入口
  docs/nav.json                   specials.<book> → 側欄與首頁書卡按鈕

必須在 site_chapters.py → align_kepan.py 之後、build_nav_data.py／validate_site.py 之前執行。
所有 HTML 由本腳本重建，不手改 docs/。
"""
import argparse
import html
import io
import json
import os
import re

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOCS = os.path.join(B, 'docs')
MAIN_OPEN = '<main id="main" tabindex="-1">'
MAIN_CLOSE = '</main>'
KP_ENTRY = '<p class="kp-entry">'
KP_HEAD = '<div class="kp-head'
KP_BOX = '<details class="kp-box">'

BOOKS = {
    'yichao': {'source': '宋·元照《四分律拾毗尼義鈔科》（CBETA X0746）',
               'author': '宋·元照', 'nav_label': '義鈔科判', 'chapters': 17,
               'pointers': [('k02/1/%d' % i, 'p%03d' % (i + 2)) for i in range(1, 16)]
                           + [('k02/0', 'k02-1'), ('k02/1', 'k02-2-1')]},
    'nicao': {'source': '宋·允堪《四分比丘尼鈔科》（CBETA X0723）',
              'author': '宋·允堪', 'nav_label': '尼鈔科判', 'chapters': 31,
              'unit': '科分', 'pointers': [('n00/1/1/1/1', 'p003'), ('n00/1/2', 'p031')]},
    'yeshu': {'source': '宋·元照《四分律刪補隨機羯磨疏科》（CBETA X0727）',
              'author': '宋·元照', 'nav_label': '業疏科判', 'chapters': 12,
              'unit': '卷', 'pointers': []},
    'jieshu': {'source': '宋·元照《四分律含注戒本疏科》（CBETA X0713）',
               'author': '宋·元照', 'nav_label': '戒疏科判', 'chapters': 12,
               'unit': '卷', 'pointers': []},
}
BOOKS['yichao'].setdefault('unit', '科分')


def read(p):
    return io.open(p, encoding='utf-8').read()


def write(p, s):
    io.open(p, 'w', encoding='utf-8', newline='\n').write(s)


def esc(s):
    return html.escape(s or '', quote=True)


def count(nodes):
    return sum(1 + count(n['c']) for n in nodes)


def strip_tag(t, start, end):
    while True:
        i = t.find(start)
        if i < 0:
            return t
        if end == '</details>':
            depth, j = 0, -1
            for m in re.finditer(r'<details\b|</details>', t[i:]):
                depth += 1 if m.group(0).startswith('<details') else -1
                if depth == 0:
                    j = i + m.start()
                    break
            if j < 0:
                return t
            t = t[:i] + t[j + len(end):]
        else:
            j = t.find(end, i)
            if j < 0:
                return t
            t = t[:i] + t[j + len(end):]


def strip_local(t):
    """移除前次插入的科判行、篇頁說明與舊版收合區塊（冪等）。"""
    t = strip_tag(t, KP_BOX, '</details>')
    while True:
        i = t.find(KP_HEAD)
        if i < 0:
            break
        j = t.find('</div>', i)
        if j < 0:
            break
        t = t[:i] + t[j + 6:]
    while True:
        i = t.find(KP_ENTRY)
        if i < 0:
            break
        j = t.find('</p>', i)
        if j < 0:
            break
        t = t[:i] + t[j + 4:]
    return t


def tree_html(nodes, links, path='', fallback='', open_depth=1):
    """科判總表階層樹；每條連到「原文｜白話」對應科名行。"""
    if not nodes:
        return ''
    out = ['<ul class="kp-tree">']
    for i, n in enumerate(nodes):
        p = '%s/%d' % (path, i)
        has_ch = bool(n['c'])
        open_attr = ' open' if (open_depth > 0 and has_ch) else ''
        url = links.get(p) or fallback
        if not url:
            q = p
            while '/' in q:
                q = q.rsplit('/', 1)[0]
                if q in links:
                    url = links[q]
                    break
        text = esc(n['t'])
        if url:
            text = ('<a class="kp-a" href="%s" title="前往原文白話對應位置">%s</a>'
                    % (url, text))
        else:
            text = '<span class="kp-t">%s</span>' % text
        if has_ch:
            out.append('<li class="kp-item has-ch"><details%s><summary>%s</summary>%s</details></li>'
                       % (open_attr, text,
                          tree_html(n['c'], links, p, fallback, open_depth - 1)))
        else:
            out.append('<li class="kp-item">%s</li>' % text)
    out.append('</ul>')
    return ''.join(out)


def block_box(root, links, first_target, open_first):
    n = count(root['c'])
    ch_link = ('<a class="kp-ch" href="%s">對應原文白話 →</a>' % first_target) if first_target else ''
    open_attr = ' open' if open_first else ''
    return ('<section class="kp-block" id="%s">'
            '<details class="kp-sec"%s><summary><span class="kp-st">%s</span>'
            '<span class="kp-sc">%d 科目</span>%s</summary>%s</details></section>'
            % (esc(root['id']), open_attr, esc(root['t']), n, ch_link,
               tree_html(root['c'], links, root['id'], first_target, 1)))


def head_html(rec):
    lv = min(rec['depth'], 4)
    return ('<div class="kp-head lv%d" id="%s"><span class="kp-tag">科</span>'
            '<span class="kp-t">%s</span></div>'
            % (lv, rec['_aid'], esc(rec['t'])))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--book', required=True, choices=sorted(BOOKS))
    a = ap.parse_args()
    book = a.book
    cfg = BOOKS[book]
    ydir = os.path.join(DOCS, book)
    d = json.load(io.open(os.path.join(B, '定稿', book + '_kepan.json'), encoding='utf-8'))
    rows = json.load(io.open(os.path.join(B, '定稿', book + '_kepan_align.json'), encoding='utf-8'))
    src, st = d['source'], d['stats']
    roots = d['roots']

    idx = strip_local(read(os.path.join(ydir, 'index.html')))
    i0 = idx.find(MAIN_OPEN)
    i1 = idx.find(MAIN_CLOSE, i0)
    pre, post = idx[:i0 + len(MAIN_OPEN)], idx[i1:]

    # 每條科判 → 白話對照正文直達 URL；每篇／每科分的第一個錨點
    links, first_anchor, first_target, by_page = {}, {}, {}, {}
    for r in rows:
        url = '%s.html#%s' % (r['stem'], r['_aid'])
        links[r['path']] = url
        first_target.setdefault(r['block'], url)
        if r['stem'] not in first_anchor:
            first_anchor[r['stem']] = r['_aid']
        by_page.setdefault(r['stem'], {}).setdefault(r['ord'], []).append(r)
    # 總目指針 → 各篇首個內嵌科名
    by_stem_target = {}
    for path, stem in cfg['pointers']:
        if stem in first_anchor:
            by_stem_target[path] = '%s.html#%s' % (stem, first_anchor[stem])
            links[path] = by_stem_target[path]
    for path, block in cfg['pointers']:
        if block in first_target:
            links[path] = first_target[block]

    # 1) 逐科插入對照正文
    total_ins = 0
    for stem, groups in sorted(by_page.items()):
        p = os.path.join(ydir, stem + '.html')
        t = strip_local(read(p))
        i0 = t.find(MAIN_OPEN)
        i1 = t.find(MAIN_CLOSE, i0)
        main = t[i0 + len(MAIN_OPEN):i1]
        chunks = main.split('<div class="pair')
        new = [chunks[0]]
        for j, c in enumerate(chunks[1:]):
            heads = ''.join(head_html(r) for r in groups.get(j, []))
            total_ins += len(groups.get(j, []))
            new.append(heads + '<div class="pair' + c)
        main = ''.join(new)
        k = main.find('<h2 class="sec"')
        k2 = main.find('</h2>', k) + 5
        note = ('%s科名依%s逐科對位嵌入正文；'
                '<a href="kepan.html">查看科判總表 →</a></p>'
                % (KP_ENTRY, esc(cfg['source'])))
        main = main[:k2] + note + main[k2:]
        write(p, t[:i0 + len(MAIN_OPEN)] + main + t[i1:])

    # 2) 全科判總表頁
    toc = []
    for root in roots:
        rid = root['id']
        ft = first_target.get(rid, '')
        if rid == 'k02' and 'k02/0' in links:
            ft = links['k02/0']
        if rid == 'n00' and 'n00/0' in links:
            ft = links['n00/0']
        ch_link = ('<a class="kp-ch" href="%s">對應原文白話 →</a>' % ft) if ft else ''
        toc.append('<li><a href="#%s">%s</a>%s</li>' % (esc(rid), esc(root['t']), ch_link))
    notes = ''.join('<li><b>[%s]</b> %s</li>' % (esc(k), esc(v))
                    for k, v in sorted(d['notes'].items()))
    main_html = (
        '<h1>%s・科判</h1>'
        '<p class="byline">%s｜%s｜%d %s／%d 科目</p>'
        '<p class="kp-entry">本頁依 <a href="%s" target="_blank" rel="noopener">CBETA %s《%s》</a>'
        ' 收錄%s所撰科判全文（%s），並已逐科對位嵌入《%s》各篇白話對照正文；'
        '點任一科名或「對應原文白話」即可直達正文中該科名與原文白話對照段。</p>'
        '<h2 class="sec" id="kp-toc">科判總覽</h2>'
        '<ul class="kp-toc">%s</ul>'
        '%s'
        '<h2 class="sec" id="kp-notes">CBETA 校注</h2>'
        '<ul class="kp-notes">%s</ul>'
        % (esc(d['book']), esc(src['byline']), esc(src['canon']), len(roots), cfg['unit'], st['items'],
           esc(src['url']), esc(src['id']), esc(src['title']),
           esc(cfg['author']), esc(src['alt_title']), esc(d['book']),
           ''.join(toc), ''.join(
               block_box(root, links,
                         first_target.get(root['id'],
                                          links.get(root['id'] + '/0', '')),
                         root['id'] in ('k01', 'k02', 'k10', 'n00'))
               for root in roots), notes))
    pre_k = pre.replace('<title>%s｜全書篇目</title>' % d['book'],
                        '<title>%s・科判｜全書篇目</title>' % d['book'])
    pre_k = pre_k.replace('<meta name="description" content="%s 全書篇目">' % d['book'],
                          '<meta name="description" content="%s・科判（CBETA %s）">'
                          % (d['book'], src['id']))
    post_k = post.replace('<a class="pgidx" href="../index.html">全站目錄</a>',
                          '<a class="pgidx" href="index.html">全書篇目</a>')
    write(os.path.join(ydir, 'kepan.html'), pre_k + main_html + post_k)

    # 3) 書目錄 index.html 加科判入口
    entry = ('<p class="kp-entry">科判：%s（%s，%d 科分／%d 科目，%d 科逐科對位嵌入各篇正文）'
             '<a href="kepan.html">查看科判總表 →</a></p>'
             % (esc(cfg['source']), esc(src['canon']), len(roots), st['items'], total_ins))
    i0 = idx.find(MAIN_OPEN)
    i1 = idx.find(MAIN_CLOSE, i0)
    main = idx[i0 + len(MAIN_OPEN):i1]
    k = main.find('</ul>')
    main = main[:k + 5] + entry + main[k + 5:]
    write(os.path.join(ydir, 'index.html'),
          idx[:i0 + len(MAIN_OPEN)] + main + idx[i1:])

    # 4) nav.json specials（側欄＋首頁書卡共用）
    nav = json.load(io.open(os.path.join(DOCS, 'nav.json'), encoding='utf-8'))
    nav.setdefault('specials', {})[book] = [[cfg['nav_label'], 'kepan']]
    write(os.path.join(DOCS, 'nav.json'), json.dumps(nav, ensure_ascii=False, indent=1) + '\n')
    print('%s 科判：逐科嵌入 %d 科（%d 篇）、kepan.html 總表、index 入口、nav 側欄'
          % (book, total_ins, cfg['chapters']))


if __name__ == '__main__':
    main()
