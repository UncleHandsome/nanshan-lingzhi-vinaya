# -*- coding: utf-8 -*-
"""科判上線（義鈔／尼鈔／業疏／戒疏／行事鈔共用）：直接讀唯一最終表重建。

輸入：
  定稿/<book>_kepan_final.json    唯一最終逐科顯示表（一本一表，只讀不推導）
輸出：
  docs/<book>/pNNN.html           對應對照段前插入 <div class="kp-head"> 或段內 <span class="kp-inline">
  docs/<book>/kepan.html          全科判總表，每條連到「原文｜白話」對應位置
  docs/<book>/index.html          全書篇目加科判入口
  docs/nav.json                   specials.<book> → 側欄與首頁書卡按鈕

必須在 site_chapters.py 之後、build_nav_data.py／validate_site.py 之前執行。
所有顯示、省略、順序與落點完全以 _kepan_final.json 為準，不執行任何猜測或重排 heuristic。
所有 HTML 由本腳本重建，不手改 docs/。
"""
import argparse
import html
import io
import json
import os
import re
import sys

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOCS = os.path.join(B, 'docs')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import site_assets as SA  # noqa: E402

MAIN_OPEN = '<main id="main" tabindex="-1">'
MAIN_CLOSE = '</main>'
KP_ENTRY = '<p class="kp-entry">'
KP_HEAD = '<div class="kp-head'
KP_BOX = '<details class="kp-box">'

def load_books():
    """由 Schema v2 表的 metadata 載入設定，程式內不再寫書別特例。"""
    books = {}
    for b in ('yeshu', 'jieshu', 'xingshichao', 'nicao', 'yichao'):
        fp = os.path.join(B, '定稿', b + '_kepan_final.json')
        if not os.path.exists(fp):
            continue
        d = json.load(io.open(fp, encoding='utf-8'))
        nc = d['nav_config']
        books[b] = {
            'out_dir': d['out_dir'], 'title': d['title'], 'author': d['author'],
            'nav_label': d['nav_label'], 'unit': d['unit'], 'item_unit': d['item_unit'],
            'page_unit': d['page_unit'], 'chapters': d['chapters'],
            'source': d['source'].get('display_source') or d['source'].get('title') or '',
            'native': d['mode'] == 'native',
            'pointers': [tuple(x) for x in nc.get('pointers', [])],
            'block_pointers': nc.get('block_pointers', {}),
            'chap_skip': set(nc.get('chap_skip', [])),
            'chap_first_override': nc.get('chap_first_override', {}),
            'chap_label_suffix': nc.get('chap_label_suffix', {}),
            'display_options': d['display_options'],
        }
    return books


BOOKS = load_books()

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


def fmt(n):
    return '{:,}'.format(n)


# 顯示層異體字歸併：保留底本原字於 data-orig，並可切換還原（不更動定稿原文）。
# 「闕」是「具闕／闕緣／闕缺」的實詞正字，非「缺」異體；誤併會把「院有闕缺」變成「院有缺缺」。
VARIANTS = {'佗': '他', '祗': '祇', '𣑽': '梵', '它': '他',
            '𢍉': '卑', '䔉': '蒜', '胷': '胸', '盋': '鉢', '弐': '式',
            '\U0002f835': '灰', '虗': '虛', '罸': '罰', '徃': '往', '煑': '煮',
            '羮': '羹', '䑛': '舐', '筭': '算', '輙': '輒', '婬': '淫',
            '緜': '綿', '呪': '咒', '竪': '豎', '歛': '斂',
            '巳': '己', '覔': '覓', '悞': '誤', '𨳝': '閏'}
# 僅供前端搜尋正規化（不包裹 .kp-var，避免改動底本原字）
VARIANTS_JS_EXTRA = {'槌': '椎', '牀': '床', '迴': '廻', '汙': '污'}


def norm_var_text(s):
    """純文字異體字歸併（供 data-crumb / 麵包屑等屬性使用，不動原始 data-orig／title）。"""
    for orig, norm in VARIANTS.items():
        if orig in s:
            s = s.replace(orig, norm)
    return s


def note_sort_key(item):
    """CBETA 校注鍵數值排序（A1, A2, ..., A10, A11 而非字典序）。"""
    k = item[0]
    prefix = re.sub(r'\d+', '', k)
    m = re.search(r'\d+', k)
    return (prefix, int(m.group(0)) if m else 0, k)


def circle(s):
    """保留 ○ 折行記號；異體字只輸出單一正規字，底本字存 data-orig 供 JS 切換。"""
    out = esc(s).replace('○', '<span class="kp-circle">○</span>')
    for orig, norm in VARIANTS.items():
        if orig in out:
            out = out.replace(orig, '<span class="kp-var" data-orig="%s" data-norm="%s" '
                              'title="底本作：%s">%s</span>'
                              % (esc(orig), esc(norm), esc(orig), esc(norm)))
    return out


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


def strip_inline(t):
    """平衡移除含巢狀 span 的 `.kp-inline` 標記。"""
    out, i = [], 0
    while True:
        j = t.find('<span class="kp-inline"', i)
        if j < 0:
            out.append(t[i:])
            break
        out.append(t[i:j])
        depth, k = 0, j
        while k < len(t):
            m = re.search(r'<span\b|</span>', t[k:])
            if not m:
                break
            depth += 1 if m.group(0).startswith('<span') else -1
            k += m.end()
            if depth == 0:
                break
        i = k
    return ''.join(out)


def strip_balanced_div(t, marker):
    """平衡移除含巢狀 div 的區塊。"""
    while True:
        i = t.find(marker)
        if i < 0:
            return t
        depth, j = 0, -1
        for m in re.finditer(r'<div\b|</div>', t[i:]):
            depth += 1 if m.group(0).startswith('<div') else -1
            if depth == 0:
                j = i + m.start()
                break
        if j < 0:
            return t
        t = t[:i] + t[j + 6:]


def strip_local(t):
    """移除前次插入的科判行、段內嵌科、篇頁說明、抽屜工具列與腳本（冪等）。"""
    t = strip_inline(t)
    t = strip_tag(t, KP_BOX, '</details>')
    t = strip_balanced_div(t, '<div class="kp-group"')
    t = strip_balanced_div(t, '<div class="kp-pagebar"')
    t = strip_tag(t, '<div class="kp-drawer-backdrop"', '</div>')
    t = strip_tag(t, '<aside class="kp-drawer"', '</aside>')
    t = strip_tag(t, '<script>\n(function(){\n  var bar=document.getElementById(\'kp-pagebar\');', '</script>\n')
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


CN_DIGITS = '一二三四五六七八九'
CN_NUM = {'一': 1, '二': 2, '三': 3, '四': 4, '五': 5, '六': 6, '七': 7,
          '八': 8, '九': 9, '十': 10}


def cn_num_val(v):
    """中文科號／子科數轉整數；支援 初、十一～十九、二十～九十九、一百、百一。"""
    if v is None:
        return None
    v = str(v).strip()
    if v.isdigit():
        return int(v)
    if v.startswith('第'):
        v = v[1:]
    if v == '初':
        return 1
    if v == '十':
        return 10
    if v.startswith('廿'):
        return 20 + (CN_DIGITS.index(v[1]) + 1 if len(v) > 1 and v[1] in CN_DIGITS else 0)
    if v.startswith('卅'):
        return 30 + (CN_DIGITS.index(v[1]) + 1 if len(v) > 1 and v[1] in CN_DIGITS else 0)
    if v.startswith('一百') or v.startswith('百'):
        rest = v[2:] if v.startswith('一百') else v[1:]
        return 100 + (CN_DIGITS.index(rest[0]) + 1 if rest and rest[0] in CN_DIGITS else 0)
    if '十' in v:
        a, b = v.split('十', 1)
        return ((CN_DIGITS.index(a) + 1) if a else 1) * 10 + \
               ((CN_DIGITS.index(b) + 1) if b else 0)
    return CN_NUM.get(v)


# 由長到短匹配序號，排除以數字起首的專詞（十誦／十住／十輪／十方／十戒／十三僧殘／十五出界／六聚）
ORD_G2 = r'(?!(?:住|誦|輪|方|戒|聚|僧殘|出界))'
ORD_G1 = r'(?!(?:住|誦|輪|方|戒|三僧殘|五出界))'
ORD_CORE = ('初|一百[〇零]?[一二三四五六七八九]?|百[〇零]?[一二三四五六七八九]|'
            '[二三四五六七八九]十(?:[一二三四五六七八九]' + ORD_G2 + r')?' + ORD_G1 + r'|'
            '十(?:[一二三四五六七八九]' + ORD_G2 + r')?' + ORD_G1 + r'|'
            '[一二三四五六七八九]')
ORD_KP = r'(?:第)?(?:' + ORD_CORE + r')'

# 「下品／下卷／下半偈／下文／下科」等為完整科名詞，非起字提示「某下」
XIA_TAG_RE = re.compile(r'^(注?[一-鿿]下)(?=[一-鿿])(?!品|卷|半偈|文|科)')
TAIL_CIRC_RE = re.compile(r'([○〇]+)$')
TAIL_CNT_RE = re.compile(
    r'(\((?:[一二三四五六七八九十廿卅\d]+|如文)\)|（(?:[一二三四五六七八九十廿卅\d]+|如文)）)+$')
TAIL_PAREN_RE = re.compile(r'([\(（][^\)）]{1,4}[\)）])$')
ORD_REF_RE = re.compile(r'[（(]第([一二三四五六七八九十百]+)[）)]')
PURE_NUM_RE = re.compile(r'^(?:[一二三四五六七八九十廿卅百〇零\d]+|如文)$')


def is_count_paren(content):
    """括號內容是否為子科數（純數字且介於 1–100，排除 (五百)、(百一) 等出處提示）。"""
    if not PURE_NUM_RE.match(content):
        return False
    v = cn_num_val(content)
    return v is not None and 1 <= v <= 100


def split_label(t, is_paren_cue=False):
    """科名顯示切分器（保留原字，不改字）：
    切出 lead(○▲)／num(序號)／title／count(子科數)／ord_ref(經文節次)／cue(起字)／ruwen／tail_c。"""
    raw = t or ''
    s = raw.strip()
    lead = ''
    while s and s[0] in '○〇▲':
        lead += s[0]
        s = s[1:]
    tail_c = ''
    m = TAIL_CIRC_RE.search(s)
    if m:
        tail_c = m.group(1)
        s = s[:m.start()]
    ord_ref = ''
    m = ORD_REF_RE.search(s)
    if m:
        ord_ref = m.group(1)
        s = (s[:m.start()] + s[m.end():]).strip()
    ruwen = bool(re.search(r'[（(]如文[）)]', s))
    s = re.sub(r'[（(]如文[）)]', '', s).strip()
    count_val, count_raw = None, ''
    while True:
        m = TAIL_CNT_RE.search(s)
        if not m:
            break
        nums = re.findall(r'[（(]([^）)]+)[）)]', m.group(0))
        if not nums or not is_count_paren(nums[-1]):
            break
        count_raw = m.group(0) + count_raw
        count_val = cn_num_val(nums[-1])
        s = s[:m.start()].strip()
    cue, cue_tail = '', False
    if is_paren_cue:
        m = TAIL_PAREN_RE.search(s)
        if m and not is_count_paren(m.group(1)[1:-1]):
            cue, cue_tail = m.group(1)[1:-1].strip(), True
            s = s[:m.start()].strip()
    num = ''
    if s.startswith('十二不定'):
        num, s = '十', s[1:]
    else:
        m = re.match(r'^(' + ORD_KP + r')', s)
        if m and len(s) > m.end():
            num = m.group(1)
            s = s[m.end():]
    if not is_paren_cue and num and len(num) > 1 and num.endswith('十') \
            and re.match(r'^下[一-鿿]', s):
        s = num[-1] + s
        num = num[:-1]
    if not is_paren_cue and num:
        m = XIA_TAG_RE.match(s)
        if m:
            cue, s = m.group(1), s[m.end():].strip()
    return {'lead': lead, 'num': num, 'title': s or raw.strip(), 'count': count_val,
            'count_raw': count_raw, 'cue': cue, 'cue_tail': cue_tail,
            'ord_ref': ord_ref, 'ruwen': ruwen, 'tail_c': tail_c, 'orig': raw}


def cue_tip_text(cue):
    if not cue:
        return ''
    return ('起「%s」以下' % cue[:-1]) if cue.endswith('下') else ('正文起首「%s」' % cue.strip('()（）'))


def parse_kp_label(t, is_paren_cue=False):
    p = split_label(t, is_paren_cue=is_paren_cue)
    lead = p['lead']
    p['num'] = ('○' if ('○' in lead or '〇' in lead) else '') + p['num']
    return p


def node_label_html(raw_t, is_paren_cue=False, actual_ch=None):
    """結構化渲染科判樹節點標籤（保留原字、○ 與 data-orig 異體字）。"""
    p = split_label(raw_t, is_paren_cue=is_paren_cue)
    parts = []
    if p['lead'] or p['num']:
        parts.append('<b class="kn">%s</b>' % circle(p['lead'] + p['num']))
    if p['cue'] and not p['cue_tail']:
        parts.append('<em class="kc">%s</em>' % esc(p['cue']))
    if p['title']:
        parts.append(circle(p['title']))
    if p['cue'] and p['cue_tail']:
        parts.append('<em class="kc">%s</em>' % circle('(%s)' % p['cue']))
    if p['ord_ref']:
        parts.append('<span class="kp-ord" title="底本標註：對應正文第%s節">(第%s)</span>'
                     % (esc(p['ord_ref']), esc(p['ord_ref'])))
    if p['ruwen']:
        parts.append('<span class="kp-ruwen">如文</span>')
    if p['count_raw']:
        warn = (actual_ch is not None and not p['ruwen'] and actual_ch != p['count'])
        if warn:
            parts.append('<i class="kq kp-count-warn" title="底本標 %d 科，其下實有 %d 科">%s</i>'
                         % (p['count'], actual_ch, esc(p['count_raw'])))
        else:
            parts.append('<i class="kq">%s</i>' % esc(p['count_raw']))
    if p['tail_c']:
        parts.append(circle(p['tail_c']))
    return ''.join(parts)


def short_pill(t):
    s = (t or '').strip().lstrip('○〇▲').rstrip('○〇').strip()
    s = re.sub(r'[（(](?:[一二三四五六七八九十\d]+|如文)[）)]$', '', s).strip()
    s = re.sub(r'分$', '', s) if len(s) > 4 else s
    return s


def major_vol(vols):
    v = vols[0] if vols else ''
    m = re.match(r'^卷([上中下一二三四])', v)
    if not m:
        return v or '全書'
    c = m.group(1)
    if c in '1234':
        c = '一二三四'[int(c) - 1]
    return '卷' + c


def tree_html(nodes, links, path2aid, cbeta, path='', fallback='', open_depth=3, depth=0,
              path2text=None, is_paren_cue=False):
    """科判總表階層樹；每條連到「原文｜白話」對應科名行。"""
    if not nodes:
        return ''
    out = ['<ul class="kp-tree kp-lv%d">' % min(depth, 10)]
    for i, n in enumerate(nodes):
        p = '%s/%d' % (path, i)
        has_ch = bool(n['c'])
        d0 = depth + 1
        open_attr = ' open' if (d0 < open_depth and has_ch) else ''
        url = links.get(p) or fallback
        if not url:
            q = p
            while '/' in q:
                q = q.rsplit('/', 1)[0]
                if q in links:
                    url = links[q]
                    break
        aid = path2aid.get(p) or ('kp-node-' + p.replace('/', '-'))
        id_attr = ' id="%s"' % aid
        cb_attr = (' data-cbeta="%s"' % cbeta[p]) if cbeta.get(p) else ''
        wrap_attr = ' data-wrap="1"' if n.get('wrap') else ''
        crumb = esc((path2text or {}).get(p, ''))
        text = node_label_html(n['t'], is_paren_cue=is_paren_cue, actual_ch=len(n['c']))
        if n.get('wrap'):
            text = '<span class="kp-wrap" title="原典 ○ 折行續前">↳ 續前</span>' + text
        if has_ch:
            if url:
                text = ('<span class="kp-t">%s</span>'
                        '<a class="kp-a kp-go" href="%s" title="前往正文對應段" aria-label="前往正文">↗</a>'
                        % (text, url))
            else:
                text = '<span class="kp-t">%s</span>' % text
            out.append('<li class="kp-item has-ch lv%d"%s%s%s data-crumb="%s">'
                       '<details data-depth="%d"%s><summary>%s</summary>%s</details></li>'
                       % (min(d0, 10), id_attr, cb_attr, wrap_attr, crumb, d0, open_attr,
                          text,
                          tree_html(n['c'], links, path2aid, cbeta, p, fallback,
                                    open_depth, d0, path2text, is_paren_cue=is_paren_cue)))
        else:
            if url:
                text = '<a class="kp-a" href="%s">%s</a>' % (url, text)
            else:
                text = '<span class="kp-t">%s</span>' % text
            out.append('<li class="kp-item lv%d"%s%s%s data-crumb="%s">%s</li>'
                       % (min(d0, 10), id_attr, cb_attr, wrap_attr, crumb, text))
    out.append('</ul>')
    return ''.join(out)


def block_box(root, links, path2aid, cbeta, first_target, open_first, item_unit,
              open_depth=3, path2text=None, is_leaf_ptr=False, is_paren_cue=False,
              subindex_html=''):
    n = count(root['c'])
    ch_link = ('<a class="kp-ch" href="%s">正文 ↗</a>' % first_target) if first_target else ''
    root_lbl = node_label_html(root['t'], is_paren_cue=is_paren_cue, actual_ch=len(root['c']))
    if n == 0:
        sc = ('欠科' if '欠科' in root['t']
              else ('原典無子科（正文略提）' if is_leaf_ptr else '單科'))
        return ('<section class="kp-block kp-block-leaf" id="%s">'
                '<div class="kp-sec kp-sec-leaf"><span class="kp-st">%s</span>'
                '<span class="kp-sc">%s</span>%s</div></section>'
                % (esc(root['id']), root_lbl, sc, ch_link))
    sc = '%s %s' % (fmt(n), item_unit)
    open_attr = ' open' if open_first else ''
    return ('<section class="kp-block" id="%s">'
            '<details class="kp-sec" data-depth="0"%s><summary><span class="kp-st">%s</span>'
            '<span class="kp-sc">%s</span>%s</summary>%s%s</details></section>'
            % (esc(root['id']), open_attr, root_lbl,
               sc, ch_link, subindex_html,
               tree_html(root['c'], links, path2aid, cbeta, root['id'], first_target,
                         open_depth, 0, path2text, is_paren_cue=is_paren_cue)))


def inline_html(rec, back_id=None, is_paren_cue=False, actual_ch=None):
    """段內嵌科：插在原文表定字元偏移 off 處，不拆 pair、不增加搜尋索引項。"""
    p = parse_kp_label(rec['t'], is_paren_cue=is_paren_cue)
    target = back_id or rec['_aid']
    num = ('<span class="kp-num">%s</span>' % circle(p['num'])) if p['num'] else ''
    cnt = ''
    if p['count']:
        if actual_ch is not None and not p['ruwen'] and actual_ch != p['count']:
            cnt = ('<span class="kp-count kp-count-warn" title="底本標 %d 科，其下實有 %d 科">%d科'
                   '<i aria-hidden="true">?</i></span>' % (p['count'], actual_ch, p['count']))
        else:
            cnt = '<span class="kp-count">%d科</span>' % p['count']
    ordh = ('<span class="kp-ord" title="底本標註：對應正文第%s節">(第%s)</span>'
            % (esc(p['ord_ref']), esc(p['ord_ref']))) if p.get('ord_ref') else ''
    tip = p['orig'] + (('（%s）' % cue_tip_text(p['cue'])) if p['cue'] else '')
    return ('<span class="kp-inline" id="%s" title="%s">%s'
            '<span class="kp-title">%s</span>%s%s'
            '<button type="button" class="kp-locate" data-aid="%s" data-tn="%s" '
            'title="在側欄科判樹定位" aria-label="定位科判">↗</button></span>'
            % (rec['_aid'], esc(tip), num, circle(p['title']), ordh, cnt, rec['_aid'], target))


def parse_o_chars(o_html):
    """將原文 HTML 轉為 (inner, base, tail, shift, chars, cnt) 供段內精確插科。"""
    i = o_html.find('class="seg-prose"')
    if i >= 0:
        j = o_html.find('>', i) + 1
        k = o_html.find('</div>', j)
        if k < 0:
            return None
        inner, base, tail = o_html[j:k], o_html[:j], o_html[k:]
    else:
        inner, base, tail = o_html, '', ''
    mlab = re.match(r'^【[^】]+】', inner)
    shift = len(mlab.group(0)) if mlab and not inner.startswith('<') else 0
    chars, cnt = [], 0
    for m in re.finditer(r'<[^>]+>|[^<]+', inner):
        if m.group(0).startswith('<'):
            continue
        hpos = m.start()
        for ch in m.group(0):
            chars.append((hpos, ch))
            hpos += 1
        cnt += len(m.group(0))
    return inner, base, tail, shift, chars, cnt


def insert_inline(o_html, markers):
    """嚴格依表定 off 字元偏移一次插入同段所有 `.kp-inline`，不做句首退回。

    markers: [(off, marker_html), ...]，依科判順序（父→子）傳入。
    兼容兩種原文結構：尼鈔／義鈔 `<div class="seg-prose">…</div>`，
    以及合編行事鈔 `<div class="o">【鈔文】…</div>`（扣除標籤前綴）。
    """
    parsed = parse_o_chars(o_html)
    if parsed is None:
        return o_html
    inner, base, tail, shift, chars, cnt = parsed
    by_pos = {}
    for off, marker in markers:
        t = max(0, min(off + shift, cnt))
        hp = chars[t][0] if t < len(chars) else len(inner)
        by_pos.setdefault(hp, []).append(marker)
    for hp in sorted(by_pos, reverse=True):
        inner = inner[:hp] + ''.join(by_pos[hp]) + inner[hp:]
    return base + inner + tail


def next_elem_id(base, seen):
    """同一段前渲染多個節點時，產生 aid／aid-2／aid-3 …的唯一元素 ID。"""
    if base not in seen:
        return base
    n = 2
    while ('%s-%d' % (base, n)) in seen:
        n += 1
    return '%s-%d' % (base, n)


# 功能性科名（結構過渡科／問答科）純視覺淡色標記，供「精簡」模式 CSS 切換
STRUCT_TITLE_RE = re.compile(
    r'^(?:初|二|三|四|五|六|七|八|九|十)*(?:標章|標名|標舉|標示|標列|標分|牒章|結略|結指|結示|結勸|結告|總結|雙結|列標舉)$')
QA_TITLE_RE = re.compile(
    r'^(?:初|[二三四五六七八九十]+)*(?:問|答|問答|敘問|答釋|答通|通問|別答|釋疑|釋難|釋妨)'
    r'|[問答]$|(?:以難|轉難)$')
QA_EXCL_RE = re.compile(
    r'(?:不應答|對答|答法|無答|出問|問難|問遮|問和|問師|問僧|問年|問乞|問成|問體|問法|問名|問數)')


def head_html(rec, short=None, back_id=None, depth=None, full_path='', struct=False,
              css_lv=None, indent_d=None, elem_id=None, is_paren_cue=False, actual_ch=None):
    """結構化科判行：序號／科名／N科／側欄定位紐，依深度分級（lv1–lv8）。"""
    raw_lbl = short or rec['t']
    p = parse_kp_label(raw_lbl, is_paren_cue=is_paren_cue)
    lv = max(1, min(css_lv if css_lv is not None else (depth if depth is not None else rec['depth']), 8))
    aid = elem_id or rec['_aid']
    target = back_id or aid
    src = 'X0727 科文（結構母科）' if struct and rec.get('_book') == 'yeshu' else (
        'X0713 科文（結構母科）' if struct and rec.get('_book') == 'jieshu' else (
            'X0727 科文／X0728 原書排科' if rec.get('_book') == 'yeshu' else (
                'X0713 科文／X0714 原書排科' if rec.get('_book') == 'jieshu' else '底本原科判')))
    tip = '%s：%s' % (src, raw_lbl if struct else rec['t'])
    ctip = cue_tip_text(p['cue'])
    if ctip:
        tip += '（%s）' % ctip
    title_attr = (' title="%s"' % esc(tip))
    num_html = ('<span class="kp-num">%s</span>' % circle(p['num'])) if p['num'] else ''
    cue_html = ('<span class="kp-cue">%s</span>' % esc(p['cue'])) if p['cue'] else ''
    cnt_html = ''
    if p['count']:
        if actual_ch is not None and not p['ruwen'] and actual_ch != p['count']:
            cnt_html = ('<span class="kp-count kp-count-warn" title="底本標 %d 科，其下實有 %d 科">%d科'
                        '<i aria-hidden="true">?</i></span>'
                        % (p['count'], actual_ch, p['count']))
        else:
            cnt_html = ('<span class="kp-count" title="下分 %d 科">%d科</span>'
                        % (p['count'], p['count']))
    ruwen_html = '<span class="kp-ruwen">如文</span>' if p['ruwen'] else ''
    ord_html = ('<span class="kp-ord" title="底本標註：對應正文第%s節">(第%s)</span>'
                % (esc(p['ord_ref']), esc(p['ord_ref']))) if p.get('ord_ref') else ''
    cb_attr = (' data-cbeta="%s"' % rec['note']) if rec.get('note') and not struct else ''
    path_attr = (' data-path="%s"' % esc(full_path)) if full_path else ''
    st_cls = ' kp-struct' if struct else ''
    tt = (p['title'] or '').strip()
    role_cls = ''
    if STRUCT_TITLE_RE.match(tt):
        role_cls = ' kp-role-mark'
    elif (actual_ch is None or actual_ch == 0) and QA_TITLE_RE.search(tt) and not QA_EXCL_RE.search(tt):
        role_cls = ' kp-role-qa'
    st_style = (' style="--d:%d"' % max(1, min(indent_d, 8))) if indent_d is not None else ''
    return ('<div class="kp-head lv%d%s%s" data-depth="%d" id="%s"%s%s%s%s'
            ' role="heading" aria-level="%d">'
            '%s%s<span class="kp-title">%s</span>%s%s%s'
            '<button type="button" class="kp-locate" data-aid="%s" data-tn="%s" '
            'title="定位科判（側欄樹）" aria-label="定位科判">↗</button>'
            '</div>'
            % (lv, st_cls, role_cls, lv, aid, cb_attr, path_attr, st_style, title_attr,
               min(lv + 2, 6),
               num_html, cue_html, circle(p['title']), ord_html, cnt_html, ruwen_html,
               aid, target))


def tools_html(has_notes=False, has_triangle=False, is_native=False):
    """科判頁專屬工具列：頁內篩選、展開收合、記號／行號／異體字／校勘、複製連結。"""
    anchor_note = ('<li><b>[科NN]</b>：CBETA 排科本原書錨點，可點「CBETA 行號」顯示以便學術核對。</li>'
                   if is_native else
                   '<li><b>頁檔:段落</b>：對應正文分頁與段落錨點（順序編號 <code>kp-*</code>），'
                   '可點「對照錨點」顯示以便核對。</li>')
    return (
        '<div class="kp-tools" role="group" aria-label="科判頁工具">'
        '<label class="kp-filter"><span>篩選科名</span>'
        '<input id="kp-filter" type="search" placeholder="輸入關鍵字，保留母科路徑…" autocomplete="off"></label>'
        '<button type="button" data-kp="depth2">展開至 2 層</button>'
        '<button type="button" data-kp="depth3">展開至 3 層</button>'
        '<button type="button" data-kp="expand">全部展開</button>'
        '<button type="button" data-kp="collapse">全部收合</button>'
        '<button type="button" data-kp="circle" aria-pressed="false">隱藏 ○ 記號</button>'
        '<button type="button" data-kp="cbeta" aria-pressed="false">%s</button>'
        % ('CBETA 行號' if is_native else '對照錨點') +
        '<button type="button" data-kp="variant" aria-pressed="false">底本異體字</button>'
        + ('<button type="button" data-kp="collation" aria-pressed="false">隱藏校勘註</button>' if has_notes else '') +
        '<button type="button" data-kp="copy">複製本頁連結</button>'
        '<span class="kp-count" id="kp-count" aria-live="polite"></span>'
        '</div>'
        '<div class="kp-breadcrumb" id="kp-breadcrumb" aria-live="polite">科判總覽</div>'
        '<details class="kp-guide"><summary>如何閱讀科判</summary><div class="kp-guide-body">'
        '<p>點葉節點科名、母科右側「↗」或「正文 ↗」可直達正文中該科名行與其下方的原文｜白話對照段；'
        '母科標題本身用於展開／收合；正文科名行的「↗」可定位側欄科判樹（Alt+點擊開啟本頁）。'
        '上方路徑列（麵包屑）每一段都可點，直接跳回該層母科；太長時自動省略前段，只保留末幾層。</p>'
        '<p class="kp-legend" aria-label="科名標記圖例">'
        '<b>圖例</b>'
        '<span><i class="kp-num">二</i> 序號（初、二、三…）</span>'
        '<span><i class="kp-cue">光下</i> 起字（所牒正文的起首字）</span>'
        '<span><i class="kp-ord">(第二)</i> 底本標註的節次</span>'
        '<span><i class="kp-count">3科</i> 底下再分幾科</span>'
        '<span><i class="kp-count kp-count-warn">2科<i aria-hidden="true">?</i></i> 底本標數與實有科數不符</span>'
        '<span><i class="kp-ruwen">如文</i> 細目見正文，不另別科</span>'
        '<span><i class="kp-cue">○</i> 原典折行記號／<i class="kp-cue">↳ 續前</i> 折行接回（部分典籍適用）</span>'
        '<span class="kp-legend-struct">淡色＝結構過渡科（標章、結略等）或問答科（問、答、釋疑等），「精簡」模式只留實質科名</span>'
        '</p>'
        '<ul><li><b>(二)、(三)</b>：該科底下再分幾科（因原典科判比正文排科細，相鄰數科可能共用同一正文排科錨點，屬正常現象）。</li>'
        '<li><b>某下</b>：以所牒正文起首字標示科文所屬位置（如「光下」指「光師所撰…」以下）。</li>'
        '<li><b>○</b>：原典紙本折行另起一列的記號；已於建置期還原為完整邏輯樹，'
        '「↳ 續前」標示由折行接回的科目（部分典籍適用），可點「隱藏 ○ 記號」切換原典折行標記顯示。</li>'
        '<li><b>(如文)</b>：細目見正文，不另別科。</li>'
        + anchor_note
        + ('<li><b>▲</b>：原典分卷／大科分界標記（如「▲中卷分」），非科名序號。</li>'
           '<li><b>○十二不定</b>：應讀作「十、二不定」，非「第十二」。</li>' if has_triangle else '') +
        '</ul></div></details>'
    )


def page_script():
    """頁內專屬互動：篩選（保留母科路徑）、展開收合、記號／行號切換、捲動路徑。"""
    return """<script>
(function(){
  var box=document.getElementById('kp-main'); if(!box) return;
  var input=document.getElementById('kp-filter'), cnt=document.getElementById('kp-count');
  var crumb=document.getElementById('kp-breadcrumb');
  var blocks=[].slice.call(box.querySelectorAll('.kp-block'));
  function selfHeadOf(li){
    return li.querySelector(':scope > details > summary')||li.querySelector(':scope > a.kp-a');
  }
  function titleText(head){
    var t=head&&head.querySelector('.kp-t'); if(!t) return '';
    var s='';
    for(var n=0;n<t.childNodes.length;n++){
      var c=t.childNodes[n];
      if(c.nodeType===1&&(c.classList.contains('kc')||c.classList.contains('kq'))) continue;
      s+=c.textContent||'';
    }
    return s.replace(/[○↗]/g,'').trim();
  }
  var allItems=box.querySelectorAll('.kp-item');
  for(var k=0;k<allItems.length;k++){
    var sh=selfHeadOf(allItems[k]), t=titleText(sh);
    if(sh&&allItems[k].getAttribute('data-cbeta'))
      sh.setAttribute('data-cbeta',allItems[k].getAttribute('data-cbeta'));
    if(/^(?:初|二|三|四|五|六|七|八|九|十)*(?:標章|標名|標舉|標示|標列|標分|牒章|結略|結指|結示|結勸|結告|總結|雙結)$/.test(t))
      allItems[k].classList.add('kp-role-mark');
    else if(!allItems[k].classList.contains('has-ch')&&__QA_RE__.test(t)&&!__QA_EXCL__.test(t))
      allItems[k].classList.add('kp-role-qa');
  }
  var VARMAP=__VARMAP__;
  function normVar(s){ return (s||'').replace(/[__VARCHARS__]/gu,function(c){return VARMAP[c]||c;}); }
  var HASH_RE=/^#(kp-|tn-|chap-|vol-|vtoc-|n\\d+$|x\\d+$|k\\d+$|y\\d+$|j\\d+$)/;
  var chaps=[].slice.call(box.querySelectorAll('details.kp-chap-group'));
  var vols=[].slice.call(box.querySelectorAll('.kp-vol-group'));
  function setDepth(n){
    if(n>=1){
      for(var c=0;c<chaps.length;c++) chaps[c].open=true;
    }
    var ds=box.querySelectorAll('details[data-depth]');
    for(var i=0;i<ds.length;i++) ds[i].open=(Number(ds[i].getAttribute('data-depth'))<n);
  }
  function openTo(id,doScroll){
    var el=document.getElementById(id); if(!el) return;
    if(el.tagName==='DETAILS'){
      el.open=true;
    } else if(el.tagName==='SECTION'){
      var sd=el.querySelector(':scope > details.kp-sec');
      if(sd) sd.open=true;
    }
    var p=el.parentElement;
    while(p&&p!==box){
      if(p.tagName==='DETAILS') p.open=true;
      p=p.parentElement;
    }
    var sec=el.closest('.kp-block'), li=el.closest('.kp-item');
    var cg=el.closest('.kp-chap-group'), vg=el.closest('.kp-vol-group');
    if((li&&li.style.display==='none')||(sec&&sec.style.display==='none')||
       (cg&&cg.style.display==='none')||(vg&&vg.style.display==='none')){
      input.value='';
      applyFilter();
    }
    el.classList.add('kp-hl');
    setTimeout(function(){el.classList.remove('kp-hl');},2600);
    if(doScroll!==false&&el.scrollIntoView){
      requestAnimationFrame(function(){requestAnimationFrame(function(){
        el.scrollIntoView({block:'start',behavior:'smooth'});
      });});
    }
  }
  if(location.hash&&HASH_RE.test(location.hash)){
    setTimeout(function(){openTo(location.hash.slice(1),false);},60);
  }
  window.addEventListener('hashchange',function(){
    if(HASH_RE.test(location.hash)) openTo(location.hash.slice(1),false);
  });
  function applyFilter(){
    var q=normVar((input.value||'').trim().toLowerCase()); var hits=0, chapHits=0;
    function walk(li){
      var head=li.querySelector(':scope > details > summary')||li.querySelector(':scope > a.kp-a');
      var self=!q||(head&&normVar(head.textContent.replace(/[○↗]/g,'')).toLowerCase().indexOf(q)>=0);
      var kids=[].slice.call(li.querySelectorAll(':scope > details > ul > li'));
      var any=false;
      for(var j=0;j<kids.length;j++) if(walk(kids[j])) any=true;
      var hit=self||any;
      li.style.display=hit?'':'none';
      if(q&&any){var d=li.querySelector(':scope > details'); if(d) d.open=true;}
      if(q&&self) hits++;
      return hit;
    }
    for(var i=0;i<blocks.length;i++){
      var ul=blocks[i].querySelector(':scope > details > ul');
      var st=blocks[i].querySelector('.kp-st');
      var rootSelf=!q||(st&&normVar(st.textContent.replace(/○/g,'')).toLowerCase().indexOf(q)>=0);
      if(!ul){
        blocks[i].style.display=rootSelf?'':'none';
        if(q&&rootSelf) hits++;
        continue;
      }
      var items=[].slice.call(ul.children);
      var any=false;
      for(var j=0;j<items.length;j++) if(walk(items[j])) any=true;
      var bHit=!q||rootSelf||any;
      blocks[i].style.display=bHit?'':'none';
      if(q&&bHit){
        if(rootSelf&&!any) hits++;
        var bd=blocks[i].querySelector(':scope > details.kp-sec');
        if(bd&&any) bd.open=true;
      }
      var bsub=blocks[i].querySelector(':scope > details > .kp-subindex');
      if(bsub) bsub.style.display=q?'none':'';
    }
    for(var c=0;c<chaps.length;c++){
      var cbs=chaps[c].querySelectorAll('.kp-block');
      var cAny=false;
      for(var bi2=0;bi2<cbs.length;bi2++) if(cbs[bi2].style.display!=='none'){cAny=true; break;}
      var cTitle=chaps[c].querySelector('.kp-chap-title');
      var cSelf=cTitle&&normVar(cTitle.textContent).toLowerCase().indexOf(q)>=0;
      var showC=!q||cAny||cSelf;
      chaps[c].style.display=showC?'':'none';
      if(q&&showC){chaps[c].open=true; chapHits++;}
      if(q&&cSelf&&!cAny){
        for(var bi3=0;bi3<cbs.length;bi3++){
          cbs[bi3].style.display='';
          var bd3=cbs[bi3].querySelector(':scope > details.kp-sec'); if(bd3) bd3.open=true;
          hits+=cbs[bi3].querySelectorAll('.kp-item').length;
        }
      }
      var sub=chaps[c].querySelector('.kp-subindex');
      if(sub) sub.style.display=q?'none':'';
    }
    for(var v=0;v<vols.length;v++){
      var vcs=vols[v].querySelectorAll('.kp-chap-group');
      var vAny=false;
      for(var ci=0;ci<vcs.length;ci++) if(vcs[ci].style.display!=='none'){vAny=true; break;}
      vols[v].style.display=(!q||vAny)?'':'none';
    }
    if(q){
      cnt.textContent=chaps.length?('符合 '+hits.toLocaleString()+' 科（'+chapHits+' 篇）'):('符合 '+hits.toLocaleString()+' 科');
    } else {
      cnt.textContent='';
    }
  }
  input.addEventListener('input',applyFilter);
  box.addEventListener('click',function(e){
    var lnk=e.target.closest('a[href^="#"]');
    if(lnk){
      var h=lnk.getAttribute('href');
      if(HASH_RE.test(h)){
        e.preventDefault(); e.stopPropagation();
        if(history.pushState) history.pushState(null,'',h); else location.hash=h;
        openTo(h.slice(1),true);
      }
    }
    var b=e.target.closest('button[data-kp]'); if(!b) return;
    var act=b.getAttribute('data-kp');
    if(act==='expand'||act==='collapse'){
      var open=(act==='expand');
      for(var c=0;c<chaps.length;c++) chaps[c].open=open;
      var ds=box.querySelectorAll('.kp-block details, .kp-tree details');
      for(var i=0;i<ds.length;i++) ds[i].open=open;
    } else if(act==='depth2'||act==='depth3'){
      setDepth(act==='depth2'?2:3);
    } else if(act==='circle'){
      var on=box.classList.toggle('kp-hide-circle');
      b.setAttribute('aria-pressed',on?'true':'false');
    } else if(act==='cbeta'){
      var on2=box.classList.toggle('kp-view-cbeta');
      b.setAttribute('aria-pressed',on2?'true':'false');
    } else if(act==='variant'){
      var on3=box.classList.toggle('kp-view-origvar');
      var vs=box.querySelectorAll('.kp-var[data-orig]');
      for(var vi=0;vi<vs.length;vi++)
        vs[vi].textContent=on3?vs[vi].getAttribute('data-orig'):vs[vi].getAttribute('data-norm');
      b.setAttribute('aria-pressed',on3?'true':'false');
    } else if(act==='collation'){
      var on4=box.classList.toggle('kp-hide-collation');
      b.setAttribute('aria-pressed',on4?'true':'false');
    } else if(act==='copy'){
      var url=location.href.split('#')[0]+(crumb.getAttribute('data-aid')?'#'+crumb.getAttribute('data-aid'):'');
      var old=b.textContent;
      function fallback(){
        var ta=document.createElement('textarea');
        ta.value=url; ta.style.cssText='position:fixed;opacity:0';
        document.body.appendChild(ta); ta.select();
        try{document.execCommand('copy');b.textContent='已複製 ✓';}
        catch(err){b.textContent='複製失敗，請手動複製';}
        ta.remove();
        setTimeout(function(){b.textContent=old;},1400);
      }
      if(navigator.clipboard&&navigator.clipboard.writeText){
        navigator.clipboard.writeText(url).then(function(){
          b.textContent='已複製 ✓';
          setTimeout(function(){b.textContent=old;},1400);
        },fallback);
      } else fallback();
    }
  });
  var printState=null;
  window.addEventListener('beforeprint',function(){
    printState=[];
    var ds=box.querySelectorAll('details');
    for(var pi=0;pi<ds.length;pi++){printState.push(ds[pi].open);ds[pi].open=true;}
  });
  window.addEventListener('afterprint',function(){
    if(!printState) return;
    var ds=box.querySelectorAll('details');
    for(var pi=0;pi<ds.length&&pi<printState.length;pi++) ds[pi].open=printState[pi];
    printState=null;
  });
  var ticking=false;
  function renderCrumb(segs){
    var shown=segs.slice();
    if(shown.length>5) shown=shown.slice(shown.length-5);
    var html='';
    if(shown.length<segs.length) html+='<span class="kp-crumb-sep">… › </span>';
    for(var i=0;i<shown.length;i++){
      var it=shown[i], t=(it.text||'').replace(/</g,'&lt;');
      if(it.id) html+='<a href="#'+it.id+'">'+t+'</a>';
      else html+='<span>'+t+'</span>';
      if(i<shown.length-1) html+='<span class="kp-crumb-sep"> › </span>';
    }
    if(!html) html='<span>科判總覽</span>';
    if(crumb.innerHTML!==html) crumb.innerHTML=html;
    crumb.setAttribute('data-aid',segs.length?(segs[segs.length-1].id||''):'');
  }
  function updateCrumb(){
    var segs=[], bi=-1;
    var barEl=document.querySelector('.topbar');
    var kph=parseFloat(getComputedStyle(document.documentElement).getPropertyValue('--kp-bar-h'))||0;
    var y=(barEl?barEl.getBoundingClientRect().height:0)+kph+24;
    for(var i=0;i<blocks.length;i++){
      if(blocks[i].style.display==='none') continue;
      if(blocks[i].getBoundingClientRect().top<=y){
        bi=i;
      }
    }
    if(bi>=0){
      var cg2=blocks[bi].closest('.kp-chap-group');
      if(cg2){
        var ct=cg2.querySelector('.kp-chap-title');
        segs.push({id:cg2.id||'',text:(ct?ct.textContent:'').trim()});
      }
      var st=blocks[bi].querySelector('.kp-st');
      segs.push({id:blocks[bi].id,text:(st?st.textContent:'').trim()});
      var items=blocks[bi].querySelectorAll('.kp-item[id]');
      for(var j=0;j<items.length;j++){
        var r=items[j].getBoundingClientRect();
        if(r.top>y) break;
        if(r.bottom>0&&items[j].offsetParent!==null){
          var trail=[], el=items[j];
          while(el&&el!==blocks[bi]){
            if(el.id||el.getAttribute('data-crumb')) trail.unshift({id:el.id,t:(el.getAttribute('data-crumb')||'').replace(/○/g,'').trim()});
            el=el.parentElement;
          }
          if(trail.length){
            segs=segs.slice(0,2).concat(trail.map(function(x){return {id:x.id,text:x.t};}));
          } else {
            segs=segs.slice(0,2).concat([{id:items[j].id,text:items[j].textContent.replace(/[○↗]/g,'').trim()}]);
          }
        }
      }
    }
    renderCrumb(segs);
    ticking=false;
  }
  window.addEventListener('scroll',function(){
    if(!ticking){ticking=true;requestAnimationFrame(updateCrumb);}
  },{passive:true});
})();
</script>"""\
        .replace('__VARMAP__', json.dumps(dict(VARIANTS, **VARIANTS_JS_EXTRA), ensure_ascii=False))\
        .replace('__VARCHARS__', ''.join(dict(VARIANTS, **VARIANTS_JS_EXTRA).keys()))\
        .replace('__QA_RE__', '/' + QA_TITLE_RE.pattern + '/')\
        .replace('__QA_EXCL__', '/' + QA_EXCL_RE.pattern + '/')


def body_tools_html(page_rows, short_by_aid=None, depth_by_aid=None, drawer_entries=None,
                    is_paren_cue=False):
    """正文頁科判工具列：顯示模式、側欄科判樹抽屜、吸頂科判路徑。"""
    short_by_aid = short_by_aid or {}
    depth_by_aid = depth_by_aid or {}
    items = []
    if drawer_entries is not None:
        for e in drawer_entries:
            p = parse_kp_label(e['label'], is_paren_cue=is_paren_cue)
            num = ('<span class="kp-num">%s</span>' % circle(p['num'])) if p['num'] else ''
            cue = ('<span class="kp-cue">%s</span>' % esc(p['cue'])) if p['cue'] else ''
            ordh = ('<span class="kp-ord">(第%s)</span>' % esc(p['ord_ref'])) if p.get('ord_ref') else ''
            cls = ' class="is-struct"' if e.get('struct') else ''
            dl = max(0, int(e.get('dl', 0)))
            items.append('<li id="d-%s" data-aid="%s"%s data-dl="%d" style="--dl:%d"><a href="#%s">%s%s'
                         '<span class="kp-title">%s</span>%s%s</a></li>'
                         % (e['id'], e['id'], cls, dl, min(dl, 8), e['id'],
                            num, cue, circle(p['title']), ordh,
                            ('<span class="kp-count">%d科</span>' % p['count']) if p['count'] else ''))
    else:
        min_d = min((depth_by_aid.get(r['_aid'], r['depth']) for r in page_rows), default=1)
        for r in page_rows:
            lbl = short_by_aid.get(r['_aid']) or r['t']
            p = parse_kp_label(lbl, is_paren_cue=is_paren_cue)
            d_rel = max(0, depth_by_aid.get(r['_aid'], r['depth']) - min_d)
            num = ('<span class="kp-num">%s</span>' % circle(p['num'])) if p['num'] else ''
            cue = ('<span class="kp-cue">%s</span>' % esc(p['cue'])) if p['cue'] else ''
            ordh = ('<span class="kp-ord">(第%s)</span>' % esc(p['ord_ref'])) if p.get('ord_ref') else ''
            items.append('<li id="d-%s" data-aid="%s" data-dl="%d" style="--dl:%d"><a href="#%s">%s%s'
                         '<span class="kp-title">%s</span>%s%s</a></li>'
                         % (r['_aid'], r['_aid'], d_rel, min(d_rel, 8), r['_aid'], num, cue,
                            circle(p['title']), ordh,
                            ('<span class="kp-count">%d科</span>' % p['count']) if p['count'] else ''))
    ico = ('<svg class="kp-ico" viewBox="0 0 16 16" width="14" height="14" aria-hidden="true" '
           'focusable="false"><path d="M2 4h12M2 8h12M2 12h12" stroke="currentColor" '
           'stroke-width="1.6" stroke-linecap="round" fill="none"/></svg>')
    return (
        '<div class="kp-pagebar" id="kp-pagebar" role="region" aria-label="科判工具">'
        '<label>科判 <select id="kp-mode">'
        '<option value="full" selected>完整</option><option value="simple">精簡</option>'
        '<option value="hide">隱藏</option></select></label>'
        '<button type="button" id="kp-drawer-btn" aria-controls="kp-drawer" aria-expanded="false">'
        '科判樹 %s</button>'
        '<a class="kp-total-link" href="kepan.html" target="_blank" rel="noopener">全書科判總表 ↗</a>'
        '<button type="button" id="kp-copy-link" title="複製目前科判段落的直達連結">複製科判連結</button>'
        '<nav class="kp-crumb" id="kp-crumb" aria-label="目前科判路徑">科判路徑</nav>'
        '</div>'
        '<div class="kp-drawer-backdrop" id="kp-drawer-backdrop" hidden></div>'
        '<aside class="kp-drawer" id="kp-drawer" role="dialog" aria-modal="true" '
        'aria-label="本頁科判樹" hidden>'
        '<div class="kp-drawer-head"><b>本頁科判樹</b>'
        '<a href="kepan.html" target="_blank" rel="noopener">全書科判總表 ↗</a>'
        '<button type="button" id="kp-drawer-close" aria-label="關閉科判樹">✕</button></div>'
        '<div class="kp-drawer-nav"><button type="button" id="kp-prev">上一科</button>'
        '<button type="button" id="kp-next">下一科</button>'
        '<button type="button" id="kp-expand-all" aria-pressed="false">全部展開</button></div>'
        '<ul class="kp-drawer-list">%s</ul></aside>'
        % (ico, ''.join(items)))


def body_page_script():
    """正文頁互動：顯示模式、可點路徑、巢狀可摺疊抽屜、scroll-spy 同步、複製科判連結。"""
    return """<script>
(function(){
  var bar=document.getElementById('kp-pagebar'); if(!bar) return;
  var root=document.documentElement;
  var mode=document.getElementById('kp-mode'), drawer=document.getElementById('kp-drawer');
  var backdrop=document.getElementById('kp-drawer-backdrop');
  var dbtn=document.getElementById('kp-drawer-btn');
  var crumb=document.getElementById('kp-crumb');
  var heads=[].slice.call(document.querySelectorAll('.kp-head'));
  var curIdx=0, lastAid='';
  var MODES=['full','simple','hide'];
  function setMode(m){
    for(var i=0;i<MODES.length;i++){
      document.body.classList.remove('kp-mode-'+MODES[i]);
      root.classList.remove('kp-mode-'+MODES[i]);
    }
    document.body.classList.add('kp-mode-'+m);
    root.classList.add('kp-mode-'+m);
  }
  function applyMode(){
    var v=MODES.indexOf(mode.value)>=0?mode.value:'full';
    setMode(v);
    try{localStorage.setItem('kp_mode',v);}catch(e){}
    updateCrumb();
  }
  try{var m0=localStorage.getItem('kp_mode'); if(m0&&MODES.indexOf(m0)>=0) mode.value=m0;}catch(e){}
  setMode(mode.value); mode.addEventListener('change',applyMode);

  var list=drawer.querySelector('.kp-drawer-list');
  (function buildTree(){
    var items=[].slice.call(list.querySelectorAll(':scope > li'));
    if(!items.length) return;
    var stack=[];
    for(var i=0;i<items.length;i++){
      var li=items[i], dl=parseInt(li.getAttribute('data-dl')||'0',10);
      while(stack.length&&stack[stack.length-1].dl>=dl) stack.pop();
      if(stack.length){
        var par=stack[stack.length-1];
        var sub=par.li.querySelector(':scope > ul.kp-sub');
        if(!sub){sub=document.createElement('ul');sub.className='kp-sub';sub.hidden=true;par.li.appendChild(sub);}
        sub.appendChild(li);
        par.li.classList.add('has-ch');
      } else {
        list.appendChild(li);
      }
      stack.push({dl:dl,li:li});
    }
    var pars=list.querySelectorAll('li.has-ch');
    for(var k=0;k<pars.length;k++){
      var b=document.createElement('button');
      b.type='button'; b.className='kp-tw'; b.setAttribute('aria-expanded','false');
      b.setAttribute('aria-label','展開子科'); b.textContent='▸';
      pars[k].insertBefore(b,pars[k].firstChild);
    }
  })();
  var ancestorMap={};
  (function buildAncestors(){
    var lis=list.querySelectorAll('li[data-aid]');
    for(var i=0;i<lis.length;i++){
      var li=lis[i], chain=[], p=li.parentElement;
      while(p&&p!==list){
        if(p.tagName==='LI'&&p.getAttribute('data-aid')){
          var a=p.querySelector(':scope > a'), t=a?a.querySelector('.kp-title'):null;
          chain.unshift({id:p.getAttribute('data-aid'),label:t?t.textContent.trim():''});
        }
        p=p.parentElement;
      }
      ancestorMap[li.getAttribute('data-aid')]=chain;
    }
  })();
  function expandLi(li){
    var p=li;
    while(p&&p!==list){
      if(p.tagName==='LI'&&p.classList.contains('has-ch')){
        var sub=p.querySelector(':scope > ul.kp-sub');
        if(sub) sub.hidden=false;
        var tw=p.querySelector(':scope > .kp-tw');
        if(tw){tw.setAttribute('aria-expanded','true');tw.textContent='▾';}
      }
      p=p.parentElement;
    }
  }
  function markOn(aid){
    var items=list.querySelectorAll('li');
    for(var i=0;i<items.length;i++){
      var on=items[i].getAttribute('data-aid')===aid;
      items[i].classList.toggle('on',on);
      if(on) expandLi(items[i]);
    }
  }
  function openDrawer(id){
    drawer.hidden=false; if(backdrop) backdrop.hidden=false;
    dbtn.setAttribute('aria-expanded','true');
    if(id){markOn(id); var li=document.getElementById('d-'+id);
      if(li&&li.scrollIntoView) li.scrollIntoView({block:'center'});}
    var cl=document.getElementById('kp-drawer-close');
    if(cl&&cl.focus) cl.focus();
  }
  function closeDrawer(){
    if(drawer.hidden) return;
    drawer.hidden=true; if(backdrop) backdrop.hidden=true;
    dbtn.setAttribute('aria-expanded','false');
    if(dbtn&&dbtn.focus) dbtn.focus();
  }
  dbtn.addEventListener('click',function(){openDrawer(heads[curIdx]?heads[curIdx].id:'');});
  document.getElementById('kp-drawer-close').addEventListener('click',closeDrawer);
  if(backdrop) backdrop.addEventListener('click',closeDrawer);
  document.addEventListener('keydown',function(e){
    if((e.key==='Escape'||e.keyCode===27)&&!drawer.hidden) closeDrawer();
  });
  drawer.addEventListener('click',function(e){
    var tw=e.target.closest('.kp-tw');
    if(tw){
      var li=tw.parentElement, sub=li.querySelector(':scope > ul.kp-sub');
      if(sub){var open=sub.hidden; sub.hidden=!open;
        tw.setAttribute('aria-expanded',open?'true':'false'); tw.textContent=open?'▾':'▸';}
      return;
    }
    var a=e.target.closest('.kp-drawer-list a'); if(!a) return;
    var href=a.getAttribute('href')||'';
    if(href.charAt(0)!=='#'||href.length<2) return;
    e.preventDefault();
    var id=href.slice(1);
    if(history.pushState) history.pushState(null,'',href); else location.hash=href;
    jumpTo(id);
    if(window.innerWidth<900) closeDrawer();
  });
  document.getElementById('kp-expand-all').addEventListener('click',function(){
    var b=this, all=b.getAttribute('aria-pressed')!=='true';
    var subs=list.querySelectorAll('ul.kp-sub'); for(var i=0;i<subs.length;i++) subs[i].hidden=!all;
    var tws=list.querySelectorAll('.kp-tw');
    for(var j=0;j<tws.length;j++){tws[j].setAttribute('aria-expanded',all?'true':'false');tws[j].textContent=all?'▾':'▸';}
    b.setAttribute('aria-pressed',all?'true':'false');
    b.textContent=all?'全部收合':'全部展開';
  });
  function jumpTo(id){
    var h=document.getElementById(id); if(!h) return;
    h.classList.add('kp-hl'); setTimeout(function(){h.classList.remove('kp-hl');},2400);
    if(h.scrollIntoView) h.scrollIntoView({block:'center',behavior:'smooth'});
  }
  document.addEventListener('click',function(e){
    var b=e.target.closest('.kp-locate'); if(!b) return;
    var aid=b.getAttribute('data-aid')||b.getAttribute('data-tn');
    var tn=b.getAttribute('data-tn')||aid;
    if(e.altKey){window.open('kepan.html#'+tn,'_blank');return;}
    openDrawer(aid);
    jumpTo(aid);
  });
  function headTitle(h){
    var t=h.querySelector('.kp-title'); return t?t.textContent.trim():'';
  }
  function headNum(h){
    var n=h.querySelector('.kp-num'); return n?n.textContent.replace(/[○〇▲\\s]/g,''):'';
  }
  function renderCrumb(trail){
    var shown=trail.slice();
    if(shown.length>4) shown=shown.slice(shown.length-4);
    var html='';
    if(shown.length<trail.length) html+='<span class="kp-crumb-sep">… › </span>';
    for(var i=0;i<shown.length;i++){
      var it=shown[i];
      var label=(i===shown.length-1)?(it.num?it.num+' ':'')+it.label:it.label;
      html+=it.id
        ? '<a href="#'+it.id+'" data-aid="'+it.id+'">'+label.replace(/</g,'&lt;')+'</a>'
        : '<span>'+label.replace(/</g,'&lt;')+'</span>';
      if(i<shown.length-1) html+='<span class="kp-crumb-sep"> › </span>';
    }
    if(crumb.innerHTML!==html) crumb.innerHTML=html;
    crumb.setAttribute('data-aid',shown.length?shown[shown.length-1].id:'');
  }
  crumb.addEventListener('click',function(e){
    var show=e.target.closest('.kp-crumb-show');
    if(show){mode.value='simple'; applyMode(); return;}
    var a=e.target.closest('a[href^="#"]');
    if(a){
      e.preventDefault();
      var id=a.getAttribute('href').slice(1);
      if(history.pushState) history.pushState(null,'',a.getAttribute('href'));
      jumpTo(id);
    }
  });
  function updateCrumb(){
    if(mode.value==='hide'||document.body.classList.contains('kp-mode-hide')){
      var hh='<span class="kp-crumb-hint">科判已隱藏</span><button type="button" class="kp-crumb-show">顯示精簡</button>';
      if(crumb.innerHTML!==hh) crumb.innerHTML=hh;
      return;
    }
    if(!heads.length) return;
    var tb=document.querySelector('.topbar');
    var kph=parseFloat(getComputedStyle(root).getPropertyValue('--kp-bar-h'))||0;
    var y=(tb?tb.getBoundingClientRect().height:0)+kph+24, found=-1;
    for(var i=0;i<heads.length;i++){
      if(heads[i].offsetParent===null) continue;
      var r=heads[i].getBoundingClientRect();
      if(r.top<=y) found=i; else if(found>=0) break;
    }
    if(found<0){
      for(var k=0;k<heads.length;k++){ if(heads[k].offsetParent!==null){ found=k; break; } }
      if(found<0) return;
    }
    curIdx=found;
    var cur=heads[found], trail=[];
    var chain=ancestorMap[cur.id];
    if(chain&&chain.length){
      trail=chain.slice();
    } else {
      var dp=(cur.getAttribute('data-path')||'').split(' › '), acc=[];
      for(var s=0;s<dp.length;s++){
        if(!dp[s]) continue;
        acc.push(dp[s]);
        var pref=acc.join(' › '), hid='';
        for(var h=0;h<heads.length;h++){
          if((heads[h].getAttribute('data-path')||'')===pref){hid=heads[h].id;break;}
        }
        trail.push({id:hid,label:dp[s],num:''});
      }
    }
    trail.push({id:cur.id,label:headTitle(cur),num:headNum(cur)});
    renderCrumb(trail);
    lastAid=cur.id;
    if(!drawer.hidden) markOn(cur.id);
  }
  var ticking=false;
  window.addEventListener('scroll',function(){
    if(!ticking){ticking=true;requestAnimationFrame(function(){ticking=false;updateCrumb();});}
  },{passive:true});
  window.addEventListener('hashchange',function(){
    if(location.hash&&location.hash.length>1){
      var id=location.hash.slice(1);
      var h=document.getElementById(id);
      if(h&&h.classList.contains('kp-head')) jumpTo(id);
    }
  });
  document.getElementById('kp-copy-link').addEventListener('click',function(){
    var b=this, old='複製科判連結';
    var aid=crumb.getAttribute('data-aid')||lastAid;
    var url=location.href.split('#')[0]+(aid?'#'+aid:'');
    function ok(){b.textContent='已複製 ✓'; setTimeout(function(){b.textContent=old;},1400);}
    function fallback(){
      var ta=document.createElement('textarea');
      ta.value=url; ta.style.cssText='position:fixed;opacity:0';
      document.body.appendChild(ta); ta.select();
      try{document.execCommand('copy');ok();}catch(err){b.textContent='複製失敗';setTimeout(function(){b.textContent=old;},1400);}
      ta.remove();
    }
    if(navigator.clipboard&&navigator.clipboard.writeText){
      navigator.clipboard.writeText(url).then(ok,fallback);
    } else fallback();
  });
  updateCrumb();
  function step(d){
    var n=curIdx+d;
    while(n>=0&&n<heads.length&&heads[n].offsetParent===null) n+=d;
    if(n<0||n>=heads.length) return;
    jumpTo(heads[n].id);
  }
  document.getElementById('kp-prev').addEventListener('click',function(){step(-1);});
  document.getElementById('kp-next').addEventListener('click',function(){step(1);});
})();
</script>"""


def load_flat_table(book, final_path):
    """Schema v2：唯一最終表，只用 nodes／anchors／cbeta_notes 重建，零推導。"""
    fin = json.load(io.open(final_path, encoding='utf-8'))
    assert fin.get('schema_version') == 2, '需 Schema v2 表'
    nodes = fin['nodes']
    d = {'book': fin['book'], 'source': fin['source'], 'stats': fin['stats'],
         'notes': fin.get('cbeta_notes') or {}, 'roots': []}
    by_path = {n['path']: n for n in nodes}
    for n in nodes:
        node = {'id': n['path'] if not n['parent'] else '', 't': n['t'],
                'juan': n.get('juan') or '', 'chapter': n.get('chapter') or '', 'c': []}
        by_path[n['path']]['_node'] = node
    for n in nodes:
        if n['parent']:
            by_path[n['parent']]['_node']['c'].append(by_path[n['path']]['_node'])
        else:
            d['roots'].append(by_path[n['path']]['_node'])
    is_tree = fin['mode'] == 'native'
    trows, rows = None, []
    if is_tree:
        trows = []
        for i, n in enumerate(nodes):
            if n['status'] != 'show':
                continue
            pl = n['placement']
            trows.append({'block': n['block'], 'path': n['path'], 'tree_t': n['t'],
                          'exact': pl['exact'], '_aid': pl['anchor_id'], '_tid': n['dom_id'],
                          'stem': pl['stem'], 'ord': pl['ord'], 'note': n.get('cbeta_ref') or '',
                          'native_t': pl.get('native_t') or '', 'omit': False})
        for a in fin['anchors']:
            rows.append({'block': a['block'], 'path': a['block'], '_aid': a['anchor_id'],
                         't': a['native_t'], 'depth': 0, 'stem': a['stem'],
                         'id': a['pair_id'], 'ord': a['ord'], 'off': 0,
                         'anchored': True, 'hide': False, 'note': a.get('cbeta_ref') or '',
                         '_book': book})
    else:
        for n in nodes:
            if n['status'] != 'show':
                continue
            pl = n['placement']
            rows.append({'block': n['block'], 'path': n['path'], '_aid': pl['anchor_id'],
                         't': n['t'], 'depth': n['depth'], 'stem': pl['stem'],
                         'id': pl['pair_id'], 'ord': pl['ord'], 'off': pl['off'],
                         'anchored': True, 'hide': False, 'note': n.get('cbeta_ref') or '',
                         '_book': book})
    coll = [[n['dom_id'], n['t'], n['collation_note']] for n in nodes if n.get('collation_note')]
    print('  [final v2] %s 讀唯一逐科表：%d 科（%d 錨點）' % (book, len(nodes), len(fin['anchors'])))
    return d, rows, trows, coll

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--book', required=True, choices=sorted(BOOKS))
    a = ap.parse_args()
    book = a.book
    cfg = BOOKS[book]
    ydir = os.path.join(DOCS, cfg['out_dir'])
    nav_out = cfg['out_dir']
    final_path = os.path.join(B, '定稿', book + '_kepan_final.json')

    d, rows, trows, coll_rows = load_flat_table(book, final_path)
    src, st, roots = d['source'], d['stats'], d['roots']
    nav = json.load(io.open(os.path.join(DOCS, 'nav.json'), encoding='utf-8'))

    # 建索引：各節點子科數、麵包屑路徑文字
    path2cnt, path2text, path2crumb = {}, {}, {}

    def idx_tree(ns, path='', trail=()):
        for i, n in enumerate(ns):
            p = '%s/%d' % (path, i)
            path2cnt[p] = len(n['c'])
            short_t = norm_var_text(re.sub(r'\([^)]*\)', '', n['t']).strip('○〇▲ ')[:40])
            path2text[p] = short_t
            cur_trail = trail + (short_t,)
            path2crumb[p] = ' › '.join(cur_trail[-4:])
            idx_tree(n['c'], p, cur_trail)

    for rt in roots:
        path2cnt[rt['id']] = len(rt['c'])
        rt_short = norm_var_text(rt['t'].strip('○〇▲ ')[:40])
        path2text[rt['id']] = rt_short
        path2crumb[rt['id']] = rt_short
        idx_tree(rt['c'], rt['id'], (rt_short,))

    rows_by_block = {}
    for r in rows:
        r['_book'] = book
        if trows or (r.get('stem') and not r.get('hide')):
            rows_by_block.setdefault(r['block'], []).append(r)

    # 原生排科書（業疏／戒疏）索引
    tree_path2aid, tree_cbeta, aid2tn, short_by_aid = {}, {}, {}, {}
    depth_by_aid, crumb_by_aid, aid_score = {}, {}, {}
    tree_children, tree_node_t, tree_trow = {}, {}, {}
    paths_by_aid = {}
    path_eid = {}
    omit_paths = set()

    if trows:
        for i, tr in enumerate(trows):
            tid = 'tn-%d' % i
            tree_path2aid[tr['path']] = tid
            if tr.get('omit'):
                omit_paths.add(tr['path'])
            aid = tr['_aid']
            if aid and tr.get('stem'):
                tree_cbeta[tr['path']] = tr['note']
                paths_by_aid.setdefault(aid, []).append(tr['path'])
                # 同錨點對應多層樹節點時，定位按鈕取最深層／精確節點
                sc = (1 if tr.get('exact') else 0, tr['path'].count('/'))
                if aid not in aid_score or sc >= aid_score[aid]:
                    aid_score[aid] = sc
                    aid2tn[aid] = tid
                    short_by_aid[aid] = tr['tree_t']
                    depth_by_aid[aid] = tr['path'].count('/')
                    if tr['path'] in path2crumb:
                        crumb_by_aid[aid] = path2crumb[tr['path']]
            tr_copy = dict(tr)
            tr_copy['_tid'] = tid
            tree_trow[tr['path']] = tr_copy

        for r in rows:
            aid2tn.setdefault(r['_aid'], r['block'])
            short_by_aid.setdefault(r['_aid'], r['t'])

        def idx_children(ns, path=''):
            for i, n in enumerate(ns):
                p = '%s/%d' % (path, i)
                tree_node_t[p] = n['t']
                tree_children[p] = ['%s/%d' % (p, k) for k in range(len(n['c']))]
                idx_children(n['c'], p)

        for rt in roots:
            tree_node_t[rt['id']] = rt['t']
            tree_children[rt['id']] = ['%s/%d' % (rt['id'], k) for k in range(len(rt['c']))]
            idx_children(rt['c'], rt['id'])
    else:
        for r in rows:
            if r.get('hide'):
                continue
            depth_by_aid[r['_aid']] = r['depth']
            if r['path'] in path2crumb:
                crumb_by_aid[r['_aid']] = path2crumb[r['path']]
            if r['path'] == r['block']:
                aid2tn[r['_aid']] = r['block']

    idx = strip_local(read(os.path.join(ydir, 'index.html')))

    # 建立分頁排程 by_page（嚴格依表內 stem / ord / show）
    links, first_anchor, first_target, by_page = {}, {}, {}, {}
    path2aid, cbeta = {}, {}
    for r in rows:
        if not r.get('stem') or (not trows and r.get('hide')):
            continue
        if r.get('ord') is None:
            print('  [warn] %s %s %s 缺少 ord，略過嵌入'
                  % (book, r['stem'], r.get('_aid') or r['path']), file=sys.stderr)
            continue
        url = '%s.html#%s' % (r['stem'], r['_aid'])
        if not trows:
            links[r['path']] = url
            path2aid.setdefault(r['path'], r['_aid'])
            first_target.setdefault(r['block'], url)
            if r.get('note'):
                cbeta[r['path']] = r['note']
        by_page.setdefault(r['stem'], {}).setdefault(r['ord'], []).append(r)

    def anc_chain(p):
        """由卷根之下到 p 的完整祖先路徑清單（不含卷根 y01/j01）。"""
        parts = p.split('/')
        return ['/'.join(parts[:k]) for k in range(2, len(parts) + 1)]

    def page_start_idx(cur_anc, stem):
        """依表內 stem 找出本頁首個出現的祖先層級（不做字串猜測）。"""
        k_stem = next((idx_a for idx_a, a in enumerate(cur_anc)
                       if tree_trow.get(a, {}).get('stem') == stem), None)
        return k_stem if k_stem is not None else len(cur_anc) - 1

    # 1) 逐科插入對照正文（嚴格依表內順序與位置輸出，不搬移、不退回、不以科名模糊去重）
    root_title_by_id = {rt['id']: rt['t'] for rt in roots}
    total_ins = 0
    aid_alias = {}

    for stem, groups in sorted(by_page.items()):
        p = os.path.join(ydir, stem + '.html')
        t = strip_local(read(p))
        i0 = t.find(MAIN_OPEN)
        i1 = t.find(MAIN_CLOSE, i0)
        main = t[i0 + len(MAIN_OPEN):i1]
        chunks = main.split('<div class="pair')
        max_ord = len(chunks) - 2
        for bad_ord, bad_rs in sorted(groups.items()):
            if bad_ord < 0 or bad_ord > max_ord:
                print('  [warn] %s %s ord=%s 超出段落範圍 0..%d（%d 列未嵌入）'
                      % (book, stem, bad_ord, max_ord, len(bad_rs)), file=sys.stderr)

        new = [chunks[0]]
        last_head_aid = None
        prev_anc, branch_base = [], 0
        seen_elem_ids = set()
        seen_blocks = set()
        rendered_paths = set()
        root_banner_before = {}
        drawer_entries = [] if trows else None

        for j, c in enumerate(chunks[1:]):
            rs = groups.get(j, [])
            if not trows:
                rs = [r for r in rs if not r.get('hide')]
            mo_o = (re.search(r'(<div class="o[^"]*">)(.*?)(</div><div class="t">)', c, re.S)
                    if rs else None)
            head_rows = [r for r in rs if not r.get('off')]
            inl_rows = [r for r in rs if r.get('off')]
            head_parts = []

            for r in head_rows:
                if trows:
                    cur_ps = paths_by_aid.get(r['_aid'])
                    if cur_ps:
                        rendered_any = False
                        for cur_p in cur_ps:
                            if cur_p in omit_paths:
                                continue
                            if cur_p in rendered_paths:
                                continue
                            cur_anc = anc_chain(cur_p)
                            lca = 0
                            while lca < len(prev_anc) and lca < len(cur_anc) and prev_anc[lca] == cur_anc[lca]:
                                lca += 1
                            if lca == 0:
                                start_idx = page_start_idx(cur_anc, stem)
                                branch_base = start_idx
                            else:
                                start_idx = lca
                            for idx_a in range(start_idx, len(cur_anc) - 1):
                                ap = cur_anc[idx_a]
                                if ap in rendered_paths:
                                    continue
                                at = tree_node_t.get(ap, '')
                                tid_a = tree_trow.get(ap, {}).get('_tid', ap.replace('/', '-'))
                                sid = next_elem_id('s-' + tid_a, seen_elem_ids)
                                seen_elem_ids.add(sid)
                                rendered_paths.add(ap)
                                path_eid.setdefault(ap, (stem, sid))
                                first_anchor.setdefault(stem, sid)
                                rel_d = max(1, (idx_a - branch_base) + 1)
                                head_parts.append(head_html(
                                    r, at, tid_a, css_lv=rel_d, indent_d=rel_d,
                                    full_path=path2crumb.get(ap, ''), struct=True, elem_id=sid,
                                    is_paren_cue=(book == 'nicao'), actual_ch=path2cnt.get(ap)))
                                drawer_entries.append({'id': sid, 'label': at, 'dl': rel_d - 1,
                                                       'struct': True})
                            rel_d = max(1, (len(cur_anc) - 1 - branch_base) + 1)
                            lbl = tree_node_t.get(cur_p, short_by_aid.get(r['_aid']) or r['t'])
                            tid_cur = tree_trow.get(cur_p, {}).get('_tid', aid2tn.get(r['_aid'], r['_aid']))
                            prev_anc = cur_anc
                            rendered_paths.add(cur_p)
                            last_head_aid = r['_aid']
                            eid = next_elem_id(r['_aid'], seen_elem_ids)
                            seen_elem_ids.add(eid)
                            path_eid.setdefault(cur_p, (stem, eid))
                            first_anchor.setdefault(stem, eid)
                            head_parts.append(head_html(
                                r, lbl, tid_cur, css_lv=rel_d, indent_d=rel_d,
                                full_path=path2crumb.get(cur_p, ''), elem_id=eid,
                                is_paren_cue=(book == 'nicao'), actual_ch=path2cnt.get(cur_p)))
                            drawer_entries.append({'id': eid, 'label': lbl, 'dl': rel_d - 1,
                                                   'struct': False})
                            rendered_any = True
                        if not rendered_any and last_head_aid:
                            aid_alias[r['_aid']] = last_head_aid
                    elif last_head_aid:
                        aid_alias[r['_aid']] = last_head_aid
                else:
                    rid = r['block']
                    if rid not in seen_blocks and rid in root_title_by_id:
                        seen_blocks.add(rid)
                        if r['path'] != rid:
                            sid = next_elem_id('s-' + rid, seen_elem_ids)
                            seen_elem_ids.add(sid)
                            first_anchor.setdefault(stem, sid)
                            head_parts.append(head_html(
                                r, root_title_by_id[rid], rid, css_lv=1, indent_d=1,
                                full_path=path2crumb.get(rid, ''), struct=True, elem_id=sid,
                                is_paren_cue=(book == 'nicao'), actual_ch=path2cnt.get(rid)))
                            root_banner_before[r['_aid']] = (sid, root_title_by_id[rid])
                    last_head_aid = r['_aid']
                    first_anchor.setdefault(stem, r['_aid'])
                    rel_d = min(max(2, (depth_by_aid.get(r['_aid'], r['depth']) or 1) + 1), 8)
                    head_parts.append(head_html(
                        r, short_by_aid.get(r['_aid']), aid2tn.get(r['_aid']),
                        css_lv=rel_d, indent_d=rel_d,
                        full_path=crumb_by_aid.get(r['_aid'], ''),
                        is_paren_cue=(book == 'nicao'), actual_ch=path2cnt.get(r['path'])))

            heads = ''.join(head_parts)
            total_ins += len(rs)
            if inl_rows and mo_o:
                markers = [(r['off'], inline_html(r, aid2tn.get(r['_aid']),
                                                  is_paren_cue=(book == 'nicao'),
                                                  actual_ch=path2cnt.get(r['path'])))
                           for r in inl_rows]
                o_html = insert_inline(mo_o.group(2), markers)
                c = c[:mo_o.start(2)] + o_html + c[mo_o.end(2):]
                first_anchor.setdefault(stem, inl_rows[0]['_aid'])
            if heads:
                new.append('<div class="kp-group" role="region" aria-label="科判階層">%s</div>' % heads)
            new.append('<div class="pair' + c)

        main = ''.join(new)
        k = main.find('<h2 class="sec"')
        k2 = main.find('</h2>', k) + 5
        if cfg.get('native'):
            note = ('%s科名依%s標示於對應疏文之前；'
                    '<a href="kepan.html">查看科判總表 →</a></p>'
                    % (KP_ENTRY, esc(cfg['source'])))
        else:
            note = ('%s科名依%s逐科對位嵌入正文；'
                    '<a href="kepan.html">查看科判總表 →</a></p>'
                    % (KP_ENTRY, esc(cfg['source'])))
        main = main[:k2] + note + main[k2:]

        page_rows = sorted(
            (r for g in groups.values() for r in g
             if r['_aid'] not in aid_alias and (trows or not r.get('hide'))),
            key=lambda x: (x['ord'], x.get('off') or 0))
        if not trows and root_banner_before:
            de = []
            for pr in page_rows:
                rb = root_banner_before.get(pr['_aid'])
                if rb:
                    de.append({'id': rb[0], 'label': rb[1], 'dl': 0, 'struct': True})
                lbl = short_by_aid.get(pr['_aid']) or pr['t']
                d_rel = max(1, (depth_by_aid.get(pr['_aid'], pr['depth']) or 1))
                de.append({'id': pr['_aid'], 'label': lbl, 'dl': d_rel, 'struct': False})
            drawer_entries = de
        main += body_tools_html(page_rows, short_by_aid, depth_by_aid, drawer_entries,
                                is_paren_cue=(book == 'nicao'))
        out_html = t[:i0 + len(MAIN_OPEN)] + main + t[i1:]
        out_html = out_html.replace('</body>', body_page_script() + '\n</body>')
        write(p, out_html)

    # 由實際渲染出的 DOM ID 建立原生排科書連結（零死連結）
    if trows:
        tree_links = {p_k: '%s.html#%s' % (st_k, eid_k)
                      for p_k, (st_k, eid_k) in path_eid.items()}
        first_target = {}
        for tr in trows:
            u = tree_links.get(tr['path'])
            if u:
                first_target.setdefault(tr['block'], u)
    else:
        for path, target in cfg['pointers']:
            if target in first_target:
                links[path] = first_target[target]
            elif target in first_anchor:
                links[path] = '%s.html#%s' % (target, first_anchor[target])

    # 2) 全科判總表頁（統一「卷 → 篇 → 科分 → 科樹」導覽）
    use_links = tree_links if trows else links
    use_ids = tree_path2aid if trows else path2aid
    use_cbeta = dict(tree_cbeta if trows else cbeta)
    if not trows:
        for r in rows:
            if not r.get('hide') and r.get('id') and r['path'] not in use_cbeta:
                use_cbeta[r['path']] = '%s:%s' % (r['stem'], r['id'])

    pvm = json.load(io.open(os.path.join(DOCS, 'pian_volume_map.json'), encoding='utf-8')).get(nav_out, [])
    chap_skip = cfg.get('chap_skip') or set()
    chap_tree_aid, chap_body_aid, chap_tree_by_root = {}, {}, {}
    if trows:
        for tr in trows:
            if tr.get('stem'):
                aid = use_ids.get(tr['path']) or ''
                chap_tree_aid.setdefault(tr['stem'], aid)
                rid0 = tr['path'].split('/')[0]
                chap_tree_by_root.setdefault((rid0, tr['stem']), aid)
        chap_body_aid = dict(first_anchor)
    else:
        for r in rows:
            if r['block'] in chap_skip or r.get('hide'):
                continue
            chap_tree_aid.setdefault(r['stem'], use_ids.get(r['path']) or path2aid.get(r['path']) or '')
            chap_body_aid.setdefault(r['stem'], r['_aid'])

    bptrs = cfg.get('block_pointers') or {}
    is_paren_cue = (book == 'nicao')

    def chap_label_html(e):
        lab = circle(e['label'])
        if cfg.get('chap_label_suffix', {}).get(e['stem']):
            lab += '（科作「雜篇」）'
        return lab

    if trows:
        chaps_by_vol = {}
        for e in pvm:
            mv = major_vol(e.get('vols') or [])
            chaps_by_vol.setdefault(mv, []).append(e)
        vol_tabs, vol_cards, tree_blocks = [], [], []
        vol_n_by_root = {r['id']: '卷' + '一二三四'[int(r['id'][1:]) - 1] for r in roots}
        for vi, root in enumerate(roots, 1):
            rid = root['id']
            vn = vol_n_by_root.get(rid, root['t'])
            n_sub = count(root['c'])
            n_anc = len(rows_by_block.get(rid, ()))
            vol_chaps = chaps_by_vol.get(vn, [])
            vol_tabs.append('<a href="#%s"><b>%s</b><span>%s 科 · %d 篇</span></a>'
                            % (esc(rid), esc(vn), fmt(n_sub), len(vol_chaps)))
            chips, c_cards = [], []
            for e in vol_chaps:
                st0 = e['stem']
                tid = chap_tree_by_root.get((rid, st0)) or chap_tree_aid.get(st0, '')
                tu = ('#%s' % tid) if tid else ('#%s' % rid)
                baid = chap_body_aid.get(st0) or first_anchor.get(st0, '')
                bu = ('%s.html#%s' % (st0, baid)) if baid else (st0 + '.html')
                lab_h = chap_label_html(e)
                chips.append('<a href="%s">%s</a>' % (tu, lab_h))
                c_cards.append(
                    '<li><a href="%s">%s</a><span class="kp-tm">%s</span>'
                    '<a class="kp-ch" href="%s">正文 ↗</a></li>'
                    % (tu, lab_h, esc(st0), bu))
            vol_cards.append(
                '<div class="kp-vol-card" id="vtoc-%d">'
                '<div class="kp-vol-card-h"><a class="kp-vol-title" href="#%s">%s</a>'
                '<span class="kp-vol-meta">%s %s · %s 排科 · %d 分頁</span>'
                '<a class="kp-ch" href="#%s">看本卷科樹 ↓</a></div>'
                '<ul class="kp-toc">%s</ul></div>'
                % (vi, esc(rid), esc(vn), fmt(n_sub), cfg['item_unit'], fmt(n_anc),
                   len(vol_chaps), esc(rid), ''.join(c_cards)))
            sub_h = ('<div class="kp-subindex"><span class="kp-sub-lbl">本卷篇目：</span>%s</div>'
                     % ''.join(chips)) if chips else ''
            tree_blocks.append(block_box(
                root, use_links, use_ids, use_cbeta,
                first_target.get(rid, ''),
                rid in ('j01', 'y01'), cfg['item_unit'],
                open_depth=3, path2text=path2text, is_paren_cue=False, subindex_html=sub_h))
        toc_section = (
            '<div class="kp-vol-tabs" aria-label="卷別跳轉">%s</div>'
            '<div class="kp-vol-grid">%s</div>'
            % (''.join(vol_tabs), ''.join(vol_cards)))
        blocks = ''.join(tree_blocks)
    else:
        stem_of_root = {}
        for root in roots:
            rid = root['id']
            if rid in rows_by_block:
                st0 = rows_by_block[rid][0]['stem']
            elif rid in bptrs and bptrs[rid] in links:
                st0 = links[bptrs[rid]].split('.html')[0]
            elif first_target.get(rid):
                st0 = first_target[rid].split('.html')[0]
            else:
                st0 = pvm[0]['stem'] if pvm else 'p001'
            stem_of_root[rid] = st0
        roots_by_stem = {}
        for root in roots:
            roots_by_stem.setdefault(stem_of_root[root['id']], []).append(root)

        vol_order, chaps_by_vol = [], {}
        for e in pvm:
            mv = major_vol(e.get('vols') or [])
            if mv not in chaps_by_vol:
                vol_order.append(mv)
                chaps_by_vol[mv] = []
            chaps_by_vol[mv].append(e)

        vol_tabs, vol_tocs, vol_trees = [], [], []
        pu = cfg.get('page_unit', '篇')
        for vi, vn in enumerate(vol_order, 1):
            v_chaps = chaps_by_vol[vn]
            v_roots = sum(len(roots_by_stem.get(e['stem'], ())) for e in v_chaps)
            v_items = sum(count(r['c']) for e in v_chaps for r in roots_by_stem.get(e['stem'], ()))
            vol_tabs.append('<a href="#vol-%d"><b>%s</b><span>%d %s · %s 科</span></a>'
                            % (vi, esc(vn), len(v_chaps), pu, fmt(v_items)))
            toc_lis, chap_htmls = [], []
            for e in v_chaps:
                st0 = e['stem']
                croots = roots_by_stem.get(st0, [])
                sub_v = '、'.join(e.get('vols') or [])
                sv_tag = ('<span class="kp-cv">%s</span>' % esc(sub_v)) if (sub_v and sub_v != vn) else ''
                c_items = sum(count(r['c']) for r in croots)
                baid = chap_body_aid.get(st0) or first_anchor.get(st0, '')
                bu = ('%s.html#%s' % (st0, baid)) if baid else (st0 + '.html')
                lab_h = chap_label_html(e)
                if croots:
                    target_u = '#chap-%s' % st0
                    meta = ('%d %s · %s %s' % (len(croots), cfg['unit'], fmt(c_items), cfg['item_unit'])
                            if len(croots) > 1 else
                            ('%s %s' % (fmt(c_items), cfg['item_unit']) if c_items else '單科'))
                else:
                    tid = (cfg.get('chap_first_override') or {}).get(st0) or chap_tree_aid.get(st0, '')
                    target_u = ('#%s' % tid) if tid else '#kp-tree'
                    meta = '見卷首科分'
                toc_lis.append(
                    '<li><a href="%s">%s</a>'
                    '<span class="kp-tm">%s%s</span>'
                    '<a class="kp-ch" href="%s">正文 ↗</a></li>'
                    % (target_u, lab_h, meta, (' · ' + esc(sub_v) if (sub_v and sub_v != vn) else ''), bu))
                if not croots:
                    continue
                pills = ''
                if len(croots) >= 3:
                    pills = ('<div class="kp-subindex"><span class="kp-sub-lbl">本篇 %d %s：</span>%s</div>'
                             % (len(croots), cfg['unit'],
                                ''.join('<a href="#%s">%s</a>' % (esc(r['id']), esc(short_pill(r['t'])))
                                        for r in croots)))
                auto_open_root = len(croots) <= 2
                inner_blocks = ''.join(
                    block_box(r, use_links, use_ids, use_cbeta,
                              first_target.get(r['id'], links.get(r['id'] + '/0', '')),
                              auto_open_root or (r['id'] in ('k01', 'k02', 'n00', 'x001')),
                              cfg['item_unit'], open_depth=3, path2text=path2text,
                              is_leaf_ptr=(r['id'] in bptrs), is_paren_cue=is_paren_cue)
                    for r in croots)
                chap_open = ' open' if st0 == 'p001' else ''
                c_meta = ('%d %s · %s %s' % (len(croots), cfg['unit'], fmt(c_items), cfg['item_unit'])
                          if len(croots) > 1 else ('%s %s' % (fmt(c_items), cfg['item_unit'])))
                chap_htmls.append(
                    '<details class="kp-chap-group" id="chap-%s"%s>'
                    '<summary class="kp-chap-sum"><span class="kp-chap-title">%s</span>%s'
                    '<span class="kp-sc">%s</span>'
                    '<a class="kp-ch" href="%s">正文 ↗</a></summary>'
                    '<div class="kp-chap-body">%s%s</div></details>'
                    % (esc(st0), chap_open, lab_h, sv_tag, c_meta, bu, pills, inner_blocks))
            vol_tocs.append(
                '<div class="kp-vol-toc" id="vtoc-%d">'
                '<div class="kp-vol-card-h"><a class="kp-vol-title" href="#vol-%d">%s</a>'
                '<span class="kp-vol-meta">%d %s · %d %s · %s %s</span>'
                '<a class="kp-ch" href="#vol-%d">看本卷科樹 ↓</a></div>'
                '<ul class="kp-toc">%s</ul></div>'
                % (vi, vi, esc(vn), len(v_chaps), pu, v_roots, cfg['unit'], fmt(v_items),
                   cfg['item_unit'], vi, ''.join(toc_lis)))
            vol_trees.append(
                '<section class="kp-vol-group" id="vol-%d">'
                '<h3 class="kp-vol-h"><span>%s</span>'
                '<span class="kp-vol-meta">%d %s · %d %s · %s %s</span>'
                '<a class="kp-back" href="#kp-toc">↑ 回目錄</a></h3>'
                '%s</section>'
                % (vi, esc(vn), len(v_chaps), pu, v_roots, cfg['unit'], fmt(v_items),
                   cfg['item_unit'], ''.join(chap_htmls)))
        toc_section = (
            '<div class="kp-vol-tabs" aria-label="卷別跳轉">%s</div>'
            '%s'
            % (''.join(vol_tabs), ''.join(vol_tocs)))
        blocks = ''.join(vol_trees)

    # CBETA 校注（若最終表含 notes）
    note_links = {}

    def idx_notes(ns, path=''):
        for i, nd in enumerate(ns):
            p = '%s/%d' % (path, i)
            ns_note = nd.get('note')
            if ns_note and use_links.get(p):
                for lb in ([ns_note] if isinstance(ns_note, str) else ns_note):
                    note_links.setdefault(lb, use_links[p])
            idx_notes(nd['c'], p)

    for rt in roots:
        idx_notes(rt['c'], rt['id'])
    notes = ''.join('<li><b>[%s]</b>%s %s</li>'
                    % (esc(k),
                       (' <a href="%s" title="前往對應科判">↗</a>' % esc(note_links[k]))
                       if k in note_links else
                       (' <span class="kp-nolink" title="本地校勘註">（本地校勘註）</span>'
                        if not re.match(r'^A\d+', k) else
                        ' <span class="kp-nolink" title="CBETA 原典此校注未附於單一科文">（未對應單一科文）</span>'),
                       esc(re.sub(r'^\[[^\]]+\]\s*', '', v)))
                    for k, v in sorted(d['notes'].items(), key=note_sort_key))
    if book == 'xingshichao' and d['notes']:
        have, max_n = set(), 0
        for k in d['notes']:
            m = re.match(r'^A(\d+)-(\d+)$', k)
            if m:
                have.add((int(m.group(1)), int(m.group(2))))
                max_n = max(max_n, int(m.group(1)))
        max_f = max((f for _, f in have), default=0)
        missing = ['A%d-%d' % (n, f) for f in range(1, max_f + 1)
                   for n in range(1, max_n + 1) if (n, f) not in have]
        if missing:
            notes += ('<li class="kp-note-info">編號說明：CBETA X0738 原典各卷自成校注序列，'
                      '其中 %s 未見定義（非跳號，亦非抽取漏失）；未附於單一科文之校注標示「未對應單一科文」。'
                      '</li>' % '、'.join('[%s]' % x for x in missing))

    # 校勘註：完全讀取最終表 note 欄
    collations = [tuple(x) for x in coll_rows]

    def _coll_pos(item):
        pos = blocks.find('id="%s"' % item[0])
        return pos if pos >= 0 else 10**9

    collations.sort(key=_coll_pos)
    coll_html = ''.join('<li><a href="#%s">%s</a>：%s</li>'
                        % (esc(a), esc(f), esc(m)) for a, f, m in collations)

    if cfg.get('native'):
        pair = 'X0728' if book == 'yeshu' else 'X0714'
        intro = ('本頁科判層級依 <a href="%s" target="_blank" rel="noopener">CBETA %s《%s》</a>'
                 ' 原書嵌套科判；正文落點取底本 <a href="https://cbetaonline.dila.edu.tw/zh-tw/%s"'
                 ' target="_blank" rel="noopener">%s</a> 每段疏文前的 [科] 排科錨點，'
                 '已依「卷 → 篇」整理。點任一科名、「↗」或「正文 ↗」直達正文對應段；'
                 '因原典科判比正文排科細，相鄰數科可能共用同一錨點，屬正常現象。'
                 % (esc(src['url']), esc(src['id']), esc(src['title']), pair, pair))
    else:
        intro = ('本頁依 <a href="%s" target="_blank" rel="noopener">CBETA %s《%s》</a>'
                 ' 收錄%s所撰科判全文（%s），已依「卷 → 篇 → 科分」分類整理並逐科嵌入《%s》正文；'
                 '點篇名展開科樹、點「正文 ↗」直達對應白話對照段。'
                 % (esc(src['url']), esc(src['id']), esc(src['title']),
                    esc(cfg['author']), esc(src['alt_title']), esc(d['book'])))

    tree_total = sum(count(r['c']) for r in roots)
    orig_note = ('（原典 %s 列）' % fmt(st['items'])) if st.get('items') and st['items'] != tree_total else ''
    byline_extra = ('｜正文 %s 處排科' % fmt(total_ins)) if trows else ''
    page_title = cfg.get('title') or d['book']
    head_part = (
        '<div id="kp-main" class="kp-show-circle">'
        '<h1>%s・科判</h1>'
        '<p class="byline">%s｜%s｜%d %s／%s %s%s%s</p>'
        '<p class="kp-entry">%s</p>'
        % (esc(page_title), esc(src['byline']), esc(src['canon']), len(roots), cfg['unit'],
           fmt(tree_total), cfg['item_unit'], orig_note, byline_extra, intro)
    )
    coll_section = (
        '<div class="kp-collation">'
        '<h2 class="sec" id="kp-collation">底本疑似訛誤校勘註</h2>'
        '<ul class="kp-notes">%s</ul></div>' % coll_html
    ) if coll_html else ''
    notes_section = ('<h2 class="sec" id="kp-notes">CBETA 校注</h2>'
                     '<ul class="kp-notes">%s</ul>') % notes if notes.strip() else ''
    body_part = (
        '<h2 class="sec" id="kp-toc">全書科判目錄（依卷・篇分類）</h2>'
        '%s'
        '<h2 class="sec" id="kp-tree">逐篇科判樹</h2>'
        '%s'
        '%s'
        '%s'
        '</div>'
        % (toc_section, blocks, coll_section, notes_section)
    )
    main_html = head_part + tools_html(bool(collations), bool(cfg['display_options'].get('has_triangle_legend')), bool(cfg.get('native'))) + body_part + page_script()
    bk = next((x for x in (nav.get('books') or []) if x.get('out') == nav_out), {})
    page = SA.page(
        '%s・科判' % page_title, main_html, prefix='../',
        current_label='科判', book_label=bk.get('title') or d['book'],
        book_short=bk.get('short') or '',
        pager=True, index_url='index.html',
        description='%s・科判（CBETA %s）' % (page_title, src['id']),
        body_class='page-kepan', head_script=False, simple=True)
    write(os.path.join(ydir, 'kepan.html'), page)

    # 3) 書目錄 index.html 加科判入口
    if cfg.get('native'):
        how = '%d 處原書排科落點標示於各篇正文' % total_ins
    else:
        how = '%d 科逐科對位嵌入各篇正文' % total_ins
    entry = ('<p class="kp-entry">科判：%s（%s，%d %s／%s %s，%s）'
             '<a href="kepan.html">查看科判總表 →</a></p>'
             % (esc(cfg['source']), esc(src['canon']), len(roots), cfg['unit'],
                fmt(tree_total), cfg['item_unit'], how))
    i0 = idx.find(MAIN_OPEN)
    i1 = idx.find(MAIN_CLOSE, i0)
    main = idx[i0 + len(MAIN_OPEN):i1]
    k = main.find('</ul>')
    main = main[:k + 5] + entry + main[k + 5:]
    write(os.path.join(ydir, 'index.html'),
          idx[:i0 + len(MAIN_OPEN)] + main + idx[i1:])

    # 4) nav.json specials（側欄＋首頁書卡共用）
    nav.setdefault('specials', {})[nav_out] = [[cfg['nav_label'], 'kepan']]
    write(os.path.join(DOCS, 'nav.json'), json.dumps(nav, ensure_ascii=False, indent=1) + '\n')
    print('%s 科判：逐科嵌入 %s 科（%d %s）、kepan.html 總表、index 入口、nav 側欄'
          % (book, fmt(total_ins), cfg['chapters'], cfg.get('page_unit', '篇')))


if __name__ == '__main__':
    main()