# -*- coding: utf-8 -*-
"""docs/prompt.html：現行提示詞（公開純文字版）。

現行版（2026-12-23）三支提示詞：
  1. 翻譯：幫我翻成白話文 反覆確認直到沒有問題（第一遍，無現成譯文時用；
     流程見 _src/翻譯流程_20261223.md）。
  2. 審閱：檢查看看有沒有甚麼問題 反覆確認直到沒有問題為止 照下面格式輸出
     （第二遍；與 _src/mk_gepian_txt.py 的 PROMPT 同步，改版須三處同步）。
  3. 句級重編：SEG_PROMPT（原 mk_ju_rebuild_materials.P03，模組已刪，2026-12-23 自 git 歷史取回內嵌）。

舊版長提示詞（積木版、公開／完整校閱版、內部 JSONL 審閱版、名相辭典）已全部刪除，不再上站。
改任一提示詞：同步對應常數／產生器／流程文件後，重跑本腳本更新 docs/prompt.html，不得手改 HTML。
"""
import html
import io
import os

import site_assets as SA
# 句級重編提示詞原文（原出處 _src/mk_ju_rebuild_materials.py 的 P03；該模組已於 4ee51ec 刪除，
# 2026-12-23 自 git 歷史 4ee51ec^ 取回原文逐字內嵌，勿改字）
SEG_PROMPT = '''## 提示詞（把本檔整份交給 AI，照下面做）

任務：
1. 先看記文，依「記文所解釋的文意邊界」把每一筆鈔文切成段落（切點以記文換段、換義處為準；
   不要逐句硬切，也不要整筆不動）。每段給「原文段」與「對應白話段」（白話依同一切點切開，
   不可改字、不可增刪）。
2. 把鈔段與記文編成「單位（unit）」：每個 unit＝「連續的鈔段群＋連續的記文群」，
   照書序排列。1:1、m:1（多鈔段對一記）、1:m（一鈔段對多記）、m:n（多對多）都用同一個 unit 表示；
   不要用兩兩配對清單。
3. 鈔段代號用 `鈔<key>-<段號>`（如 `鈔114-1`、`鈔GAP02-1`），記文用 `P` 編號。

規則：
- unit 內兩邊都必須是連續區間、各自遞增；unit 之間順序也遞增；同一鈔段／P 只能出現一次。
- 不是每筆鈔文都有記文：篇名、目次、題名、科文等 `ji` 留空，`note` 說明（如「目次無記文」），不要硬配。
- 篇首「釋○篇」記文自成 unit（`chao` 空、`note` 寫「篇頭」）。
- 一段記文若整體解釋整筆鈔文，該筆鈔文就不切（該 key 只有一段）。
- 原文、白話都不可改字或增刪。

只輸出 JSON（勿加 code fence）：
{"scope":"...",
 "segs":{"114":[{"o":"原文段1","t":"白話段1"},{"o":"原文段2","t":"白話段2"}]},
 "units":[{"chao":["114-1","114-2"],"ji":["P207"],"note":""},
          {"chao":[],"ji":["P205"],"note":"篇頭"}]}'''

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOCS = os.path.join(B, 'docs')

TRANSLATE = '''幫我翻成白話文 反覆確認直到沒有問題 照下面格式輸出

## 代號

【白話】翻好的完整白話'''

REVIEW = '''檢查看看有沒有甚麼問題 反覆確認直到沒有問題為止 照下面格式輸出

## 代號

【原文】修正後的完整原文(無修正輸出"無修正")

【白話】修正後的完整白話(無修正輸出"無修正")'''

TOOLBAR_CSS = '''<style>
body.page-prompt .prompt-toolbar {
  position: sticky; top: var(--chrome-h); z-index: 85;
  display: flex; flex-wrap: wrap; align-items: center; gap: .7rem;
  margin: 0 0 1rem; padding: .6rem 0 .55rem;
  background: var(--bg); border-bottom: 1px solid var(--line);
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
      ta.value = text; ta.setAttribute('readonly', ''); ta.style.position = 'fixed';
      ta.style.opacity = '0'; ta.style.visibility = 'hidden';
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
<li><b>唯一來源</b>：原文與譯文只讀 <code>定稿/*.jsonl</code>；底本漢字座標以
<code>TXT_句讀校定/</code> 為準；網站 <code>docs/**/*.html</code> 只是輸出，禁止手改，一律由產生器重建。</li>
<li><b>翻譯（第一遍）</b>：把有句讀的原文做成材料（每段 <code>## 代號</code>＋<code>【原文】</code>／
<code>【白話】</code> 留空），整份接上「翻譯提示詞」交給 AI 翻譯；回覆另存，不直接改定稿。
操作細節見 <code>_src/翻譯流程_20261223.md</code>。</li>
<li><b>審閱（第二遍）</b>：已翻好的材料或回覆整份接上「審閱提示詞」（檢查看看有沒有甚麼問題……）
交給 AI 檢查修正：無修正照格式輸出「無修正」，有修正給出完整【原文】與【白話】。
此支與 <code>_src/mk_gepian_txt.py</code> 的 <code>PROMPT</code> 同步；流程見
<code>_src/審閱翻譯流程手冊_20261220.md</code>。</li>
<li><b>句級重編材料</b>：把「白話＋原文」與記文原文做成材料，請 AI 依「記文所解釋的文意邊界」
切分鈔文（不逐句硬切、也不整筆不動），並輸出 unit 模型 JSON：<code>segs</code>（每筆鈔文的原文段／白話段）
＋<code>units</code>（連續鈔段群×連續記文群；1:1、m:1、1:m、m:n 都用同一種表示；沒有記文的鈔文
<code>ji</code> 留空；篇首「釋○篇」記文自成 unit）。</li>
<li><b>套用回寫定稿</b>：一律用標準工具 <code>_src/apply_reply_all.py</code>：先 dry-run（errors 須為 0，
warnings「內容不同者」人工核對），再加 <code>--apply</code>（串接寫回定稿→底本同步→trim→重建→驗證）。
資持記無可靠底本，不同步。拆段／併段／改標籤等結構修正不得走回覆套用（見審閱手冊 §2.3）。</li>
<li><b>網站與出書重建</b>：<code>python -X utf8 _src/build_all.py</code>（預設只重出全部 PDF：守門→一般版／合編／影印版／合訂→QA，不動網站）；加 <code>--site</code> 才重建靜態網站（含打包 ZIP、離線版、下載頁），加 <code>--release</code> 才同步 GitHub Release（需 <code>GH_TOKEN</code> 環境變數），
任一步失敗即中止，不手改產出補洞。</li>
<li><b>驗收</b>：<code>_src/canonical_guard.py</code> 八書 0 錯、<code>_src/validate_site.py</code> errors 0
（SIZE 警告可忽略）；<code>source == raw</code>、未定位 0、重疊 0。</li>
<li><b>記錄與清理</b>：材料與結果放同一批次資料夾；收尾跑 <code>_src/cleanup_workspace.py</code>
（預設只列，<code>--apply</code> 才刪）；commit 只 stage 本次真正改的檔案，不 <code>git add -A</code>；
金鑰／Token 留本機、不入版控、不打包對外。</li>
</ol>'''


def build():
    body = [
        '<h1>提示詞</h1>',
        '<p class="byline">現行版（2026-12-23）：翻譯（第一遍）、審閱（第二遍，與審閱稿產生器同步）、句級重編，共三支。'
        '舊版長提示詞（共用核心／校閱積木、內部 JSONL 審閱版、名相辭典整理）已刪除，不再刊出。</p>',
        '<div class="prompt-toolbar" role="group" aria-label="複製提示詞">'
        '<button class="copy-btn" type="button" data-copy="translate">⧉ 複製翻譯提示詞</button>'
        '<button class="copy-btn" type="button" data-copy="review">⧉ 複製審閱提示詞</button>'
        '<button class="copy-btn" type="button" data-copy="seg">⧉ 複製句級重編提示詞</button>'
        '<span class="copy-msg" id="copyMsg" role="status" aria-live="polite"></span></div>',
        section('translate', '一、翻譯提示詞（第一遍）',
                '材料（有句讀原文，每段 <code>## 代號</code>＋<code>【原文】</code>／<code>【白話】</code> 留空）'
                '接在這句後面整份交給 AI；回覆另存，不直接改定稿。譯完再接審閱提示詞送第二遍。',
                '<pre class="prompt-box" id="p-translate">%s</pre>' % html.escape(TRANSLATE)),
        section('review', '二、審閱提示詞（第二遍）',
                '已翻好的材料或回覆整份接在這句後面交給 AI：檢查看看問題、反覆確認，照固定格式輸出'
                '（<code>## 代號</code>＋<code>【原文】</code>／<code>【白話】</code>，無修正輸出「無修正」）。'
                '與 <code>_src/mk_gepian_txt.py</code> 的 <code>PROMPT</code> 同步，改版須同步更新產生器與本頁。',
                '<pre class="prompt-box" id="p-review">%s</pre>' % html.escape(REVIEW)),
        section('seg', '三、句級重編提示詞（切鈔文＋句級對位）',
                '把已譯好的鈔文依記文文意邊界切段，並將 CBETA 記文配到鈔段；輸出 unit 模型 JSON。'
                '此檔可用「句級重編材料」整份執行。',
                '<pre class="prompt-box" id="p-seg">%s</pre>' % html.escape(SEG_PROMPT.strip())),
        section('flow', '四、現行流程（2026-12-23）',
                '從原典到網站、Word/PDF 的完整處理順序；資料一律以定稿 jsonl 為唯一來源，網站只由生成器重建。',
                FLOW_HTML),
        COPY_JS,
    ]
    out = SA.page('提示詞｜南山律典', '\n'.join(body), prefix='',
                  book_label='提示詞', book_short='提示詞',
                  body_class='page-prompt',
                  extra_head=TOOLBAR_CSS,
                  description='南山律典白話現行提示詞：翻譯、審閱、句級重編與操作流程，可整份複製。')
    io.open(os.path.join(DOCS, 'prompt.html'), 'w', encoding='utf-8', newline='\n').write(out)
    print('prompt.html')


if __name__ == '__main__':
    build()
