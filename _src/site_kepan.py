# -*- coding: utf-8 -*-
"""科判上線（義鈔／尼鈔／業疏／戒疏共用）：逐科插入白話對照正文＋全科判總表。

輸入：
  定稿/<book>_kepan.json          科判全文樹（roots；業疏／戒疏取 X0727／X0713 嵌套樹）
  定稿/<book>_kepan_align.json    逐科對位／原書排科落點（正文插入位置）
  定稿/<book>_kepan_tree_align.json  （業疏／戒疏）科判樹 node → 排科落點的單調對齊
輸出：
  docs/<book>/pNNN.html           對應對照段前插入 <div class="kp-head"> 科名行（不增加 pair）
  docs/<book>/kepan.html          全科判總表，每條連到「原文｜白話」對應位置
  docs/<book>/index.html          全書篇目加科判入口
  docs/nav.json                   specials.<book> → 側欄與首頁書卡按鈕

必須在 site_chapters.py → align_kepan.py／extract_kepan_cbeta.py 之後、
build_nav_data.py／validate_site.py 之前執行。所有 HTML 由本腳本重建，不手改 docs/。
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

BOOKS = {
    'yichao': {'source': '宋·元照《四分律拾毗尼義鈔科》（CBETA X0746）',
               'author': '宋·元照', 'nav_label': '義鈔科判', 'chapters': 17,
               'unit': '科分', 'item_unit': '科目',
               'pointers': [('k02/1/%d' % i, 'p%03d' % (i + 2)) for i in range(1, 16)]
                           + [('k02/0', 'k02-1'), ('k02/1', 'k02-2-1')]},
    'nicao': {'source': '宋·允堪《四分比丘尼鈔科》（CBETA X0723）',
              'author': '宋·允堪', 'nav_label': '尼鈔科判', 'chapters': 31,
              'unit': '科分', 'item_unit': '科目',
              'pointers': [('n00/1/1/1/1', 'p003'), ('n00/1/2', 'p031')]},
    'yeshu': {'source': '宋·元照《四分律刪補隨機羯磨疏科》（X0727）＋底本 X0728 原書排科',
              'author': '宋·元照', 'nav_label': '業疏科判', 'chapters': 12,
              'unit': '卷', 'item_unit': '科目', 'pointers': [], 'native': True},
    'jieshu': {'source': '宋·元照《釋四分律含注戒本疏科》（X0713）＋底本 X0714 原書排科',
               'author': '宋·元照', 'nav_label': '戒疏科判', 'chapters': 12,
               'unit': '卷', 'item_unit': '科目', 'pointers': [], 'native': True},
    'xingshichao': {'source': '宋·元照《四分律行事鈔科》（CBETA X0738）',
                    'author': '宋·元照', 'nav_label': '行事鈔科判', 'chapters': 34,
                    'unit': '科分', 'item_unit': '科目', 'pointers': [],
                    'dir': 'hebian'},
}


def read(p):
    return io.open(p, encoding='utf-8').read()


def write(p, s):
    io.open(p, 'w', encoding='utf-8', newline='\n').write(s)


def esc(s):
    return html.escape(s or '', quote=True)


def fmt(n):
    return '{:,}'.format(n)


# 顯示層異體字歸併：保留底本原字於 title，並可切換還原（不更動定稿原文）
VARIANTS = {'佗': '他', '闕': '缺', '祗': '祇', '𣑽': '梵', '它': '他'}


def circle(s):
    """保留 ○ 折行記號；異體字只輸出單一正規字，底本字存 data-orig 供 JS 切換。"""
    out = esc(s).replace('○', '<span class="kp-circle">○</span>')
    for orig, norm in VARIANTS.items():
        if orig in out:
            out = out.replace(orig, '<span class="kp-var" data-orig="%s" data-norm="%s" '
                              'title="底本作：%s">%s</span>'
                              % (esc(orig), esc(norm), esc(orig), esc(norm)))
    return out


# 底本疑似訛誤／體例存疑：忠實保留底本，另附淡淡校勘註（可切換）
KP_NOTES = {
    'jieshu': [
        ('kp-X0714-0761k06', '二問示釋',
         '底本 X0714 如此；其下分「初立問、二答釋」，疑為「問答釋」之異寫或訛字，存疑備考。'),
    ],
}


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


def strip_local(t):
    """移除前次插入的科判行、段內嵌科、篇頁說明與舊版收合區塊（冪等）。"""
    t = strip_inline(t)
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


def tree_html(nodes, links, path2aid, cbeta, path='', fallback='', open_depth=1):
    """科判總表階層樹；每條連到「原文｜白話」對應科名行，並可回連定位。"""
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
        aid = path2aid.get(p)
        id_attr = (' id="%s"' % aid) if aid else ''
        cb_attr = (' data-cbeta="%s"' % cbeta[p]) if cbeta.get(p) else ''
        text = circle(n['t'])
        if url:
            text = '<a class="kp-a" href="%s">%s</a>' % (url, text)
        else:
            text = '<span class="kp-t">%s</span>' % text
        if has_ch:
            out.append('<li class="kp-item has-ch"%s%s><details%s><summary>%s</summary>%s</details></li>'
                       % (id_attr, cb_attr, open_attr, text,
                          tree_html(n['c'], links, path2aid, cbeta, p, fallback, open_depth - 1)))
        else:
            out.append('<li class="kp-item"%s%s>%s</li>' % (id_attr, cb_attr, text))
    out.append('</ul>')
    return ''.join(out)


def block_box(root, links, path2aid, cbeta, first_target, open_first, item_unit):
    n = count(root['c'])
    ch_link = ('<a class="kp-ch" href="%s">對應原文白話 →</a>' % first_target) if first_target else ''
    open_attr = ' open' if open_first else ''
    return ('<section class="kp-block" id="%s">'
            '<details class="kp-sec"%s><summary><span class="kp-st">%s</span>'
            '<span class="kp-sc">%s %s</span>%s</summary>%s</details></section>'
            % (esc(root['id']), open_attr, esc(root['t']), fmt(n), item_unit, ch_link,
               tree_html(root['c'], links, path2aid, cbeta, root['id'], first_target, 1)))


def inline_html(rec, back_id=None):
    """段內嵌科：插在原文 .o 的精確字元位置，不拆 pair、不增加搜尋索引項。"""
    back = ('<a class="kp-back" href="kepan.html#%s" title="在科判總表中定位">科判 ↑</a>'
            % (back_id or rec['_aid']))
    return ('<span class="kp-inline" id="%s"><span class="kp-tag">科</span>'
            '<span class="kp-t">%s</span>%s</span>'
            % (rec['_aid'], circle(rec['t']), back))


def insert_inline(o_html, off, marker):
    """在 .o 純文字第 off 字處插入 marker，不破壞既有標籤。

    兼容兩種原文結構：尼鈔／義鈔 `<div class="seg-prose">…</div>`，
    以及合編行事鈔 `<div class="o">【鈔文】…</div>`（無 seg-prose，且需扣除標籤前綴）。
    """
    i = o_html.find('class="seg-prose"')
    if i >= 0:
        j = o_html.find('>', i) + 1
        k = o_html.find('</div>', j)
        if k < 0:
            return o_html
        inner = o_html[j:k]
        base = o_html[:j]
        tail = o_html[k:]
    else:
        inner = o_html
        base, tail = '', ''
    # 扣掉段首【鈔文／疏文…】標籤（align 端已排除此標籤）
    mlab = re.match(r'^【[^】]+】', inner)
    shift = len(mlab.group(0)) if mlab and not inner.startswith('<') else 0
    cnt = 0
    for m in re.finditer(r'<[^>]+>|[^<]+', inner):
        if m.group(0).startswith('<'):
            continue
        if cnt + len(m.group(0)) >= off + shift:
            at = m.start() + (off + shift - cnt)
            return base + inner[:at] + marker + inner[at:] + tail
        cnt += len(m.group(0))
    return base + inner + marker + tail


def head_html(rec, short=None, back_id=None):
    lv = min(rec['depth'], 4)
    back = ('<a class="kp-back" href="kepan.html#%s" title="在科判總表中定位">科判 ↑</a>'
            % (back_id or rec['_aid']))
    cb_attr = (' data-cbeta="%s"' % rec['note']) if rec.get('note') else ''
    title_attr = (' title="原書排科全串：%s"' % esc(rec['t'])) if short else ''
    return ('<div class="kp-head lv%d" id="%s"%s><span class="kp-tag">科</span>'
            '<span class="kp-t"%s>%s</span>%s</div>'
            % (lv, rec['_aid'], cb_attr, title_attr,
               circle(short or rec['t']), back))


def tools_html(has_notes=False):
    """科判頁專屬工具列：頁內篩選、展開收合、記號／行號／異體字／校勘、複製連結。"""
    return (
        '<div class="kp-tools" role="group" aria-label="科判頁工具">'
        '<label class="kp-filter"><span>篩選科名</span>'
        '<input id="kp-filter" type="search" placeholder="輸入關鍵字，保留母科路徑…" autocomplete="off"></label>'
        '<button type="button" data-kp="expand">全部展開</button>'
        '<button type="button" data-kp="collapse">全部收合</button>'
        '<button type="button" data-kp="circle" aria-pressed="false">隱藏 ○ 記號</button>'
        '<button type="button" data-kp="cbeta" aria-pressed="false">CBETA 行號</button>'
        '<button type="button" data-kp="variant" aria-pressed="false">底本異體字</button>'
        + ('<button type="button" data-kp="collation" aria-pressed="false">校勘註</button>' if has_notes else '') +
        '<button type="button" data-kp="copy">複製本頁連結</button>'
        '<span class="kp-count" id="kp-count" aria-live="polite"></span>'
        '</div>'
        '<div class="kp-breadcrumb" id="kp-breadcrumb" aria-live="polite">科判總覽</div>'
        '<details class="kp-guide"><summary>如何閱讀科判</summary><div class="kp-guide-body">'
        '<p>點任一科名或「對應原文白話 →」可直達正文中該科名行與其下方的原文｜白話對照段；'
        '正文科名行的「科判 ↑」可回到本頁對應位置。</p>'
        '<ul><li><b>(二)、(三)</b>：該科底下再分幾科。</li>'
        '<li><b>某下</b>：以所牒正文起首字標示科文所屬位置（如「光下」指「光師所撰…」以下）。</li>'
        '<li><b>○</b>：原典紙本折行另起一列的記號；預設隱藏以利閱讀，可點「原典 ○ 記號」還原。</li>'
        '<li><b>(如文)</b>：細目見正文，不另別科。</li>'
        '<li><b>[科NN]</b>：CBETA 排科本原書錨點，可點「CBETA 行號」顯示以便學術核對。</li>'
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
  // 功能性科名極淡視覺區分（釋注／問答／標結）
  var allItems=box.querySelectorAll('.kp-item');
  for(var k=0;k<allItems.length;k++){
    var t=allItems[k].textContent;
    if(/釋注/.test(t)) allItems[k].classList.add('kp-role-note');
    else if(/問|答/.test(t)) allItems[k].classList.add('kp-role-qa');
    else if(/標|結/.test(t)) allItems[k].classList.add('kp-role-mark');
  }
  var VARMAP={'𣑽':'梵','佗':'他','闕':'缺','祗':'祇','巳':'已','它':'他'};
  function normVar(s){ return (s||'').replace(/[𣑽佗闕祗巳它]/g,function(c){return VARMAP[c]||c;}); }
  function applyFilter(){
    var q=normVar((input.value||'').trim().toLowerCase()); var hits=0;
    function walk(li){
      var head=li.firstElementChild;
      var self=!q||(head&&normVar(head.textContent.replace(/○/g,'')).toLowerCase().indexOf(q)>=0);
      var kids=[].slice.call(li.querySelectorAll(':scope > details > ul > li'));
      var any=false;
      for(var j=0;j<kids.length;j++) if(walk(kids[j])) any=true;
      var hit=self||any;
      li.style.display=hit?'':'none';
      if(q&&any){var d=li.querySelector(':scope > details'); if(d) d.open=true;}
      if(q&&self&&!head.classList.contains('kp-a')) hits++;
      else if(q&&self&&li.querySelector(':scope > a.kp-a')) hits++;
      return hit;
    }
    for(var i=0;i<blocks.length;i++){
      var ul=blocks[i].querySelector(':scope > details > ul');
      if(!ul) continue;
      var items=[].slice.call(ul.children);
      var any=false;
      for(var j=0;j<items.length;j++) if(walk(items[j])) any=true;
      blocks[i].style.display=(!q||any)?'':'none';
    }
    cnt.textContent=q?('符合 '+hits.toLocaleString()+' 科'):'';
  }
  input.addEventListener('input',applyFilter);
  box.addEventListener('click',function(e){
    var b=e.target.closest('button[data-kp]'); if(!b) return;
    var act=b.getAttribute('data-kp');
    if(act==='expand'||act==='collapse'){
      var ds=box.querySelectorAll('.kp-block details, .kp-tree details');
      for(var i=0;i<ds.length;i++) ds[i].open=(act==='expand');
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
      var on4=box.classList.toggle('kp-view-collation');
      b.setAttribute('aria-pressed',on4?'true':'false');
    } else if(act==='copy'){
      var url=location.href.split('#')[0]+(crumb.getAttribute('data-aid')?'#'+crumb.getAttribute('data-aid'):'');
      if(navigator.clipboard&&navigator.clipboard.writeText){
        navigator.clipboard.writeText(url);
      }
      var old=b.textContent; b.textContent='已複製 ✓';
      setTimeout(function(){b.textContent=old;},1400);
    }
  });
  var ticking=false;
  function updateCrumb(){
    var cur='科判總覽', aid='', y=140, bi=-1;
    for(var i=0;i<blocks.length;i++){
      if(blocks[i].style.display==='none') continue;
      if(blocks[i].getBoundingClientRect().top<=y){
        cur=blocks[i].querySelector('.kp-st').textContent+'｜科判總覽';
        aid=blocks[i].id; bi=i;
      }
    }
    if(bi>=0){
      var items=blocks[bi].querySelectorAll('.kp-item[id]');
      for(var j=0;j<items.length;j++){
        var r=items[j].getBoundingClientRect();
        if(r.top>y) break;
        if(r.bottom>0&&items[j].offsetParent!==null){
          cur=items[j].textContent.replace(/○/g,'').trim().slice(0,48);
          aid=items[j].id;
        }
      }
    }
    if(crumb.textContent!==cur) crumb.textContent=cur;
    crumb.setAttribute('data-aid',aid);
    ticking=false;
  }
  window.addEventListener('scroll',function(){
    if(!ticking){ticking=true;requestAnimationFrame(updateCrumb);}
  },{passive:true});
})();
</script>"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--book', required=True, choices=sorted(BOOKS))
    a = ap.parse_args()
    book = a.book
    cfg = BOOKS[book]
    ydir = os.path.join(DOCS, cfg.get('dir', book))
    nav_out = cfg.get('dir', book)
    d = json.load(io.open(os.path.join(B, '定稿', book + '_kepan.json'), encoding='utf-8'))
    rows = json.load(io.open(os.path.join(B, '定稿', book + '_kepan_align.json'), encoding='utf-8'))
    trows = (json.load(io.open(os.path.join(B, '定稿', book + '_kepan_tree_align.json'),
                               encoding='utf-8')) if cfg.get('native') else None)
    src, st = d['source'], d['stats']
    roots = d['roots']
    nav = json.load(io.open(os.path.join(DOCS, 'nav.json'), encoding='utf-8'))

    # 原生排科書（業疏／戒疏）：科判樹取 X0727／X0713 的 <ul> 層級，
    # 正文落點取 X0728／X0714 的 [科NN] 錨點，由 tree_align 單調對齊。
    tree_links, tree_path2aid, tree_cbeta, aid2tn, short_by_aid = {}, {}, {}, {}, {}
    if trows:
        for i, tr in enumerate(trows):
            tid = 'tn-%d' % i
            tree_path2aid[tr['path']] = tid
            if tr['_aid']:
                tree_links[tr['path']] = '%s.html#%s' % (tr['stem'], tr['_aid'])
                tree_cbeta[tr['path']] = tr['note']
                aid2tn.setdefault(tr['_aid'], tid)
                short_by_aid.setdefault(tr['_aid'], tr['tree_t'])
        # 確保每條正文排科都有可回連的樹節點
        for r in rows:
            if r['_aid'] not in aid2tn:
                cand = [tr['path'] for tr in trows if tr['block'] == r['block']]
                if cand:
                    aid2tn[r['_aid']] = tree_path2aid[cand[0]]
                    short_by_aid.setdefault(r['_aid'],
                                            next(tr['tree_t'] for tr in trows if tr['path'] == cand[0]))

    idx = strip_local(read(os.path.join(ydir, 'index.html')))
    i0 = idx.find(MAIN_OPEN)
    i1 = idx.find(MAIN_CLOSE, i0)

    # 每條科判 → 白話對照正文直達 URL；每篇／每科分的第一個錨點
    links, first_anchor, first_target, by_page = {}, {}, {}, {}
    path2aid, cbeta = {}, {}
    for r in rows:
        url = '%s.html#%s' % (r['stem'], r['_aid'])
        links[r['path']] = url
        path2aid.setdefault(r['path'], r['_aid'])
        if r.get('note'):
            cbeta[r['path']] = r['note']
        first_target.setdefault(r['block'], url)
        if r['stem'] not in first_anchor:
            first_anchor[r['stem']] = r['_aid']
        by_page.setdefault(r['stem'], {}).setdefault(r['ord'], []).append(r)
    # 總目指針 → 各篇首個內嵌科名
    for path, stem in cfg['pointers']:
        if stem in first_anchor:
            links[path] = '%s.html#%s' % (stem, first_anchor[stem])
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
            rs = groups.get(j, [])
            heads = ''.join(head_html(r, short_by_aid.get(r['_aid']), aid2tn.get(r['_aid']))
                            for r in rs if not r.get('off'))
            inlines = [r for r in rs if r.get('off')]
            total_ins += len(rs)
            if inlines:
                # 由後往前插入，避免字元偏移因前面插入而位移
                mo = re.search(r'(<div class="o[^"]*">)(.*?)(</div><div class="t">)', c, re.S)
                if mo:
                    o_html = mo.group(2)
                    for r in sorted(inlines, key=lambda x: -x['off']):
                        o_html = insert_inline(o_html, r['off'],
                                               inline_html(r, aid2tn.get(r['_aid'])))
                    c = c[:mo.start(2)] + o_html + c[mo.end(2):]
            new.append(heads + '<div class="pair' + c)
        main = ''.join(new)
        k = main.find('<h2 class="sec"')
        k2 = main.find('</h2>', k) + 5
        if cfg.get('native'):
            note = ('%s科名依%s原書排科標示於對應疏文之前；'
                    '<a href="kepan.html">查看科判總表 →</a></p>'
                    % (KP_ENTRY, esc(cfg['source'])))
        else:
            note = ('%s科名依%s逐科對位嵌入正文；'
                    '<a href="kepan.html">查看科判總表 →</a></p>'
                    % (KP_ENTRY, esc(cfg['source'])))
        main = main[:k2] + note + main[k2:]
        write(p, t[:i0 + len(MAIN_OPEN)] + main + t[i1:])

    # 2) 全科判總表頁（乾淨骨架，無失效卷導覽與對照閱讀工具列）
    toc = []
    for root in roots:
        rid = root['id']
        ft = first_target.get(rid, '')
        if rid == 'k02' and 'k02/0' in links:
            ft = links['k02/0']
        if rid == 'n00' and 'n00/0' in links:
            ft = links['n00/0']
        ch_link = ('<a class="kp-ch" href="%s">對應原文白話 →</a>' % ft) if ft else ''
        stem = ft.split('.html')[0] if ft else ''
        meta = '%s %s%s' % (fmt(count(root['c'])), cfg['item_unit'],
                           (' · ' + stem + ' 起') if stem else '')
        toc.append('<li><a href="#%s">%s</a><span class="kp-tm">%s</span>%s</li>'
                   % (esc(rid), esc(root['t']), meta, ch_link))
    # 篇目快速導覽（依 pian_volume_map.json，讓讀者按篇名而非卷號查找）
    pvm = json.load(io.open(os.path.join(DOCS, 'pian_volume_map.json'), encoding='utf-8')).get(nav_out, [])
    chaps = []
    for e in pvm:
        stem = e['stem']
        url = ('%s.html#%s' % (stem, first_anchor[stem])) if stem in first_anchor else (stem + '.html')
        vol = '、'.join('卷%d' % ('一二三四'.index(v[-1]) + 1)
                       if v.startswith('卷') and len(v) == 2 and v[-1] in '一二三四'
                       else v for v in (e.get('vols') or []))
        chaps.append('<li><a href="%s">%s</a><span class="kp-cv">%s</span></li>'
                     % (url, esc(e['label']), esc(vol)))
    notes = ''.join('<li><b>[%s]</b> %s</li>' % (esc(k), esc(v))
                    for k, v in sorted(d['notes'].items()))
    collations = KP_NOTES.get(book, [])
    coll_html = ''.join(
        '<li><a href="#%s">%s</a>：%s</li>' % (aid2tn.get(aid, aid), esc(label), esc(msg))
        for aid, label, msg in collations)
    if cfg.get('native'):
        pair = 'X0728' if book == 'yeshu' else 'X0714'
        intro = ('本頁科判層級依 <a href="%s" target="_blank" rel="noopener">CBETA %s《%s》</a>'
                 ' 原書嵌套科判；正文落點則取底本 <a href="https://cbetaonline.dila.edu.tw/zh-tw/%s"'
                 ' target="_blank" rel="noopener">%s</a> 每段疏文前的 [科] 排科錨點，'
                 '兩者依卷內先後順序逐一對齊，故點任一科名或「對應原文白話」即可直達正文中該科名與原文白話對照段。'
                 '正文科名行只顯示單科名，滑鼠移過（桌機）可看原書全串排科；'
                 '因原典科判比正文排科細，相鄰數科可能共用同一正文排科錨點，屬正常現象。'
                 % (esc(src['url']), esc(src['id']), esc(src['title']), pair, pair))
    else:
        intro = ('本頁依 <a href="%s" target="_blank" rel="noopener">CBETA %s《%s》</a>'
                 ' 收錄%s所撰科判全文（%s），並已逐科對位嵌入《%s》各篇白話對照正文；'
                 '點任一科名或「對應原文白話」即可直達正文中該科名與原文白話對照段。'
                 % (esc(src['url']), esc(src['id']), esc(src['title']),
                    esc(cfg['author']), esc(src['alt_title']), esc(d['book'])))
    use_links = tree_links if trows else links
    use_ids = tree_path2aid if trows else path2aid
    use_cbeta = tree_cbeta if trows else cbeta
    blocks = ''.join(
        block_box(root, use_links, use_ids, use_cbeta,
                  first_target.get(root['id'], links.get(root['id'] + '/0', '')),
                  root['id'] in ('k01', 'k02', 'k10', 'n00', 'j01'), cfg['item_unit'])
        for root in roots)
    # 總數一律由各卷實際節點數加總，避免 stats.items 與總覽差 4 筆
    tree_total = sum(count(r['c']) for r in roots)
    orig_note = ('（原典 %s 列）' % fmt(st['items'])) if st['items'] != tree_total else ''
    byline_extra = ('｜正文 %s 處排科' % fmt(len(rows))) if trows else ''
    head_part = (
        '<div id="kp-main" class="kp-show-circle">'
        '<h1>%s・科判</h1>'
        '<p class="byline">%s｜%s｜%d %s／%s %s%s%s</p>'
        '<p class="kp-entry">%s</p>'
        % (esc(d['book']), esc(src['byline']), esc(src['canon']), len(roots), cfg['unit'],
           fmt(tree_total), cfg['item_unit'], orig_note, byline_extra, intro)
    )
    coll_section = (
        '<div class="kp-collation">'
        '<h2 class="sec" id="kp-collation">底本疑似訛誤校勘註</h2>'
        '<ul class="kp-notes">%s</ul></div>' % coll_html
    ) if coll_html else ''
    body_part = (
        '<h2 class="sec" id="kp-toc">科判總覽</h2>'
        '<ul class="kp-toc">%s</ul>'
        '<h2 class="sec" id="kp-chaps">依篇目快速導覽（全書 %d 分頁）</h2>'
        '<ul class="kp-chaps">%s</ul>'
        '<h2 class="sec" id="kp-tree">逐科開展</h2>'
        '%s'
        '%s'
        '<h2 class="sec" id="kp-notes">CBETA 校注</h2>'
        '<ul class="kp-notes">%s</ul>'
        '</div>'
        % (''.join(toc), len(chaps), ''.join(chaps), blocks,
           coll_section, notes)
    )
    main_html = head_part + tools_html(bool(collations)) + body_part + page_script()
    bk = next((x for x in (nav.get('books') or []) if x.get('out') == nav_out), {})
    page = SA.page(
        '%s・科判' % d['book'], main_html, prefix='../',
        current_label='科判', book_label=bk.get('title') or d['book'],
        book_short=bk.get('short') or '',
        pager=True, index_url='index.html',
        description='%s・科判（CBETA %s）' % (d['book'], src['id']),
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
    print('%s 科判：逐科嵌入 %s 科（%d 篇）、kepan.html 總表、index 入口、nav 側欄'
          % (book, fmt(total_ins), cfg['chapters']))


if __name__ == '__main__':
    main()
