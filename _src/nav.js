/* 全站導覽 v12（一篇一頁）：全站頂部列、書 → 卷 → 篇三層鑽取、所在篇（scroll 推導）、
   閱讀模式（原文／白話／雙欄）、複製本段連結、桌面預設展開側欄、
   收合後左緣 hover／focus 露出、窄螢幕自動抽屜。
   v62：nav.json 的 secs = [anchor, label, 篇頁 stem]；側欄點篇直接進篇頁，
   「全卷」進卷目錄頁，當前篇用 aria-current="page" 高亮。
   v63：左緣 hover 展開（peek）時，側欄標頭出現「📌 固定」，一鍵固定目錄。 */
(function () {
  'use strict';

  var box = document.getElementById('navtree');
  if (!box) return;

  var nav = document.getElementById('sidebar') || box.closest('nav');
  var root = box.getAttribute('data-root') || '';
  var version = box.getAttribute('data-nav-version') || '12';
  var path = safePath();
  var curStem = pageStem();
  var isMobileQuery = window.matchMedia ? window.matchMedia('(max-width: 1100px)') : null;
  var BOOK_KEY = 'dsh-nav-book-v3';
  // 以書為單位保存側欄捲動位置：同書各篇切換時延續，不因 path 不同而一直累積 sessionStorage
  var SCROLL_KEY = 'dsh-nav-scroll-v4:';
  var SIDE_KEY = 'dsh-nav-side-v2';
  var DATA = null;
  // 選書下拉簡稱（單一資料源：nav.json 各書 short 欄位；此表僅供未帶 short 的舊資料退回）
  var BOOK_SHORTS = {
    hebian: '鈔記', jieshu: '戒疏', yeshu: '業疏',
    nicao: '尼鈔', yichao: '義鈔', beilan: '備覽略編', t1895: '輕重儀'
  };
  function shortName(b) {
    return (b && (b.short || BOOK_SHORTS[b.out])) || (b && b.title) || '';
  }
  var curBook = null;
  var openVol = null;
  var bodyEl = null;
  var activeLink = null;
  var drawerOpen = false;
  var pinned = true;
  var peeking = false;
  var peekTimer = null;
  var toggle = document.getElementById('navtoggle');
  var closeBtn = document.getElementById('navclose');
  var scrim = document.getElementById('navscrim');
  var edge = document.getElementById('edgepeek');
  var pinBtn = document.getElementById('navpin');

  function safePath() {
    try { return decodeURIComponent(location.pathname); }
    catch (e) { return location.pathname; }
  }

  // 目前頁面 stem：卷目錄頁是「卷上」，篇頁是「卷上__p3」。
  function pageStem() {
    var m = /\/([^\/]+)\.html$/.exec(safePath());
    return m ? m[1] : '';
  }

  // 側欄／首頁樹的篇連結：新版 nav 的 sec[2] 是篇頁 stem；
  // 舊格式（只有兩欄）才退回卷頁 + 錨點，方便尚未重建的頁面。
  function secHref(bookOut, volName, sec) {
    if (sec && sec[2]) return root + bookOut + '/' + sec[2] + '.html';
    return root + bookOut + '/' + volName + '.html#' + (sec ? sec[0] : '');
  }

  function readStr(key) {
    try { return localStorage.getItem(key) || ''; } catch (e) { return ''; }
  }

  function writeStr(key, value) {
    try { localStorage.setItem(key, value); } catch (e) {}
  }

  function esc(s) {
    return String(s).replace(/[&<>"']/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
    });
  }

  function isMobile() {
    return !!(isMobileQuery && isMobileQuery.matches);
  }

  // 全域搜尋：搜尋頁優先用主輸入框，其餘頁面用頂部列（≥1200px 才可見）。
  function visibleSearchBox() {
    var q = document.getElementById('q');
    if (q && q.offsetParent !== null) return q;
    var tb = document.getElementById('tbq');
    if (tb && tb.offsetParent !== null) return tb;
    return null;
  }

  function focusOrGoSearch() {
    var box = visibleSearchBox();
    if (box) { box.focus(); box.select(); return; }
    location.href = root + 'search.html';
  }

  // ── 資料與渲染 ─────────────────────────────────────────────
  function bookOfPath() {
    if (!DATA) return '';
    for (var i = 0; i < DATA.books.length; i++) {
      if (path.indexOf('/' + DATA.books[i].out + '/') >= 0) return DATA.books[i].out;
    }
    return '';
  }

  function bookByOut(out) {
    if (!DATA) return null;
    for (var i = 0; i < DATA.books.length; i++) {
      if (DATA.books[i].out === out) return DATA.books[i];
    }
    return null;
  }

  // 首頁與非書頁沒有「目前卷」：側欄只列書目，不顯示空的卷／篇 TOC。
  // 首頁／搜尋頁側欄：書 → 卷 → 篇 三層樹。
  // 點書名、卷名都只展開，不跳頁；點到最後一層（篇）才進入內文。
  // 篇名拆成「篇號 + 名稱」；合編的「標宗顯德篇」去掉尾字「篇」。
  function secParts(label) {
    var m = /^第\s*(\d+)\s*篇[\u3000\s]*(.*)$/.exec(label || '');
    if (m) return {num: m[1], name: m[2] || label};
    m = /^(.+?)篇$/.exec(label || '');
    if (m) return {num: '', name: m[1]};
    return {num: '', name: label || ''};
  }

  function renderHome() {
    // 順序直接取自 nav.json（單一資料源，不再寫死已刪除的 xingshichao／zhichi）
    var books = DATA.books || [];
    var html = '<p class="navgrouplabel">書目</p><div class="navhometree">';
    books.forEach(function (b) {
      var chs = b.chapters || [];
      if (chs.length) {
        var hereIdx = curStem === 'index';
        html += '<details class="navbookhome" data-book="' + esc(b.out) + '">' +
          '<summary><span class="bk">' + esc(b.title) + '</span>' +
          '<span class="bcount">' + chs.length + ' 章節</span></summary>' +
          '<ul class="secs">' +
          '<li class="wholevol"><a href="' + root + b.out + '/index.html"' +
          (hereIdx ? ' class="cursec" aria-current="page"' : '') +
          '>全書目錄</a></li>';
        ((DATA.specials && DATA.specials[b.out]) || []).forEach(function (sp) {
          var spHere = !!(sp[1] && sp[1] === curStem);
          html += '<li><a href="' + root + b.out + '/' + sp[1] + '.html' +
            '" title="' + esc(sp[0]) + '"' +
            (spHere ? ' class="cursec" aria-current="page"' : '') + '>' + esc(sp[0]) + '</a></li>';
        });
        chs.forEach(function (c) {
          var p = secParts(c[1]);
          html += '<li><a href="' + root + b.out + '/' + c[2] + '.html" title="' + esc(c[1]) + '">' +
            (p.num ? '<span class="secnum">' + esc(p.num) + '</span>' : '<span class="secdots">·</span>') +
            '<span class="secname">' + esc(p.name) + '</span></a></li>';
        });
        html += '</ul></details>';
        return;
      }
      var vols = b.vols || [];
      if (!vols.length) return;
      html += '<details class="navbookhome" data-book="' + esc(b.out) + '">' +
        '<summary><span class="bk">' + esc(b.title) + '</span>' +
        '<span class="bcount">' + vols.length + ' 卷</span></summary>' +
        '<ul class="vols">';
      vols.forEach(function (v) {
        var secs = v.secs || [];
        if (!secs.length) {
          html += '<li class="volitem"><a class="navvolwhole" href="' + root + b.out +
            '/' + v.v + '.html">' + esc(v.v) + '</a></li>';
          return;
        }
        html += '<li class="volitem"><details class="navvol"><summary>' +
          '<span class="vname">' + esc(v.v) + '</span>' +
          '<span class="vcount">' + secs.length + ' 篇</span></summary>' +
          '<ul class="secs">';
        secs.forEach(function (s) {
          var p = secParts(s[1]);
          html += '<li><a href="' + secHref(b.out, v.v, s) +
            '" title="' + esc(s[1]) + '">' +
            (p.num ? '<span class="secnum">' + esc(p.num) + '</span>' : '<span class="secdots">·</span>') +
            '<span class="secname">' + esc(p.name) + '</span></a></li>';
        });
        html += '</ul></details></li>';
      });
      html += '</ul></details>';
    });
    html += '</div>';

    bodyEl = document.createElement('div');
    bodyEl.className = 'navbody';
    bodyEl.innerHTML = html;
    box.innerHTML = '';
    box.appendChild(bodyEl);
    bindHomeTree();
  }

  // 首頁樹：同時只展開一本書（避免側欄過長）；卷可多個展開。
  function bindHomeTree() {
    if (!bodyEl) return;
    bodyEl.querySelectorAll('.navbookhome').forEach(function (d) {
      d.addEventListener('toggle', function () {
        if (!d.open) return;
        bodyEl.querySelectorAll('.navbookhome').forEach(function (o) {
          if (o !== d) o.open = false;
        });
      });
    });
  }

  function render() {
    // 首頁與搜尋／附錄／未譯等「不屬於任何書」的頁面：側欄列全部書目 → 卷。
    if (!bookOfPath()) { renderHome(); return; }
    var b = bookByOut(curBook) || (DATA.books || [])[0];
    if (!b) return;
    curBook = b.out;
    writeStr(BOOK_KEY, b.out);

    var html = '<div class="navvols">';
    if ((b.chapters || []).length) {
      html += '<details class="vol" open data-v=""><summary>' +
        '<span class="vname">' + esc(b.title) + '</span>' +
        '<span class="vcount">' + b.chapters.length + ' 章節</span></summary><ul>' +
        '<li class="wholevol"><a href="' + root + b.out + '/index.html"' +
        (curStem === 'index' ? ' class="cursec" aria-current="page"' : '') +
        '>全書目錄</a></li>';
      // 等特殊頁（如義鈔科判 kepan.html）：不列入 chapters，避免被當成 pair 篇頁驗收
      ((DATA.specials && DATA.specials[b.out]) || []).forEach(function (sp) {
        var spHere = !!(sp[1] && sp[1] === curStem);
        html += '<li><a href="' + root + b.out + '/' + sp[1] + '.html' +
          '" title="' + esc(sp[0]) + '"' +
          (spHere ? ' class="cursec" aria-current="page"' : '') + '>' + esc(sp[0]) + '</a></li>';
      });
      b.chapters.forEach(function (c) {
        var here = !!(c[2] && c[2] === curStem);
        html += '<li><a href="' + root + b.out + '/' + c[2] + '.html' +
          '" title="' + esc(c[1]) + '"' +
          (here ? ' class="cursec" aria-current="page"' : '') + '>' + esc(c[1]) + '</a></li>';
      });
      html += '</ul></details></div>';
      bodyEl = document.createElement('div');
      bodyEl.className = 'navbody';
      bodyEl.innerHTML = html;
      box.innerHTML = '';
      box.appendChild(bodyEl);
      bindVols();
      revealCurrent();
      return;
    }
    (b.vols || []).forEach(function (v) {
      var isCurVolPage = curStem === v.v;
      var curSecInVol = false;
      (v.secs || []).forEach(function (s) {
        if (s[2] && s[2] === curStem) curSecInVol = true;
      });
      var open = isCurVolPage || curSecInVol || openVol === v.v;
      var n = (v.secs || []).length;
      html += '<details class="vol' + (isCurVolPage ? ' curpage' : '') + '"' +
        (open ? ' open' : '') + ' data-v="' + esc(v.v) + '">' +
        '<summary><span class="vname">' + esc(v.v) + '</span>' +
        '<span class="vcount">' + (n ? n + ' 篇' : '全卷') + '</span></summary><ul>' +
        '<li class="wholevol"><a href="' + root + b.out + '/' + v.v + '.html">全卷（卷目錄）</a></li>';
      (v.secs || []).forEach(function (s) {
        var here = !!(s[2] && s[2] === curStem) ||
          (!s[2] && isCurVolPage && location.hash === '#' + s[0]);
        html += '<li><a href="' + secHref(b.out, v.v, s) +
          '" title="' + esc(s[1]) + '"' +
          (here ? ' class="cursec" aria-current="page"' : '') + '>' + esc(s[1]) + '</a></li>';
      });
      html += '</ul></details>';
    });
    html += '</div>';

    bodyEl = document.createElement('div');
    bodyEl.className = 'navbody';
    bodyEl.innerHTML = html;

    box.innerHTML = '';
    box.appendChild(bodyEl);

    bindVols();
    revealCurrent();
  }

  function bindVols() {
    bodyEl.querySelectorAll('details.vol').forEach(function (d) {
      d.addEventListener('toggle', function () {
        if (!d.open) return;
        bodyEl.querySelectorAll('details.vol[open]').forEach(function (o) {
          if (o !== d) o.open = false;
        });
        openVol = d.getAttribute('data-v');
      });
    });
  }

  // 把「所在篇」帶進視野；若使用者上次的側欄位置已還原則不打扰
  function revealCurrent() {
    if (!nav) return;
    var a = box.querySelector('a.cursec') ||
      box.querySelector('details.vol.curpage > summary');
    if (!a) return;
    var r = a.getBoundingClientRect();
    var nr = nav.getBoundingClientRect();
    if (r.top < nr.top + 110 || r.bottom > nr.bottom - 24) {
      nav.scrollTop += r.top - nr.top - 150;
    }
  }

  function restoreScroll() {
    if (!nav) return false;
    var key = SCROLL_KEY + (bookOfPath() || 'home');
    var top = 0;
    try {
      // 清掉舊版以 path 為 key 的殘留項目
      for (var k in sessionStorage) {
        if (k.indexOf('dsh-nav-scroll-v3:') === 0) sessionStorage.removeItem(k);
      }
      top = parseInt(sessionStorage.getItem(key) || '0', 10);
    } catch (e) {}
    nav.addEventListener('scroll', function () {
      try { sessionStorage.setItem(key, String(nav.scrollTop)); } catch (e) {}
    }, { passive: true });
    if (top > 0) { nav.scrollTop = top; return true; }
    return false;
  }

  // ── 所在篇高亮（scroll 位置推導，不用 IntersectionObserver）──────
  // 搜尋落地／快速跳轉會跳過中間所有節，IO 不會回報；直接用捲動位置
  // 找「最後一個在視窗頂端上方的 h2」，hash 落地與手動捲動都會正確。
  var heads = [];
  var headTops = [];
  var secLinks = {};
  var scrollTick = false;

  function collectHeads() {
    heads = [].slice.call(document.querySelectorAll('main h2.sec'));
    headTops = heads.map(function (h) {
      return h.getBoundingClientRect().top + window.pageYOffset;
    });
    secLinks = {};
    // 一篇一頁後篇連結不再帶 #pN；保留舊格式頁面的同頁錨點對應。
    [].slice.call(box.querySelectorAll('a[href*="#p"]')).forEach(function (a) {
      var u;
      try { u = new URL(a.href, location.href); } catch (e) { return; }
      if (u.pathname !== location.pathname) return;
      var id = u.hash.slice(1);
      if (id) secLinks[id] = a;
    });
  }

  function setCurrent(a) {
    if (activeLink === a) return false;
    if (activeLink) {
      activeLink.classList.remove('cursec');
      activeLink.removeAttribute('aria-current');
    }
    activeLink = a || null;
    if (activeLink) {
      activeLink.classList.add('cursec');
      activeLink.setAttribute('aria-current', 'location');
    }
    return true;
  }

  function revealLink(a) {
    if (!nav || !a) return;
    var r = a.getBoundingClientRect();
    var nr = nav.getBoundingClientRect();
    if (r.top < nr.top + 110 || r.bottom > nr.bottom - 24) {
      nav.scrollTop += r.top - nr.top - 150;
    }
  }

  function syncCurrentByScroll() {
    if (!heads.length) return;
    var y = window.pageYOffset + topGap() + 8;
    var cur = null;
    for (var i = 0; i < heads.length; i++) {
      if (headTops[i] <= y) cur = secLinks[heads[i].id] || cur;
      else break;
    }
    // 在第一節之前（頁首 h1／byline 區）也先指向第一節，避免「目前位置」空白
    if (!cur && heads.length) cur = secLinks[heads[0].id] || null;
    // 篇頁只有一節、側欄連結也不帶錨點：保留 render() 靜態標好的 aria-current
    if (!cur) return;
    if (setCurrent(cur)) revealLink(cur);
  }

  function onScrollSpy() {
    if (scrollTick) return;
    scrollTick = true;
    (window.requestAnimationFrame || setTimeout)(function () {
      scrollTick = false;
      syncCurrentByScroll();
    }, 16);
  }

  function spy() {
    collectHeads();
    activeLink = box.querySelector('a.cursec') || null;
    if (activeLink) activeLink.classList.add('cursec');
    syncCurrentByScroll();
  }

  window.addEventListener('scroll', onScrollSpy, { passive: true });
  window.addEventListener('resize', function () {
    collectHeads();
    syncCurrentByScroll();
  }, { passive: true });

  // ── 錨點定位 ──────────────────────────────────────────────
  // 長卷（近百萬像素高）載入時版面未必已定稿，只對位一次會落在錯的位置；
  // 改成反覆校正到連續兩次一致為止。
  var jumpSeq = 0;
  var userMoved = false;

  window.addEventListener('wheel', function () { userMoved = true; }, { passive: true });
  window.addEventListener('touchstart', function () { userMoved = true; }, { passive: true });
  window.addEventListener('keydown', function (e) {
    if (/^(PageDown|PageUp|ArrowDown|ArrowUp|Home|End| )$/.test(e.key)) userMoved = true;
  });

  function topGap() {
    // 頂部列高度（單列；內容真正的上緣）
    var h = 0;
    var bar = document.querySelector('.topbar');
    if (bar) {
      var cs = window.getComputedStyle(bar);
      if (cs.display !== 'none') h = bar.getBoundingClientRect().height;
    }
    // 科判貼附列（總表 .kp-tools+.kp-breadcrumb／篇頁 .kp-pagebar）由 ui.js 實測寫入
    // --kp-bar-h（無貼附列時為 0）；與 CSS 的容器 scroll-padding + 目標 scroll-margin 對齊。
    var kph = parseFloat(window.getComputedStyle(document.documentElement)
      .getPropertyValue('--kp-bar-h'));
    if (kph > 0) return (h > 0 ? h : 0) + kph + 12;
    return h > 0 ? h + 12 : 14;
  }

  // 搜尋索引的錨點有三種：
  //   u…     → 定稿 key 衍生的穩定 id（新索引；關 JS 也能原生跳轉）
  //   pair-N → main 裡第 N 個 .pair（舊索引；N 從 0 起算）
  //   sN     → 舊合編頁的位置錨點（N 從 1 起算；保留舊分享連結）
  function resolveAnchor(id) {
    var el = document.getElementById(id);
    if (el) return el;
    var m = /^pair-(\d+)$/.exec(id);
    if (m) {
      var list = document.querySelectorAll('main .pair');
      return list[parseInt(m[1], 10)] || null;
    }
    m = /^s(\d+)$/.exec(id);
    if (m) {
      var list2 = document.querySelectorAll('main .pair');
      return list2[parseInt(m[1], 10) - 1] || null;
    }
    return null;
  }

  var hitEl = null;
  function markHit(el) {
    if (!el) return;
    if (hitEl && hitEl !== el) hitEl.classList.remove('searchhit');
    if (!el.classList.contains('pair') && !el.classList.contains('sec')) return;
    hitEl = el;
    el.classList.remove('searchhit');
    void el.offsetWidth;          // 重新觸發動畫
    el.classList.add('searchhit');
  }

  // ── 段內關鍵字高亮 ────────────────────────────────────────
  // 著陸後只換目標段內的文字節點，包成 <mark class="kw">；原文／譯文文字不變。
  function getQueryParam() {
    var q = '';
    try { q = new URLSearchParams(location.search).get('q') || ''; }
    catch (e) {
      var mm = location.search.match(/[?&]q=([^&]*)/);
      if (mm) {
        try { q = decodeURIComponent(mm[1].replace(/\+/g, ' ')); } catch (err) { q = ''; }
      }
    }
    return q;
  }

  function escRe(s) {
    return String(s).replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
  }

  var kwKey = '';
  function clearKw() {
    var marks = document.querySelectorAll('mark.kw');
    for (var i = 0; i < marks.length; i++) {
      var m = marks[i], p = m.parentNode;
      if (!p) continue;
      p.replaceChild(document.createTextNode(m.textContent || ''), m);
      p.normalize();
    }
    kwKey = '';
  }

  function markQuery(el) {
    if (!el) return;
    if (!el.classList.contains('pair') && !el.classList.contains('sec')) { clearKw(); return; }
    var terms = getQueryParam().split(/\s+/).filter(function (t) { return t.length > 0; });
    if (!terms.length) { clearKw(); return; }
    terms.sort(function (a, b) { return b.length - a.length; });
    var list = document.querySelectorAll('main .pair');
    var key = (el.id || ('pair-' + Array.prototype.indexOf.call(list, el))) + '|' + terms.join(' ');
    if (key === kwKey && el.querySelector('mark.kw')) return;
    clearKw();
    var re;
    try { re = new RegExp('(' + terms.map(escRe).join('|') + ')', 'gi'); }
    catch (e) { return; }
    var walker = document.createTreeWalker(el, NodeFilter.SHOW_TEXT, null);
    var nodes = [], n;
    while ((n = walker.nextNode())) {
      if (!n.nodeValue || !/\S/.test(n.nodeValue)) continue;
      var tag = n.parentNode ? n.parentNode.nodeName : '';
      if (/^(SCRIPT|STYLE|MARK|TEXTAREA)$/.test(tag)) continue;
      re.lastIndex = 0;
      if (re.test(n.nodeValue)) nodes.push(n);
    }
    nodes.forEach(function (node) {
      var text = node.nodeValue, frag = document.createDocumentFragment(), last = 0, m;
      re.lastIndex = 0;
      while ((m = re.exec(text)) !== null) {
        if (m.index > last) frag.appendChild(document.createTextNode(text.slice(last, m.index)));
        var mk = document.createElement('mark');
        mk.className = 'kw';
        mk.textContent = m[0];
        frag.appendChild(mk);
        last = m.index + m[0].length;
        if (m.index === re.lastIndex) re.lastIndex++;
      }
      if (!frag.childNodes.length) return;
      if (last < text.length) frag.appendChild(document.createTextNode(text.slice(last)));
      node.parentNode.replaceChild(frag, node);
    });
    kwKey = key;
  }

  function jumpToHash() {
    if (!location.hash) return;
    var id;
    try { id = decodeURIComponent(location.hash.slice(1)); }
    catch (e) { id = location.hash.slice(1); }
    var el = resolveAnchor(id);
    if (!el) return;
    markHit(el);
    markQuery(el);

    var seq = ++jumpSeq;
    userMoved = false;
    var tries = 0, last = null, stable = 0;

    (function settle() {
      if (userMoved || seq !== jumpSeq) return;
      var top = Math.max(0, Math.round(
        el.getBoundingClientRect().top + window.pageYOffset - topGap()));
      if (last !== null && Math.abs(top - last) <= 1) {
        if (++stable >= 2) {
          // 落地後重算「目前位置」；讓側欄高亮與畫面一致
          if (heads.length) { headTops = heads.map(function (h) {
            return h.getBoundingClientRect().top + window.pageYOffset;
          }); }
          syncCurrentByScroll();
          // 讓螢幕閱讀器知道到了哪一段（不捲動畫面）
          if (el.id && el.focus) {
            if (!el.hasAttribute('tabindex')) el.setAttribute('tabindex', '-1');
            try { el.focus({ preventScroll: true }); } catch (err) { el.focus(); }
          }
          return;
        }
      } else {
        stable = 0;
        last = top;
        window.scrollTo(0, top);
      }
      if (++tries < 24) setTimeout(settle, tries < 6 ? 50 : 150);
    })();
  }

  // 先立即定位一次：即使 nav.json 還沒回來（或載入失敗），pair 錨點也能到位
  jumpToHash();

  // ── 側欄狀態：桌面 pinned／peek、窄螢幕 drawer ──────────────
  function navVisible() {
    return isMobile() ? drawerOpen : (pinned || peeking);
  }

  function syncNav() {
    var body = document.body;
    var mob = isMobile();
    body.classList.toggle('nav-drawer-open', mob && drawerOpen);
    body.classList.toggle('nav-collapsed', !mob && !pinned && !peeking);
    body.classList.toggle('nav-peek', !mob && peeking);
    fireRelayout();
    var hidden = mob ? !drawerOpen : (!pinned && !peeking);
    if (nav) {
      if (hidden) {
        nav.setAttribute('inert', '');
        nav.setAttribute('aria-hidden', 'true');
      } else {
        nav.removeAttribute('inert');
        nav.removeAttribute('aria-hidden');
      }
    }
    if (scrim) scrim.hidden = !(mob && drawerOpen);
    if (toggle) {
      var vis = navVisible();
      toggle.setAttribute('aria-expanded', vis ? 'true' : 'false');
      toggle.setAttribute('aria-label', vis ? '收合目錄' : '展開目錄');
      toggle.title = (vis ? '收合目錄' : '展開目錄') + '（[ 或 Alt+M）';
    }
  }

  function setPinned(on, save) {
    pinned = !!on;
    if (pinned) peeking = false;
    clearTimeout(peekTimer);
    syncNav();
    if (save) writeStr(SIDE_KEY, pinned ? 'open' : 'collapsed');
  }

  function openPeek() {
    if (isMobile() || pinned) return;
    clearTimeout(peekTimer);
    if (!peeking) {
      peeking = true;
      syncNav();
    }
  }

  function closePeek(delay) {
    if (!peeking) return;
    clearTimeout(peekTimer);
    peekTimer = setTimeout(function () {
      if (nav && nav.contains(document.activeElement)) return;
      peeking = false;
      syncNav();
    }, typeof delay === 'number' ? delay : 160);
  }

  function openDrawer() {
    if (!isMobile() || drawerOpen) return;
    drawerOpen = true;
    syncNav();
    if (closeBtn) closeBtn.focus();
  }

  function closeDrawer(returnFocus) {
    if (!isMobile() || !drawerOpen) return;
    drawerOpen = false;
    syncNav();
    if (returnFocus && toggle) toggle.focus();
  }

  function toggleNav() {
    if (isMobile()) {
      if (drawerOpen) closeDrawer(true); else openDrawer();
    } else {
      setPinned(!pinned, true);
    }
  }

  function trapFocus(e) {
    if (!drawerOpen || e.key !== 'Tab' || !nav) return;
    var items = [].slice.call(nav.querySelectorAll('a[href],button,input,summary,[tabindex]')).filter(function (el) {
      return !el.disabled && el.offsetParent !== null;
    });
    if (!items.length) return;
    var first = items[0], last = items[items.length - 1];
    if (e.shiftKey && document.activeElement === first) {
      e.preventDefault(); last.focus();
    } else if (!e.shiftKey && document.activeElement === last) {
      e.preventDefault(); first.focus();
    }
  }

  function globalKey(e) {
    if (e.key === 'Escape') {
      if (peeking) {
        e.preventDefault();
        // syncNav() 會對 nav 加 inert／aria-hidden，先把焦點還給可見的觸發元件
        var hadFocus = !!(nav && nav.contains(document.activeElement));
        peeking = false;
        syncNav();
        if (hadFocus) (edge || toggle).focus();
        return;
      }
      if (drawerOpen) { e.preventDefault(); closeDrawer(true); return; }
    }
    // 修飾鍵快捷鍵：焦點在輸入框裡也要生效
    if ((e.ctrlKey || e.metaKey) && !e.altKey && String(e.key || '').toLowerCase() === 'k') {
      e.preventDefault();
      focusOrGoSearch();
      return;
    }
    if (e.target && (e.target.isContentEditable ||
                     /input|textarea|select/i.test(e.target.tagName || ''))) return;
    // 目錄開合：Alt+M 或 [（不搶輸入框；不用先找按鈕）
    if ((e.altKey && !e.ctrlKey && !e.metaKey && String(e.key || '').toLowerCase() === 'm') ||
        (e.key === '[' && !e.ctrlKey && !e.metaKey && !e.altKey)) {
      e.preventDefault();
      toggleNav();
      return;
    }
    if (e.key === '/' && !e.ctrlKey && !e.metaKey && !e.altKey) {
      e.preventDefault();
      focusOrGoSearch();
    }
  }

  // 頂部列「上篇／下篇」——以 nav.json 的全書 chapters 順序為準（單一資料源）
  function setupChapterNav(attempt) {
    var crumb = document.querySelector('.tb-crumb');
    if (!crumb || crumb.querySelector('.tb-pian')) return;
    var now = crumb.querySelector('.tb-now');
    if (!now) {
      if ((attempt || 0) < 20) setTimeout(function () { setupChapterNav((attempt || 0) + 1); }, 60);
      return;
    }
    var b = bookByOut(bookOfPath());
    if (!b || !(b.chapters || []).length) return;
    var list = b.chapters.map(function (c) {
      return { stem: c[2], label: c[1] || '' };
    }).filter(function (x) { return !!x.stem; });
    var at = -1;
    for (var k = 0; k < list.length; k++) { if (list[k].stem === curStem) { at = k; break; } }
    if (at < 0) return;
    function mk(item, dir) {
      var a = document.createElement('a');
      a.className = 'tb-pian ' + (dir < 0 ? 'tb-pian-prev' : 'tb-pian-next');
      a.href = root + b.out + '/' + item.stem + '.html';
      a.title = (dir < 0 ? '上篇：' : '下篇：') + item.label;
      a.setAttribute('aria-label', a.title);
      var arr = document.createElement('span');
      arr.className = 'arr';
      arr.setAttribute('aria-hidden', 'true');
      arr.textContent = dir < 0 ? '‹' : '›';
      var lbl = document.createElement('span');
      lbl.className = 'lbl';
      lbl.textContent = dir < 0 ? '上篇' : '下篇';
      a.appendChild(arr);
      a.appendChild(lbl);
      return a;
    }
    if (at > 0) crumb.insertBefore(mk(list[at - 1], -1), now);
    if (at < list.length - 1) {
      var nx = mk(list[at + 1], 1);
      if (now.nextSibling) crumb.insertBefore(nx, now.nextSibling);
      else crumb.appendChild(nx);
    }
  }

  // ── 選書下拉：由 __NAV_DATA__.books 動態產生（單一資料源，不寫死在 HTML）──
  // 兼容既有已產生的舊頁（option 寫死在 HTML、無 data-* 屬性）：從既有 option
  // 推導路徑前綴與目前選中的書，再以 nav 資料重建，故加書／改書不必重生任何頁面。
  function fillBookPick(data) {
    var pick = document.getElementById('tb-bookpick');
    if (!pick || !data || !data.books) return;
    var prefix = pick.getAttribute('data-book-prefix');
    var short = pick.getAttribute('data-book-short') || '';
    var oldOpts = Array.prototype.slice.call(pick.options || []);
    if (prefix === null) {
      // 舊頁：從第一個書目 option 的 value 推導前綴（'' 或 '../'）
      var ref = '';
      for (var i = 0; i < oldOpts.length; i++) {
        if (oldOpts[i].value) { ref = oldOpts[i].value; break; }
      }
      var m = ref.match(/^(.*?)(?:[a-z0-9]+)\/index\.html$/);
      prefix = m ? m[1] : '';
      // 舊頁：若原本選中的不是「選書…」，取其簡稱做 selected 依據
      for (var j = 0; j < oldOpts.length; j++) {
        if (oldOpts[j].selected && oldOpts[j].value) {
          short = oldOpts[j].textContent.trim();
          break;
        }
      }
    }
    var opts = ['<option value="">選書…</option>'];
    data.books.forEach(function (b) {
      var s = shortName(b) || b.out;
      var sel = short && short === s ? ' selected' : '';
      opts.push('<option value="' + esc(prefix + b.out + '/index.html') + '"' + sel + '>' + esc(s) + '</option>');
    });
    pick.innerHTML = opts.join('');
  }

  // ── 載入 ─────────────────────────────────────────────────
  function loadTree() {
    box.innerHTML = '<div class="navloading" role="status">目錄載入中…</div>';
    // 內嵌資料（nav_data.js）優先：線上與離線版共用同一份 js，
    // file:// 下 fetch 會被瀏覽器阻擋，改讀頁面已內嵌的 window.__NAV_DATA__。
    var req = window.__NAV_DATA__
      ? Promise.resolve({ ok: true, status: 200, json: function () { return Promise.resolve(window.__NAV_DATA__); } })
      : fetch(root + 'nav.json?v=' + version, { cache: 'no-cache' });
    req
      .then(function (r) { if (!r.ok) throw new Error('HTTP ' + r.status); return r.json(); })
      .then(function (data) {
        DATA = data;
        fillBookPick(data);
        curBook = bookOfPath() || readStr(BOOK_KEY);
        render();
        setupChapterNav(0);
        var restored = restoreScroll();
        spy();
        if (!restored) revealCurrent();
        jumpToHash();
      })
      .catch(function () {
        box.innerHTML = '<div class="navfail">目錄載入失敗。<button type="button" id="navretry">重試</button></div>';
        var b = document.getElementById('navretry');
        if (b) b.addEventListener('click', loadTree);
      });
  }

  // ── 閱讀工具列（原文／白話各自開關、雙欄、複製連結）───────
  var SHOW_O_KEY = 'dsh-show-o';
  var SHOW_T_KEY = 'dsh-show-t';
  var TWO_KEY = 'dsh-twocol';

  function showState() {
    var h = document.documentElement;
    return {o: !h.classList.contains('hide-o'), t: !h.classList.contains('hide-t')};
  }

  function syncReadButtons(bar) {
    var st = showState();
    [].slice.call(bar.querySelectorAll('button[data-show]')).forEach(function (b) {
      var isO = b.getAttribute('data-show') === 'o';
      var on = isO ? st.o : st.t;
      b.setAttribute('aria-pressed', on ? 'true' : 'false');
      b.title = (on ? '隱藏' : '顯示') + (isO ? '原文' : '白話');
    });
    var two = bar.querySelector('button[data-twocol-toggle]');
    if (two) {
      var wide = !window.matchMedia || window.matchMedia('(min-width: 1200px)').matches;
      two.disabled = !wide;
      two.title = wide ? '原文與白話左右並排' : '視窗需至少 1200px 才能並排';
      two.setAttribute('aria-pressed',
        document.documentElement.classList.contains('twocol') ? 'true' : 'false');
    }
  }

  function fireRelayout() {
    document.dispatchEvent(new Event('dsh:layoutchange'));
  }

  function setShow(side, on) {
    var h = document.documentElement;
    var st = showState();
    var other = side === 'o' ? 't' : 'o';
    // 不允許原文／白話同時關閉：關掉最後一邊時自動顯示另一邊
    if (!on && !st[other]) {
      h.classList.toggle(other === 'o' ? 'hide-o' : 'hide-t', false);
      writeStr(other === 'o' ? SHOW_O_KEY : SHOW_T_KEY, '1');
      on = true;
    }
    h.classList.toggle(side === 'o' ? 'hide-o' : 'hide-t', !on);
    writeStr(side === 'o' ? SHOW_O_KEY : SHOW_T_KEY, on ? '1' : '0');
    // 版面高度變了，重算節位置與所在篇
    collectHeads();
    syncCurrentByScroll();
    fireRelayout();
  }

  function setTwocol(on) {
    document.documentElement.classList.toggle('twocol', !!on);
    writeStr(TWO_KEY, on ? '1' : '0');
    collectHeads();
    syncCurrentByScroll();
    fireRelayout();
  }

  function topVisibleAnchor() {
    var list = document.querySelectorAll('main .pair[id], main h2.sec[id]');
    var y = window.pageYOffset + topGap() + 8;
    var best = null;
    for (var i = 0; i < list.length; i++) {
      var top = list[i].getBoundingClientRect().top + window.pageYOffset;
      if (top <= y) best = list[i];
      else break;
    }
    return best || (list.length ? list[0] : null);
  }

  function copyText(s) {
    if (navigator.clipboard && navigator.clipboard.writeText) {
      return navigator.clipboard.writeText(s);
    }
    return new Promise(function (resolve, reject) {
      var ta = document.createElement('textarea');
      ta.value = s;
      ta.setAttribute('readonly', '');
      ta.style.position = 'fixed';
      ta.style.left = '-9999px';
      document.body.appendChild(ta);
      ta.select();
      try { document.execCommand('copy') ? resolve() : reject(new Error('copy failed')); }
      catch (e) { reject(e); }
      document.body.removeChild(ta);
    });
  }

  function initReadTools() {
    var bar = document.querySelector('.tb-readtools') || document.querySelector('.readtools');
    if (!bar) return;
    syncReadButtons(bar);
    var colSel = document.querySelector('[data-colratio-select]');
    if (colSel) {
      colSel.addEventListener('change', function () {
        if (window.DSHColRatio) window.DSHColRatio.setMode(colSel.value);
      });
    }
    bar.addEventListener('click', function (e) {
      var btn = e.target.closest ? e.target.closest('button') : null;
      if (!btn) return;
      if (btn.hasAttribute('data-show')) {
        var side = btn.getAttribute('data-show');
        var st = showState();
        setShow(side, side === 'o' ? !st.o : !st.t);
        syncReadButtons(bar);
        return;
      }
      if (btn.hasAttribute('data-twocol-toggle')) {
        setTwocol(!document.documentElement.classList.contains('twocol'));
        syncReadButtons(bar);
        return;
      }
      if (btn.hasAttribute('data-copy-anchor')) {
        var el = topVisibleAnchor();
        // file:// 下 location.origin 為 "null"，會複製出 null/...html；用目前完整網址去掉 hash 最安全
        var url = location.href.split('#')[0] + (el && el.id ? '#' + el.id : '');
        var old = btn.textContent;
        copyText(url).then(function () {
          btn.textContent = '已複製';
          setTimeout(function () { btn.textContent = old; }, 1400);
        }).catch(function () {
          btn.textContent = '複製失敗';
          setTimeout(function () { btn.textContent = old; }, 1400);
        });
      }
    });
  }

  // ── 段別隱藏（記文／註文／律文／序文／疏文／鈔文）────────
  function initLabelFilters() {
    var btns = [].slice.call(document.querySelectorAll('button[data-hide-label]'));
    if (!btns.length) return;
    var KEY = 'dsh-hide-labels-v1';
    var saved = {};
    try { saved = JSON.parse(readStr(KEY) || '{}') || {}; } catch (e) { saved = {}; }
    btns.forEach(function (btn) {
      var cls = btn.getAttribute('data-hide-label');
      var has = !!document.querySelector('.pair.' + cls);
      btn.hidden = !has;
      if (!has) return;
      function set(hidden, save) {
        document.documentElement.classList.toggle('hide-' + cls, hidden);
        btn.setAttribute('aria-pressed', hidden ? 'false' : 'true');
        btn.title = (hidden ? '顯示' : '隱藏') + btn.textContent.trim();
        saved[cls] = !!hidden;
        if (save) writeStr(KEY, JSON.stringify(saved));
      }
      set(!!saved[cls], false);
      btn.addEventListener('click', function () {
        set(!document.documentElement.classList.contains('hide-' + cls), true);
        collectHeads();
        syncCurrentByScroll();
        fireRelayout();
      });
    });
    var wrap = document.querySelector('.tb-labelseg');
    if (wrap && !btns.some(function (b) { return !b.hidden; })) wrap.hidden = true;

    // 段別順序與中文名（與 tools_html 的 data-hide-label 同源）
    var names = {j: '記文', z: '註文', lv: '律文', x: '序文', s: '疏文', c: '鈔文', jm: '羯磨'};
    var main = document.querySelector('main');
    if (!main) return;
    var status = document.createElement('div');
    status.className = 'ui-labelstatus';
    status.id = 'labelstatus';
    status.hidden = true;
    main.parentNode.insertBefore(status, main);
    function syncStatus() {
      var hidden = Object.keys(names).filter(function (cls) {
        return document.documentElement.classList.contains('hide-' + cls);
      });
      if (!hidden.length) { status.hidden = true; return; }
      status.innerHTML = '<span>已隱藏：' + hidden.map(function (c) { return names[c]; }).join('、') +
        '</span><button type="button" data-showall>一鍵全部顯示</button>';
      status.hidden = false;
    }
    status.addEventListener('click', function (e) {
      if (!e.target.closest || !e.target.closest('[data-showall]')) return;
      saved = {};
      writeStr(KEY, '{}');
      btns.forEach(function (btn) {
        var cls = btn.getAttribute('data-hide-label');
        if (btn.hidden) return;
        document.documentElement.classList.remove('hide-' + cls);
        btn.setAttribute('aria-pressed', 'true');
        btn.title = '隱藏' + btn.textContent.trim();
      });
      syncStatus();
      collectHeads();
      syncCurrentByScroll();
      fireRelayout();
    });
    btns.forEach(function (btn) {
      btn.addEventListener('click', syncStatus);
    });
    syncStatus();
  }

  var bookPick = document.getElementById('tb-bookpick');
  if (bookPick) bookPick.addEventListener('change', function () {
    if (bookPick.value) location.href = bookPick.value;
  });

  // skip link：把焦點真的移進 main（P1-7）
  var skip = document.querySelector('.skip-link');
  if (skip) {
    skip.addEventListener('click', function () {
      var m = document.getElementById('main');
      if (m) setTimeout(function () { m.focus({ preventScroll: true }); }, 0);
    });
  }

  // 初始化：桌面預設展開；首頁與科判頁一律展開，不讓舊的收合狀態綁住入口
  function forceSidebarOpen() {
    return document.body.classList.contains('page-home') ||
           document.body.classList.contains('page-kepan');
  }
  pinned = readStr(SIDE_KEY) !== 'collapsed';
  if (forceSidebarOpen()) pinned = true;
  initReadTools();
  initLabelFilters();
  syncNav();
  loadTree();

  if (toggle) toggle.addEventListener('click', toggleNav);
  if (closeBtn) closeBtn.addEventListener('click', function () { closeDrawer(true); });
  if (scrim) scrim.addEventListener('click', function () { closeDrawer(true); });
  var collapseBtn = document.getElementById('navcollapse');
  if (collapseBtn) collapseBtn.addEventListener('click', function () {
    if (isMobile()) {
      closeDrawer(false);
    } else {
      setPinned(false, true);
      if (toggle) toggle.focus();
    }
  });
  // v63：peek 時側欄標頭的「📌 固定」；按了就固定並記住（不必回左上角按 ☰）
  if (pinBtn) pinBtn.addEventListener('click', function () {
    setPinned(true, true);
    if (toggle) toggle.focus();
  });

  // 左緣 peek：hover／focus 就露出側欄，不必先找按鈕
  if (edge) {
    edge.addEventListener('mouseenter', openPeek);
    edge.addEventListener('mouseleave', function () { if (peeking) closePeek(180); });
    edge.addEventListener('focus', openPeek);
    edge.addEventListener('click', function () {
      setPinned(true, true);
      if (toggle) toggle.focus();
    });
  }
  if (nav) {
    nav.addEventListener('mouseenter', function () { clearTimeout(peekTimer); });
    nav.addEventListener('mouseleave', function () { if (peeking) closePeek(180); });
    nav.addEventListener('focusin', function () { if (peeking) clearTimeout(peekTimer); });
    nav.addEventListener('focusout', function () { if (peeking) closePeek(200); });
  }

  document.addEventListener('pointerdown', function (e) {
    if (!peeking) return;
    if (nav && nav.contains(e.target)) return;
    if (edge && edge.contains(e.target)) return;
    closePeek(0);
  });

  document.addEventListener('keydown', function (e) { trapFocus(e); globalKey(e); });

  function onModeChange() {
    if (isMobile()) {
      peeking = false;
      drawerOpen = false;
    } else {
      drawerOpen = false;
      peeking = false;
      pinned = readStr(SIDE_KEY) !== 'collapsed';
      if (forceSidebarOpen()) pinned = true;
    }
    syncNav();
  }
  if (isMobileQuery) {
    if (isMobileQuery.addEventListener) isMobileQuery.addEventListener('change', onModeChange);
    else if (isMobileQuery.addListener) isMobileQuery.addListener(onModeChange);
  }

  window.addEventListener('resize', function () {
    var bar = document.querySelector('.tb-readtools');
    if (bar) syncReadButtons(bar);
  });

  // 同一頁內的錨點：交給瀏覽器預設行為前先攔下來，避免整頁重載
  box.addEventListener('click', function (e) {
    var a = e.target.closest ? e.target.closest('a') : null;
    if (!a) return;
    var u;
    try { u = new URL(a.href, location.href); } catch (err) { return; }
    if (u.pathname !== location.pathname || !u.hash) {
      if (isMobile()) closeDrawer(false);
      return;
    }
    e.preventDefault();
    if (history.pushState) history.pushState(null, '', u.hash);
    else location.hash = u.hash;
    jumpToHash();
    if (isMobile()) closeDrawer(false);
    else if (peeking) { peeking = false; syncNav(); }
  });

  window.addEventListener('hashchange', function () { setTimeout(jumpToHash, 0); });
  // 長頁（合編可達 30 萬 px）載入初期版面可能還在變動：load 後再校正，
  // 900ms 後若使用者還沒自己捲動，再補一次，避免落在錯的段落。
  window.addEventListener('load', function () {
    setTimeout(jumpToHash, 0);
    setTimeout(function () { if (!userMoved) jumpToHash(); }, 900);
  });
  window.addEventListener('pageshow', function (e) {
    if (e.persisted && location.hash) setTimeout(jumpToHash, 0);
  });

  // 回頂端
  var top = document.getElementById('toTop');
  if (!top) {
    top = document.createElement('button');
    top.id = 'toTop';
    top.type = 'button';
    top.setAttribute('aria-label', '回到頁面頂端');
    top.title = '回頂端';
    top.textContent = '↑';
    document.body.appendChild(top);
  }
  top.addEventListener('click', function () { window.scrollTo({ top: 0, behavior: 'smooth' }); });
  window.addEventListener('scroll', function () {
    top.classList.toggle('show', window.scrollY > 600);
  }, { passive: true });

  // ── 研讀體驗升級：段落工具、引用、書籤／繼續閱讀、三主題、快捷鍵 ──
  var NUMS_KEY = 'dsh-show-nums';
  var THEME_KEY = 'dsh-theme';
  var BM_KEY = 'dsh-bookmarks';
  var CONT_KEY = 'dsh-continue';
  var THEMES = ['light', 'sepia', 'dark'];
  var THEME_ICON = {light: '☀', sepia: '📜', dark: '☾'};
  var THEME_NAME = {light: '明亮', sepia: '宣紙護眼', dark: '深色'};

  function toastMsg(msg) {
    var t = document.querySelector('.ui-toast');
    if (!t) {
      t = document.createElement('div');
      t.className = 'ui-toast';
      document.body.appendChild(t);
    }
    t.textContent = msg;
    t.classList.add('show');
    clearTimeout(toastMsg._t);
    toastMsg._t = setTimeout(function () { t.classList.remove('show'); }, 1600);
  }

  function readJSON(key, fallback) {
    try { return JSON.parse(readStr(key)) || fallback; }
    catch (e) { return fallback; }
  }

  function numberPairs() {
    var pairs = document.querySelectorAll('main .pair');
    for (var i = 0; i < pairs.length; i++) {
      var p = pairs[i];
      p.setAttribute('data-segnum', String(i + 1));
      var first = p.firstElementChild;
      if (first && first.classList.contains('seg-num')) {
        first.textContent = String(i + 1);
      } else {
        var s = document.createElement('span');
        s.className = 'seg-num';
        s.setAttribute('aria-hidden', 'true');
        s.textContent = String(i + 1);
        p.insertBefore(s, first);
      }
    }
  }

  function segInfo() {
    var list = document.querySelectorAll('main .pair');
    var el = topVisibleAnchor();
    if (!el || !el.classList || !el.classList.contains('pair')) el = list[0] || null;
    var idx = el ? Array.prototype.indexOf.call(list, el) : -1;
    var num = idx >= 0 ? String(idx + 1) : '';
    var id = el && el.id ? el.id : (idx >= 0 ? 'pair-' + idx : '');
    var bk = bookByOut(bookOfPath());
    var chapEl = document.querySelector('.tb-now');
    var chap = chapEl && chapEl.textContent ? chapEl.textContent.trim()
      : ((document.querySelector('main h1') || {}).textContent || '');
    var o = el ? el.querySelector('.o, .o2') : null;
    var preview = o ? (o.textContent || '').replace(/\s+/g, ' ').trim().slice(0, 36) : '';
    var max = Math.max(1, (document.documentElement.scrollHeight - window.innerHeight));
    return {
      el: el, num: num, id: id, book: bk ? bk.title : '',
      chap: String(chap).replace(/\s+/g, ' ').trim(), preview: preview,
      pct: Math.max(0, Math.min(100, Math.round(window.scrollY / max * 100))),
      url: location.href.split('#')[0] + (id ? '#' + id : '')
    };
  }

  function citationText(info) {
    var head = (info.book ? '《' + info.book + '》' : '南山律典・白話對照')
      + (info.chap ? '・' + info.chap : '')
      + (info.num ? '，第 ' + info.num + ' 段' : '');
    return head + (info.preview ? '\n「' + info.preview + '…」' : '') + '\n' + info.url;
  }

  function getBookmarks() {
    var arr = readJSON(BM_KEY, []);
    return Array.isArray(arr) ? arr : [];
  }
  function setBookmarks(arr) { writeStr(BM_KEY, JSON.stringify(arr.slice(0, 60))); }

  function toggleBookmark() {
    var info = segInfo();
    var arr = getBookmarks();
    var at = -1;
    for (var i = 0; i < arr.length; i++) { if (arr[i].url === info.url) { at = i; break; } }
    if (at >= 0) {
      arr.splice(at, 1);
      setBookmarks(arr);
      toastMsg('已移除書籤');
    } else {
      arr.unshift({url: info.url, book: info.book, chap: info.chap,
                   num: info.num, preview: info.preview, ts: Date.now()});
      setBookmarks(arr);
      toastMsg('已加入書籤：第 ' + (info.num || '?') + ' 段');
    }
    renderResume();
  }

  // 繼續閱讀：以書為單位記憶最後可見段落；只在本機 localStorage，不上传
  function saveContinue() {
    var b = bookOfPath();
    if (!b || !document.querySelector('main .pair')) return;
    var info = segInfo();
    var all = readJSON(CONT_KEY, {});
    if (!all || typeof all !== 'object') all = {};
    all[b] = {url: info.url, book: info.book, chap: info.chap,
              num: info.num, preview: info.preview, pct: info.pct, ts: Date.now()};
    var keys = Object.keys(all).sort(function (x, y) { return (all[y].ts || 0) - (all[x].ts || 0); });
    var trimmed = {};
    keys.slice(0, 12).forEach(function (k) { trimmed[k] = all[k]; });
    writeStr(CONT_KEY, JSON.stringify(trimmed));
  }
  var contTimer = 0;
  window.addEventListener('scroll', function () {
    clearTimeout(contTimer);
    contTimer = setTimeout(saveContinue, 900);
  }, { passive: true });
  window.addEventListener('pagehide', saveContinue);

  function escHTML(s) {
    return String(s || '').replace(/[&<>"']/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
    });
  }

  function renderResume() {
    var box = document.getElementById('ui-resume');
    if (!box) return;
    var cont = readJSON(CONT_KEY, {});
    var recent = Object.keys(cont || {}).map(function (k) { return cont[k]; })
      .filter(function (x) { return x && x.url; })
      .sort(function (a, b) { return (b.ts || 0) - (a.ts || 0); }).slice(0, 3);
    var bms = getBookmarks();
    if (!recent.length && !bms.length) { box.hidden = true; return; }
    var html = '<div class="ui-resume-h"><strong>繼續閱讀</strong>' +
      '<span class="ui-resume-sub">進度只存於本機瀏覽器</span></div>';
    recent.forEach(function (x) {
      var label = (x.book ? '《' + x.book + '》' : '') +
        (x.chap ? '・' + x.chap : '') + (x.num ? '，第 ' + x.num + ' 段' : '');
      html += '<div class="ui-resume-row"><a href="' + escHTML(x.url) + '">' +
        escHTML(label || '回到上次位置') + '</a>' +
        '<span class="ui-resume-meta">' + (x.pct ? '約 ' + x.pct + '%' : '') +
        (x.preview ? '　「' + escHTML(x.preview) + '…」' : '') + '</span></div>';
    });
    if (bms.length) {
      html += '<details><summary>我的書籤（' + bms.length + '）</summary>';
      bms.forEach(function (x, i) {
        var label = (x.book ? '《' + x.book + '》' : '') +
          (x.chap ? '・' + x.chap : '') + (x.num ? '，第 ' + x.num + ' 段' : '');
        html += '<div class="ui-resume-row"><a href="' + escHTML(x.url) + '">' +
          escHTML(label || '書籤') + '</a>' +
          '<span class="ui-resume-meta">' + escHTML(x.preview || '') + '</span>' +
          '<button type="button" class="ui-bm-del" data-bmdel="' + i + '" aria-label="移除此書籤">移除</button></div>';
      });
      html += '</details>';
    }
    box.innerHTML = html;
    box.hidden = false;
  }
  var resume = document.getElementById('ui-resume');
  if (resume) {
    resume.addEventListener('click', function (e) {
      var del = e.target.closest ? e.target.closest('[data-bmdel]') : null;
      if (!del) return;
      var arr = getBookmarks();
      var i = parseInt(del.getAttribute('data-bmdel'), 10);
      if (i >= 0 && i < arr.length) { arr.splice(i, 1); setBookmarks(arr); renderResume(); toastMsg('已移除書籤'); }
    });
    renderResume();
  }

  // 三主題：明亮／宣紙護眼／深色；dark-theme class 為深色樣式唯一開關
  function effectiveTheme() {
    var manual = readStr(THEME_KEY);
    if (THEMES.indexOf(manual) >= 0) return manual;
    return document.documentElement.classList.contains('dark-theme') ? 'dark' : 'light';
  }
  function applyTheme(th, save) {
    var h = document.documentElement;
    if (THEMES.indexOf(th) >= 0) {
      h.setAttribute('data-theme', th);
      h.classList.toggle('dark-theme', th === 'dark');
      if (save) writeStr(THEME_KEY, th);
    } else {
      h.removeAttribute('data-theme');
      h.classList.toggle('dark-theme', !!(window.matchMedia &&
        window.matchMedia('(prefers-color-scheme: dark)').matches));
      if (save) writeStr(THEME_KEY, '');
    }
    var btn = document.getElementById('themeToggle');
    var cur = effectiveTheme();
    if (btn) {
      btn.textContent = THEME_ICON[cur] || '☀';
      btn.title = '配色主題：' + THEME_NAME[cur] + '（點擊切換）';
      btn.setAttribute('aria-label', btn.title);
    }
  }
  var themeBtn = document.createElement('button');
  themeBtn.id = 'themeToggle';
  themeBtn.type = 'button';
  themeBtn.className = 'ui-fab';
  document.body.appendChild(themeBtn);
  applyTheme(readStr(THEME_KEY), false);
  themeBtn.addEventListener('click', function () {
    var cur = effectiveTheme();
    var next = THEMES[(THEMES.indexOf(cur) + 1) % THEMES.length];
    applyTheme(next, true);
    toastMsg('已切換：' + THEME_NAME[next]);
  });
  if (window.matchMedia) {
    var dmq = window.matchMedia('(prefers-color-scheme: dark)');
    var onScheme = function () { if (!readStr(THEME_KEY)) applyTheme('', false); };
    if (dmq.addEventListener) dmq.addEventListener('change', onScheme);
    else if (dmq.addListener) dmq.addListener(onScheme);
  }

  // 快捷鍵說明（? 或右下 ? 鈕）
  var helpBox = document.createElement('div');
  helpBox.className = 'ui-help';
  helpBox.id = 'ui-help';
  helpBox.hidden = true;
  helpBox.innerHTML = '<h2>快捷鍵與閱讀工具</h2><dl>' +
    '<dt>[ / Alt+M</dt><dd>開合左側全書目錄</dd>' +
    '<dt>/ / Ctrl·⌘ K</dt><dd>全文搜尋</dd>' +
    '<dt>j / k</dt><dd>下一篇／上一篇</dd>' +
    '<dt>t</dt><dd>開合篇內目錄</dd>' +
    '<dt>?</dt><dd>開合本說明</dd>' +
    '<dt>Esc</dt><dd>關閉浮層與目錄</dd>' +
    '</dl><p class="ui-help-foot">頂列「⋯」可複製引用格式、加入書籤、顯示段落編號；' +
    '右下圓鈕可切換明亮／宣紙／深色主題。閱讀進度與書籤只存本機。</p>';
  document.body.appendChild(helpBox);
  var helpBtn = document.createElement('button');
  helpBtn.id = 'helpToggle';
  helpBtn.type = 'button';
  helpBtn.className = 'ui-fab';
  helpBtn.textContent = '?';
  helpBtn.title = '快捷鍵說明（?）';
  helpBtn.setAttribute('aria-label', '快捷鍵說明');
  document.body.appendChild(helpBtn);
  function toggleHelp(force) {
    var open = typeof force === 'boolean' ? force : helpBox.hidden;
    helpBox.hidden = !open;
    helpBtn.setAttribute('aria-expanded', open ? 'true' : 'false');
  }
  helpBtn.addEventListener('click', function () { toggleHelp(); });

  // 段落工具選單（⋯）：引用格式、書籤、段落編號、快捷鍵
  var segMenu = document.createElement('div');
  segMenu.className = 'segtoolmenu';
  segMenu.id = 'segtoolmenu';
  segMenu.hidden = true;
  segMenu.innerHTML =
    '<button type="button" data-act="cite">複製引用格式</button>' +
    '<button type="button" data-act="bookmark">加入／移除本段書籤</button>' +
    '<button type="button" data-act="nums">顯示／隱藏段落編號</button>' +
    '<button type="button" data-act="help">快捷鍵說明</button>';
  document.body.appendChild(segMenu);
  var segBtn = document.querySelector('[data-segtools]');
  function toggleSegMenu(force) {
    var open = typeof force === 'boolean' ? force : segMenu.hidden;
    segMenu.hidden = !open;
    segMenu.classList.toggle('open', open);
    if (segBtn) segBtn.setAttribute('aria-expanded', open ? 'true' : 'false');
  }
  if (segBtn) segBtn.addEventListener('click', function (e) {
    e.stopPropagation();
    toggleHelp(false);
    toggleSegMenu();
  });
  segMenu.addEventListener('click', function (e) {
    var b = e.target.closest ? e.target.closest('button[data-act]') : null;
    if (!b) return;
    var act = b.getAttribute('data-act');
    toggleSegMenu(false);
    if (act === 'cite') {
      copyText(citationText(segInfo())).then(function () {
        toastMsg('已複製引用格式');
      }).catch(function () { toastMsg('複製失敗'); });
    } else if (act === 'bookmark') {
      toggleBookmark();
    } else if (act === 'nums') {
      var on = !document.documentElement.classList.contains('show-nums');
      document.documentElement.classList.toggle('show-nums', on);
      writeStr(NUMS_KEY, on ? '1' : '0');
      toastMsg(on ? '已顯示段落編號' : '已隱藏段落編號');
    } else if (act === 'help') {
      toggleHelp(true);
    }
  });
  document.addEventListener('click', function (e) {
    if (!segMenu.hidden && !segMenu.contains(e.target) &&
        !(segBtn && segBtn.contains(e.target))) toggleSegMenu(false);
    if (!helpBox.hidden && !helpBox.contains(e.target) &&
        !(helpBtn && helpBtn.contains(e.target))) toggleHelp(false);
  });
  document.addEventListener('keydown', function (e) {
    if (e.key === '?' && !/input|textarea|select/i.test((e.target.tagName || '')) &&
        !e.target.isContentEditable) {
      e.preventDefault();
      toggleHelp();
      return;
    }
    if (e.key === 'Escape') {
      if (!segMenu.hidden) toggleSegMenu(false);
      if (!helpBox.hidden) toggleHelp(false);
    }
  });

  if (readStr(NUMS_KEY) === '1') document.documentElement.classList.add('show-nums');
  numberPairs();
  window.addEventListener('load', numberPairs);

})();
