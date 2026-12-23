# -*- coding: utf-8 -*-
"""合編本改章節制（採用資持記章節版本），並移除單獨的行事鈔／資持記。

1. 讀 `docs/nav.json` 的資持記章節（37）→ 併掉「卷首（…）」的 1 段殘章（併入前一章），
   得 35 章，並由各章頁的 pair id 取得該章涵蓋的記文 row key。
2. 讀合編的卷頁（`docs/hebian/<卷>.html`）pair 順序，依記文 key → 章節對應，
   逐 pair 分派章節（鈔段沿用目前章節；記文換章時切換）。
3. 產出 `docs/hebian/index.html`＋`docs/hebian/pNNN.html`（一章一頁），刪舊卷頁；
   刪 `docs/xingshichao`、`docs/zhichi`；nav 移除該兩書，合編改 chapters、
   書名改「四分律行事鈔資持記」（不再標合編）。
"""
import html
import io
import json
import os
import re
import shutil

from retire_files import retire
import pian_link

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOCS = os.path.join(B, 'docs')
NAV = os.path.join(DOCS, 'nav.json')
MAIN_OPEN = '<main id="main" tabindex="-1">'
MANIFEST = os.path.join(B, '定稿', '對位結果_20261125', 'hebian_chapters.json')
PAGER_RE = re.compile(r'<nav class="pager"[^>]*>.*?</nav>', re.S)
H1_RE = re.compile(r'<h1>.*?</h1>', re.S)
TITLE_RE = re.compile(r'<title>.*?</title>', re.S)
DESC_RE = re.compile(r'<meta name="description" content="[^"]*">')
BYLINE_RE = re.compile(r'<p class="byline">.*?</p>', re.S)
ID_RE = re.compile(r'\bid="([^"]+)"')
VOLNAV_RE = re.compile(r'<nav class="tb-volnav"[^>]*>.*?</nav>', re.S)
NUM = '一二三四五六七八九十'


def pian_nav_html(prv, cur, nxt):
    """工具列篇導覽：← 上一篇／目前篇名／下一篇 →（取代原本的分卷導覽）。"""
    parts = ['<nav class="tb-volnav tb-piannav" aria-label="篇導覽">']
    if prv:
        parts.append('<a class="tb-vol tb-volprev" rel="prev" href="%s.html" '
                     'title="上一篇：%s">'
                     '<span class="tb-vol-arrow" aria-hidden="true">←</span>'
                     '<span class="tb-vol-name">上一篇</span></a>'
                     % (prv[1], esc(prv[0])))
    parts.append('<span class="tb-volcur" aria-current="page">%s</span>' % esc(cur))
    if nxt:
        parts.append('<a class="tb-vol tb-volnext" rel="next" href="%s.html" '
                     'title="下一篇：%s">'
                     '<span class="tb-vol-name">下一篇</span>'
                     '<span class="tb-vol-arrow" aria-hidden="true">→</span></a>'
                     % (nxt[1], esc(nxt[0])))
    parts.append('</nav>')
    return ''.join(parts)


def read(p):
    return io.open(p, encoding='utf-8').read()


def write(p, s):
    io.open(p, 'w', encoding='utf-8', newline='\n').write(s)


def esc(s):
    return html.escape(s or '', quote=True)


def split_page(t):
    i = t.find(MAIN_OPEN)
    j = t.find('</main>', i)
    return t[:i], t[i:j + len('</main>')], t[j + len('</main>'):]


def pair_blocks(main):
    """回傳 main 內所有 top-level `<div class="pair …">…</div>` HTML。"""
    out = []
    pos = 0
    while True:
        i = main.find('<div class="pair', pos)
        if i < 0:
            break
        depth = 0
        j = i
        while j < len(main):
            if main.startswith('<div', j):
                depth += 1
                j += 4
            elif main.startswith('</div>', j):
                depth -= 1
                j += 6
                if depth == 0:
                    break
            else:
                j += 1
        out.append(main[i:j])
        pos = j
    return out


def pair_tokens(main):
    """依序回傳 ('h2', html) / ('pair', html)：h2.sec 標題與 pair 交錯。"""
    out = []
    pos = 0
    while pos < len(main):
        i_pair = main.find('<div class="pair', pos)
        i_h2 = main.find('<h2 class="sec"', pos)
        cand = [x for x in (i_pair, i_h2) if x >= 0]
        if not cand:
            break
        i = min(cand)
        if i == i_h2:
            j = main.find('</h2>', i)
            j = len(main) if j < 0 else j + 5
            out.append(('h2', main[i:j]))
            pos = j
            continue
        depth = 0
        j = i
        while j < len(main):
            if main.startswith('<div', j):
                depth += 1
                j += 4
            elif main.startswith('</div>', j):
                depth -= 1
                j += 6
                if depth == 0:
                    break
            else:
                j += 1
        out.append(('pair', main[i:j]))
        pos = j
    return out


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


def main():
    nav = json.load(io.open(NAV, encoding='utf-8'))
    bookmap = {b['out']: b for b in nav['books']}

    # ── 1) 資持記章節（合併 1 段殘章）─────────────────────────────
    zc = bookmap.get('zhichi')
    chs = []
    if not zc and os.path.isfile(MANIFEST):
        mf = json.load(io.open(MANIFEST, encoding='utf-8'))
        merged = [dict(label=c['label'], keys=set(c['keys']), pairs=c['pairs'])
                  for c in mf['chapters']]
        print('由 manifest 讀入資持記章節', len(merged))
    for sid, label, stem in (zc.get('chapters') if zc else []):
        t = read(os.path.join(DOCS, 'zhichi', stem + '.html'))
        ids = ID_RE.findall(t)
        keys = set()
        npair = 0
        for i in re.finditer(r'<div class="pair[^"]*"[^>]*id="([^"]+)"', t):
            npair += 1
            m = re.match(r'^u(\d+)$', i.group(1))
            if m:
                keys.add(m.group(1))
        chs.append(dict(label=label, keys=keys, pairs=npair))
    if not zc:
        pass
    else:
        merged = []
        for c in chs:
            if (merged and c['label'].startswith('卷首（') and c['pairs'] <= 2):
                merged[-1]['keys'] |= c['keys']
                merged[-1]['pairs'] += c['pairs']
                continue
            merged.append(dict(c))
        if merged and merged[0]['label'].startswith('卷首（'):
            merged[0]['label'] = '卷首'
    print('資持記章節', len(chs), '→ 合併後', len(merged))

    # ── 1b) 被卷切斷的短尾段併回相鄰篇（產生器層，重跑不失效）──
    def _base(lab):
        return re.sub(r'（[一二三四五六七八九十]+）$', '', lab).strip()

    MERGE_MAX_PAIRS = 200
    MERGE_MAX_RATIO = 0.25
    groups = []
    cur = []
    for c in merged:
        if cur and _base(cur[-1]['label']) != _base(c['label']):
            groups.append(cur)
            cur = []
        cur.append(c)
    if cur:
        groups.append(cur)
    merged2 = []
    for g in groups:
        if len(g) > 1:
            total = sum(c['pairs'] for c in g)
            short = [i for i, c in enumerate(g)
                     if c['pairs'] < MERGE_MAX_PAIRS and c['pairs'] < total * MERGE_MAX_RATIO]
            changed = []
            for i in short:
                tgt = next((j for j in (i - 1, i + 1)
                            if 0 <= j < len(g) and j not in short and j not in changed), None)
                if tgt is None:
                    continue
                g[tgt]['keys'] |= g[i]['keys']
                g[tgt]['pairs'] += g[i]['pairs']
                changed.append(i)
                print('  併回 %s(%d段) → %s' % (g[i]['label'], g[i]['pairs'], g[tgt]['label']))
            g = [c for i, c in enumerate(g) if i not in changed]
            if len(g) == 1:
                g[0]['label'] = _base(g[0]['label'])
            else:
                base = _base(g[0]['label'])
                for k, c in enumerate(g):
                    c['label'] = '%s（%s）' % (base, NUM[k] if k < len(NUM) else str(k + 1))
        merged2.extend(g)
    merged = merged2

    for c in merged:
        if c['pairs'] <= 1:
            print('  WARN 章節段數過少：', c['label'], c['pairs'])

    # ── 2) 合編卷頁 pair 分派章節 ────────────────────────────────
    key2ch = {}
    for ci, c in enumerate(merged):
        for k in c['keys']:
            key2ch[k] = ci
    hb = bookmap['hebian']
    book_title = '四分律行事鈔資持記'
    vol_pages = []
    for v in hb.get('vols') or []:
        vol = v['v']
        t = read(os.path.join(DOCS, 'hebian', vol + '.html'))
        pre, main_html, post = split_page(t)
        vol_pages.append(dict(vol=vol, pre=pre, main=main_html, post=post,
                              pairs=pair_blocks(main_html)))
    label2idx = {}
    for ci, c in enumerate(merged):
        mm = re.match(r'^第(\d+)篇', c['label'])
        if mm:
            label2idx.setdefault(int(mm.group(1)), ci)
    all_pairs = []
    for vp in vol_pages:
        for kind, h in pair_tokens(vp['main']):
            if kind == 'h2':
                mm = re.search(r'id="p(\d+)"', h)
                all_pairs.append((vp['vol'], 'h2', int(mm.group(1)) if mm else None))
            else:
                m = ID_RE.search(h)
                all_pairs.append((vp['vol'], 'pair', (h, m.group(1) if m else '')))
    print('合編 pair', sum(1 for x in all_pairs if x[1] == 'pair'))

    # 跨卷重複的 <h2 id="p14">（第14篇跨卷中之一～之三）不能一律映射到「第14篇首章」，
    # 否則卷中之二／之三／之四開頭的戒名鈔段（如 uc-620「無主僧不處分過量房戒第六」、
    # uc-681「與未具人同誦戒六」）會被誤植到「隨戒釋相（一）」末尾，造成標題錯位、
    # 鈔記分離。對這類無記文 key 的篇頭鈔段，改以「同卷內緊隨首個可解析 uj 記文的章節」
    # 決定歸屬（units 交錯渲染下，緊隨記文即該鈔段對應記文）。
    N_ap = len(all_pairs)
    next_ch = [None] * N_ap
    _last = None
    for _i in range(N_ap - 1, -1, -1):
        _vol, _kind, _pay = all_pairs[_i]
        if _i + 1 < N_ap and all_pairs[_i + 1][0] != _vol:
            _last = None
        if _kind == 'pair':
            _m = re.match(r'^uj-(\d+)', _pay[1])
            if _m and _m.group(1) in key2ch:
                _last = key2ch[_m.group(1)]
        next_ch[_i] = _last

    assigned = [[] for _ in merged]
    cur = 0
    drops = 0
    h2_idx = None
    fresh = False
    for _i, (vol, kind, pay) in enumerate(all_pairs):
        if kind == 'h2':
            if pay in label2idx:
                h2_idx = label2idx[pay]
                fresh = True
            continue
        h, pid = pay
        ci = None
        m = re.match(r'^uj-(\d+)', pid)
        if m:
            ci = key2ch.get(m.group(1))
            fresh = False
        elif fresh and h2_idx is not None:
            ci = next_ch[_i] if next_ch[_i] is not None else h2_idx
        if ci is None:
            ci = cur
        elif ci < cur:
            drops += 1
        cur = ci
        assigned[ci].append(h)
    print('章節分派完成；逆序跳轉', drops)
    empty = [merged[i]['label'] for i in range(len(merged)) if not assigned[i]]
    if empty:
        print('WARN 空章節', empty)
        return

    # ── 3) 產出章節頁 ───────────────────────────────────────────
    d = os.path.join(DOCS, 'hebian')
    old_files = sorted(f for f in os.listdir(d) if f.endswith('.html'))
    base_pre, base_post = vol_pages[0]['pre'], vol_pages[0]['post']
    rows = []
    for i, c in enumerate(merged):
        rows.append(dict(label=c['label'], pairs=assigned[i], stem='p%03d' % (i + 1)))
    total_pairs = sum(len(r['pairs']) for r in rows)
    for i, r in enumerate(rows):
        nxt = (rows[i + 1]['label'], rows[i + 1]['stem']) if i + 1 < len(rows) else None
        prv = (rows[i - 1]['label'], rows[i - 1]['stem']) if i > 0 else None
        h1 = '%s・%s' % (book_title, r['label'])
        pre = TITLE_RE.sub('<title>%s｜%s</title>' % (esc(r['label']), esc(book_title)),
                           base_pre, count=1)
        pre = DESC_RE.sub('<meta name="description" content="%s">' % esc(h1), pre, count=1)
        # 工具列：原本「分卷導覽」換成「篇導覽」（上一篇／目前篇／下一篇）
        pre = VOLNAV_RE.sub(lambda m: pian_nav_html(prv, r['label'], nxt), pre, count=1)
        byline = ('鈔文（淺褐）、記文（淺藍）與白話逐段並列；對位依文意判定，允許一對多。'
                  '原文 CBETA，白話本站。｜共 %d 段' % len(r['pairs']))
        dlbtn = pian_link.download_button('hebian', r['label'], prefix='../')
        main = ('<main id="main" tabindex="-1">'
                '<div class="pian-head"><h1>%s</h1>%s</div>'
                '<p class="byline">%s</p>'
                '<h2 class="sec" id="p%d">%s</h2>%s</main>'
                % (esc(h1), dlbtn, esc(byline), i + 1, esc(r['label']), ''.join(r['pairs'])))
        post = PAGER_RE.sub('', base_post, count=1)
        write(os.path.join(d, r['stem'] + '.html'),
              pre + main + pager_html(prv, nxt) + post)

    # 書目錄
    lis = ''.join('<li><a href="%s.html"><span class="tn">%s</span>'
                  '<span class="n">%d 段</span></a></li>'
                  % (r['stem'], esc(r['label']), len(r['pairs'])) for r in rows)
    pre = TITLE_RE.sub('<title>%s｜全書篇目</title>' % esc(book_title), base_pre, count=1)
    pre = DESC_RE.sub('<meta name="description" content="%s 全書篇目">' % esc(book_title),
                      pre, count=1)
    pre = VOLNAV_RE.sub('<nav class="tb-volnav tb-piannav" aria-label="篇導覽">'
                        '<span class="tb-volcur" aria-current="page">全書篇目</span></nav>',
                        pre, count=1)
    main = ('<main id="main" tabindex="-1">'
            '<h1>%s</h1>'
            '<p class="byline">鈔文（淺褐）、記文（淺藍）與白話逐段並列；對位依文意判定，'
            '允許一對多。原文 CBETA，白話本站。｜全書 %d 章節｜共 %d 段</p>'
            '<h2 class="sec" id="p-toc">全書篇目</h2><ul class="voltoc">%s</ul></main>'
            % (esc(book_title), len(rows), total_pairs, lis))
    post = PAGER_RE.sub('', base_post, count=1)
    idx_pager = ('<nav class="pager" aria-label="書導覽">'
                 '<a class="pgidx" href="../index.html">全站目錄</a>'
                 '<a class="pgnext" rel="next" href="%s.html">%s →</a></nav>'
                 % (rows[0]['stem'], esc(rows[0]['label'])))
    write(os.path.join(d, 'index.html'), pre + main + idx_pager + post)

    # 刪舊頁
    keep = {r['stem'] + '.html' for r in rows} | {'index.html'}
    for f in old_files:
        if f not in keep:
            retire(os.path.join(d, f), 'site_hebian_chapters')

    # ── 4) 移除單獨的行事鈔／資持記；nav 更新 ────────────────────
    for out in ('xingshichao', 'zhichi'):
        p = os.path.join(DOCS, out)
        if os.path.isdir(p):
            retire(p, 'site_hebian_chapters')
    nav['books'] = [b for b in nav['books'] if b.get('out') not in ('xingshichao', 'zhichi')]
    for b in nav['books']:
        if b['out'] == 'hebian':
            b.pop('vols', None)
            b['title'] = book_title
            b['chapters'] = [['p%d' % (i + 1), r['label'], r['stem']]
                             for i, r in enumerate(rows)]
    # 存章節 manifest（未來重建用；記文 key 由章節頁 pair id 反推）
    mf_ch = []
    for r in rows:
        t = read(os.path.join(d, r['stem'] + '.html'))
        keys = set()
        for m in re.finditer(r'<div class="pair[^"]*"[^>]*id="uj-(\d+)', t):
            keys.add(m.group(1))
        mf_ch.append(dict(label=r['label'], keys=sorted(keys), pairs=len(r['pairs'])))
    io.open(MANIFEST, 'w', encoding='utf-8', newline='\n').write(
        json.dumps(dict(title=book_title, chapters=mf_ch), ensure_ascii=False, indent=1) + '\n')
    write(NAV, json.dumps(nav, ensure_ascii=False, indent=1) + '\n')
    print('合編章節頁', len(rows), '段', total_pairs)
    print('已移除 xingshichao／zhichi；nav 已更新')


if __name__ == '__main__':
    main()
