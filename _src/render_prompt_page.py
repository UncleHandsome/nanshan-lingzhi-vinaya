# -*- coding: utf-8 -*-
"""docs/prompt.html：校閱（審閱）／翻譯提示詞（公開純文字版）。

兩版共用同一核心（_src/prompt_modules.py）；網站只放公開純文字版，
含 JSONL 的內部批次版不上站。複製鈕固定在頁面頂部，整份複製。
"""
import html
import io
import os

import site_assets as SA

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOCS = os.path.join(B, 'docs')
SRC = os.path.join(B, '_src')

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
</style>'''

COPY_JS = '''<script>
(function () {
  var msg = document.getElementById('copyMsg');
  function flash(text) {
    if (!msg) return;
    msg.textContent = text;
    setTimeout(function () { msg.textContent = ''; }, 2400);
  }
  function done(ok, label) {
    flash(ok ? ('已複製「' + label + '」整份提示詞' ) : '複製失敗，請手動全選複製');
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
      var pre = document.getElementById(btn.getAttribute('data-target'));
      if (!pre) return;
      var text = pre.textContent;
      var label = btn.getAttribute('data-label') || '提示詞';
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(text).then(function () { done(true, label); },
                                                 function () { fallback(text, label); });
      } else { fallback(text, label); }
    });
  });
})();
</script>'''


def section(anchor, title, desc, pre_id, text):
    return ('<section class="prompt-wrap" id="%s">'
            '<h2>%s</h2><p class="byline">%s</p>'
            '<pre class="prompt-box" id="%s">%s</pre></section>' %
            (anchor, title, desc, pre_id, html.escape(text)))


def build():
    rv = io.open(os.path.join(SRC, 'review_prompt_public.md'), encoding='utf-8').read().strip()
    tv = io.open(os.path.join(SRC, 'translate_prompt_public.md'), encoding='utf-8').read().strip()

    body = [
        '<h1>提示詞</h1>',
        '<p class="byline">「校閱」與「翻譯」兩份提示詞共用同一核心（體裁與檢索原則、共同標準與體例），'
        '只差任務開頭與輸出格式。用下面的按鈕整份複製即可；網站只放公開純文字版，'
        '含 JSONL 的內部批次版不上站。</p>',
        '<div class="prompt-toolbar" role="group" aria-label="複製提示詞">'
        '<button class="copy-btn" type="button" data-target="review-box" '
        'data-label="校閱提示詞">⧉ 複製校閱提示詞</button>'
        '<button class="copy-btn" type="button" data-target="translate-box" '
        'data-label="翻譯提示詞">⧉ 複製翻譯提示詞</button>'
        '<span class="copy-msg" id="copyMsg" role="status" aria-live="polite"></span></div>',
        section('review', '一、校閱提示詞',
                '檢查既有白話：抓錯譯、漏譯、不當增譯與錯誤括註，提出修正或標記「存疑待查」。',
                'review-box', rv),
        section('translate', '二、翻譯提示詞',
                '原文直接翻成白話：附考據說明、語言覆核與定稿譯文。',
                'translate-box', tv),
        '<p class="byline">兩份提示詞由同一組積木組裝；日後調整標準只要改共用核心，兩份同步生效。</p>',
        COPY_JS,
    ]
    out = SA.page('提示詞｜南山律典', '\n'.join(body), prefix='',
                  book_label='提示詞', book_short='提示詞',
                  body_class='page-prompt',
                  extra_head=TOOLBAR_CSS,
                  description='南山律典白話提示詞：校閱與翻譯兩份，共用同一核心，可整份複製。')
    io.open(os.path.join(DOCS, 'prompt.html'), 'w', encoding='utf-8', newline='\n').write(out)
    print('prompt.html')


if __name__ == '__main__':
    build()
