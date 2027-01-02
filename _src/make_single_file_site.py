# -*- coding: utf-8 -*-
"""產生「網站離線版（單一 HTML）」：一個檔案包含整站，雙擊即開。

做法：把 docs/ 各頁的 <main> 內容、style.css、nav.json、搜尋索引全部內嵌，
頁內連結改寫為 hash 路由（#/hebian/p001@段落id），用內嵌的輕量檢視器切頁與搜尋。
並帶入線上版同源的閱讀工具（原文／白話、並排、字級、段別隱藏、書目切換、
側欄開合、複製段落連結、進度條），設定寫入與線上相同的 localStorage 鍵；
日後定稿更新只要重跑本腳本，工具列就會自動一起更新，不需手動改輸出 HTML。
不動 docs/ 原檔。

輸出：打包下載_ZIP/南山律典網站離線版.html（由 make_release.py 上傳為 offline-site.html）

執行：python -X utf8 _src/make_single_file_site.py
"""
import io
import json
import os
import re

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOCS = os.path.join(B, 'docs')
OUT = os.path.join(B, '打包下載_ZIP', '南山律典網站離線版.html')

VIEWER_CSS = """
html,body{margin:0;padding:0}
#sf-top{position:sticky;top:0;z-index:50;background:#234;color:#fff;padding:8px 14px;display:flex;gap:12px;align-items:center;flex-wrap:wrap}
#sf-top .sf-title{font-size:17px;font-weight:700;color:#fff;text-decoration:none}
#sf-search{flex:1;min-width:200px;max-width:480px;padding:6px 10px;border-radius:4px;border:0;font-size:15px}
#sf-layout{display:flex;align-items:flex-start}
#sf-side{width:250px;flex:0 0 250px;position:sticky;top:45px;height:calc(100vh - 45px);overflow:auto;border-right:1px solid #ccc;padding:10px 8px;background:#f7f5ef}
#sf-side .sf-book{display:block;width:100%;text-align:left;margin:8px 0 4px;padding:6px 8px;border:0;background:none;font-size:15px;font-weight:700;cursor:pointer;color:#234}
#sf-side .sf-book.on{background:#234;color:#fff;border-radius:4px}
#sf-side a.sf-ch{display:block;padding:3px 10px;color:#333;text-decoration:none;font-size:14px;border-radius:3px}
#sf-side a.sf-ch:hover{background:#e8e2d2}
#sf-side a.sf-ch.on{background:#d8cfae;font-weight:700}
#sf-main{flex:1;min-width:0;padding:18px 26px 60px}
#sf-main .sf-pn{display:flex;justify-content:space-between;margin:22px 0 0;font-size:15px}
#sf-hits{position:absolute;left:14px;right:14px;top:46px;max-height:60vh;overflow:auto;background:#fff;color:#222;border:1px solid #999;border-radius:6px;box-shadow:0 6px 24px rgba(0,0,0,.3);padding:8px 12px;z-index:60}
#sf-hits a{display:block;padding:6px 4px;border-bottom:1px solid #eee;color:#234;text-decoration:none}
#sf-hits a:hover{background:#f0ead8}
#sf-hits mark{background:#ffe58a}
#sf-hitswrap{position:relative;flex:1;max-width:520px}
.sf-card{display:inline-block;width:280px;vertical-align:top;margin:0 14px 14px 0;padding:12px 14px;border:1px solid #ccc;border-radius:8px;background:#fff}
.sf-card a{color:#234;font-weight:700;text-decoration:none;font-size:16px}
@media(max-width:760px){#sf-side{display:none}#sf-main{padding:12px 12px 50px}}

/* ── 與線上版相同的閱讀工具（單一 HTML 離線版）──────────── */
#sf-navtoggle,#sf-bookpick,#sf-tools button,#sf-tools a{
  padding:4px 8px;border:1px solid var(--line,#b9b09a);border-radius:6px;background:var(--surface,#fff);color:var(--fg,#234);
  font:12.5px/1.2 "Microsoft YaHei","PingFang SC",sans-serif;text-decoration:none;cursor:pointer;
  white-space:nowrap;
}
#sf-navtoggle:hover,#sf-bookpick:hover,#sf-tools button:hover,#sf-tools a:hover{background:var(--surface-3,#efe9da);border-color:var(--accent2,#8a7c5c)}
#sf-tools{display:flex;align-items:center;gap:5px;flex-wrap:wrap;overflow-x:auto;scrollbar-width:none}
#sf-tools::-webkit-scrollbar{display:none}
#sf-tools .sf-seg{display:inline-flex;align-items:center;gap:0;overflow:hidden;border-radius:6px}
#sf-tools .sf-seg button{border-radius:0;border-right:1px solid var(--line,#d8d0bd)}
#sf-tools .sf-seg button:last-child{border-right:1px solid var(--line,#b9b09a)}
#sf-tools button[aria-pressed="true"],#sf-tools a[aria-pressed="true"]{background:var(--accent,#234);color:#fff;border-color:var(--accent,#234);font-weight:700}
#sf-tools button[aria-pressed="false"]{opacity:.5}
#sf-tools button:disabled{opacity:.4;cursor:not-allowed}
#sf-tools .sf-labelseg button{font-size:12px;padding:4px 6px}
#sf-hitswrap{position:relative;flex:1;min-width:220px;max-width:520px}
#sf-progress{position:fixed;left:0;top:0;height:3px;background:var(--accent,#c06a2b);z-index:80;width:0}
#sf-layout.sf-noside #sf-side{display:none}
html.twocol #sf-main{max-width:none;padding-left:1.4rem;padding-right:1.4rem}
html.twocol #sf-main .pair{display:grid;grid-template-columns:minmax(0,2fr) minmax(0,5fr);gap:.2rem 1.6rem;align-items:start;max-width:none}
html.twocol #sf-main .pair>.o,html.twocol #sf-main .pair>.o2,html.twocol #sf-main .pair>.t{min-width:0;overflow-wrap:anywhere}
html.twocol #sf-main .pair>.o,html.twocol #sf-main .pair>.o2{grid-column:1;text-align:left}
html.twocol #sf-main .pair>.t{grid-column:2;grid-row:auto;margin-top:0;text-align:justify;text-justify:inter-character}
html.twocol #sf-main .pair .note{grid-column:2;max-width:none;margin-top:.15rem}
html.twocol #sf-main .pair.ko{display:block}
html.twocol #sf-main .pair.j.tie{padding-left:0!important;border-left:0!important}
html.twocol #sf-main .pair.j.tie::before{left:-.55em}
#sf-toast{position:fixed;right:18px;bottom:18px;z-index:90;background:var(--accent,#234);color:#fff;padding:8px 14px;border-radius:6px;opacity:0;transition:opacity .2s;pointer-events:none}
#sf-toast.show{opacity:1}
@media(max-width:1100px){#sf-tools{order:9;flex-basis:100%}}

/* 與線上版三主題同源：離線單檔外框跟隨 data-theme／dark-theme */
#sf-top{background:var(--panel,#234);color:var(--fg,#fff);border-bottom:1px solid var(--line,#ccc)}
#sf-top .sf-title{color:var(--fg,#fff)}
#sf-side{background:var(--panel,#f7f5ef);border-right:1px solid var(--line,#ccc)}
#sf-side .sf-book{color:var(--fg,#234)}
#sf-side .sf-book.on{background:var(--accent,#234);color:#fff}
#sf-side a.sf-ch{color:var(--fg,#333)}
#sf-side a.sf-ch:hover{background:var(--surface-2,#e8e2d2)}
#sf-side a.sf-ch.on{background:var(--surface-3,#d8cfae);color:var(--fg,#222)}
#sf-hits{background:var(--surface,#fff);color:var(--fg,#222);border-color:var(--line,#999)}
#sf-hits a{color:var(--fg,#234);border-bottom-color:var(--line,#eee)}
#sf-hits a:hover{background:var(--surface-3,#f0ead8)}
.sf-card{background:var(--surface,#fff);border-color:var(--line,#ccc)}
.sf-card a{color:var(--accent,#234)}
#sf-labelstatus{margin:.5rem 1.4rem 0;padding:.45rem .7rem;border:1px solid var(--line);border-left:3px solid var(--accent2);border-radius:6px;background:var(--surface-2);color:var(--fg2);font:12.5px/1.5 var(--font-ui);display:flex;align-items:center;gap:.6rem;flex-wrap:wrap}
#sf-labelstatus[hidden]{display:none}
#sf-labelstatus button{padding:.15rem .55rem;border:1px solid var(--accent2);border-radius:5px;background:var(--surface);color:var(--accent);font:inherit;font-size:12px;cursor:pointer}
.sf-fab{position:fixed;right:14px;z-index:85;width:2.4rem;height:2.4rem;border-radius:50%;border:1px solid var(--line);background:var(--surface);color:var(--accent);font-size:1rem;cursor:pointer;box-shadow:0 2px 8px rgba(0,0,0,.15)}
#sf-themeToggle{bottom:60px}#sf-helpToggle{bottom:100px}
#sf-help{position:fixed;right:14px;bottom:142px;z-index:90;width:min(20rem,calc(100vw - 2rem));padding:.75rem 1rem;border:1px solid var(--line);border-radius:8px;background:var(--surface);color:var(--fg);box-shadow:0 4px 18px rgba(0,0,0,.2);font:12.5px/1.7 var(--font-ui)}
#sf-help[hidden]{display:none}
#sf-help h2{margin:0 0 .4rem;font-size:14px;border:0;padding:0;color:var(--fg)}
#sf-help dl{display:grid;grid-template-columns:auto 1fr;gap:.2rem .6rem;margin:0}
#sf-help dt{color:var(--accent);font-family:ui-monospace,monospace}
#sf-help dd{margin:0;color:var(--fg2)}
"""

PREF_JS = """<script>try{var h=document.documentElement;var o=localStorage.getItem("dsh-show-o"),t=localStorage.getItem("dsh-show-t");if(o===null&&t===null){var m=localStorage.getItem("dsh-read-mode")||"";if(m==="o"){o="1";t="0";}else if(m==="t"){o="0";t="1";}}if(o==="0"&&t==="0"){o="1";t="1";}if(o==="0")h.classList.add("hide-o");if(t==="0")h.classList.add("hide-t");var tw=localStorage.getItem("dsh-twocol");if(tw!=="0" && (!window.matchMedia || window.matchMedia("(min-width: 1200px)").matches))h.classList.add("twocol");var f=parseInt(localStorage.getItem("dsh-fs")||"100",10);if(f>=80&&f<=170){document.documentElement.style.setProperty("--fs",(18*f/100).toFixed(1)+"px");}var th=localStorage.getItem("dsh-theme");if(th==="light"||th==="sepia"||th==="dark")h.setAttribute("data-theme",th);else th="";var dk=th==="dark"||(!th&&window.matchMedia&&window.matchMedia("(prefers-color-scheme: dark)").matches);if(dk)h.classList.add("dark-theme");var l=JSON.parse(localStorage.getItem("dsh-hide-labels-v1")||"{}")||{};["j","z","lv","x","s","c","jm"].forEach(function(k){if(l[k])h.classList.add("hide-"+k);});}catch(e){}</script>"""

VIEWER_JS = r"""
(function(){
'use strict';
var NAV=window.__NAV__, PAGES=window.__PAGES__, SIDX=window.SIDX||{};
var byOut={}; NAV.books.forEach(function(b){byOut[b.out]=b;});
var main=document.getElementById('sf-main'), side=document.getElementById('sf-side');
var q=document.getElementById('sf-search'), hits=document.getElementById('sf-hits');
var tools=document.getElementById('sf-tools'), layout=document.getElementById('sf-layout');
var sel=document.getElementById('sf-bookpick'), toastEl=document.getElementById('sf-toast');
var LABEL_CLS=['j','z','lv','x','s','c','jm'];
var hideState={}; try{hideState=JSON.parse(localStorage.getItem('dsh-hide-labels-v1')||'{}')||{};}catch(e){}
function ls(k,v){try{if(v===undefined)return localStorage.getItem(k);localStorage.setItem(k,v);}catch(e){}return '';}
function esc(s){return String(s==null?'':s).replace(/[&<>"']/g,function(c){return{'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c];});}
function getFS(){var v=parseInt(ls('dsh-fs')||'',10);return (v>=80&&v<=170)?v:100;}
function applyFS(pct){document.documentElement.style.setProperty('--fs',(18*pct/100).toFixed(1)+'px');ls('dsh-fs',String(pct));syncReadButtons();}
function showState(){var h=document.documentElement;return {o:!h.classList.contains('hide-o'),t:!h.classList.contains('hide-t')};}
function setShow(sideName,on){var h=document.documentElement,st=showState(),other=sideName==='o'?'t':'o';if(!on&&!st[other]){h.classList.toggle(other==='o'?'hide-o':'hide-t',false);ls(other==='o'?'dsh-show-o':'dsh-show-t','1');on=true;}h.classList.toggle(sideName==='o'?'hide-o':'hide-t',!on);ls(sideName==='o'?'dsh-show-o':'dsh-show-t',on?'1':'0');syncReadButtons();}
function setTwocol(on){document.documentElement.classList.toggle('twocol',!!on);ls('dsh-twocol',on?'1':'0');syncReadButtons();}
function syncReadButtons(){
  var st=showState(),h=document.documentElement;
  if(tools){
    tools.querySelectorAll('button[data-show]').forEach(function(b){
      var isO=b.getAttribute('data-show')==='o',on=isO?st.o:st.t;
      b.setAttribute('aria-pressed',on?'true':'false');
      b.title=(on?'隱藏':'顯示')+(isO?'原文':'白話');
    });
    var two=tools.querySelector('button[data-twocol-toggle]');
    if(two){
      var wide=!window.matchMedia||window.matchMedia('(min-width: 1200px)').matches;
      two.disabled=!wide;
      two.title=wide?'原文與白話左右並排':'視窗需至少 1200px 才能並排';
      two.setAttribute('aria-pressed',h.classList.contains('twocol')?'true':'false');
    }
    var reset=tools.querySelector('[data-fs="reset"]'); if(reset)reset.textContent=getFS()+'%';
    var dec=tools.querySelector('[data-fs="dec"]'),inc=tools.querySelector('[data-fs="inc"]');
    if(dec)dec.disabled=getFS()<=80; if(inc)inc.disabled=getFS()>=170;
    tools.querySelectorAll('button[data-hide-label]').forEach(function(b){
      var c=b.getAttribute('data-hide-label');
      b.setAttribute('aria-pressed',h.classList.contains('hide-'+c)?'false':'true');
    });
  }
}
var LABEL_NAMES={j:'記文',z:'註文',lv:'律文',x:'序文',s:'疏文',c:'鈔文',jm:'羯磨'};
var lbStatus=document.getElementById('sf-labelstatus');
function syncLabelStatus(){
  if(!lbStatus)return;
  var hid=Object.keys(LABEL_NAMES).filter(function(c){return document.documentElement.classList.contains('hide-'+c);});
  if(!hid.length){lbStatus.hidden=true;return;}
  lbStatus.innerHTML='<span>已隱藏：'+hid.map(function(c){return LABEL_NAMES[c];}).join('、')+'</span><button type="button" data-sfall>一鍵全部顯示</button>';
  lbStatus.hidden=false;
}
function updateLabelButtons(){
  if(tools){
    tools.querySelectorAll('button[data-hide-label]').forEach(function(b){
      var c=b.getAttribute('data-hide-label');
      b.hidden=!main.querySelector('.pair.'+c);
    });
    var seg=tools.querySelector('.sf-labelseg');
    if(seg)seg.hidden=!tools.querySelector('button[data-hide-label]:not([hidden])');
    syncReadButtons();
  }
  syncLabelStatus();
}
function toast(msg){if(!toastEl)return;toastEl.textContent=msg||'已複製本段連結';toastEl.classList.add('show');clearTimeout(toast._t);toast._t=setTimeout(function(){toastEl.classList.remove('show');},1600);}
function copyText(s){if(navigator.clipboard&&navigator.clipboard.writeText){navigator.clipboard.writeText(s).then(function(){toast('已複製本段連結');},function(){fallbackCopy(s);});}else fallbackCopy(s);}
function fallbackCopy(s){var ta=document.createElement('textarea');ta.value=s;ta.style.position='fixed';ta.style.opacity='0';document.body.appendChild(ta);ta.select();try{document.execCommand('copy');}catch(e){}document.body.removeChild(ta);toast('已複製本段連結');}
function topVisibleAnchor(){
  var list=main.querySelectorAll('.pair[id], h2.sec[id]'),best=null,y=window.pageYOffset+70;
  for(var i=0;i<list.length;i++){var top=list[i].getBoundingClientRect().top+window.pageYOffset;if(top<=y)best=list[i];else break;}
  return best||(list.length?list[0]:null);
}
function currentCopyUrl(){
  var h=location.hash.replace(/^#\/?/,''),at=h.indexOf('@');
  if(at<0){var el=topVisibleAnchor();if(el&&el.id)h+='@'+el.id;}
  return location.href.split('#')[0]+'#'+h;
}
function postRender(b){
  if(sel)sel.value=b||'';
  updateLabelButtons();
  var p=document.getElementById('sf-progress');if(p)p.style.width='0';
}
function parseHash(){
  var h=location.hash.replace(/^#\/?/,'');
  var at=h.indexOf('@'), anchor='';
  if(at>=0){anchor=h.slice(at+1); h=h.slice(0,at);}
  var seg=h.split('/').filter(Boolean);
  return {book:seg[0]||'', file:seg[1]||'', anchor:anchor};
}
function curBook(r){ return byOut[r.book]||null; }
function renderSide(book){
  var html='';
  NAV.books.forEach(function(b){
    var on=(book&&b.out===book.out)?' on':'';
    html+='<button type="button" class="sf-book'+on+'" data-book="'+esc(b.out)+'">'+esc(b.title)+'</button>';
    if(book&&b.out===book.out){
      b.chapters.forEach(function(c){
        var key=b.out+'/'+c[2];
        html+='<a class="sf-ch" href="#/'+esc(key)+'">'+esc(c[1])+'</a>';
      });
    }
  });
  side.innerHTML=html;
  side.querySelectorAll('.sf-book').forEach(function(el){
    el.addEventListener('click',function(){
      var b=byOut[el.getAttribute('data-book')];
      if(b&&b.chapters.length) location.hash='#/'+b.out+'/'+b.chapters[0][2];
    });
  });
}
function markActive(file){
  side.querySelectorAll('a.sf-ch').forEach(function(a){
    a.classList.toggle('on', a.getAttribute('href')==='#/'+ (parseHash().book)+'/'+file);
  });
}
function render(){
  var r=parseHash();
  hideHits();
  if(!r.book){
    document.title='南山律典｜離線版';
    renderSide(null);
    var html='<h1>南山律典・白話對照本（離線版）</h1><p>本檔案包含全部書頁與全文搜尋，雙擊即可離線瀏覽，不需網路與伺服器。點選下方書名開始閱讀。</p>';
    NAV.books.forEach(function(b){
      html+='<div class="sf-card"><a href="#/'+esc(b.out)+'/'+esc(b.chapters[0][2])+'">'+esc(b.title)+'</a><br>共 '+b.chapters.length+' 章</div>';
    });
    html+='<p><a href="#/download">下載 Word／PDF</a>　<a href="#/search">搜尋說明</a>　'
         +'<a href="#/appendix">附錄</a>　<a href="#/prompt">譯例與說明</a></p>';
    main.innerHTML=html; postRender(''); window.scrollTo(0,0); return;
  }
  var key=r.book+(r.file?('/'+r.file):'');
  var page=PAGES[key];
  var book=curBook(r);
  renderSide(book);
  if(!page){
    if(book&&book.chapters.length){ location.hash='#/'+book.out+'/'+book.chapters[0][2]; return; }
    main.innerHTML='<p>找不到此頁。</p>'; postRender(book?book.out:''); return;
  }
  document.title=(page.t||'')+'｜南山律典離線版';
  var pn='';
  if(book&&r.file){
    var idx=-1;
    book.chapters.forEach(function(c,i){ if(c[2]===r.file) idx=i; });
    var prev=idx>0?book.chapters[idx-1]:null, next=(idx>=0&&idx<book.chapters.length-1)?book.chapters[idx+1]:null;
    pn='<div class="sf-pn"><span>'+(prev?'<a href="#/'+esc(book.out)+'/'+esc(prev[2])+'">← '+esc(prev[1])+'</a>':'')+
       '</span><span>'+(next?'<a href="#/'+esc(book.out)+'/'+esc(next[2])+'">'+esc(next[1])+' →</a>':'')+'</span></div>';
  }
  main.innerHTML=page.h+pn;
  postRender(book?book.out:'');
  markActive(r.file);
  if(r.anchor){
    requestAnimationFrame(function(){
      var el=document.getElementById(r.anchor);
      if(el){ el.scrollIntoView(); }
      else{ window.scrollTo(0,0); }
    });
  }else{ window.scrollTo(0,0); }
}
function hideHits(){ hits.style.display='none'; hits.innerHTML=''; }
function snippet(text,term){
  var i=text.toLowerCase().indexOf(term);
  if(i<0) return esc(text.slice(0,120))+'…';
  var s=Math.max(0,i-60), e=Math.min(text.length,i+term.length+80);
  return (s>0?'…':'')+esc(text.slice(s,i)).replace(new RegExp('('+term.replace(/[.*+?^${}()|[\]\\]/g,'\\$&')+')','gi'),'<mark>$1</mark>')+esc(text.slice(i+term.length,e))+(e<text.length?'…':'');
}
var timer=null;
q.addEventListener('input',function(){
  clearTimeout(timer);
  timer=setTimeout(doSearch,250);
});
function doSearch(){
  var terms=q.value.trim().toLowerCase().split(/\s+/).filter(Boolean);
  if(!terms.length){ hideHits(); return; }
  var out=[], total=0;
  NAV.books.forEach(function(b){
    var data=SIDX[b.out]; if(!data||!data.entries) return;
    var hitsB=0;
    for(var i=0;i<data.entries.length&&hitsB<25;i++){
      var e=data.entries[i];
      var hayLo=(e.o+'\n'+e.t).toLowerCase();
      var ok=true;
      for(var j=0;j<terms.length;j++){ if(hayLo.indexOf(terms[j])<0){ ok=false; break; } }
      if(!ok) continue;
      hitsB++; total++;
      var src=(e.t&&e.t.toLowerCase().indexOf(terms[0])>=0)?e.t:e.o;
      out.push('<a href="#/'+esc(b.out)+'/'+esc(e.v)+'@'+esc(e.i)+'"><b>'+esc(b.title.split('・')[0])+'</b>｜'+esc(e.s||'')+'<br>'+snippet(src,terms[0])+'</a>');
      if(out.length>=80) break;
    }
    if(out.length>=80) return;
  });
  hits.innerHTML=(out.length?('共 '+out.length+' 筆結果（顯示上限 80）<br>'):'查無結果')+out.join('');
  hits.style.display='block';
}
q.addEventListener('keydown',function(ev){ if(ev.key==='Escape') hideHits(); });

// 閱讀工具：與線上版共用同一組 localStorage 設定
if(tools){
  tools.addEventListener('click',function(ev){
    var b=ev.target.closest?ev.target.closest('button'):null;
    if(!b)return;
    if(b.hasAttribute('data-fs')){
      var pct=getFS(),act=b.getAttribute('data-fs');
      if(act==='inc')pct=Math.min(170,pct+10);
      else if(act==='dec')pct=Math.max(80,pct-10);
      else pct=100;
      applyFS(pct);
    }else if(b.hasAttribute('data-show')){
      var side=b.getAttribute('data-show'),st=showState();
      setShow(side,side==='o'?!st.o:!st.t);
    }else if(b.hasAttribute('data-twocol-toggle')){
      setTwocol(!document.documentElement.classList.contains('twocol'));
    }else if(b.hasAttribute('data-hide-label')){
      var c=b.getAttribute('data-hide-label');
      var hidden=!document.documentElement.classList.contains('hide-'+c);
      document.documentElement.classList.toggle('hide-'+c,hidden);
      hideState[c]=hidden;ls('dsh-hide-labels-v1',JSON.stringify(hideState));
      b.title=(hidden?'顯示':'隱藏')+b.textContent.trim();
      syncReadButtons();syncLabelStatus();
    }else if(b.hasAttribute('data-copy-anchor')){
      copyText(currentCopyUrl());
    }
  });
}
var navtoggle=document.getElementById('sf-navtoggle');
if(navtoggle)navtoggle.addEventListener('click',function(){
  var off=layout.classList.toggle('sf-noside');
  navtoggle.setAttribute('aria-pressed',off?'false':'true');
  navtoggle.title=off?'顯示目錄':'隱藏目錄';
});
if(sel){
  NAV.books.forEach(function(b){
    var o=document.createElement('option');o.value=b.out;o.textContent=b.title.split('・')[0]||b.title;sel.appendChild(o);
  });
  sel.addEventListener('change',function(){
    var b=byOut[sel.value];
    if(b&&b.chapters.length)location.hash='#/'+b.out+'/'+b.chapters[0][2];
  });
}
// 三主題與快捷鍵說明（與線上版共用 dsh-theme 設定鍵）
var THEMES=['light','sepia','dark'],THEME_ICON={light:'☀',sepia:'📜',dark:'☾'},THEME_NAME={light:'明亮',sepia:'宣紙護眼',dark:'深色'};
function effectiveTheme(){var m=ls('dsh-theme');return THEMES.indexOf(m)>=0?m:(document.documentElement.classList.contains('dark-theme')?'dark':'light');}
function applyTheme(th,save){
  var h=document.documentElement;
  if(THEMES.indexOf(th)>=0){h.setAttribute('data-theme',th);h.classList.toggle('dark-theme',th==='dark');if(save)ls('dsh-theme',th);}
  else{h.removeAttribute('data-theme');h.classList.toggle('dark-theme',!!(window.matchMedia&&window.matchMedia('(prefers-color-scheme: dark)').matches));if(save)ls('dsh-theme','');}
  var b=document.getElementById('sf-themeToggle'),cur=effectiveTheme();
  if(b){b.textContent=THEME_ICON[cur]||'☀';b.title='配色主題：'+THEME_NAME[cur]+'（點擊切換）';}
}
var themeBtn=document.getElementById('sf-themeToggle');
applyTheme(ls('dsh-theme'),false);
if(themeBtn)themeBtn.addEventListener('click',function(){
  var next=THEMES[(THEMES.indexOf(effectiveTheme())+1)%THEMES.length];
  applyTheme(next,true);toast('已切換：'+THEME_NAME[next]);
});
var helpBox=document.getElementById('sf-help'),helpBtn=document.getElementById('sf-helpToggle');
function toggleHelp(force){if(!helpBox)return;var open=typeof force==='boolean'?force:helpBox.hidden;helpBox.hidden=!open;if(helpBtn)helpBtn.setAttribute('aria-expanded',open?'true':'false');}
if(helpBtn)helpBtn.addEventListener('click',function(){toggleHelp();});
if(lbStatus)lbStatus.addEventListener('click',function(ev){
  if(!ev.target.closest||!ev.target.closest('[data-sfall]'))return;
  hideState={};ls('dsh-hide-labels-v1','{}');
  Object.keys(LABEL_NAMES).forEach(function(c){document.documentElement.classList.remove('hide-'+c);});
  syncReadButtons();syncLabelStatus();
});
window.addEventListener('resize',syncReadButtons);
var progress=document.getElementById('sf-progress');
function updateProgress(){
  if(!progress)return;
  var h=document.documentElement,max=h.scrollHeight-h.clientHeight;
  progress.style.width=(max>0?Math.max(0,Math.min(100,window.pageYOffset/max*100)):0)+'%';
}
window.addEventListener('scroll',updateProgress,{passive:true});
document.addEventListener('keydown',function(ev){
  if(ev.ctrlKey||ev.metaKey||ev.altKey)return;
  var tag=(ev.target.tagName||'').toLowerCase();
  if(tag==='input'||tag==='textarea'||tag==='select'||ev.target.isContentEditable)return;
  var links=main.querySelectorAll('.sf-pn a');
  if(ev.key==='j'||ev.key==='k'){
    for(var i=0;i<links.length;i++){
      var tx=links[i].textContent||'';
      if((ev.key==='j'&&/下一|→/.test(tx))||(ev.key==='k'&&/上一|←/.test(tx))){
        var href=links[i].getAttribute('href');if(href)location.hash=href;break;
      }
    }
    ev.preventDefault();
  }else if(ev.key==='t'&&navtoggle){navtoggle.click();ev.preventDefault();}
  else if(ev.key==='?'){toggleHelp();ev.preventDefault();}
  else if(ev.key==='Escape'){toggleHelp(false);hideHits();}
});
document.addEventListener('click',function(ev){ if(!hits.contains(ev.target)&&ev.target!==q&&!(tools&&tools.contains(ev.target))) hideHits(); });
window.addEventListener('hashchange',render);
applyFS(getFS());
syncReadButtons();
render();
})();
"""


def rewrite_href(href, cur_out, cur_file):
    h = href.strip()
    if h.startswith(('http://', 'https://', 'mailto:', 'javascript:')):
        return href
    if h.startswith('#'):
        return '#/%s/%s@%s' % (cur_out, cur_file, h[1:])
    m = re.match(r'^((?:\.\./)*)([A-Za-z0-9_-]+/)?([A-Za-z0-9_-]+)\.html(?:#(.+))?$', h)
    if not m:
        return '#/'
    ups, sub, name, anchor = m.groups()
    if sub:
        book = sub.rstrip('/')
        file = name
    elif ups:
        book, file = cur_out, name      # ../xxx.html 指到同書以外的頁，退回本站首頁
        if name not in ('p001',) and not re.match(r'^p\d+$', name):
            return '#/'
    else:
        book, file = cur_out, name
    if name == 'index':
        return '#/%s/' % book if book else '#/'
    if name in ('download', 'search'):
        return '#/'
    base = '#/%s/%s' % (book, file)
    return base + ('@' + anchor if anchor else '')


def extract_main(path):
    t = io.open(path, encoding='utf-8').read()
    m = re.search(r'<main[^>]*>(.*?)</main>', t, re.S)
    tm = re.search(r'<title>([^<]*)</title>', t)
    html = m.group(1) if m else ''
    # 剔除正文內嵌的 <script>（如提示詞頁複製按鈕）：innerHTML 插入不會執行，留著只會干擾標籤計數
    html = re.sub(r'<script\b.*?</script\s*>', '', html, flags=re.S | re.I)
    return html, (tm.group(1) if tm else '')


def main():
    nav = json.load(io.open(os.path.join(DOCS, 'nav.json'), encoding='utf-8'))
    pages = {}
    for b in nav['books']:
        out = b['out']
        for _pid, _label, file in b['chapters']:
            p = os.path.join(DOCS, out, file + '.html')
            if not os.path.exists(p):
                print('缺頁，跳過', p)
                continue
            html, title = extract_main(p)
            html = re.sub(r'href="([^"]+)"',
                          lambda m: 'href="%s"' % rewrite_href(m.group(1), out, file), html)
            pages['%s/%s' % (out, file)] = {'t': title, 'h': html}
    # 2026-12-20：連同線上版的「下載」「搜尋」頁一併內嵌，
    # 讓單一 HTML 的首頁也有相同入口，不必回到線上才能找下載清單。
    for special in ('appendix', 'prompt', 'download', 'search'):
        p = os.path.join(DOCS, special + '.html')
        if os.path.exists(p):
            html, title = extract_main(p)
            html = re.sub(r'href="([^"]+)"',
                          lambda m: 'href="%s"' % rewrite_href(m.group(1), '', ''), html)
            pages[special] = {'t': title, 'h': html}
    print('頁面數：%d' % len(pages))

    css = io.open(os.path.join(DOCS, 'style.css'), encoding='utf-8').read()
    sidx_js = []
    man = json.load(io.open(os.path.join(DOCS, 'download_manifest.json'), encoding='utf-8')) \
        if os.path.exists(os.path.join(DOCS, 'download_manifest.json')) else {}
    for b in nav['books']:
        sp = os.path.join(DOCS, 'search', b['out'] + '.js')
        if os.path.exists(sp):
            sidx_js.append(io.open(sp, encoding='utf-8').read())
    print('搜尋索引：%d 本' % len(sidx_js))

    pages_json = json.dumps(pages, ensure_ascii=False, separators=(',', ':'))
    pages_json = re.sub(r'</script', r'<\\/script', pages_json, flags=re.I)
    nav_json = json.dumps(nav, ensure_ascii=False, separators=(',', ':'))

    html = (
        '<!DOCTYPE html>\n<html lang="zh-Hant">\n<head>\n<meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
        '<meta name="color-scheme" content="light dark">\n'
        '<title>南山律典｜離線版</title>\n'
        + PREF_JS + '\n'
        '<style>\n' + css + '\n</style>\n<style>\n' + VIEWER_CSS + '\n</style>\n'
        '</head>\n<body>\n'
        '<div id="sf-progress"></div>\n'
        '<header id="sf-top">'
        '<a class="sf-title" href="#/">南山律典・白話對照本</a>'
        '<span>離線版</span>'
        '<button id="sf-navtoggle" type="button" aria-pressed="true" title="開合目錄">☰ 目錄</button>'
        '<select id="sf-bookpick" aria-label="切換書目"><option value="">選書…</option></select>'
        '<span id="sf-hitswrap"><input id="sf-search" type="search" placeholder="全文搜尋（原文與白話）…" autocomplete="off">'
        '<div id="sf-hits" style="display:none"></div></span>'
        '<div id="sf-tools" class="sf-tools" role="group" aria-label="閱讀設定">'
        '<span class="sf-seg"><button type="button" data-show="o" aria-pressed="true" title="顯示／隱藏原文">原文</button>'
        '<button type="button" data-show="t" aria-pressed="true" title="顯示／隱藏白話">白話</button></span>'
        '<button type="button" data-twocol-toggle aria-pressed="false" title="原文與白話左右並排">並排</button>'
        '<span class="sf-seg"><button type="button" data-fs="dec" title="縮小字級">A－</button>'
        '<button type="button" data-fs="reset" title="重設字級">100%</button>'
        '<button type="button" data-fs="inc" title="放大字級">A＋</button></span>'
        '<span class="sf-seg sf-labelseg">'
        '<button type="button" data-hide-label="j" aria-pressed="true" title="隱藏記文">記文</button>'
        '<button type="button" data-hide-label="z" aria-pressed="true" title="隱藏註文">註文</button>'
        '<button type="button" data-hide-label="lv" aria-pressed="true" title="隱藏律文">律文</button>'
        '<button type="button" data-hide-label="x" aria-pressed="true" title="隱藏序文">序文</button>'
        '<button type="button" data-hide-label="s" aria-pressed="true" title="隱藏疏文">疏文</button>'
        '<button type="button" data-hide-label="c" aria-pressed="true" title="隱藏鈔文">鈔文</button>'
        '<button type="button" data-hide-label="jm" aria-pressed="true" title="隱藏羯磨文">羯磨</button>'
        '</span>'
        '<button type="button" data-copy-anchor title="複製目前段落的網址">複製</button>'
        '<a href="#/download" title="下載 Word／PDF">下載</a>'
        '</div></header>\n'
        '<div id="sf-labelstatus" hidden></div>\n'
        '<div id="sf-layout"><aside id="sf-side"></aside><main id="sf-main"></main></div>\n'
        '<div id="sf-toast"></div>\n'
        '<button id="sf-themeToggle" class="sf-fab" type="button" aria-label="切換配色主題"></button>\n'
        '<button id="sf-helpToggle" class="sf-fab" type="button" title="快捷鍵說明（?）" aria-label="快捷鍵說明">?</button>\n'
        '<div id="sf-help" hidden><h2>快捷鍵與閱讀工具</h2><dl>' +
        '<dt>t</dt><dd>開合左側全書目錄</dd>' +
        '<dt>j / k</dt><dd>下一篇／上一篇</dd>' +
        '<dt>?</dt><dd>開合本說明</dd>' +
        '<dt>Esc</dt><dd>關閉浮層與搜尋結果</dd>' +
        '</dl></div>\n'
        '<script>window.__NAV__=' + nav_json + ';</script>\n'
        '<script>window.__PAGES__=' + pages_json + ';</script>\n'
        + ''.join('<script>\n' + s + '\n</script>\n' for s in sidx_js) +
        '<script>\n' + VIEWER_JS + '\n</script>\n'
        '</body>\n</html>\n'
    )
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    io.open(OUT, 'w', encoding='utf-8', newline='\n').write(html)
    sz = os.path.getsize(OUT)
    print('已寫 %s（%.1f MB）' % (OUT, sz / 1048576))

    # 簡易驗證：路由鍵齊、無殘留相對連結、script 標籤成對、閱讀工具不可缺
    need = ['data-twocol-toggle', 'data-show="o"', 'data-show="t"',
            'data-hide-label', 'data-fs="inc"', 'sf-bookpick', 'sf-navtoggle']
    missing = [x for x in need if x not in html]
    if missing:
        raise SystemExit('離線版缺少閱讀工具：%s' % missing)
    left = len(re.findall(r'href="(?!#|https?://)[^"]*\.html', html))
    print('殘留相對 .html 連結：%d' % left)
    print('script 標籤：open=%d close=%d' % (html.count('<script'), html.count('</script>')))
    print('頁面路由抽查 hebian/p001：', 'hebian/p001' in pages, 'jieshu/p001：', 'jieshu/p001' in pages)


if __name__ == '__main__':
    main()
