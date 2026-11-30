# -*- coding: utf-8 -*-
"""docs/prompt.html：校閱／翻譯提示詞（公開純文字版）。

兩版共用同一核心，網站只列一次：共用核心一次＋各版「任務開頭／輸出格式」。
上方複製鈕會自動把整份組好（開頭＋核心＋輸出格式），直接貼上即可用。
網站只放純文字版；含 JSONL 的內部批次版不上站。
"""
import html
import io
import os

import prompt_modules as M
import site_assets as SA
import mk_ju_rebuild_materials as RB

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOCS = os.path.join(B, 'docs')
SRC = os.path.join(B, '_src')

REVIEW_OUT = M.OUT_REVIEW_HEAD + '\n' + M.OUT_REVIEW_PLAIN
TRANSLATE_OUT = M.OUT_TRANSLATE_HEAD + '\n' + M.OUT_TRANSLATE_PLAIN


def assemble(open_part, out_part):
    return open_part + '\n\n' + M.CORE + '\n\n' + out_part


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
body.page-prompt .prompt-sub { margin: .2rem 0 1.1rem; }
body.page-prompt .prompt-sub h3 { font-size: .95rem; color: var(--fg2); margin: 0 0 .3rem; }
</style>'''

COPY_JS = '''<script>
(function () {
  var msg = document.getElementById('copyMsg');
  var JOBS = {
    shared: { label: '共用核心', ids: ['p-core'] },
    review: { label: '校閱提示詞', ids: ['p-ro', 'p-core', 'p-rf'] },
    translate: { label: '翻譯提示詞', ids: ['p-to', 'p-core', 'p-tf'] }
  };
  // 校閱／翻譯的實際順序是「開頭 → 共用核心 → 輸出格式」
  function flash(text) {
    if (!msg) return;
    msg.textContent = text;
    setTimeout(function () { msg.textContent = ''; }, 2400);
  }
  function done(ok, label) {
    flash(ok ? ('已複製「' + label + '」') : '複製失敗，請手動全選複製');
  }
  function buildText(job) {
    return job.ids.map(function (id) {
      var el = document.getElementById(id);
      return el ? el.textContent.trim() : '';
    }).filter(Boolean).join('\\n\\n');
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
      var text = buildText(job);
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
<li><b>校閱材料</b>：把翻譯回覆前接校閱提示詞（審核校閱、把備註併回各段、必要考證留補註），
再交 AI 校閱；回覆與原回覆合併成定稿候選（<code>*_合併定稿候選.jsonl</code>）。</li>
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



def sub_block(title, pre_id, text):
    return ('<div class="prompt-sub"><h3>%s</h3>'
            '<pre class="prompt-box" id="%s">%s</pre></div>' %
            (title, pre_id, html.escape(text)))


def build():
    rv = io.open(os.path.join(SRC, 'review_prompt_public.md'), encoding='utf-8').read().strip()
    tv = io.open(os.path.join(SRC, 'translate_prompt_public.md'), encoding='utf-8').read().strip()
    # 網頁組裝結果必須與實際檔案完全相同
    assert assemble(M.OPEN_REVIEW, REVIEW_OUT).strip() == rv
    assert assemble(M.OPEN_TRANSLATE, TRANSLATE_OUT).strip() == tv

    body = [
        '<h1>提示詞</h1>',
        '<p class="byline">校閱與翻譯共用同一核心，只差任務開頭與輸出格式。下面共用核心只列一次，'
        '各版只列差異；上方的複製鈕會自動把整份組好（開頭 → 共用核心 → 輸出格式），直接貼上就能用。'
        '網站只放公開純文字版，含 JSONL 的內部批次版不上站。</p>',
        '<div class="prompt-toolbar" role="group" aria-label="複製提示詞">'
        '<button class="copy-btn" type="button" data-copy="shared">⧉ 複製共用核心</button>'
        '<button class="copy-btn" type="button" data-copy="review">⧉ 複製校閱提示詞</button>'
        '<button class="copy-btn" type="button" data-copy="translate">⧉ 複製翻譯提示詞</button>'
        '<span class="copy-msg" id="copyMsg" role="status" aria-live="polite"></span></div>',
        section('shared', '一、共用核心（兩版完全相同）',
                '體裁與檢索原則、共同標準與體例。校閱與翻譯都用這一段；日後調整標準只要改這裡。',
                '<pre class="prompt-box" id="p-core">%s</pre>' % html.escape(M.CORE)),
        section('review', '二、校閱提示詞（＝共用核心＋以下兩段）',
                '檢查既有白話：抓錯譯、漏譯、不當增譯與錯誤括註，提出修正或標記「存疑待查」。',
                sub_block('任務開頭', 'p-ro', M.OPEN_REVIEW)
                + sub_block('輸出格式', 'p-rf', REVIEW_OUT)),
        section('translate', '三、翻譯提示詞（＝共用核心＋以下兩段）',
                '原文直接翻成白話：附考據說明、語言覆核與定稿譯文。',
                sub_block('任務開頭', 'p-to', M.OPEN_TRANSLATE)
                + sub_block('輸出格式', 'p-tf', TRANSLATE_OUT)),
        '<p class="byline">兩份提示詞由同一組積木組裝（任務開頭＋共用核心＋輸出格式）；'
        '改共用核心，校閱與翻譯同步生效。</p>',
        section('flow', '四、現行流程（2026-11-30）',
                '從原典到網站、Word/PDF 的完整處理順序；資料一律以定稿 jsonl 為唯一來源，網站只由生成器重建。',
                FLOW_HTML),
        section('seg', '五、句級重編提示詞（切鈔文＋句級對位）',
                '把已譯好的鈔文依記文文意邊界切段，並將 CBETA 記文配到鈔段；輸出 unit 模型 JSON。'
                '此檔可用「卷首～第30篇 句級重編材料」整份執行。',
                '<pre class="prompt-box" id="p-seg">%s</pre>' % html.escape(RB.P03.strip())),
        COPY_JS,
    ]
    out = SA.page('提示詞｜南山律典', '\n'.join(body), prefix='',
                  book_label='提示詞', book_short='提示詞',
                  body_class='page-prompt',
                  extra_head=TOOLBAR_CSS,
                  description='南山律典白話提示詞：共用核心只列一次，校閱與翻譯兩份可整份複製。')
    io.open(os.path.join(DOCS, 'prompt.html'), 'w', encoding='utf-8', newline='\n').write(out)
    print('prompt.html')


if __name__ == '__main__':
    build()
