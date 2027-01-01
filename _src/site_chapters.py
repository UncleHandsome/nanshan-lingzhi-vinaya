# -*- coding: utf-8 -*-
"""把六書網站改成「章節制」：去掉卷層，一章一頁；被卷切開的章節照切（如資持記第17篇分兩頁）。

輸入：目前 docs/<book>/ 的卷目錄頁＋篇頁＋docs/nav.json（books → vols → secs）。
輸出：
  docs/<book>/index.html      書目錄（全書章節清單）
  docs/<book>/pNNN.html       章節頁（一章一頁；跨卷章節每段各一頁，標題加（一）（二）…）
  docs/nav.json               books[book] = {out,title,chapters:[[sid,label,stem],…]}（移除 vols）
  舊的 <卷>.html／<卷>__pN.html 全刪。

六書 = 行事鈔、戒疏、業疏、資持記、尼鈔、義鈔；合編（hebian）維持卷制。
"""
import argparse
import html
import io
import json
import os
import re

from retire_files import retire
import pian_link
import site_assets as SA

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOCS = os.path.join(B, 'docs')
NAV = os.path.join(DOCS, 'nav.json')

FLAT_BOOKS = ['jieshu', 'yeshu', 'nicao', 'yichao', 'beilan', 't1895']
BOOK_TITLES = {
    'xingshichao': '四分律刪繁補闕行事鈔',
    'jieshu': '四分律含注戒本疏',
    'yeshu': '四分律刪補隨機羯磨疏',
    'zhichi': '四分律行事鈔資持記',
    'nicao': '四分律比丘尼鈔',
    'yichao': '四分律拾毗尼義鈔',
    'beilan': '南山律在家備覽略編',
    't1895': '量處輕重儀',
}
MAIN_OPEN = '<main id="main" tabindex="-1">'
PAGER_RE = re.compile(r'<nav class="pager"[^>]*>.*?</nav>', re.S)
VOLNAV_RE = re.compile(r'<nav class="tb-volnav"[^>]*>.*?</nav>', re.S)
H1_RE = re.compile(r'<h1>.*?</h1>', re.S)
TITLE_RE = re.compile(r'<title>.*?</title>', re.S)
DESC_RE = re.compile(r'<meta name="description" content="[^"]*">')
BYLINE_RE = re.compile(r'<p class="byline">.*?</p>', re.S)
NUM = '一二三四五六七八九十'
H2_RE = re.compile(r'(<h2 class="sec"[^>]*>)(.*?)(</h2>)', re.S)

# 跨卷切出的短尾段併回相鄰段（「被卷切斷」的篇）：段數極少且不及同篇 1/4 才併。
MERGE_MAX_PAIRS = 200     # 低於此段數視為短尾
MERGE_MAX_RATIO = 0.25    # 且不及同篇總段的 1/4 才併，避免把兩大段硬併成超長頁


def read(p):
    with io.open(p, encoding='utf-8') as f:
        return f.read()


def write(p, s):
    import time
    tmp = p + '.tmp'
    for i in range(6):
        try:
            with io.open(tmp, 'w', encoding='utf-8', newline='\n') as f:
                f.write(s)
            os.replace(tmp, p)
            return
        except OSError:
            if i == 5:
                raise
            time.sleep(0.4 * (i + 1))


def esc(s):
    return html.escape(s or '', quote=True)


def pager_html(prev, nxt):
    parts = ['<nav class="pager" aria-label="篇導覽">']
    if prev:
        parts.append('<a class="pgprev" rel="prev" href="%s.html">← %s</a>'
                     % (prev[1], esc(prev[0])))
    parts.append('<a class="pgidx" href="index.html">目錄</a>')
    if nxt:
        parts.append('<a class="pgnext" rel="next" href="%s.html">%s →</a>'
                     % (nxt[1], esc(nxt[0])))
    parts.append('</nav>')
    return ''.join(parts)


def build_rows(entries):
    """entries=[(vol,sid,label,stem)] → [dict(vol,sid,label,src)]（跨卷章節已拆）"""
    groups = []
    cur = None
    for vol, sid, label, stem in entries:
        base = re.sub(r'（續[^）]*）\s*$', '', label).strip()
        if base == '卷首':
            base = '卷首（%s）' % vol
        if cur and cur['base'] == base:
            cur['parts'].append((vol, sid, label, stem))
        else:
            cur = dict(base=base, parts=[(vol, sid, label, stem)])
            groups.append(cur)
    out = []
    for g in groups:
        n = len(g['parts'])
        for k, (vol, sid, label, stem) in enumerate(g['parts']):
            lab = g['base'] if n == 1 else '%s（%s）' % (
                g['base'], NUM[k] if k < len(NUM) else str(k + 1))
            out.append(dict(vol=vol, sid=sid, label=lab, src=stem))
    return out


def base_label(label):
    """去掉（一）（二）…尾綴，取篇名主體。"""
    return re.sub(r'（[一二三四五六七八九十]+）$', '', label).strip()


def merge_short_parts(rows, log):
    """把被卷切斷的短尾段（同篇、段數少）併回相鄰段。

    rows 已含 r['main']（含 h1/byline/h2/pairs）與 r['pairs']。
    併法：把短段的 pair 區塊接到相鄰較大段 main 的 </main> 前，
    更新段數、移除短段，再把同篇剩下段重新編號（一）（二）…。
    若併完同篇只剩一段，則去掉（一）尾綴。
    """
    # 依 base_label 分組（只處理相鄰且同篇者）
    groups = []
    cur = []
    for r in rows:
        b = base_label(r['label'])
        if cur and base_label(cur[-1]['label']) != b:
            groups.append(cur)
            cur = []
        cur.append(r)
    if cur:
        groups.append(cur)

    changed = []
    out = []
    for g in groups:
        if len(g) > 1:
            total = sum(r['pairs'] for r in g)
            # 短段：段數 < 閾值 且 明顯小於同篇（< 1/4）
            short_idx = [i for i, r in enumerate(g)
                         if r['pairs'] < MERGE_MAX_PAIRS
                         and r['pairs'] < total * MERGE_MAX_RATIO]
            for i in short_idx:
                # 目標：相鄰較大段（優先前一段，其次後一段）
                tgt = None
                for j in (i - 1, i + 1):
                    if 0 <= j < len(g) and j not in short_idx:
                        tgt = j
                        break
                if tgt is None:
                    continue
                if tgt in changed:      # 已被合併掉的目標不再用
                    continue
                src = g[i]
                m = re.search(r'(<h2 class="sec"[^>]*>.*?</h2>)(.*)(</main>)', src['main'], re.S)
                if not m:
                    continue
                frag = m.group(2)
                dst = g[tgt]
                if i < tgt:
                    # 短段在目標之前 → 以原文順序插在目標 pair 區塊前
                    dm = re.search(r'(<h2 class="sec"[^>]*>.*?</h2>)(.*)(</main>)', dst['main'], re.S)
                    dst['main'] = dm.group(1) + frag + dm.group(2) + dm.group(3)
                else:
                    dst['main'] = dst['main'].replace('</main>', frag + '</main>', 1)
                dst['pairs'] += src['pairs']
                changed.append(i)
                log.append('  併回 %s(%d段) → %s' % (src['label'], src['pairs'], dst['label']))

        kept = [r for i, r in enumerate(g) if i not in changed]
        if len(kept) == 1:
            kept[0]['label'] = base_label(kept[0]['label'])
        elif len(kept) > 1:
            base = base_label(kept[0]['label'])
            for k, r in enumerate(kept):
                r['label'] = '%s（%s）' % (base, NUM[k] if k < len(NUM) else str(k + 1))
        out.extend(kept)
    return out


def split_page(t):
    """→ (prefix, main, post)；main 含 <main…>…</main>。"""
    i = t.find(MAIN_OPEN)
    if i < 0:
        raise SystemExit('找不到 main')
    j = t.find('</main>', i)
    if j < 0:
        raise SystemExit('找不到 /main')
    return t[:i], t[i:j + len('</main>')], t[j + len('</main>'):]



def dedupe_pair_blocks(main, seen):
    """移除跨頁重複的 pair block（同一 id 只保留第一次出現）。回傳 (main, dropped)。"""
    import re as _re
    out = []
    pos = 0
    dropped = 0
    n = len(main)
    while True:
        m = _re.search(r'<div class="pair(?=[\s"])', main[pos:])
        if not m:
            out.append(main[pos:])
            break
        i = pos + m.start()
        out.append(main[pos:i])
        j = i
        depth = 0
        while j < n:
            if main.startswith('<div', j):
                depth += 1
                j += 4
                continue
            if main.startswith('</div>', j):
                depth -= 1
                j += 6
                if depth == 0:
                    break
                continue
            j += 1
        block = main[i:j]
        idm = _re.search(r'\bid="([^"]+)"', block[:300])
        pid = idm.group(1) if idm else None
        if pid and pid in seen:
            dropped += 1
        else:
            if pid:
                seen.add(pid)
            out.append(block)
        pos = j
    return ''.join(out), dropped


def fix_volnav(book):
    """卷頁已退役：篇頁頂部分卷導覽只顯示本篇所屬卷名，不殘留失效的卷頁連結。

    split_by_section.py 會把最後一卷的 tb-volnav 複製到所有篇頁，
    造成尼鈔 p011–p014 等篇誤顯示「卷下」。此函式依 pian_volume_map.json 校正。
    """
    pv = json.load(io.open(os.path.join(DOCS, 'pian_volume_map.json'),
                           encoding='utf-8')).get(book, [])
    vol_of = {e['stem']: (e.get('vols') or [''])[0] for e in pv}
    d = os.path.join(DOCS, book)
    if not os.path.isdir(d):
        return 0
    n = 0
    for f in sorted(os.listdir(d)):
        m = re.match(r'^(p\d{3})\.html$', f)
        if not m:
            continue
        vol = vol_of.get(m.group(1))
        if not vol:
            continue
        p = os.path.join(d, f)
        t = read(p)
        new = VOLNAV_RE.sub(
            '<nav class="tb-volnav" aria-label="分卷導覽">'
            '<span class="tb-volcur" aria-current="page">%s</span></nav>' % esc(vol),
            t, count=1)
        if new != t:
            write(p, new)
            n += 1
    return n


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--book', action='append')
    ap.add_argument('--fix-volnav', action='store_true',
                    help='只依 pian_volume_map.json 校正篇頁頂部分卷導覽')
    args = ap.parse_args()
    books = args.book or FLAT_BOOKS
    if args.fix_volnav:
        for book in books:
            print('%s 分卷導覽校正 %d 頁' % (book, fix_volnav(book)))
        return

    nav = json.load(io.open(NAV, encoding='utf-8'))
    bookmap = {b['out']: b for b in nav.get('books', [])}

    for book in books:
        nb = bookmap.get(book)
        if not nb:
            print('SKIP 不在 nav：', book)
            continue
        if not nb.get('vols'):
            print('SKIP 已是章節制：', book)
            continue
        title = nb.get('title') or BOOK_TITLES.get(book, book)
        entries = []
        for v in nb['vols']:
            vol = v.get('v')
            for s in v.get('secs') or []:
                if isinstance(s, (list, tuple)) and len(s) == 3 and s[2]:
                    entries.append((vol, s[0], s[1], s[2]))
        if entries:
            _first = os.path.join(DOCS, book, entries[0][3] + '.html')
            if os.path.isfile(_first):
                _m = re.search(r'<h1>(.*?)</h1>', read(_first), re.S)
                if _m:
                    _t = html.unescape(re.sub(r'<[^>]+>', '', _m.group(1))).split('・')[0].strip()
                    if _t:
                        title = _t
        rows = build_rows(entries)
        for _i, _r in enumerate(rows, 1):
            _r['sid'] = 'p%d' % _i
        d = os.path.join(DOCS, book)
        old_files = sorted(f for f in os.listdir(d) if f.endswith('.html'))

        # 讀來源頁（prefix/main/post）
        for i, r in enumerate(rows, 1):
            r['stem'] = 'p%03d' % i
            src = os.path.join(d, r['src'] + '.html')
            pre, main, post = split_page(read(src))
            post = PAGER_RE.sub('', post, count=1)
            r['pre'], r['main'], r['post'] = pre, main, post
            r['pairs'] = main.count('<div class="pair')

        # 跨頁重複 pair 去重（同一 pair id 只留第一次；例：戒疏卷題跨卷邊界）
        seen_pids = set()
        dropped_total = 0
        for r in rows:
            r['main'], _d = dedupe_pair_blocks(r['main'], seen_pids)
            if _d:
                r['pairs'] -= _d
                dropped_total += _d
        if dropped_total:
            print('  dedupe 跨頁重複 pair：%d' % dropped_total)
        # 去重後 0 段的章節（多為跨卷邊界重疊造成的空「卷首」）不立章，避免空頁
        empty_rows = [r for r in rows if r['pairs'] == 0]
        if empty_rows:
            rows = [r for r in rows if r['pairs'] > 0]
            print('  略過 0 段章節：%s' % '、'.join('%s(%s)' % (r['label'], r['vol']) for r in empty_rows))
            # 去掉空章後，相鄰同名章節（原被空章隔開）補回（一）（二）…
            i = 0
            while i < len(rows):
                j = i + 1
                while j < len(rows) and rows[j]['label'] == rows[i]['label']:
                    j += 1
                if j - i > 1:
                    for k, r in enumerate(rows[i:j]):
                        r['label'] = '%s（%s）' % (r['label'], NUM[k] if k < len(NUM) else str(k + 1))
                i = j
        # 被卷切斷的短尾段併回相鄰篇（產生器層修正，重跑不失效）
        merge_log = []
        rows = merge_short_parts(rows, log=merge_log)
        for line in merge_log:
            print('  ' + line)
        total_pairs = sum(r['pairs'] for r in rows)
        # 章節頁
        for i, r in enumerate(rows):
            nxt = (rows[i + 1]['label'], rows[i + 1]['stem']) if i + 1 < len(rows) else None
            prv = (rows[i - 1]['label'], rows[i - 1]['stem']) if i > 0 else None
            h1 = '%s・%s' % (title, r['label'])
            pre = TITLE_RE.sub('<title>%s｜%s</title>' % (esc(r['label']), esc(title)),
                               pre, count=1)
            pre = DESC_RE.sub('<meta name="description" content="%s">' % esc(h1),
                              pre, count=1)
            main = H1_RE.sub('<h1>%s</h1>' % esc(h1), r['main'], count=1)
            main = H2_RE.sub(lambda m: re.sub(r'id="[^"]*"', 'id="%s"' % r['sid'], m.group(1), count=1) + esc(r['label']) + m.group(3), main, count=1)
            main = PAGER_RE.sub('', main)
            bm1 = BYLINE_RE.search(main)
            if bm1:
                txt = re.sub(r'<[^>]+>', '', bm1.group(0)).strip()
                parts = [x.strip() for x in txt.split('｜')]
                out = []
                for x in parts:
                    if re.match(r'^本卷\s*第', x):
                        continue
                    if x.startswith('本卷：'):
                        out.append(r['vol'])
                        out.append(x[3:])
                    else:
                        out.append(x)
                # 合併短尾段後，byline 的「共 N 段」必須同步為合併後的段數，
                # 否則目錄與頁首段數不一致（p007 曾顯示 1410 實為 1507）。
                out = [re.sub(r'共\s*\d+\s*段', '共 %d 段' % r['pairs'], x)
                       for x in out]
                main = main.replace(bm1.group(0),
                                    '<p class="byline">%s</p>' % esc('｜'.join(out)), 1)
            # 「下載本篇」：右上四顆按鈕（單／雙欄 × Word／PDF），直接連 Release 檔。
            dlbtn = pian_link.download_button(book, r['label'], prefix='../')
            if dlbtn:
                mh = re.search(r'<h1>.*?</h1>', main, re.S)
                if mh:
                    main = (main[:mh.start()] + '<div class="pian-head">' + mh.group(0)
                            + dlbtn + '</div>' + main[mh.end():])
            new = pre + main + pager_html(prv, nxt) + r['post']
            write(os.path.join(d, r['stem'] + '.html'), new)

        # 書目錄 index.html
        r0 = rows[0]
        bm = BYLINE_RE.search(r0['main'])
        byline_base = ''
        if bm:
            byline_base = re.sub(r'<[^>]+>', '', bm.group(0))
            byline_base = re.split(r'｜\s*本卷', byline_base)[0].strip()
        lis = ''.join(
            '<li><a href="%s.html"><span class="tn">%s</span>'
            '<span class="n">%d 段</span></a></li>'
            % (r['stem'], esc(r['label']), r['pairs']) for r in rows)
        main = ('<main id="main" tabindex="-1">'
                + '<h1>%s</h1>' % esc(title)
                + ('<p class="byline">%s｜全書 %d 章節｜共 %d 段</p>'
                   % (byline_base, len(rows), total_pairs) if byline_base else '')
                + '<h2 class="sec" id="p-toc">全書篇目</h2>'
                + '<ul class="voltoc">%s</ul>' % lis
                + '</main>')
        pre = TITLE_RE.sub('<title>%s｜全書篇目</title>' % esc(title), r0['pre'], count=1)
        pre = DESC_RE.sub('<meta name="description" content="%s 全書篇目">'
                          % esc(title), pre, count=1)
        main = PAGER_RE.sub('', main)
        post = PAGER_RE.sub('', r0['post'])
        idx_pager = ('<nav class="pager" aria-label="書導覽">'
                     '<a class="pgidx" href="../index.html">全站目錄</a>'
                     '<a class="pgnext" rel="next" href="%s.html">%s →</a></nav>'
                     % (rows[0]['stem'], esc(rows[0]['label'])) if rows else '')
        write(os.path.join(d, 'index.html'), pre + main + idx_pager + post)

        # 刪舊頁（保留特別頁，如義鈔科判 kepan.html）
        specials = {s[1] + '.html' for s in (nav.get('specials') or {}).get(book, [])
                    if len(s) >= 2}
        keep = {r['stem'] + '.html' for r in rows} | {'index.html'} | specials
        for f in old_files:
            if f not in keep:
                retire(os.path.join(d, f), 'site_chapters_' + book)

        nb.pop('vols', None)
        nb['title'] = title
        nb['short'] = SA.BOOK_SHORTS.get(book, nb.get('short', ''))
        nb['chapters'] = [[r['sid'], r['label'], r['stem']] for r in rows]
        fix_volnav(book)
        print('%s：%d 章節頁、%d 段（原 %d 篇頁）'
              % (book, len(rows), total_pairs, len(entries)))

    write(NAV, json.dumps(nav, ensure_ascii=False, indent=1) + '\n')
    print('nav.json 已更新')


if __name__ == '__main__':
    main()
