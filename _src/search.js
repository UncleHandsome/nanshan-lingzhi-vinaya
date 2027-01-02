/* 全站全文搜尋 v1：目錄捷徑、漸進載入、競態保護、特殊字元安全 */
(function () {
  'use strict';

  var input = document.getElementById('q');
  if (!input) return;

  var hitsEl = document.getElementById('hits');
  var quickEl = document.getElementById('quickhits');
  var countEl = document.getElementById('count');
  var statusEl = document.getElementById('searchstatus');
  var errorEl = document.getElementById('searcherror');
  var bookFilter = document.getElementById('bookfilter');
  var fieldFilter = document.getElementById('fieldfilter');
  var labelFilter = document.getElementById('labelfilter');
  var navTree = document.getElementById('navtree');
  var BOOKS = window.SEARCH_BOOKS || [];
  var loaded = {};
  var loading = {};
  var navData = null;
  var querySeq = 0;
  var currentQuery = '';
  var currentTerms = [];
  var activeIndex = -1;
  var timer = null;
  var navVersion = navTree ? (navTree.getAttribute('data-nav-version') || '11') : '11';

  // 比對／計分用的異體字與簡繁歸一（不改變顯示文字）：佛典常見異體混用不應漏檢
  var VAR_GROUPS = [['毗', '毘'], ['鉢', '盋'], ['磚', '甎', '塼'],
                    ['鼓', '皷'], ['穀', '糓'], ['踊', '踴'], ['麵', '麫'],
                    ['灰', '\u2f835'], ['虛', '虗'], ['罰', '罸'], ['往', '徃'],
                    ['煮', '煑'], ['羹', '羮'], ['舐', '䑛'], ['算', '筭'],
                    ['輒', '輙'], ['淫', '婬'], ['綿', '緜'], ['咒', '呪'],
                    ['豎', '竪'], ['斂', '歛']];
  // 常用簡→繁對照：讀者可能以簡體輸入，索引全文為繁體（每組兩字，空格分隔）
  var SIMP_STR = '钞鈔 记記 业業 义義 览覽 备備 编編 轻輕 处處 仪儀 坛壇 经經 论論 术術 ' +
    '问問 隐隱 显顯 释釋 萨薩 护護 归歸 摄攝 杂雜 众眾 说說 语語 请請 诵誦 课課 ' +
    '莲蓮 华華 严嚴 净淨 宝寶 钟鐘 斋齋 禅禪 滤濾 荡蕩 扫掃 执執 断斷 续續 纠糾 ' +
    '结結 缚縛 脱脫 离離 难難 师師 贤賢 圣聖 弥彌 礼禮 忏懺 愿願 过過 报報 应應 ' +
    '缘緣 注註 译譯 证證 据據 参參 录錄 汇匯 辑輯 页頁 节節 条條 项項 类類 别別 ' +
    '号號 码碼 标標 题題 对對 与與 无無 为為 来來 个個 这這 们們';
  var SIMP_GROUPS = [];
  var VAR_MAP = {};
  VAR_GROUPS.forEach(function (g) {
    g.forEach(function (c) { VAR_MAP[c] = g[0]; });
  });
  SIMP_STR.trim().split(/\s+/).forEach(function (pair) {
    if (pair.length !== 2 || pair.charAt(0) === pair.charAt(1)) return;
    var sc = pair.charAt(0), tc = pair.charAt(1);
    SIMP_GROUPS.push([tc, sc]);
    VAR_MAP[sc] = tc;
  });
  var ALL_GROUPS = VAR_GROUPS.concat(SIMP_GROUPS);
  var NORM_RE = new RegExp('[' + Object.keys(VAR_MAP).join('') + ']', 'g');
  var PUNCT_RE = /[\s，。、；：！？「」『』（）()【】〔〕〈〉《》·．.,;:!?\-—…'"“”‘’]/g;
  var LABEL_NAMES = {s: '疏文', j: '記文', c: '鈔文', lv: '律文',
                     z: '註文', x: '序文', jm: '羯磨文'};
  function norm(s) {
    return String(s || '').toLocaleLowerCase().replace(PUNCT_RE, '')
      .replace(NORM_RE, function (c) { return VAR_MAP[c] || c; });
  }
  // 顯示文字高亮時，把已歸一的字展開回所有異體／簡繁字形
  function variantPattern(term) {
    return String(term).split('').map(function (ch) {
      for (var i = 0; i < ALL_GROUPS.length; i++) {
        if (ALL_GROUPS[i].indexOf(ch) >= 0) return '[' + ALL_GROUPS[i].join('') + ']';
      }
      return escRe(ch);
    }).join('');
  }

  function esc(s) {
    return String(s || '').replace(/[&<>"']/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
    });
  }

  function escRe(s) {
    return String(s).replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
  }

  /* 索引 anchor 由 build_search_index.py 依實際頁面產生：
     pair-N（第 N 個 pair）或頁面原有 id（u…、合編 sN、篇名 pN）。
     一篇一頁後 v 是篇頁 stem（卷上__p3），vv 是卷顯示名。
     帶上 ?q=，著陸後 nav.js 才能在該段內標出關鍵字。 */
  function hitHref(x, q) {
    var url = x.bid + '/' + x.v + '.html';
    if (q) url += '?q=' + encodeURIComponent(q);
    return url + (x.i ? '#' + x.i : '');
  }

  function highlight(text, terms) {
    var t = String(text || '');
    if (!terms.length) return esc(t);
    // 依詞長降序：搜「戒 戒本」時先標較長詞，避免只標到「戒」
    var sorted = terms.slice().sort(function (a, b) { return b.length - a.length; });
    var re = new RegExp('(' + sorted.map(variantPattern).join('|') + ')', 'gi');
    var out = '', last = 0, m;
    while ((m = re.exec(t)) !== null) {
      out += esc(t.slice(last, m.index)) + '<mark>' + esc(m[0]) + '</mark>';
      last = m.index + m[0].length;
      if (m.index === re.lastIndex) re.lastIndex++;
    }
    return out + esc(t.slice(last));
  }

  function snippet(text, terms, length) {
    var t = String(text || '');
    if (!terms.length) return esc(t.slice(0, length));
    if (t.length <= length) return highlight(t, terms);
    var lower = norm(t), starts = [0];
    terms.forEach(function (term) {
      var needle = norm(term);
      if (!needle) return;
      var from = 0, i;
      while ((i = lower.indexOf(needle, from)) >= 0) {
        starts.push(Math.max(0, i - 30));
        from = i + needle.length;
      }
    });
    // 選能容納最多關鍵字的視窗；同分時取較早者，避免相隔兩詞時摘要只見第一詞
    var best = 0, bestScore = -1;
    starts.forEach(function (s) {
      s = Math.min(s, t.length - length);
      var win = lower.slice(s, s + length), sc = 0;
      terms.forEach(function (term) { if (win.indexOf(norm(term)) >= 0) sc++; });
      if (sc > bestScore || (sc === bestScore && s < best)) { bestScore = sc; best = s; }
    });
    var end = Math.min(t.length, best + length);
    return (best > 0 ? '…' : '') + highlight(t.slice(best, end), terms) + (end < t.length ? '…' : '');
  }

  // 索引條目 v 是篇頁 stem（URL 用），vv 是卷顯示名（比對／顯示用）
  function entryVol(entry) {
    return entry.vv || entry.v;
  }

  // 索引載入時就把歸一字串算好並快取，避免每次按鍵都重算三萬多筆
  function fields(entry) {
    if (entry._hay === undefined) {
      entry._no = norm(entry.o);
      entry._nt = norm(entry.t);
      entry._nv = norm(entryVol(entry));
      entry._hay = entry._no + '\n' + entry._nt + '\n' + entry._nv;
      entry._c = entry.c || '';
    }
    return entry;
  }

  function score(entry, terms, phrase) {
    var e = fields(entry), o = e._no, t = e._nt, v = e._nv;
    var s = 0;
    if (o.indexOf(phrase) === 0) s += 12;
    if (o.indexOf(phrase) >= 0) s += 7;
    if (t.indexOf(phrase) >= 0) s += 3;
    if (v.indexOf(phrase) >= 0) s += 5;
    terms.forEach(function (term) {
      if (o.indexOf(term) === 0) s += 4;
      else if (o.indexOf(term) >= 0) s += 2;
      if (t.indexOf(term) >= 0) s += 1;
      if (v.indexOf(term) >= 0) s += 1;
    });
    return s;
  }

  function matches(entry, terms) {
    var e = fields(entry);
    if (labelFilter && labelFilter.value && e._c !== labelFilter.value) return false;
    var field = fieldFilter ? fieldFilter.value : '';
    var hay = field === 'o' ? e._no : (field === 't' ? e._nt : e._hay);
    for (var i = 0; i < terms.length; i++) {
      if (hay.indexOf(terms[i]) < 0) return false;
    }
    return true;
  }

  /* 2026-11-30：行事鈔／資持記單書已移除，合編本就是主文，所有書一律納入；
     manifest 條目用 id，nav.json 條目用 out，兩邊都要認。 */
  function bookId(b) {
    return b.id || b.out || '';
  }

  function includeBook(b) {
    var id = bookId(b);
    if (bookFilter && bookFilter.value) return bookFilter.value === id;
    return true;
  }

  function loadBook(book) {
    if (loaded[book.id]) return Promise.resolve(loaded[book.id]);
    if (loading[book.id]) return loading[book.id];
    loading[book.id] = new Promise(function (resolve, reject) {
      var s = document.createElement('script');
      s.src = book.file;
      s.async = true;
      s.setAttribute('data-sidx', book.id);
      s.onload = function () {
        var data = window.SIDX && window.SIDX[book.id];
        if (!data) { reject(new Error('索引格式錯誤：' + book.title)); return; }
        (data.entries || []).forEach(fields);
        loaded[book.id] = data;
        resolve(data);
      };
      s.onerror = function () { reject(new Error('索引載入失敗：' + book.title)); };
      document.head.appendChild(s);
    });
    return loading[book.id];
  }

  function loadNav() {
    if (navData) return Promise.resolve(navData);
    // 內嵌資料優先（與 nav.js 同源）；離線版 file:// 下用此路徑，不需 patch。
    if (window.__NAV_DATA__) {
      navData = window.__NAV_DATA__;
      return Promise.resolve(navData);
    }
    return fetch('nav.json?v=' + navVersion, { cache: 'no-cache' })
      .then(function (r) { if (!r.ok) throw new Error('HTTP ' + r.status); return r.json(); })
      .then(function (d) { navData = d; return d; })
      .catch(function () { return null; });
  }

  function setUrl(q) {
    if (!history.replaceState) return;
    var base = location.pathname;
    // file:// 或沙箱環境呼叫 replaceState 會丟 SecurityError，不能讓它中斷搜尋
    try {
      history.replaceState(null, '', q ? base + '?q=' + encodeURIComponent(q) : base);
    } catch (e) {}
  }

  function getQuery() {
    try {
      return new URLSearchParams(location.search).get('q') || '';
    } catch (e) {
      var m = location.search.match(/[?&]q=([^&]*)/);
      if (!m) return '';
      try { return decodeURIComponent(m[1].replace(/\+/g, ' ')); }
      catch (err) { return ''; }
    }
  }

  function quickResults(q) {
    if (!navData || !q) return [];
    var out = [], needle = norm(q);
    (navData.books || []).forEach(function (book) {
      if (out.length >= 8) return;
      if (!includeBook(book)) return;   // 跟「限定書籍」一致
      // 新版 nav.json：books[].chapters = [[sid, label, stem], ...]
      var chs = book.chapters || [];
      if (chs.length) {
        if (norm(book.title).indexOf(needle) >= 0) {
          out.push({ bid: book.out, v: chs[0][2] || 'index', i: '',
                     title: book.title, kind: '書' });
        }
        chs.forEach(function (c) {
          if (out.length >= 8) return;
          if (norm(c[1]).indexOf(needle) >= 0) {
            out.push({ bid: book.out, v: c[2], i: '', title: c[1], kind: '篇' });
          }
        });
        return;
      }
      // 舊版 vols 格式（保留相容）
      if (norm(book.title).indexOf(needle) >= 0) {
        var first = (book.vols || [])[0];
        if (first) out.push({ bid: book.out, v: first.v, i: '', title: book.title, kind: '書' });
      }
      (book.vols || []).forEach(function (vol) {
        if (out.length >= 8) return;
        if (norm(vol.v).indexOf(needle) >= 0) {
          out.push({ bid: book.out, v: vol.v, i: '', title: book.title + '　' + vol.v, kind: '卷' });
        }
        (vol.secs || []).forEach(function (sec) {
          if (out.length >= 8) return;
          if (norm(sec[1]).indexOf(needle) >= 0) {
            out.push({ bid: book.out, v: (sec[2] || vol.v),
                       i: (sec[2] ? '' : sec[0]), title: sec[1], kind: '篇' });
          }
        });
      });
    });
    return out;
  }

  function renderQuick(q, terms) {
    if (!quickEl) return;
    var items = quickResults(q);
    if (!items.length) { quickEl.innerHTML = ''; quickEl.hidden = true; return; }
    var html = '<h2 class="quicktitle">篇目捷徑</h2><div class="quicklist">';
    items.forEach(function (x) {
      var href = hitHref(x, q);
      html += '<a class="quickhit" href="' + href + '"><span class="qkind">' + esc(x.kind) + '</span>' +
        '<span class="qtext">' + highlight(x.title, terms) + '</span></a>';
    });
    quickEl.innerHTML = html + '</div>';
    quickEl.hidden = false;
  }

  var lastRender = null;
  var RESULT_STEP = 100;

  function renderResults(results, q, terms, elapsed, failed, limit) {
    if (!hitsEl) return;
    var cap = limit || RESULT_STEP;
    lastRender = {results: results, q: q, terms: terms, cap: cap, elapsed: elapsed, failed: failed || 0};
    if (!results.length) {
      hitsEl.innerHTML = '<div class="empty">查無「' + esc(q) + '」。可試：' +
        '<a href="?q=羯磨">羯磨</a>、<a href="?q=波羅夷">波羅夷</a>、' +
        '<a href="?q=安居">安居</a>，或較短的關鍵字。</div>';
      if (countEl) countEl.textContent = '沒有結果';
      if (statusEl) statusEl.textContent = '沒有結果';
      return;
    }
    var total = results.length;
    results.sort(function (a, b) { return b.sc - a.sc || a.order - b.order; });
    var byBook = {};
    var byPage = {};
    results.forEach(function (r) {
      (byBook[r.bid] = byBook[r.bid] || []).push(r);
      var pg = r.bid + '|' + r.v;
      (byPage[pg] = byPage[pg] || []).push(r);
    });
    // 每書先分最多 cap 筆；未達 total 時以「顯示更多結果」明確補上，不再靜默截斷
    var perBook = (bookFilter && bookFilter.value) ? cap
      : Math.max(20, Math.floor(cap / Math.max(1, Object.keys(byBook).length)));
    var shown = 0;
    var frag = document.createDocumentFragment();
    BOOKS.forEach(function (book) {
      var arr = byBook[book.id];
      if (!arr || !arr.length) return;
      var h = document.createElement('h3');
      h.className = 'hitbook';
      h.textContent = book.title + '（' + arr.length + '）';
      frag.appendChild(h);
      arr.slice(0, perBook).forEach(function (x, idx) {
        var a = document.createElement('a');
        a.className = 'hit';
        a.href = hitHref(x, q);
        // 多關鍵字可能跨欄命中：逐詞檢查原文／白話／篇卷名，不再碰到第一詞就 break
        var fO = false, fT = false, fV = false;
        for (var ti = 0; ti < terms.length; ti++) {
          if (norm(x.o).indexOf(terms[ti]) >= 0) fO = true;
          if (norm(x.t).indexOf(terms[ti]) >= 0) fT = true;
          if (norm(x.vv || x.v).indexOf(terms[ti]) >= 0) fV = true;
        }
        var found = [];
        if (fO) found.push('原文命中');
        if (fT) found.push('白話命中');
        if (fV && !fO && !fT) found.push('篇卷名命中');
        var field = found.join('／');
        var label = x.c && LABEL_NAMES[x.c]
          ? '<span class="hitbadge">' + LABEL_NAMES[x.c] + '</span>' : '';
        // 同篇命中跳轉：指向同一書同一篇頁的下一筆命中錨點
        var pgList = byPage[x.bid + '|' + x.v] || [];
        var pos = pgList.indexOf(x);
        var next = pos >= 0 ? pgList[pos + 1] : null;
        var same = '';
        if (next) {
          same = '<span class="samepage">同篇另有 ' + (pgList.length - 1) + ' 筆命中 · ' +
            '<a href="' + esc(hitHref(next, q)) + '">下一筆 ↓</a></span>';
        }
        a.innerHTML = '<div class="meta">' + label + esc(x.vv || x.v) +
          (x.s ? '　·　' + esc(x.s) : '') +
          (x.n ? '　·　本篇第 ' + esc(x.n) + ' 段' : '') +
          (field ? '　·　' + field : '') +
          '　<span>跳到該段 →</span>' + same + '</div>' +
          '<div class="o">' + snippet(x.o, terms, 110) + '</div>' +
          '<div class="t">' + snippet(x.t, terms, 110) + '</div>';
        frag.appendChild(a);
        shown++;
      });
    });
    hitsEl.innerHTML = '';
    hitsEl.appendChild(frag);
    if (shown < total) {
      var more = document.createElement('button');
      more.type = 'button';
      more.className = 'hitmore';
      more.setAttribute('data-more', '');
      more.textContent = '顯示更多結果（尚有 ' + (total - shown) + ' 筆）';
      hitsEl.appendChild(more);
    }
    activeIndex = -1;
    var capTxt = shown < total ? '（已顯示 ' + shown + ' 筆）' : '';
    if (countEl) countEl.textContent = '找到 ' + total + ' 筆' + capTxt + '　·　' + elapsed + ' ms';
    if (statusEl) statusEl.textContent = '找到 ' + total + ' 筆結果';
    // 部分索引失敗也要給重試鈕，不能只靜默標在筆數旁
    if (failed > 0 && errorEl) {
      errorEl.hidden = false;
      errorEl.innerHTML = '<span>' + failed + ' 本書索引載入失敗。</span>'
        + '<button type="button" id="searchretry">重試</button>';
    }
  }

  function setActive(i) {
    var hs = hitsEl ? hitsEl.querySelectorAll('.hit') : [];
    if (!hs.length) return;
    if (activeIndex >= 0 && hs[activeIndex]) hs[activeIndex].classList.remove('active');
    activeIndex = (i + hs.length) % hs.length;
    hs[activeIndex].classList.add('active');
    hs[activeIndex].scrollIntoView({ block: 'nearest' });
  }

  function run(q) {
    q = String(q || '').trim();
    currentQuery = q;
    // 索引與比對一律走 norm()（小寫＋異體字歸一），查詢詞也必須同源歸一
    currentTerms = q ? q.split(/\s+/).filter(Boolean).map(norm) : [];
    var seq = ++querySeq;
    setUrl(q);
    if (errorEl) { errorEl.hidden = true; errorEl.innerHTML = ''; }
    if (!q) {
      if (hitsEl) hitsEl.innerHTML = '';
      if (quickEl) { quickEl.innerHTML = ''; quickEl.hidden = true; }
      if (countEl) countEl.textContent = '';
      if (statusEl) statusEl.textContent = '';
      return;
    }
    if (countEl) countEl.textContent = '搜尋中…';
    if (statusEl) statusEl.textContent = '搜尋中';
    if (hitsEl) hitsEl.innerHTML = '';
    loadNav().then(function () {
      if (seq !== querySeq) return;
      renderQuick(q, currentTerms);
    });
    var targets = BOOKS.filter(includeBook);
    if (!targets.length) {
      if (countEl) countEl.textContent = '沒有可搜尋的書籍';
      return;
    }
    var results = [];
    var failed = 0;
    var pending = targets.length;
    var started = Date.now();
    var order = 0;
    targets.forEach(function (book) {
      loadBook(book).then(function (data) {
        if (seq !== querySeq) return;
        (data.entries || []).forEach(function (e) {
          if (matches(e, currentTerms)) {
            results.push({
              bid: book.id, v: e.v, vv: e.vv || '', o: e.o, t: e.t,
              i: e.i || '', n: e.n || 0,
              s: e.s || '', sc: score(e, currentTerms, norm(q)), order: order++
            });
          }
        });
        pending--;
        if (pending === 0) {
          renderResults(results, q, currentTerms, Date.now() - started, failed);
        } else if (statusEl) {
          statusEl.textContent = '已載入 ' + (targets.length - pending) + ' / ' + targets.length + ' 本書';
        }
      }).catch(function () {
        if (seq !== querySeq) return;
        delete loading[book.id];
        failed++;
        pending--;
        if (pending === 0) {
          if (!results.length && failed === targets.length) {
            if (countEl) countEl.textContent = '索引載入失敗';
            if (statusEl) statusEl.textContent = '索引載入失敗';
            if (errorEl) {
              errorEl.hidden = false;
              errorEl.innerHTML = '<span>無法載入搜尋索引。</span><button type="button" id="searchretry">重試</button>';
            }
          } else {
            renderResults(results, q, currentTerms, Date.now() - started, failed);
          }
        }
      });
    });
  }

  function init() {
    if (!BOOKS.length) {
      if (countEl) countEl.textContent = '搜尋索引清單載入失敗。';
      return;
    }
    var initial = getQuery();
    if (initial) {
      input.value = initial;
      run(initial);
    } else {
      loadNav();
    }
    input.addEventListener('input', function () {
      clearTimeout(timer);
      timer = setTimeout(function () { run(input.value); }, 180);
    });
    input.addEventListener('keydown', function (e) {
      if (e.key === 'ArrowDown') { e.preventDefault(); setActive(activeIndex + 1); }
      else if (e.key === 'ArrowUp') { e.preventDefault(); setActive(activeIndex - 1); }
      else if (e.key === 'Enter') {
        // 180ms debounce 期間按 Enter：立刻改查目前輸入，不誤開前一次查詢的舊結果
        if (timer) {
          e.preventDefault();
          clearTimeout(timer); timer = null;
          run(input.value);
          return;
        }
        var a = hitsEl ? hitsEl.querySelector('.hit.active') : null;
        if (!a) a = hitsEl ? hitsEl.querySelector('.hit') : null;
        if (a) location.href = a.href;
      } else if (e.key === 'Escape') {
        input.value = '';
        run('');
        input.focus();
      }
    });
    if (bookFilter) bookFilter.addEventListener('change', function () { run(input.value); });
    if (fieldFilter) fieldFilter.addEventListener('change', function () { run(input.value); });
    if (labelFilter) labelFilter.addEventListener('change', function () { run(input.value); });
    if (hitsEl) hitsEl.addEventListener('click', function (e) {
      if (!e.target.closest || !e.target.closest('[data-more]') || !lastRender) return;
      lastRender.cap += RESULT_STEP;
      renderResults(lastRender.results, lastRender.q, lastRender.terms,
                    lastRender.elapsed, lastRender.failed, lastRender.cap);
    });
    if (errorEl) errorEl.addEventListener('click', function (e) {
      if (!e.target.closest || !e.target.closest('#searchretry')) return;
      loaded = {};
      loading = {};
      // 移除前幾次重試留下的 <script>，避免索引檔反覆附加與覆寫
      var oldScripts = document.querySelectorAll('script[data-sidx]');
      for (var i = 0; i < oldScripts.length; i++) oldScripts[i].remove();
      run(input.value);
    });
  }

  init();
})();
