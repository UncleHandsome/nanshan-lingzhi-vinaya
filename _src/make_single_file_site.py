# -*- coding: utf-8 -*-
"""產生「網站離線版（單一 HTML）」：一個檔案包含整站，雙擊即開。

做法：把 docs/ 各頁的 <main> 內容、style.css、nav.json、搜尋索引全部內嵌，
頁內連結改寫為 hash 路由（#/hebian/p001@段落id），用內嵌的輕量檢視器切頁與搜尋。
不動 docs/ 原檔。

輸出：打包下載_ZIP/南山律典網站離線版.html（由 make_release.py 上傳為 offline-site.html）

執行：python -X utf8 _src/make_single_file_site.py
"""
import io
import json
import os
import re

B = r'C:\Users\lionc\OneDrive\桌面\XW\三大部'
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
"""

VIEWER_JS = r"""
(function(){
'use strict';
var NAV=window.__NAV__, PAGES=window.__PAGES__, SIDX=window.SIDX||{};
var byOut={}; NAV.books.forEach(function(b){byOut[b.out]=b;});
var main=document.getElementById('sf-main'), side=document.getElementById('sf-side');
var q=document.getElementById('sf-search'), hits=document.getElementById('sf-hits');
function esc(s){return String(s==null?'':s).replace(/[&<>"']/g,function(c){return{'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c];});}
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
    main.innerHTML=html; window.scrollTo(0,0); return;
  }
  var key=r.book+(r.file?('/'+r.file):'');
  var page=PAGES[key];
  var book=curBook(r);
  renderSide(book);
  if(!page){
    if(book&&book.chapters.length){ location.hash='#/'+book.out+'/'+book.chapters[0][2]; return; }
    main.innerHTML='<p>找不到此頁。</p>'; return;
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
document.addEventListener('click',function(ev){ if(!hits.contains(ev.target)&&ev.target!==q) hideHits(); });
window.addEventListener('hashchange',render);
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
        '<title>南山律典｜離線版</title>\n'
        '<style>\n' + css + '\n</style>\n<style>\n' + VIEWER_CSS + '\n</style>\n'
        '</head>\n<body>\n'
        '<header id="sf-top"><a class="sf-title" href="#/">南山律典・白話對照本</a>'
        '<span>離線版（單一檔案）</span>'
        '<span id="sf-hitswrap"><input id="sf-search" type="search" placeholder="全文搜尋（原文與白話）…" autocomplete="off">'
        '<div id="sf-hits" style="display:none"></div></span></header>\n'
        '<div id="sf-layout"><aside id="sf-side"></aside><main id="sf-main"></main></div>\n'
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

    # 簡易驗證：路由鍵齊、無殘留相對連結、script 標籤成對
    left = len(re.findall(r'href="(?!#|https?://)[^"]*\.html', html))
    print('殘留相對 .html 連結：%d' % left)
    print('script 標籤：open=%d close=%d' % (html.count('<script'), html.count('</script>')))
    print('頁面路由抽查 hebian/p001：', 'hebian/p001' in pages, 'jieshu/p001：', 'jieshu/p001' in pages)


if __name__ == '__main__':
    main()
