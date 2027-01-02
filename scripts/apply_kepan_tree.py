# -*- coding: utf-8 -*-
"""科判上線（純樹版）：唯一輸入 定稿/<book>_kepan_tree.json 的 t / at / c。

所有輸出（正文 kp-head、側欄抽屜、全科判總表、麵包屑、統計）一律由 c 與祖先鏈
直接生成：無 dl 堆疊、無序號／起字猜測、無 pointers／override、無單科特例。

用法：python scripts/apply_kepan_tree.py --book <book>
"""
import argparse
import collections
import html
import io
import json
import os
import re
import sys
import time

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOCS = os.path.join(B, 'docs')
S = os.path.join(B, '_src')
sys.path.insert(0, S)
import site_assets as SA  # noqa: E402
import site_kepan as SK   # noqa: E402  （strip_local 唯一乾淨正文清洗口徑）

MAIN_OPEN = '<main id="main" tabindex="-1">'
MAIN_CLOSE = '</main>'
KP_ENTRY = '<p class="kp-entry">'

OUT_DIRS = {
    'yichao': 'yichao', 'nicao': 'nicao', 'yeshu': 'yeshu',
    'jieshu': 'jieshu', 'xingshichao': 'hebian',
}
# 書別中繼資料（書名／卷數／重在／頁單位；不含科判規則）
BOOK_META = {
    'yichao': {'source': '宋·元照《四分律拾毗尼義鈔科》（CBETA X0746）',
               'author': '宋·元照', 'nav_label': '義鈔科判', 'chapters': 17,
               'unit': '科分', 'item_unit': '科目'},
    'nicao': {'source': '宋·允堪《四分比丘尼鈔科》（CBETA X0723）',
              'author': '宋·允堪', 'nav_label': '尼鈔科判', 'chapters': 31,
              'unit': '科分', 'item_unit': '科目'},
    'yeshu': {'source': '宋·元照《四分律刪補隨機羯磨疏科》（X0727）＋底本 X0728 原書排科',
              'author': '宋·元照', 'nav_label': '業疏科判',
              'title': '四分律刪補隨機羯磨疏濟緣記', 'chapters': 12,
              'unit': '卷', 'item_unit': '科目'},
    'jieshu': {'source': '宋·元照《釋四分律含注戒本疏科》（X0713）＋底本 X0714 原書排科',
               'author': '宋·元照', 'nav_label': '戒疏科判',
               'title': '四分律含注戒本疏行宗記', 'chapters': 12,
               'unit': '卷', 'item_unit': '科目'},
    'xingshichao': {'source': '宋·元照《四分律行事鈔科》（CBETA X0738）',
                    'author': '宋·元照', 'nav_label': '行事鈔科判', 'chapters': 34,
                    'unit': '科分', 'item_unit': '科目', 'page_unit': '分頁'},
}
# 單一底本異體字對照表：同時供科名 .kp-var 與前端搜尋 normVar
VARIANTS = {'佗': '他', '祗': '祇', '𣑽': '梵', '它': '他',
            '𢍉': '卑', '䔉': '蒜', '胷': '胸', '盋': '鉢', '弐': '式',
            '\U0002f835': '灰', '虗': '虛', '罸': '罰', '徃': '往', '煑': '煮',
            '羮': '羹', '䑛': '舐', '筭': '算', '輙': '輒', '婬': '淫',
            '緜': '綿', '呪': '咒', '竪': '豎', '歛': '斂',
            '巳': '已', '覔': '覓', '悞': '誤', '𨳝': '閏',
            '汙': '污', '徧': '遍', '䖍': '虔', '閙': '鬧',
            '㭊': '析', '牓': '榜', '准': '準', '艸': '草', '蚕': '蠶',
            '牀': '床', '闘': '鬥', '𩰖': '鬥', '咀': '詛'}


def read(p):
    with io.open(p, encoding='utf-8') as f:
        return f.read()


def write(p, s):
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


def parse_at(at):
    if not at or '#' not in at:
        return None, None
    return at.split('#', 1)


def count(nodes):
    return sum(1 + count(n.get('c', ())) for n in nodes)


def iter_nodes(nodes):
    for n in nodes:
        yield n
        yield from iter_nodes(n.get('c', ()))


def note_sort_key(item):
    k = item[0]
    prefix = re.sub(r'\d+', '', k)
    m = re.search(r'\d+', k)
    return (prefix, int(m.group(0)) if m else 0, k)


def display_label(t):
    """唯一的顯示用科名：去掉轉檔遺留且無對應 CBETA 校注的 [N] 標記（不改底本）。"""
    return re.sub(r'\[\d+\]', '', t or '')


def label_html(t):
    """原典科名照原樣渲染：只標 ○ 記號與底本異體字，不解析序號／起字／科數。"""
    out = []
    for c in display_label(t):
        if c in '○〇▲':
            out.append('<span class="kp-circle">%s</span>' % esc(c))
        elif c in VARIANTS:
            norm = VARIANTS[c]
            out.append('<span class="kp-var" data-orig="%s" data-norm="%s" title="底本作：%s">%s</span>'
                       % (esc(c), esc(norm), esc(c), esc(norm)))
        else:
            out.append(esc(c))
    return '<span class="kp-title">%s</span>' % ''.join(out)


def depth_cls(depth):
    return 'lv%d' % min(depth, 24)


def head_html(nd, elem_id, back_id, depth):
    cb = nd.get('cbeta') or (nd.get('at').replace('#', ':') if nd.get('at') else '')
    cb_attr = (' data-cbeta="%s"' % esc(cb)) if cb else ''
    crumb = esc(nd['_crumb'])
    crumb_ids = esc(nd['_crumb_ids'])
    tip = '%s：%s' % (nd['_src_label'], display_label(nd['t']))
    return ('<div class="kp-head %s" data-depth="%d" id="%s"%s style="--d:%d" '
            'data-crumb="%s" data-crumb-ids="%s" title="%s" role="heading" aria-level="%d">'
            '%s<button type="button" class="kp-locate" data-aid="%s" data-tn="%s" '
            'title="定位科判（側欄樹）" aria-label="定位科判">↗</button></div>'
            % (depth_cls(depth), depth, elem_id, cb_attr, depth, crumb, crumb_ids,
               esc(tip), min(depth + 2, 6), label_html(nd['t']), elem_id, back_id))


def tools_html(drawer='', has_notes=False, has_triangle=False, is_native=False):
    ico = ('<svg class="kp-ico" viewBox="0 0 16 16" width="14" height="14" aria-hidden="true" '
           'focusable="false"><path d="M2 4h12M2 8h12M2 12h12" stroke="currentColor" '
           'stroke-width="1.6" stroke-linecap="round" fill="none"/></svg>')
    anchor_note = ('<li><b>CBETA 行號</b>：可切換顯示原書排科錨點供學術核對。</li>'
                   if is_native else '<li><b>頁檔:段落</b>：對應正文分頁與段落錨點。</li>')
    cbeta_lbl = 'CBETA 行號' if is_native else '對照錨點'
    parts = [
        '<div class="kp-tools" role="group" aria-label="科判頁工具">'
        '<label class="kp-filter"><span>篩選科名</span>'
        '<input id="kp-filter" type="search" placeholder="輸入關鍵字，保留母科路徑…" autocomplete="off"></label>'
        '<button type="button" data-kp="depth2">展開至 2 層</button>'
        '<button type="button" data-kp="depth3">展開至 3 層</button>'
        '<button type="button" data-kp="expand">全部展開</button>'
        '<button type="button" data-kp="collapse">全部收合</button>'
        '<button type="button" data-kp="circle" aria-pressed="false">隱藏 ○ 記號</button>'
        '<button type="button" data-kp="cbeta" aria-pressed="false">%s</button>'
        '<button type="button" data-kp="variant" aria-pressed="false">底本異體字</button>' % cbeta_lbl,
        '<button type="button" data-kp="collation" aria-pressed="false">隱藏校勘註</button>' if has_notes else '',
        '<button type="button" data-kp="copy">複製本頁連結</button>'
        '<span class="kp-count" id="kp-count" aria-live="polite"></span>'
        '</div>'
        '<div class="kp-breadcrumb" id="kp-breadcrumb" aria-live="polite">科判總覽</div>'
        '<details class="kp-guide"><summary>如何閱讀科判</summary><div class="kp-guide-body">'
        '<p>點葉節點科名、母科右側「↗」或「正文 ↗」可直達正文中該科名行與其下方的原文｜白話對照段；'
        '母科標題本身用於展開／收合；正文科名行的「↗」可定位側欄科判樹（Alt+點擊開啟本頁）。</p>'
        '<p class="kp-legend" aria-label="科名標記圖例">'
        '<b>圖例</b><span><i class="kp-circle">○</i> 原典懸科／折行記號</span>'
        '<span><i class="kp-var">底本字</i> 底本異體字（可切換原字／規範字）</span>'
        '</p><ul><li><b>樹狀縮排</b>：依原典科判嵌套層級，由 <code>c</code> 結構直接呈現。</li>',
        anchor_note,
        '<li><b>▲</b>：原典分卷／大科分界標記。</li>' if has_triangle else '',
        '</ul></div></details>',
    ]
    return ''.join(parts)


def body_tools_html(drawer=''):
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
        % (ico, drawer)
    )


def drawer_items_html(nodes, depth=0):
    """抽屜樹直接由祖先鏈嵌成的 nodes 渲染，JS 不再堆疊重建。"""
    out = []
    for e in nodes:
        kids = e['children']
        cls = ' class="%s%s"' % ('is-struct ' if e['struct'] else '', 'has-ch' if kids else '')
        if not cls.strip():
            cls = ''
        sub = ('<ul class="kp-sub" hidden>%s</ul>' % drawer_items_html(kids, depth + 1)) if kids else ''
        out.append('<li id="d-%s" data-aid="%s"%s data-dl="%d" style="--dl:%d">'
                   '<a href="#%s">%s</a>%s</li>'
                   % (e['nid'], e['nid'], cls, depth, min(depth, 24),
                      e['nid'], label_html(e['label']), sub))
    return ''.join(out)


def page_script():
    return """<script>
(function(){
  var box=document.getElementById('kp-main'); if(!box) return;
  var input=document.getElementById('kp-filter'), cnt=document.getElementById('kp-count');
  var crumb=document.getElementById('kp-breadcrumb');
  var blocks=[].slice.call(box.querySelectorAll('.kp-block'));
  var VARMAP=__VARMAP__;
  function normVar(s){
    s=(s||'').replace(/[__VARCHARS__]/gu,function(c){return VARMAP[c]||c;});
    for(var i=0;i<8;i++){
      var t=s.replace(/[__VARCHARS__]/gu,function(c){return VARMAP[c]||c;});
      if(t===s) break; s=t;
    }
    return s;
  }
  var HASH_RE=/^#(kp-|tn-|chap-|vol-|vtoc-|n\\d+$|x\\d+$|k\\d+$|y\\d+$|j\\d+$)/;
  var chaps=[].slice.call(box.querySelectorAll('details.kp-chap-group'));
  var vols=[].slice.call(box.querySelectorAll('.kp-vol-group'));
  function setDepth(n){
    if(n>=1){ for(var c=0;c<chaps.length;c++) chaps[c].open=true; }
    var ds=box.querySelectorAll('details[data-depth]');
    for(var i=0;i<ds.length;i++) ds[i].open=(Number(ds[i].getAttribute('data-depth'))<n);
  }
  function openTo(id,doScroll){
    var el=document.getElementById(id); if(!el) return;
    if(el.tagName==='DETAILS') el.open=true;
    else if(el.tagName==='SECTION'){ var sd=el.querySelector(':scope > details.kp-sec'); if(sd) sd.open=true; }
    var p=el.parentElement;
    while(p&&p!==box){ if(p.tagName==='DETAILS') p.open=true; p=p.parentElement; }
    var sec=el.closest('.kp-block'), li=el.closest('.kp-item');
    var cg=el.closest('.kp-chap-group'), vg=el.closest('.kp-vol-group');
    if((li&&li.style.display==='none')||(sec&&sec.style.display==='none')||
       (cg&&cg.style.display==='none')||(vg&&vg.style.display==='none')){
      input.value=''; applyFilter();
    }
    el.classList.add('kp-hl'); setTimeout(function(){el.classList.remove('kp-hl');},2600);
    if(doScroll!==false&&el.scrollIntoView){
      requestAnimationFrame(function(){requestAnimationFrame(function(){
        el.scrollIntoView({block:'start',behavior:'smooth'});
      });});
    }
  }
  if(location.hash&&HASH_RE.test(location.hash)) setTimeout(function(){openTo(location.hash.slice(1),false);},60);
  window.addEventListener('hashchange',function(){ if(HASH_RE.test(location.hash)) openTo(location.hash.slice(1),false); });
  function applyFilter(){
    var q=normVar((input.value||'').trim().toLowerCase()); var hits=0, chapHits=0;
    function walk(li){
      var head=li.querySelector(':scope > details > summary')||li.querySelector(':scope > a.kp-a');
      var self=!q||(head&&normVar(head.textContent.replace(/[○↗]/g,'')).toLowerCase().indexOf(q)>=0);
      var kids=[].slice.call(li.querySelectorAll(':scope > details > ul > li')), any=false;
      for(var j=0;j<kids.length;j++) if(walk(kids[j])) any=true;
      var hit=self||any; li.style.display=hit?'':'none';
      if(q&&any){var d=li.querySelector(':scope > details'); if(d) d.open=true;}
      if(q&&self) hits++;
      return hit;
    }
    for(var i=0;i<blocks.length;i++){
      var ul=blocks[i].querySelector(':scope > details > ul'), st=blocks[i].querySelector('.kp-st');
      var rootSelf=!q||(st&&normVar(st.textContent.replace(/○/g,'')).toLowerCase().indexOf(q)>=0);
      if(!ul){ blocks[i].style.display=rootSelf?'':'none'; if(q&&rootSelf) hits++; continue; }
      var items=[].slice.call(ul.children), any=false;
      for(var j=0;j<items.length;j++) if(walk(items[j])) any=true;
      var bHit=!q||rootSelf||any; blocks[i].style.display=bHit?'':'none';
      if(q&&bHit){ if(rootSelf&&!any) hits++; var bd=blocks[i].querySelector(':scope > details.kp-sec'); if(bd&&any) bd.open=true; }
      var bsub=blocks[i].querySelector(':scope > details > .kp-subindex'); if(bsub) bsub.style.display=q?'none':'';
    }
    for(var c=0;c<chaps.length;c++){
      var cbs=chaps[c].querySelectorAll('.kp-block'), cAny=false;
      for(var bi2=0;bi2<cbs.length;bi2++) if(cbs[bi2].style.display!=='none'){cAny=true; break;}
      var cTitle=chaps[c].querySelector('.kp-chap-title');
      var cSelf=cTitle&&normVar(cTitle.textContent).toLowerCase().indexOf(q)>=0;
      var showC=!q||cAny||cSelf; chaps[c].style.display=showC?'':'none';
      if(q&&showC){chaps[c].open=true; chapHits++;}
      if(q&&cSelf&&!cAny){
        for(var bi3=0;bi3<cbs.length;bi3++){
          cbs[bi3].style.display='';
          var bd3=cbs[bi3].querySelector(':scope > details.kp-sec'); if(bd3) bd3.open=true;
          hits+=cbs[bi3].querySelectorAll('.kp-item').length;
        }
      }
      var sub=chaps[c].querySelector('.kp-subindex'); if(sub) sub.style.display=q?'none':'';
    }
    for(var v=0;v<vols.length;v++){
      var vcs=vols[v].querySelectorAll('.kp-chap-group'), vAny=false;
      for(var ci=0;ci<vcs.length;ci++) if(vcs[ci].style.display!=='none'){vAny=true; break;}
      vols[v].style.display=(!q||vAny)?'':'none';
    }
    cnt.textContent=q?(chaps.length?('符合 '+hits.toLocaleString()+' 科（'+chapHits+' 篇）'):('符合 '+hits.toLocaleString()+' 科')):'';
  }
  input.addEventListener('input',applyFilter);
  box.addEventListener('click',function(e){
    var lnk=e.target.closest('a[href^="#"]');
    if(lnk){
      var h=lnk.getAttribute('href');
      if(HASH_RE.test(h)){ e.preventDefault(); e.stopPropagation(); if(history.pushState) history.pushState(null,'',h); else location.hash=h; openTo(h.slice(1),true); }
    }
    var b=e.target.closest('button[data-kp]'); if(!b) return;
    var act=b.getAttribute('data-kp');
    if(act==='expand'||act==='collapse'){
      var open=(act==='expand');
      for(var c=0;c<chaps.length;c++) chaps[c].open=open;
      var ds=box.querySelectorAll('.kp-block details, .kp-tree details');
      for(var i=0;i<ds.length;i++) ds[i].open=open;
    } else if(act==='depth2'||act==='depth3'){ setDepth(act==='depth2'?2:3); }
    else if(act==='circle'){ var on=box.classList.toggle('kp-hide-circle'); b.setAttribute('aria-pressed',on?'true':'false'); }
    else if(act==='cbeta'){ var on2=box.classList.toggle('kp-view-cbeta'); b.setAttribute('aria-pressed',on2?'true':'false'); }
    else if(act==='variant'){
      var on3=box.classList.toggle('kp-view-origvar');
      var vs=box.querySelectorAll('.kp-var[data-orig]');
      for(var vi=0;vi<vs.length;vi++) vs[vi].textContent=on3?vs[vi].getAttribute('data-orig'):vs[vi].getAttribute('data-norm');
      b.setAttribute('aria-pressed',on3?'true':'false');
    } else if(act==='collation'){ var on4=box.classList.toggle('kp-hide-collation'); b.setAttribute('aria-pressed',on4?'true':'false'); }
    else if(act==='copy'){
      var url=location.href.split('#')[0]+(crumb.getAttribute('data-aid')?'#'+crumb.getAttribute('data-aid'):'');
      var old=b.textContent;
      function ok(){b.textContent='已複製 ✓'; setTimeout(function(){b.textContent=old;},1400);}
      function fb(){
        var ta=document.createElement('textarea'); ta.value=url; ta.style.cssText='position:fixed;opacity:0';
        document.body.appendChild(ta); ta.select();
        try{document.execCommand('copy'); ok();}catch(err){b.textContent='複製失敗'; setTimeout(function(){b.textContent=old;},1400);}
        ta.remove();
      }
      if(navigator.clipboard&&navigator.clipboard.writeText) navigator.clipboard.writeText(url).then(ok,fb); else fb();
    }
  });
  var printState=null;
  window.addEventListener('beforeprint',function(){
    printState=[]; var ds=box.querySelectorAll('details');
    for(var pi=0;pi<ds.length;pi++){printState.push(ds[pi].open);ds[pi].open=true;}
  });
  window.addEventListener('afterprint',function(){
    if(!printState) return; var ds=box.querySelectorAll('details');
    for(var pi=0;pi<ds.length&&pi<printState.length;pi++) ds[pi].open=printState[pi]; printState=null;
  });
  var ticking=false;
  function updateCrumb(){
    var segs=[], bi=-1, barEl=document.querySelector('.topbar');
    var kph=parseFloat(getComputedStyle(document.documentElement).getPropertyValue('--kp-bar-h'))||0;
    var y=(barEl?barEl.getBoundingClientRect().height:0)+kph+24;
    for(var i=0;i<blocks.length;i++){ if(blocks[i].style.display!=='none'&&blocks[i].getBoundingClientRect().top<=y) bi=i; }
    if(bi>=0){
      var cg2=blocks[bi].closest('.kp-chap-group');
      if(cg2){ var ct=cg2.querySelector('.kp-chap-title'); segs.push({id:cg2.id||'',text:(ct?ct.textContent:'').trim()}); }
      var st=blocks[bi].querySelector('.kp-st'); segs.push({id:blocks[bi].id,text:(st?st.textContent:'').trim()});
      var items=blocks[bi].querySelectorAll('.kp-item[id]');
      for(var j=0;j<items.length;j++){
        var r=items[j].getBoundingClientRect(); if(r.top>y) break;
        if(r.bottom>0&&items[j].offsetParent!==null){
          var trail=[], el=items[j];
          while(el&&el!==blocks[bi]){
            if(el.id||el.getAttribute('data-crumb'))
              trail.unshift({id:el.id||'',text:(el.getAttribute('data-crumb')||'').replace(/○/g,'').trim()});
            el=el.parentElement;
          }
          segs=segs.slice(0,2).concat(trail);
        }
      }
    }
    renderCrumb(segs); ticking=false;
  }
  function renderCrumb(segs){
    var shown=segs.slice(); if(shown.length>5) shown=shown.slice(shown.length-5);
    var html=''; if(shown.length<segs.length) html+='<span class="kp-crumb-sep">… › </span>';
    for(var i=0;i<shown.length;i++){
      var it=shown[i], t=(it.text||'').replace(/</g,'&lt;');
      html+=it.id?('<a href="#'+it.id+'">'+t+'</a>'):('<span>'+t+'</span>');
      if(i<shown.length-1) html+='<span class="kp-crumb-sep"> › </span>';
    }
    if(!html) html='<span>科判總覽</span>';
    if(crumb.innerHTML!==html) crumb.innerHTML=html;
    crumb.setAttribute('data-aid',segs.length?(segs[segs.length-1].id||''):'');
  }
  window.addEventListener('scroll',function(){ if(!ticking){ticking=true;requestAnimationFrame(updateCrumb);} },{passive:true});
  updateCrumb();
})();
</script>"""\
        .replace('__VARMAP__', json.dumps(VARIANTS, ensure_ascii=False))\
        .replace('__VARCHARS__', ''.join(VARIANTS.keys()))


def body_page_script():
    """側欄抽屜已在 HTML 內依樹嵌好；JS 只做展開、定位、麵包屑，不再堆疊重建。"""
    return """<script>
(function(){
  var bar=document.getElementById('kp-pagebar'); if(!bar) return;
  var root=document.documentElement;
  var mode=document.getElementById('kp-mode'), drawer=document.getElementById('kp-drawer');
  var backdrop=document.getElementById('kp-drawer-backdrop'), dbtn=document.getElementById('kp-drawer-btn');
  var crumb=document.getElementById('kp-crumb'), heads=[].slice.call(document.querySelectorAll('.kp-head'));
  var curIdx=0, lastAid='', MODES=['full','simple','hide'];
  function setMode(m){
    for(var i=0;i<MODES.length;i++){ document.body.classList.remove('kp-mode-'+MODES[i]); root.classList.remove('kp-mode-'+MODES[i]); }
    document.body.classList.add('kp-mode-'+m); root.classList.add('kp-mode-'+m);
  }
  function applyMode(){
    var v=MODES.indexOf(mode.value)>=0?mode.value:'full'; setMode(v);
    try{localStorage.setItem('kp_mode',v);}catch(e){} updateCrumb();
  }
  try{var m0=localStorage.getItem('kp_mode'); if(m0&&MODES.indexOf(m0)>=0) mode.value=m0;}catch(e){}
  setMode(mode.value); mode.addEventListener('change',applyMode);
  var list=drawer.querySelector('.kp-drawer-list');
  var pars=list.querySelectorAll('li.has-ch');
  for(var k=0;k<pars.length;k++){
    var b=document.createElement('button'); b.type='button'; b.className='kp-tw';
    b.setAttribute('aria-expanded','false'); b.setAttribute('aria-label','展開子科'); b.textContent='▸';
    pars[k].insertBefore(b,pars[k].firstChild);
  }
  function expandLi(li){
    var p=li;
    while(p&&p!==list){
      if(p.tagName==='LI'&&p.classList.contains('has-ch')){
        var sub=p.querySelector(':scope > ul.kp-sub'); if(sub) sub.hidden=false;
        var tw=p.querySelector(':scope > .kp-tw'); if(tw){tw.setAttribute('aria-expanded','true');tw.textContent='▾';}
      }
      p=p.parentElement;
    }
  }
  function markOn(aid){
    var items=list.querySelectorAll('li');
    for(var i=0;i<items.length;i++){ var on=items[i].getAttribute('data-aid')===aid; items[i].classList.toggle('on',on); if(on) expandLi(items[i]); }
  }
  function openDrawer(id){
    drawer.hidden=false; if(backdrop) backdrop.hidden=false; dbtn.setAttribute('aria-expanded','true');
    if(id){markOn(id); var li=document.getElementById('d-'+id); if(li&&li.scrollIntoView) li.scrollIntoView({block:'center'});}
    var cl=document.getElementById('kp-drawer-close'); if(cl&&cl.focus) cl.focus();
  }
  function closeDrawer(){
    if(drawer.hidden) return; drawer.hidden=true; if(backdrop) backdrop.hidden=true;
    dbtn.setAttribute('aria-expanded','false'); if(dbtn&&dbtn.focus) dbtn.focus();
  }
  dbtn.addEventListener('click',function(){openDrawer(heads[curIdx]?heads[curIdx].id:'');});
  document.getElementById('kp-drawer-close').addEventListener('click',closeDrawer);
  if(backdrop) backdrop.addEventListener('click',closeDrawer);
  document.addEventListener('keydown',function(e){ if((e.key==='Escape'||e.keyCode===27)&&!drawer.hidden) closeDrawer(); });
  drawer.addEventListener('click',function(e){
    var tw=e.target.closest('.kp-tw');
    if(tw){
      var li=tw.parentElement, sub=li.querySelector(':scope > ul.kp-sub');
      if(sub){var open=sub.hidden; sub.hidden=!open; tw.setAttribute('aria-expanded',open?'true':'false'); tw.textContent=open?'▾':'▸';}
      return;
    }
    var a=e.target.closest('.kp-drawer-list a'); if(!a) return;
    var href=a.getAttribute('href')||''; if(href.charAt(0)!=='#'||href.length<2) return;
    e.preventDefault(); var id=href.slice(1);
    if(history.pushState) history.pushState(null,'',href); else location.hash=href;
    jumpTo(id); if(window.innerWidth<900) closeDrawer();
  });
  document.getElementById('kp-expand-all').addEventListener('click',function(){
    var b=this, all=b.getAttribute('aria-pressed')!=='true';
    var subs=list.querySelectorAll('ul.kp-sub'); for(var i=0;i<subs.length;i++) subs[i].hidden=!all;
    var tws=list.querySelectorAll('.kp-tw');
    for(var j=0;j<tws.length;j++){tws[j].setAttribute('aria-expanded',all?'true':'false');tws[j].textContent=all?'▾':'▸';}
    b.setAttribute('aria-pressed',all?'true':'false'); b.textContent=all?'全部收合':'全部展開';
  });
  function jumpTo(id){
    var h=document.getElementById(id); if(!h) return;
    h.classList.add('kp-hl'); setTimeout(function(){h.classList.remove('kp-hl');},2400);
    if(h.scrollIntoView) h.scrollIntoView({block:'center',behavior:'smooth'});
  }
  document.addEventListener('click',function(e){
    var b=e.target.closest('.kp-locate'); if(!b) return;
    var aid=b.getAttribute('data-aid')||b.getAttribute('data-tn'), tn=b.getAttribute('data-tn')||aid;
    if(e.altKey){window.open('kepan.html#'+tn,'_blank');return;}
    openDrawer(aid); jumpTo(aid);
  });
  function renderCrumb(trail){
    var shown=trail.slice(); if(shown.length>4) shown=shown.slice(shown.length-4);
    var html=''; if(shown.length<trail.length) html+='<span class="kp-crumb-sep">… › </span>';
    for(var i=0;i<shown.length;i++){
      var it=shown[i], label=(i===shown.length-1)?it.label:it.label;
      html+=it.id?('<a href="#'+it.id+'" data-aid="'+it.id+'">'+label.replace(/</g,'&lt;')+'</a>'):('<span>'+label.replace(/</g,'&lt;')+'</span>');
      if(i<shown.length-1) html+='<span class="kp-crumb-sep"> › </span>';
    }
    if(crumb.innerHTML!==html) crumb.innerHTML=html;
    crumb.setAttribute('data-aid',shown.length?shown[shown.length-1].id:'');
  }
  crumb.addEventListener('click',function(e){
    if(e.target.closest('.kp-crumb-show')){mode.value='simple'; applyMode(); return;}
    var a=e.target.closest('a[href^="#"]');
    if(a){ e.preventDefault(); var id=a.getAttribute('href').slice(1); if(history.pushState) history.pushState(null,'',a.getAttribute('href')); jumpTo(id); }
  });
  function updateCrumb(){
    if(mode.value==='hide'||document.body.classList.contains('kp-mode-hide')){
      var hh='<span class="kp-crumb-hint">科判已隱藏</span><button type="button" class="kp-crumb-show">顯示精簡</button>';
      if(crumb.innerHTML!==hh) crumb.innerHTML=hh; return;
    }
    if(!heads.length) return;
    var tb=document.querySelector('.topbar'), kph=parseFloat(getComputedStyle(root).getPropertyValue('--kp-bar-h'))||0;
    var y=(tb?tb.getBoundingClientRect().height:0)+kph+24, found=-1;
    for(var i=0;i<heads.length;i++){
      if(heads[i].offsetParent===null) continue;
      if(heads[i].getBoundingClientRect().top<=y) found=i; else if(found>=0) break;
    }
    if(found<0){ for(var k=0;k<heads.length;k++){ if(heads[k].offsetParent!==null){ found=k; break; } } if(found<0) return; }
    curIdx=found; var cur=heads[found];
    var labels=(cur.getAttribute('data-crumb')||'').split(' › ');
    var ids=(cur.getAttribute('data-crumb-ids')||'').split(' › ');
    var trail=[];
    for(var s=0;s<labels.length;s++){ if(labels[s]) trail.push({id:ids[s]||'',label:labels[s]}); }
    renderCrumb(trail); lastAid=cur.id; if(!drawer.hidden) markOn(cur.id);
  }
  var ticking=false;
  window.addEventListener('scroll',function(){ if(!ticking){ticking=true;requestAnimationFrame(function(){ticking=false;updateCrumb();});} },{passive:true});
  window.addEventListener('hashchange',function(){
    if(location.hash&&location.hash.length>1){ var id=location.hash.slice(1), h=document.getElementById(id); if(h&&h.classList.contains('kp-head')) jumpTo(id); }
  });
  document.getElementById('kp-copy-link').addEventListener('click',function(){
    var b=this, old='複製科判連結', aid=crumb.getAttribute('data-aid')||lastAid;
    var url=location.href.split('#')[0]+(aid?'#'+aid:'');
    function ok(){b.textContent='已複製 ✓'; setTimeout(function(){b.textContent=old;},1400);}
    function fb(){
      var ta=document.createElement('textarea'); ta.value=url; ta.style.cssText='position:fixed;opacity:0';
      document.body.appendChild(ta); ta.select();
      try{document.execCommand('copy');ok();}catch(err){b.textContent='複製失敗';setTimeout(function(){b.textContent=old;},1400);}
      ta.remove();
    }
    if(navigator.clipboard&&navigator.clipboard.writeText) navigator.clipboard.writeText(url).then(ok,fb); else fb();
  });
  updateCrumb();
  function step(d){
    var n=curIdx+d; while(n>=0&&n<heads.length&&heads[n].offsetParent===null) n+=d;
    if(n>=0&&n<heads.length) jumpTo(heads[n].id);
  }
  document.getElementById('kp-prev').addEventListener('click',function(){step(-1);});
  document.getElementById('kp-next').addEventListener('click',function(){step(1);});
})();
</script>"""


def major_vol(vols):
    v = vols[0] if vols else ''
    m = re.match(r'^卷([上中下一二三四])', v)
    if not m:
        return v or '全書'
    c = m.group(1)
    if c in '1234':
        c = '一二三四'[int(c) - 1]
    return '卷' + c


def tree_html(nodes, links, desc_links, fallback, depth=0):
    if not nodes:
        return ''
    out = ['<ul class="kp-tree kp-lv%d">' % min(depth, 24)]
    for n in nodes:
        nid = n['_nid']
        ch = n.get('c', ())
        d0 = depth + 1
        url = (links.get(nid) or desc_links.get(nid)
               or next((links.get(a['_nid']) for a in reversed(n['_anc']) if a['_nid'] in links), None)
               or fallback or '')
        cb = n.get('cbeta') or (n.get('at').replace('#', ':') if n.get('at') else '')
        cb_attr = (' data-cbeta="%s"' % esc(cb)) if cb else ''
        crumb = esc(n['_short'])
        text = label_html(n['t'])
        cls = ('kp-item has-ch %s' % depth_cls(d0)) if ch else ('kp-item %s' % depth_cls(d0))
        if ch:
            inner = ('<details data-depth="%d"%s><summary><span class="kp-t">%s</span>%s</summary>%s</details>'
                     % (d0, ' open' if d0 < 3 else '', text,
                        ('<a class="kp-a kp-go" href="%s" title="前往正文對應段" aria-label="前往正文">↗</a>' % url) if url else '',
                        tree_html(ch, links, desc_links, fallback, d0)))
            out.append('<li class="%s" id="%s"%s data-crumb="%s">%s</li>'
                       % (cls, nid, cb_attr, crumb, inner))
        else:
            link = ('<a class="kp-a" href="%s">%s</a>' % (url, text)) if url else ('<span class="kp-t">%s</span>' % text)
            out.append('<li class="%s" id="%s"%s data-crumb="%s">%s</li>'
                       % (cls, nid, cb_attr, crumb, link))
    out.append('</ul>')
    return ''.join(out)


def block_box(root, links, desc_links, fallback, item_unit, open_first=False):
    ch = root.get('c', ())
    n = count(ch)
    ch_link = ('<a class="kp-ch" href="%s">正文 ↗</a>' % fallback) if fallback else ''
    root_lbl = label_html(root['t'])
    if n == 0:
        return ('<section class="kp-block kp-block-leaf" id="%s">'
                '<div class="kp-sec kp-sec-leaf"><span class="kp-st">%s</span>'
                '<span class="kp-sc">單科</span>%s</div></section>'
                % (esc(root['id']), root_lbl, ch_link))
    return ('<section class="kp-block" id="%s">'
            '<details class="kp-sec" data-depth="0"%s><summary><span class="kp-st">%s</span>'
            '<span class="kp-sc">%s %s</span>%s</summary>%s</details></section>'
            % (esc(root['id']), ' open' if open_first else '', root_lbl,
               fmt(n), item_unit, ch_link,
               tree_html(ch, links, desc_links, fallback, 0)))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--book', required=True, choices=sorted(OUT_DIRS))
    a = ap.parse_args()
    book = a.book
    data = json.load(io.open(os.path.join(B, '定稿', book + '_kepan_tree.json'), encoding='utf-8'))
    cfg = dict(BOOK_META[book])
    for k in ('out_dir', 'title', 'author', 'nav_label', 'unit', 'item_unit',
              'page_unit', 'chapters', 'display_options'):
        if data.get(k) is not None:
            cfg[k] = data[k]
    out_dir = cfg['out_dir'] = cfg.get('out_dir') or OUT_DIRS[book]
    nav_out = out_dir
    ydir = os.path.join(DOCS, out_dir)
    src = data['source']
    roots = data['roots']
    nav = json.load(io.open(os.path.join(DOCS, 'nav.json'), encoding='utf-8'))

    # 通則：尾綴 ○ 且與兄弟共用同一 at 者為懸科／總目，只留總表、不嵌正文
    omit_ids = set()
    def mark_omit(nodes):
        c = collections.Counter(n.get('at') for n in nodes
                                if n.get('at') and n['t'].rstrip().endswith('○'))
        for n in nodes:
            if n.get('at') and n['t'].rstrip().endswith('○') and c[n['at']] >= 2:
                omit_ids.add(id(n))
            mark_omit(n.get('c', ()))
    mark_omit(roots)

    # 前序走訪：唯一 ID、祖先鏈、麵包屑、at 分頁索引
    seq = 0
    used_ids = set()
    by_page = {}
    collations = []
    stems_by_root = {}
    first_nid_by_root_stem = {}
    stem_first_nid = {}

    def idx_walk(nd, root_id, anc, labels, ids):
        nonlocal seq
        nd['_root'] = root_id
        nd['_anc'] = anc
        nd['_src_label'] = src['title']
        if nd.get('id') and nd['id'] not in used_ids:
            nid = nd['id']
        else:
            seq += 1
            nid = 'kp-%s-%d' % (book, seq)
        nd['_nid'] = nid
        used_ids.add(nid)
        nd['_short'] = re.sub(r'[○〇▲\s]', '', display_label(nd['t']))
        chain_l = labels + (nd['_short'],)
        chain_i = ids + (nid,)
        nd['_crumb'] = ' › '.join(chain_l[-4:])
        nd['_crumb_ids'] = ' › '.join(chain_i[-4:])
        if nd.get('note'):
            collations.append((nid, nd['t'], nd['note']))
        st, pid = parse_at(nd.get('at'))
        if st and pid:
            by_page.setdefault(st, {}).setdefault(pid, []).append(nd)
            stems_by_root.setdefault(root_id, []).append(st)
            first_nid_by_root_stem.setdefault((root_id, st), nid)
            stem_first_nid.setdefault(st, nid)
        for ch in nd.get('c', ()):
            idx_walk(ch, root_id, anc + [nd], chain_l, chain_i)

    for rt in roots:
        idx_walk(rt, rt['id'], [], (), ())

    # 1) 逐頁寫入正文：依樹的祖先鏈生成 kp-head 與抽屜嵌套
    rendered_dom = {}
    first_anchor = {}
    first_target = {}
    total_ins = 0

    def add_drawer(nodes, lookup, nd, elem_id, struct):
        if elem_id in lookup:
            return
        node = {'nid': elem_id, 'label': nd['t'], 'struct': struct, 'children': []}
        lookup[elem_id] = node
        parent = next((lookup[a['_nid']] for a in reversed(nd['_anc']) if a['_nid'] in lookup), None)
        (parent['children'] if parent else nodes).append(node)

    for stem, pid_map in sorted(by_page.items()):
        p = os.path.join(ydir, stem + '.html')
        if not os.path.exists(p):
            print('  [warn] %s 找不到 %s.html' % (book, stem), file=sys.stderr)
            continue
        t = SK.strip_local(read(p))
        i0 = t.find(MAIN_OPEN)
        i1 = t.find(MAIN_CLOSE, i0)
        main = t[i0 + len(MAIN_OPEN):i1]
        chunks = main.split('<div class="pair')
        new = [chunks[0]]
        rendered_on_page = set()
        seen_elem_ids = set()
        drawer_roots = []
        drawer_lookup = {}

        for c in chunks[1:]:
            mid = re.search(r'\bid="([^"]+)"', c[:240])
            pid = mid.group(1) if mid else ''
            ns = [n for n in pid_map.get(pid, ()) if id(n) not in omit_ids]
            head_parts = []
            for nd in ns:
                nid = nd['_nid']
                if nid in rendered_on_page:
                    continue
                for a_nd in nd['_anc']:
                    anid = a_nd['_nid']
                    if anid in rendered_on_page:
                        continue
                    sid = anid
                    while sid in seen_elem_ids:
                        sid += '-2'
                    seen_elem_ids.add(sid)
                    rendered_on_page.add(anid)
                    rendered_dom.setdefault(anid, (stem, sid))
                    first_anchor.setdefault(stem, sid)
                    head_parts.append(head_html(a_nd, sid, anid, len(a_nd['_anc']) + 1))
                    add_drawer(drawer_roots, drawer_lookup, a_nd, sid, True)
                seen_elem_ids.add(nid)
                rendered_on_page.add(nid)
                rendered_dom.setdefault(nid, (stem, nid))
                first_anchor.setdefault(stem, nid)
                first_target.setdefault(nd['_root'], '%s.html#%s' % (stem, nid))
                head_parts.append(head_html(nd, nid, nid, len(nd['_anc']) + 1))
                add_drawer(drawer_roots, drawer_lookup, nd, nid, False)
                total_ins += 1
            if head_parts:
                new.append('<div class="kp-group" role="region" aria-label="科判階層">%s</div>' % ''.join(head_parts))
            new.append('<div class="pair' + c)

        main = ''.join(new)
        k = main.find('<h2 class="sec"')
        k2 = main.find('</h2>', k) + 5
        verb = '標示於對應疏文之前' if src.get('native') else '逐科對位嵌入正文'
        note = '%s科名依%s%s；<a href="kepan.html">查看科判總表 →</a></p>' % (KP_ENTRY, esc(src['byline']), verb)
        main = main[:k2] + note + main[k2:]
        main = main[:k2 + len(note)] + body_tools_html(drawer_items_html(drawer_roots)) + main[k2 + len(note):]
        out_html = t[:i0 + len(MAIN_OPEN)] + main + t[i1:]
        out_html = out_html.replace('</body>', body_page_script() + '\n</body>')
        write(p, out_html)

    # 2) 全科判總表 kepan.html
    links = {nid: '%s.html#%s' % (st, eid) for nid, (st, eid) in rendered_dom.items()}
    desc_links = {}
    def desc_pass(nd):
        u = ''
        for ch in nd.get('c', ()):
            u = links.get(ch['_nid']) or desc_pass(ch)
            if u:
                break
        desc_links[nd['_nid']] = u
        return u
    for rt in roots:
        desc_pass(rt)

    pvm = json.load(io.open(os.path.join(DOCS, 'pian_volume_map.json'), encoding='utf-8')).get(nav_out, [])
    stem_of_root = {}
    for rt in roots:
        rid = rt['id']
        stem_of_root[rid] = (stems_by_root.get(rid) or ([e['stem'] for e in pvm] or ['p001']))[0]
    roots_by_stem = {}
    for rt in roots:
        roots_by_stem.setdefault(stem_of_root[rt['id']], []).append(rt)

    vol_order, chaps_by_vol = [], {}
    for e in pvm:
        mv = major_vol(e.get('vols') or [])
        if mv not in chaps_by_vol:
            vol_order.append(mv)
            chaps_by_vol[mv] = []
        chaps_by_vol[mv].append(e)

    # 單一科數口徑：每篇科數一律數 at 落在該篇的科節點（不依根所屬首篇）
    stem_count = collections.Counter(
        st for n in iter_nodes(roots) for st, _pid in [parse_at(n.get('at'))] if st)

    vol_tabs, vol_tocs, vol_trees = [], [], []
    for vi, vn in enumerate(vol_order, 1):
        v_chaps = chaps_by_vol[vn]
        v_roots = [r for e in v_chaps for r in roots_by_stem.get(e['stem'], ())]
        v_items = sum(stem_count.get(e['stem'], 0) for e in v_chaps)
        vol_tabs.append('<a href="#vol-%d"><b>%s</b><span>%d %s · %s 科</span></a>'
                        % (vi, esc(vn), len(v_chaps), cfg.get('page_unit', '篇'), fmt(v_items)))
        toc_lis, chap_htmls = [], []
        for e in v_chaps:
            st0 = e['stem']
            croots = roots_by_stem.get(st0, [])
            baid = first_anchor.get(st0, '')
            bu = ('%s.html#%s' % (st0, baid)) if baid else (st0 + '.html')
            lab = esc(e['label'])
            target_u = ('#%s' % stem_first_nid[st0]) if st0 in stem_first_nid else '#kp-tree'
            toc_lis.append('<li><a href="%s">%s</a><span class="kp-tm">%s 科</span>'
                           '<a class="kp-ch" href="%s">正文 ↗</a></li>'
                           % (target_u, lab, fmt(stem_count.get(st0, 0)), bu))
            if not croots:
                continue
            pills = ''
            if len(croots) >= 3:
                pills = ('<div class="kp-subindex"><span class="kp-sub-lbl">本篇 %d %s：</span>%s</div>'
                         % (len(croots), cfg['unit'],
                            ''.join('<a href="#%s">%s</a>' % (esc(r['id']), esc(r['t'])) for r in croots)))
            inner_blocks = ''.join(
                block_box(r, links, desc_links, first_target.get(r['id'], '%s.html' % st0),
                          cfg['item_unit'], r['id'] in ('k01', 'k02', 'n00', 'x001'))
                for r in croots)
            c_meta = '%d %s · %s %s' % (len(croots), cfg['unit'],
                                        fmt(stem_count.get(st0, 0)), cfg['item_unit'])
            chap_htmls.append(
                '<details class="kp-chap-group" id="chap-%s"%s>'
                '<summary class="kp-chap-sum"><span class="kp-chap-title">%s</span>'
                '<span class="kp-sc">%s</span><a class="kp-ch" href="%s">正文 ↗</a></summary>'
                '<div class="kp-chap-body">%s%s</div></details>'
                % (esc(st0), ' open' if st0 == 'p001' else '', lab, c_meta, bu, pills, inner_blocks))
        vol_tocs.append(
            '<div class="kp-vol-toc" id="vtoc-%d"><div class="kp-vol-card-h">'
            '<a class="kp-vol-title" href="#vol-%d">%s</a>'
            '<span class="kp-vol-meta">%d %s · %d %s · %s 科</span>'
            '<a class="kp-back" href="#kp-toc">↑ 回目錄</a></div>'
            '<ul class="kp-toc">%s</ul></div>'
            % (vi, vi, esc(vn), len(v_chaps), cfg.get('page_unit', '篇'), len(v_roots), cfg['unit'],
               fmt(v_items), ''.join(toc_lis)))
        vol_trees.append(
            '<section class="kp-vol-group" id="vol-%d"><h3 class="kp-vol-h"><span>%s</span>'
            '<span class="kp-vol-meta">%d %s · %d %s · %s 科</span>'
            '<a class="kp-back" href="#kp-toc">↑ 回目錄</a></h3>%s</section>'
            % (vi, esc(vn), len(v_chaps), cfg.get('page_unit', '篇'), len(v_roots), cfg['unit'],
               fmt(v_items), ''.join(chap_htmls)))
    toc_section = '<div class="kp-vol-tabs" aria-label="卷別跳轉">%s</div>%s' % (''.join(vol_tabs), ''.join(vol_tocs))
    blocks = ''.join(vol_trees)

    coll_html = ''.join('<li><a href="#%s">%s</a>：%s</li>' % (esc(a), esc(f), esc(m)) for a, f, m in collations)
    notes_dict = data.get('notes') or {}
    notes = ''.join('<li><b>[%s]</b> %s</li>' % (esc(k), esc(re.sub(r'^\[[^\]]+\]\s*', '', v)))
                    for k, v in sorted(notes_dict.items(), key=note_sort_key))

    tree_total = sum(count(r.get('c', ())) for r in roots)
    orig_items = data.get('orig_items') or tree_total
    orig_note = ('（原典 %s 列）' % fmt(orig_items)) if orig_items != tree_total else ''
    if src.get('native'):
        intro = ('本頁科判層級依 <a href="%s" target="_blank" rel="noopener">CBETA %s《%s》</a>'
                 ' 原書嵌套科判；正文落點取底本每段前的排科錨點，點任一科名或「正文 ↗」直達對應段。'
                 % (esc(src['url']), esc(src['id']), esc(src['title'])))
    else:
        intro = ('本頁依 <a href="%s" target="_blank" rel="noopener">CBETA %s《%s》</a>'
                 ' 收錄%s所撰科判全文（%s），依「卷 → 篇 → 科分」分類整理並逐科嵌入正文。'
                 % (esc(src['url']), esc(src['id']), esc(src['title']),
                    esc(cfg['author']), esc(src['alt_title'])))
    head_part = (
        '<div id="kp-main" class="kp-show-circle">'
        '<h1>%s・科判</h1>'
        '<p class="byline">%s｜%s｜%d %s／%s %s%s｜正文 %s 處排科</p>'
        '<p class="kp-entry">%s</p>'
        % (esc(cfg.get('title') or book), esc(src['byline']), esc(src['canon']),
           len(roots), cfg['unit'], fmt(tree_total), cfg['item_unit'], orig_note,
           fmt(total_ins), intro)
    )
    coll_section = ('<div class="kp-collation"><h2 class="sec" id="kp-collation">底本疑似訛誤校勘註</h2>'
                    '<ul class="kp-notes">%s</ul></div>' % coll_html) if coll_html else ''
    notes_section = ('<h2 class="sec" id="kp-notes">CBETA 校注</h2>'
                     '<ul class="kp-notes">%s</ul>' % notes) if notes.strip() else ''
    body_part = ('<h2 class="sec" id="kp-toc">全書科判目錄（依卷・篇分類）</h2>%s'
                 '<h2 class="sec" id="kp-tree">逐篇科判樹</h2>%s%s%s</div>'
                 % (toc_section, blocks, coll_section, notes_section))
    opts = data.get('display_options') or {}
    main_html = (head_part + tools_html('', bool(collations), bool(opts.get('has_triangle_legend')),
                                       bool(src.get('native')))
                 + body_part + page_script())
    page_title = cfg.get('title') or book
    bk = next((x for x in (nav.get('books') or []) if x.get('out') == nav_out), {})
    page = SA.page(
        '%s・科判' % page_title, main_html, prefix='../',
        current_label='科判', book_label=bk.get('title') or page_title,
        book_short=bk.get('short') or '', pager=True, index_url='index.html',
        description='%s・科判（CBETA %s）' % (page_title, src['id']),
        body_class='page-kepan', head_script=False, simple=True)
    write(os.path.join(ydir, 'kepan.html'), page)

    # 3) index.html 加科判入口
    idx = SK.strip_local(read(os.path.join(ydir, 'index.html')))
    how = '%s 處科判標示於各篇正文' % fmt(total_ins)
    entry = ('<p class="kp-entry">科判：%s（%s，%d %s／%s %s，%s）'
             '<a href="kepan.html">查看科判總表 →</a></p>'
             % (esc(cfg['source']), esc(src['canon']), len(roots), cfg['unit'],
                fmt(tree_total), cfg['item_unit'], how))
    i0 = idx.find(MAIN_OPEN)
    i1 = idx.find(MAIN_CLOSE, i0)
    main = idx[i0 + len(MAIN_OPEN):i1]
    k = main.find('</ul>')
    main = main[:k + 5] + entry + main[k + 5:]
    write(os.path.join(ydir, 'index.html'), idx[:i0 + len(MAIN_OPEN)] + main + idx[i1:])

    # 4) nav.json
    nav.setdefault('specials', {})[nav_out] = [[cfg['nav_label'], 'kepan']]
    write(os.path.join(DOCS, 'nav.json'), json.dumps(nav, ensure_ascii=False, indent=1) + '\n')
    print('%s 科判：嵌入 %s 科（%d %s）、kepan.html 總表、index 入口、nav 側欄'
          % (book, fmt(total_ins), len(pvm), cfg.get('page_unit', '篇')))


if __name__ == '__main__':
    main()
