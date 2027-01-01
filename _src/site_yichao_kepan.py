# -*- coding: utf-8 -*-
"""義鈔科判上線：把 CBETA X0746 科判逐科對位插入白話對照正文。

輸入：
  定稿/yichao_kepan.json         X0746 完整科判樹（18 科分／2149 科目）
  定稿/yichao_kepan_align.json   align_yichao_kepan.py 產生的逐科對位結果
輸出：
  docs/yichao/p001–p017.html     在對應對照段前插入 <div class="kp-head"> 科名行（不增加 pair）
  docs/yichao/kepan.html         科判總表（含「對應本篇」直達內嵌科名錨點）
  docs/yichao/index.html         全書篇目加科判說明與總表入口
  docs/nav.json                  specials.yichao → 側欄「義鈔科判」

必須在 site_chapters.py → align_yichao_kepan.py 之後、build_nav_data.py／validate_site.py 之前執行。
所有 HTML 由本腳本重建，不手改 docs/。
"""
import html
import io
import json
import os
import re

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOCS = os.path.join(B, 'docs')
YDIR = os.path.join(DOCS, 'yichao')
DATA = os.path.join(B, '定稿', 'yichao_kepan.json')
ALIGN = os.path.join(B, '定稿', 'yichao_kepan_align.json')
NAV = os.path.join(DOCS, 'nav.json')

MAIN_OPEN = '<main id="main" tabindex="-1">'
MAIN_CLOSE = '</main>'
KP_ENTRY = '<p class="kp-entry">'
KP_HEAD = '<div class="kp-head'
KP_BOX = '<details class="kp-box">'


def read(p):
    return io.open(p, encoding='utf-8').read()


def write(p, s):
    io.open(p, 'w', encoding='utf-8', newline='\n').write(s)


def esc(s):
    return html.escape(s or '', quote=True)


def count(nodes):
    return sum(1 + count(n['c']) for n in nodes)


def strip_tag(t, start, end):
    """移除冪等區塊；end 為 '</details>' 時支援巢狀。"""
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
    """移除前次插入的科判行、篇頁科判前言與舊版收合區塊。"""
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


def tree_html(nodes, prefix='', open_depth=1):
    """科判總表用的階層樹。"""
    if not nodes:
        return ''
    out = ['<ul class="kp-tree">']
    for i, n in enumerate(nodes, 1):
        aid = ('%s-%d' % (prefix, i)) if prefix else ''
        has_ch = bool(n['c'])
        open_attr = ' open' if (open_depth > 0 and has_ch) else ''
        text = esc(n['t'])
        if aid:
            text = '<a class="kp-a" id="%s" href="#%s">%s</a>' % (aid, aid, text)
        else:
            text = '<span class="kp-t">%s</span>' % text
        if has_ch:
            out.append('<li class="kp-item has-ch"><details%s><summary>%s</summary>%s</details></li>'
                       % (open_attr, text, tree_html(n['c'], aid, open_depth - 1)))
        else:
            out.append('<li class="kp-item">%s</li>' % text)
    out.append('</ul>')
    return ''.join(out)


def block_box(block, first_anchor):
    ch = block['chapter']
    ch_link = ('<a class="kp-ch" href="%s.html%s">對應本篇 →</a>'
               % (ch, ('#' + first_anchor) if first_anchor else '')) if ch else ''
    n = count(block['tree'])
    open_attr = ' open' if block['id'] in ('k01', 'k02', 'k10') else ''
    return ('<section class="kp-block" id="%s">'
            '<details class="kp-sec"%s><summary><span class="kp-st">%s</span>'
            '<span class="kp-sc">%d 科目</span>%s</summary>%s</details></section>'
            % (block['id'], open_attr, esc(block['title']), n, ch_link,
               tree_html(block['tree'], block['id'], 1)))


def head_html(rec):
    """對照正文中的單行科判標題（id 由 align 結果全書唯一編號）。"""
    lv = min(rec['depth'], 4)
    return ('<div class="kp-head lv%d" id="%s"><span class="kp-tag">科</span>'
            '<span class="kp-t">%s</span></div>'
            % (lv, rec['_aid'], esc(rec['t'])))


def main():
    d = json.load(io.open(DATA, encoding='utf-8'))
    rows = json.load(io.open(ALIGN, encoding='utf-8'))
    src, st = d['source'], d['stats']
    idx = strip_local(read(os.path.join(YDIR, 'index.html')))
    i0 = idx.find(MAIN_OPEN)
    i1 = idx.find(MAIN_CLOSE, i0)
    pre, post = idx[:i0 + len(MAIN_OPEN)], idx[i1:]

    # 每篇第一個科判錨點（供總表「對應本篇」直達）
    first_anchor = {}
    by_page = {}
    block_seq = {}
    for r in rows:
        k = (r['block'], r['stem'])
        n = block_seq.get(k, 0)
        block_seq[k] = n + 1
        r['_aid'] = 'kp-%s-%d' % (r['block'], n)
        if r['stem'] not in first_anchor:
            first_anchor[r['stem']] = r['_aid']
        by_page.setdefault(r['stem'], {}).setdefault(r['ord'], []).append(r)

    # 1) 逐科插入對照正文
    total_ins = 0
    for stem, groups in sorted(by_page.items()):
        p = os.path.join(YDIR, stem + '.html')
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
        # 在 h2.sec 後加一句簡短說明與總表連結
        h2 = '<h2 class="sec"'
        k = main.find(h2)
        k2 = main.find('</h2>', k) + 5
        note = ('%s科名依宋·元照《四分律拾毗尼義鈔科》（CBETA X0746）逐科對位嵌入正文；'
                '<a href="kepan.html">查看科判總表 →</a></p>' % KP_ENTRY)
        main = main[:k2] + note + main[k2:]
        write(p, t[:i0 + len(MAIN_OPEN)] + main + t[i1:])

    # 2) 科判總表頁
    toc = []
    for b in d['blocks']:
        ch = b['chapter']
        fa = first_anchor.get(ch, '') if ch else ''
        ch_link = ('<a class="kp-ch" href="%s.html%s">本篇科判 →</a>'
                   % (ch, ('#' + fa) if fa else '')) if ch else ''
        toc.append('<li><a href="#%s">%s</a>%s</li>' % (b['id'], esc(b['title']), ch_link))
    notes = ''.join('<li><b>[%s]</b> %s</li>' % (esc(k), esc(v))
                    for k, v in sorted(d['notes'].items()))
    main_html = (
        '<h1>四分律拾毗尼義鈔・科判</h1>'
        '<p class="byline">%s｜%s｜%d 科分／%d 科目</p>'
        '<p class="kp-entry">本頁依 <a href="%s" target="_blank" rel="noopener">CBETA %s《%s》</a>'
        ' 收錄宋·元照所撰科判全文（%s），並已逐科對位嵌入《四分律拾毗尼義鈔》各篇白話對照正文；'
        '點「本篇科判」可直達該篇正文中的對應科名。</p>'
        '<h2 class="sec" id="kp-toc">科判總覽</h2>'
        '<ul class="kp-toc">%s</ul>'
        '%s'
        '<h2 class="sec" id="kp-notes">CBETA 校注</h2>'
        '<ul class="kp-notes">%s</ul>'
        % (esc(src['byline']), esc(src['canon']), st['blocks'], st['items'],
           esc(src['url']), esc(src['id']), esc(src['title']), esc(src['alt_title']),
           ''.join(toc), ''.join(block_box(b, first_anchor.get(b['chapter'], ''))
                                 for b in d['blocks']), notes))
    pre_k = pre.replace('<title>四分律拾毗尼義鈔｜全書篇目</title>',
                        '<title>四分律拾毗尼義鈔・科判｜全書篇目</title>')
    pre_k = pre_k.replace('<meta name="description" content="四分律拾毗尼義鈔 全書篇目">',
                          '<meta name="description" content="四分律拾毗尼義鈔・科判（CBETA X0746，宋·元照錄）">')
    post_k = post.replace('<a class="pgidx" href="../index.html">全站目錄</a>',
                          '<a class="pgidx" href="index.html">義鈔篇目</a>')
    write(os.path.join(YDIR, 'kepan.html'), pre_k + main_html + post_k)

    # 3) 義鈔 index.html 加科判入口
    entry = ('<p class="kp-entry">科判：宋·元照《四分律拾毗尼義鈔科》（CBETA X0746，'
             '%d 科分／%d 科目，%d 科逐科對位嵌入各篇正文）'
             '<a href="kepan.html">查看科判總表 →</a></p>'
             % (st['blocks'], st['items'], total_ins))
    i0 = idx.find(MAIN_OPEN)
    i1 = idx.find(MAIN_CLOSE, i0)
    main = idx[i0 + len(MAIN_OPEN):i1]
    k = main.find('</ul>')
    main = main[:k + 5] + entry + main[k + 5:]
    write(os.path.join(YDIR, 'index.html'),
          idx[:i0 + len(MAIN_OPEN)] + main + idx[i1:])

    # 4) nav.json specials
    nav = json.load(io.open(NAV, encoding='utf-8'))
    nav.setdefault('specials', {})['yichao'] = [['義鈔科判', 'kepan']]
    write(NAV, json.dumps(nav, ensure_ascii=False, indent=1) + '\n')
    print('義鈔科判：逐科嵌入 %d 科（17 篇）、kepan.html 總表、index 入口、nav 側欄'
          % total_ins)


if __name__ == '__main__':
    main()
