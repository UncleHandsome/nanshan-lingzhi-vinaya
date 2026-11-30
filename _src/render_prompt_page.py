# -*- coding: utf-8 -*-
"""docs/prompt.html：現行提示詞（公開純文字版）。

現行版（2026-11-30）三支提示詞：
  1. 翻譯：把材料（原文逐段 ## 代號）整份交給 AI 翻成白話。
  2. 審閱：檢查既有白話，依 JSONL 輸出修正結果（來源：校閱提示詞_內部版_JSONL.md）。
  3. 句級重編：依記文文意邊界切鈔文＋配鈔記對位（mk_ju_rebuild_materials.P03）。

舊版長提示詞（共用核心／校閱／翻譯積木）已停用，不再上站。
"""
import html
import io
import os

import site_assets as SA
import mk_ju_rebuild_materials as RB

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOCS = os.path.join(B, 'docs')

TRANSLATE = '翻成白話文　沒把握的地方去查母本經律與南山宗疏記'
REVIEW = io.open(os.path.join(B, '校閱提示詞_內部版_JSONL.md'), encoding='utf-8').read().strip()

TOOLBAR_CSS = '''<style>
body.page-prompt .prompt-toolbar {
  position: sticky; top: var(--chrome-h); z-index: 85;
  display: flex; flex-wrap: wrap; align-items: center; gap: .7rem;
  margin: 0 0 1rem; padding: .6rem 0 .55rem;
  background: var(--bg);
  border-bottom: 1px solid var(--line);
}
body.page-prompt .prompt-toolbar .copy-btn { font-size: 14.5px; }
body.page-prompt .prompt-toolbar .copy-msg { font-size: 13px; color: var(--fg2); }
body.page-prompt .prompt-wrap { margin: 0 0 2.2rem; }
body.page-prompt .prompt-wrap h2 { margin-bottom: .35rem; }
body.page-prompt .prompt-box { white-space: pre-wrap; }
</style>'''

COPY_JS = '''<script>
(function () {
  var msg = document.getElementById('copyMsg');
  var JOBS = {
    translate: { label: '翻譯提示詞', id: 'p-translate' },
    review: { label: '審閱提示詞', id: 'p-review' },
    seg: { label: '句級重編提示詞', id: 'p-seg' }
  };
  function flash(text) {
    if (!msg) return;
    msg.textContent = text;
    setTimeout(function () { msg.textContent = ''; }, 2400);
  }
  function done(ok, label) {
    flash(ok ? ('已複製「' + label + '」') : '複製失敗，請手動全選複製');
  }
  function fallback(text, label) {
    try {
      var ta = document.createElement('textarea');
      ta.value = text; ta.setAttribute('readonly', '');
      ta.style.position = 'fixed'; ta.style.opacity = '0';
      document.body.appendChild(ta); ta.select();
      var ok = document.execCommand('copy');
      document.body.removeChild(ta); done(ok, label);
    } catch (e) { done(false, label); }
  }
  document.querySelectorAll('.prompt-toolbar .copy-btn').forEach(function (btn) {
    btn.addEventListener('click', function () {
      var job = JOBS[btn.getAttribute('data-copy')];
      if (!job) return;
      var el = document.getElementById(job.id);
      var text = el ? el.textContent.trim() : '';
      if (!text) return;
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(text).then(function () { done(true, job.label); },
                                                 function () { fallback(text, job.label); });
      } else { fallback(text, job.label); }
    });
  });
})();
</script>'''


def section(anchor, title, desc, inner):
    return ('<section class="prompt-wrap" id="%s">'
            '<h2>%s</h2><p class="byline">%s</p>%s</section>' %
            (anchor, title, desc, inner))


FLOW_HTML = '''<ol class="flow-list">
<li><b>唯一來源</b>：原文與譯文只讀 <code>定稿/*.jsonl</code>；鈔文用舊版切分（<code>xingshichao.jsonl</code> 的
<code>segments</code>），記文用 CBETA 段落單位（<code>zhichi_cbeta.jsonl</code>），鈔↔記對位讀
<code>對位結果_20261125/pairs_v2_index.json</code>。網站 <code>docs/**/*.html</code> 只是輸出，禁止手改。</li>
<li><b>翻譯材料</b>：依對位或整篇，把原文＋提示詞做成材料（每段 <code>## 鈔N</code>／<code>## Pxxx</code>，
鈔文在前、記文在後），整份交給 AI 翻譯；回覆存檔（<code>xz*.txt</code>）。</li>
<li><b>審閱</b>：把回覆的每段【原文】＋【現行白話】接上審閱提示詞交 AI，依 JSONL 收回
<code>fixed</code>／<code>uncertain</code>；<code>fixed</code> 依 <code>key</code> 寫回定稿候選，
<code>uncertain</code> 進人工清單（<code>*_合併定稿候選.jsonl</code>）。</li>
<li><b>句級重編材料</b>：把「新白話＋原文」與記文原文做成材料，請 AI 依「記文所解釋的文意邊界」
切分鈔文（不逐句硬切、也不整筆不動），並輸出 unit 模型 JSON：<code>segs</code>（每筆鈔文的原文段／白話段）
＋<code>units</code>（連續鈔段群×連續記文群；1:1、m:1、1:m、m:n 都用同一種表示；沒有記文的鈔文
<code>ji</code> 留空；篇首「釋○篇」記文自成 unit）。</li>
<li><b>套用</b>：把 <code>segs</code> 寫回鈔文 <code>segments</code>（原文＋白話），依 <code>units</code> 重配段級對位
（<code>chao2ji</code>／<code>ji2chao</code>），記文用 CBETA 單位置換舊 row；每次套用前先備份。套用腳本：
<code>_src/apply_s0_units.py</code>（同類流程可參照）。</li>
<li><b>網站重建（固定順序）</b>：<code>render_canonical_cb.py --book xingshichao --apply</code> →
<code>render_zhichi.py --nav</code> 再 <code>--apply</code> → <code>site_hebian2.py</code> →
<code>split_by_section.py hebian zhichi xingshichao</code> → <code>build_search_index.py</code> →
<code>render_static.py</code> → <code>validate_site.py</code>。驗收必須 <b>errors 0</b>；若 pairs／search 條數因切段改變，
同步更新 <code>validate_site.py</code> 的 EXPECT 常數並註明原因。</li>
<li><b>出書</b>：<code>export_hebian_books.py --vol 卷上之一</code>（單欄＋雙欄 DOCX／PDF）；
需要單篇 Word 時加 <code>--page 卷上之一__pN --label …</code>；產物放
<code>白話對照本_標楷_{單欄,雙欄}_{DOCX,PDF}/</code>。</li>
<li><b>Release</b>：用 <code>_src/gh_release.py --upload-release &lt;tag&gt; --file …</code>（token 讀
<code>.gh_token</code>，勿外印），同檔名刪舊上傳新，再回查大小。</li>
<li><b>記錄與清理</b>：材料與結果放同一資料夾；用畢的階段材料標作廢或移入
<code>三大部_ARCHIVE_*</code>；commit 只 add 本次真正改的檔案，不 <code>git add -A</code>，備份檔不進版控。</li>
</ol>'''


def build():
    body = [
        '<h1>提示詞</h1>',
        '<p class="byline">現行版（2026-11-30）：翻譯一句、審閱一支（JSONL 輸出）、句級重編一支。'
        '舊版長提示詞（共用核心、校閱、翻譯積木）已停用，不再刊出。</p>',
        '<div class="prompt-toolbar" role="group" aria-label="複製提示詞">'
        '<button class="copy-btn" type="button" data-copy="translate">⧉ 複製翻譯提示詞</button>'
        '<button class="copy-btn" type="button" data-copy="review">⧉ 複製審閱提示詞</button>'
        '<button class="copy-btn" type="button" data-copy="seg">⧉ 複製句級重編提示詞</button>'
        '<span class="copy-msg" id="copyMsg" role="status" aria-live="polite"></span></div>',
        section('translate', '一、翻譯提示詞',
                '材料（原文，每段 <code>## 代號</code>）接在這句後面整份交給 AI；回覆另存，不直接改定稿。',
                '<pre class="prompt-box" id="p-translate">%s</pre>' % html.escape(TRANSLATE)),
        section('review', '二、審閱提示詞（新版）',
                '檢查已翻好的白話：抓錯譯、漏譯、誤斷、錯誤夾註，並把生硬晦澀處改順；'
                '依 JSONL 輸出（<code>status</code> ok／fixed／uncertain＋<code>glossary</code>）。'
                '每段附【原文】＋【現行白話】，接在本提示詞後面整份交給 AI。',
                '<pre class="prompt-box" id="p-review">%s</pre>' % html.escape(REVIEW)),
        section('seg', '三、句級重編提示詞（切鈔文＋句級對位）',
                '把已譯好的鈔文依記文文意邊界切段，並將 CBETA 記文配到鈔段；輸出 unit 模型 JSON。'
                '此檔可用「句級重編材料」整份執行。',
                '<pre class="prompt-box" id="p-seg">%s</pre>' % html.escape(RB.P03.strip())),
        section('flow', '四、現行流程（2026-11-30）',
                '從原典到網站、Word/PDF 的完整處理順序；資料一律以定稿 jsonl 為唯一來源，網站只由生成器重建。',
                FLOW_HTML),
        COPY_JS,
    ]
    out = SA.page('提示詞｜南山律典', '\n'.join(body), prefix='',
                  book_label='提示詞', book_short='提示詞',
                  body_class='page-prompt',
                  extra_head=TOOLBAR_CSS,
                  description='南山律典白話現行提示詞：翻譯、審閱、句級重編三支，可整份複製。')
    io.open(os.path.join(DOCS, 'prompt.html'), 'w', encoding='utf-8', newline='\n').write(out)
    print('prompt.html')


if __name__ == '__main__':
    build()
