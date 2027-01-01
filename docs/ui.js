/* 閱讀增強 ui.js
 * 1) 字級調整（記憶於 localStorage）
 * 2) 目前所在篇名顯示於頂部列
 * 3) 回到頂端浮動鈕
 * 4) 段落錨點（滑過顯示 §，點擊複製本段連結）
 */
(function () {
  'use strict';
  var root = document.documentElement;
  var FS_KEY = 'dsh-fs';
  var MIN = 80, MAX = 170, STEP = 10, DEF = 100;

  function getFS() {
    var v = 0;
    try { v = parseInt(localStorage.getItem(FS_KEY) || '', 10); } catch (e) {}
    return (v >= MIN && v <= MAX) ? v : DEF;
  }
  function applyFS(pct) {
    root.style.setProperty('--fs', (18 * pct / 100).toFixed(1) + 'px');
    try { localStorage.setItem(FS_KEY, String(pct)); } catch (e) {}
    syncButtons(pct);
    if (window.DSHColRatio) window.DSHColRatio.recalc();
  }
  function syncButtons(pct) {
    var b;
    b = document.querySelector('[data-fs="reset"]');
    if (b) b.textContent = pct + '%';
    var dec = document.querySelector('[data-fs="dec"]');
    var inc = document.querySelector('[data-fs="inc"]');
    if (dec) dec.disabled = pct <= MIN;
    if (inc) inc.disabled = pct >= MAX;
  }
  applyFS(getFS());

  document.addEventListener('click', function (ev) {
    var t = ev.target.closest ? ev.target.closest('[data-fs]') : null;
    if (t) {
      var pct = getFS();
      var act = t.getAttribute('data-fs');
      if (act === 'inc') pct = Math.min(MAX, pct + STEP);
      else if (act === 'dec') pct = Math.max(MIN, pct - STEP);
      else pct = DEF;
      applyFS(pct);
      ev.preventDefault();
      return;
    }
    var anchor = ev.target.closest ? ev.target.closest('[data-copy-url]') : null;
    if (anchor) {
      var url = anchor.getAttribute('data-copy-url');
      copy(url);
      ev.preventDefault();
    }
  });

  function copy(text) {
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(toast, function () { fallback(text); });
    } else { fallback(text); }
  }
  function fallback(text) {
    var ta = document.createElement('textarea');
    ta.value = text; ta.style.position = 'fixed'; ta.style.opacity = '0';
    document.body.appendChild(ta); ta.select();
    try { document.execCommand('copy'); } catch (e) {}
    document.body.removeChild(ta);
    toast();
  }
  var toastEl = null, toastTimer = 0;
  function toast(msg) {
    if (!toastEl) {
      toastEl = document.createElement('div');
      toastEl.className = 'ui-toast';
      document.body.appendChild(toastEl);
    }
    toastEl.textContent = msg || '已複製本段連結';
    toastEl.classList.add('show');
    clearTimeout(toastTimer);
    toastTimer = setTimeout(function () { toastEl.classList.remove('show'); }, 1600);
  }


  // ── 閱讀進度條 ─────────────────────────────────────────
  var bar = document.createElement('div');
  bar.className = 'ui-progress';
  document.body.appendChild(bar);
  function updateBar() {
    var h = document.documentElement;
    var max = h.scrollHeight - h.clientHeight;
    var pct = max > 0 ? (h.scrollTop || window.scrollY) / max * 100 : 0;
    bar.style.width = Math.max(0, Math.min(100, pct)) + '%';
  }

  // ── 篇內小目錄（h2/h3）──────────────────────────────────
  var toc = null, tocBtn = null;
  function buildToc() {
    var items = [];
    // 抓 main 內所有 h2/h3（含附錄等不帶 .sec 的大標），依文件順序不重複
    var nodes = document.querySelectorAll('main h2, main h3');
    for (var i = 0; i < nodes.length; i++) {
      var el = nodes[i];
      var txt = (el.textContent || '').trim();
      if (!txt) continue;
      if (!el.id) el.id = 'sec-' + i;
      items.push({ id: el.id, text: txt, level: el.tagName === 'H2' ? 1 : 2 });
    }
    if (items.length < 3) return;
    toc = document.createElement('nav');
    toc.className = 'ui-toc';
    toc.id = 'ui-toc';
    toc.setAttribute('aria-label', '篇內目錄');
    var h = '<div class="ui-toc-h">篇內目錄</div>';
    for (var j = 0; j < items.length; j++) {
      h += '<a class="lv' + items[j].level + '" href="#' + items[j].id + '">' +
           escU(items[j].text) + '</a>';
    }
    toc.innerHTML = h;
    document.body.appendChild(toc);
    tocBtn = document.createElement('button');
    tocBtn.type = 'button';
    tocBtn.className = 'ui-tocbtn';
    tocBtn.title = '篇內目錄';
    tocBtn.setAttribute('aria-label', '開合篇內目錄');
    tocBtn.setAttribute('aria-controls', 'ui-toc');
    tocBtn.setAttribute('aria-expanded', 'false');
    tocBtn.textContent = '☰';
    function toggleToc(force) {
      var open = typeof force === 'boolean' ? force : !toc.classList.contains('open');
      toc.classList.toggle('open', open);
      tocBtn.setAttribute('aria-expanded', open ? 'true' : 'false');
    }
    tocBtn.addEventListener('click', function () { toggleToc(); });
    // 手機版點章節連結後自動收合，避免目錄鋪滿全寬擋住內文
    toc.addEventListener('click', function (ev) {
      if (!ev.target.closest || !ev.target.closest('a')) return;
      if (window.matchMedia && window.matchMedia('(max-width: 900px)').matches) toggleToc(false);
    });
    function closeTocOutside(ev) {
      if (!toc.classList.contains('open')) return;
      if (toc.contains(ev.target) || tocBtn.contains(ev.target)) return;
      toggleToc(false);
    }
    document.addEventListener('keydown', function (ev) {
      if (ev.key === 'Escape' && toc.classList.contains('open')) {
        toggleToc(false);
        tocBtn.focus();
      }
    });
    document.addEventListener('click', closeTocOutside);
    document.body.appendChild(tocBtn);
  }
  function escU(s) {
    return s.replace(/[&<>"]/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c];
    });
  }

  // ── 鍵盤：j 下一篇 / k 上一篇 / t 目錄 ────────────────────
  function navByKey(dir) {
    var sel = dir > 0
      ? '.pager a[rel~="next"], .pager .next a, a.pager-next'
      : '.pager a[rel~="prev"], .pager .prev a, a.pager-prev';
    var a = document.querySelector(sel);
    if (!a) {
      var links = document.querySelectorAll('.pager a');
      for (var i = 0; i < links.length; i++) {
        var tx = links[i].textContent || '';
        if (dir > 0 && /下一/.test(tx)) { a = links[i]; break; }
        if (dir < 0 && /上一/.test(tx)) { a = links[i]; break; }
      }
    }
    if (a && a.href) { location.href = a.href; return true; }
    return false;
  }
  document.addEventListener('keydown', function (ev) {
    if (ev.ctrlKey || ev.metaKey || ev.altKey) return;
    var tag = (ev.target.tagName || '').toLowerCase();
    if (tag === 'input' || tag === 'textarea' || tag === 'select' || ev.target.isContentEditable) return;
    var k = ev.key;
    // 沒有 .pager 的頁面（首頁／搜尋／附錄等）不吞掉 j/k 按鍵
    if (k === 'j') { if (navByKey(1)) ev.preventDefault(); }
    else if (k === 'k') { if (navByKey(-1)) ev.preventDefault(); }
    else if (k === 't' && toc) { toc.classList.toggle('open'); ev.preventDefault(); }
  });


  // ── 頁面右上角的大下載鈕 ───────────────────────────────
  function addDownloadCta() {
    // 首頁與功能頁（下載／搜尋／附錄／提示詞）不插入重複或隱藏的下載 CTA
    if (document.body.classList.contains('page-home')) return;
    if (/(download|search|appendix|prompt)\.html?$/.test(location.pathname)) return;
    // 篇頁已由產生器放上「四顆直接下載鈕」（.pian-dl），不再插入舊的單一按鈕，
    // 避免同一頁出現兩個下載入口（線上與離線共用此 js，一併生效）。
    if (document.querySelector('.pian-dl')) return;
    if (document.body.classList.contains('page-kepan')) return;
    var h1 = document.querySelector('main h1');
    if (!h1) return;
    var a = document.createElement('a');
    a.className = 'ui-dl-inline';
    // 讀頁面頂部工具列的下載連結（site_assets.py 用 prefix 正確產生，如 hebian 頁是
    // ../download.html）。不可寫死 'download.html'：在子目錄頁會解析成
    // hebian/download.html → 404。線上與離線版共用此 js，一併修正。
    var topDl = document.querySelector('.tb-dl');
    a.href = topDl ? topDl.getAttribute('href') : 'download.html';
    a.textContent = '⬇ 下載 Word／PDF';
    a.title = '下載白話對照本（Word／PDF）';
    h1.parentNode.insertBefore(a, h1);
  }

  // ── 並排欄寬自動平衡（整頁實測高度，鎖在 34%~44%）──────────
  // 保留「整頁一條固定中線」：不逐段跳動；字級／視窗／顯隱／側欄變動才重算，捲動不重算。
  var COL_KEY = 'dsh-colratio';  // 'auto' | '35' | '38' | '40' | '50'

  function getColMode() {
    var v = 'auto';
    try { v = localStorage.getItem(COL_KEY) || 'auto'; } catch (e) {}
    return /^(auto|35|38|40|50)$/.test(v) ? v : 'auto';
  }
  function applyColRatio(leftPct) {
    root.style.setProperty('--col-l', leftPct + 'fr');
    root.style.setProperty('--col-r', (100 - leftPct) + 'fr');
  }
  function syncColSelect(mode, pct) {
    var sel = document.querySelector('[data-colratio-select]');
    if (!sel) return;
    sel.value = mode;
    var opt = sel.options[sel.selectedIndex];
    if (opt) opt.textContent = mode === 'auto'
      ? ('自動 ' + pct + ':' + (100 - pct)) : (pct + ':' + (100 - pct));
  }
  function computeAutoLeftPct() {
    if (!root.classList.contains('twocol')) return 38;
    var rows = [].slice.call(document.querySelectorAll('.pair')).filter(function (r) {
      if (r.classList.contains('diagram') || r.classList.contains('stack') ||
          r.classList.contains('ko') || r.classList.contains('missing') || !r.offsetParent) return false;
      var l = r.querySelector('.o, .o2'), rt = r.querySelector('.t');
      if (!l || !rt) return false;
      var lc = (l.textContent || '').trim().length;
      var rc = (rt.textContent || '').trim().length;
      var ratio = rc / Math.max(1, lc);
      return lc >= 25 && ratio >= 1.0 && ratio <= 3.5;
    });
    if (rows.length < 3) return 38;

    var main = document.querySelector('main') || document.querySelector('.content');
    var cs0 = getComputedStyle(rows[0]);
    var gap = parseFloat(cs0.columnGap) || 25.6;
    // 讀原文字級（非縮小後的白話字級），小一號檔差 1px 時上限放寬到 44%
    var fs = parseFloat(getComputedStyle(rows[0].querySelector('.o, .o2')).fontSize) || 19;
    // 實測 main 左右內距（html.twocol main 為各 1.4rem ≈ 44.8px，不再是舊的 28px）
    var mcs = main ? getComputedStyle(main) : null;
    var padX = mcs ? (parseFloat(mcs.paddingLeft) || 0) + (parseFloat(mcs.paddingRight) || 0) : 44.8;
    var usableW = (main ? main.getBoundingClientRect().width : 1180) - padX - gap;
    // 左欄至少 19 個中文字；極窄／大字時上限放寬到 46% 護住可讀下限
    var minPct = Math.min(46, Math.max(34, Math.ceil(19 * fs / Math.max(1, usableW) * 100)));
    var clamp = function (p) { return minPct > 44 ? minPct : Math.max(minPct, Math.min(44, p)); };

    // 均勻抽樣最多 40 段，維持長頁面流暢度
    var step = Math.max(1, Math.floor(rows.length / 40));
    var sample = rows.filter(function (_, i) { return i % step === 0; });
    var innerH = function (el) {
      var cs = getComputedStyle(el);
      return Math.max(0, el.getBoundingClientRect().height -
        parseFloat(cs.paddingTop) - parseFloat(cs.paddingBottom));
    };
    var p = 38;
    for (var it = 0; it < 2; it++) {
      applyColRatio(p);
      var sumL = 0, sumR = 0;
      for (var i = 0; i < sample.length; i++) {
        sumL += innerH(sample[i].querySelector('.o, .o2'));
        sumR += innerH(sample[i].querySelector('.t'));
      }
      if (!sumL || !sumR) break;
      var k = (sumR * (100 - p)) / (sumL * p);
      var next = clamp(Math.round(100 / (1 + k)));
      if (Math.abs(next - p) < 1) { p = next; break; }
      p = next;
    }
    return clamp(p);
  }
  function updateLayout() {
    // <1200px 時雙欄網格停用，不以單欄寬度重算並寫回 --col-l／--col-r
    if (window.innerWidth < 1200) return;
    var mode = getColMode();
    var pct = mode === 'auto' ? computeAutoLeftPct() : parseInt(mode, 10);
    applyColRatio(pct);
    syncColSelect(mode, pct);
  }
  var relayoutTimer = 0, lastW = window.innerWidth;
  function scheduleRelayout() {
    clearTimeout(relayoutTimer);
    relayoutTimer = setTimeout(function () { updateLayout(); }, 150);
  }
  window.addEventListener('resize', function () {
    if (Math.abs(window.innerWidth - lastW) > 80) {
      lastW = window.innerWidth;
      scheduleRelayout();
    }
  }, { passive: true });
  document.addEventListener('dsh:layoutchange', scheduleRelayout);
  window.DSHColRatio = {
    recalc: updateLayout,
    setMode: function (mode) {
      try { localStorage.setItem(COL_KEY, mode); } catch (e) {}
      updateLayout();
    }
  };

  // ── 科判貼附列實測高度（單一來源 --kp-bar-h，供 nav.js 錨點與 CSS scroll-margin 共用）──
  // 總表頁：.kp-tools + .kp-breadcrumb；篇頁嵌入科判：.kp-pagebar。
  // 皆以實際 sticky 高度為準，不猜折行；無貼附列時為 0。
  function syncKpToolsHeight() {
    var tools = document.querySelector('.kp-tools');
    var crumb = document.querySelector('.kp-breadcrumb');
    var pagebar = document.querySelector('.kp-pagebar');
    if (tools) {
      var th = tools.getBoundingClientRect().height;
      root.style.setProperty('--kp-tools-h', Math.ceil(th + 6) + 'px');
    }
    var barH = 0;
    if (tools && window.getComputedStyle(tools).position === 'sticky') {
      barH += tools.getBoundingClientRect().height;
      if (crumb && window.getComputedStyle(crumb).position === 'sticky')
        barH += crumb.getBoundingClientRect().height;
    } else if (pagebar && window.getComputedStyle(pagebar).position === 'sticky') {
      barH += pagebar.getBoundingClientRect().height;
    }
    root.style.setProperty('--kp-bar-h', Math.ceil(barH) + 'px');
  }

  // ── 目前篇名 + 回到頂端 ────────────────────────────────
  var secs = [], nowEl = null;
  function init() {
    secs = Array.prototype.slice.call(document.querySelectorAll('h2.sec'));
    var crumb = document.querySelector('.tb-crumb');
    if (crumb) {
      nowEl = document.createElement('span');
      nowEl.className = 'tb-now';
      nowEl.setAttribute('aria-live', 'polite');
      crumb.appendChild(nowEl);
    }
    // 篇頁只有一節：頂部列一開始就顯示篇名（卷目錄頁／首頁則留空）
    if (nowEl && secs.length === 1) nowEl.textContent = secs[0].textContent.trim();
    addDownloadCta();
    buildToc();
    updateLayout();
    syncKpToolsHeight();
    onScroll();
    updateBar();
    if (window.ResizeObserver) {
      var ro = new ResizeObserver(syncKpToolsHeight);
      var tools = document.querySelector('.kp-tools');
      var crumb = document.querySelector('.kp-breadcrumb');
      var pagebar = document.querySelector('.kp-pagebar');
      if (tools) ro.observe(tools);
      if (crumb) ro.observe(crumb);
      if (pagebar) ro.observe(pagebar);
    }
  }
  // 字型載入後再實測一次，避免首屏用回退字型算出偏差
  window.addEventListener('load', function () { updateLayout(); syncKpToolsHeight(); });
  window.addEventListener('resize', syncKpToolsHeight, { passive: true });

  var tick = false;
  function onScroll() {
    if (tick) return;
    tick = true;
    requestAnimationFrame(function () {
      tick = false;
      var y = window.scrollY || document.documentElement.scrollTop || 0;
      updateBar();
      if (nowEl) {
        // 「目前篇名」判定的門檻＝頂部列實際高度
        var base = 45;
        var bar = document.querySelector('.topbar');
        if (bar) base = bar.getBoundingClientRect().height;
        base += 30;
        var cur = '';
        for (var i = 0; i < secs.length; i++) {
          var r = secs[i].getBoundingClientRect();
          if (r.top <= base) cur = secs[i].textContent; else break;
        }
        if (!cur && secs.length === 1) cur = secs[0].textContent.trim();
        if (nowEl.textContent !== cur) nowEl.textContent = cur;
      }
    });
  }
  window.addEventListener('scroll', onScroll, { passive: true });

  // ── 段落錨點 § 已移除（浮動標記點不到、且會壓到版面）────────
  // 複製連結改由頂部列的「複製」按鈕（nav.js 綁定）提供。

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
  } else { init(); }
})();
