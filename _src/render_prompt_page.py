# -*- coding: utf-8 -*-
"""docs/prompt.html：校閱提示詞＋翻譯提示詞（皆有複製鈕）。

網站只放公開純文字版：
  _src/review_prompt_public.md
  _src/translate_prompt_public.md
內部 JSONL 版（review_prompt_universal.md／translate_prompt_universal.md）不上網站。
"""
import html
import io
import os

import site_assets as SA

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOCS = os.path.join(B, 'docs')
SRC = os.path.join(B, '_src')

COPY_JS = '''<script>
(function () {
  var boxes = document.querySelectorAll('.prompt-wrap');
  boxes.forEach(function (box) {
    var btn = box.querySelector('.copy-btn');
    var pre = box.querySelector('.prompt-box');
    var msg = box.querySelector('.copy-msg');
    if (!btn || !pre) return;
    function done(ok) {
      if (msg) { msg.textContent = ok ? '已複製到剪貼簿' : '複製失敗，請手動全選複製'; }
      setTimeout(function () { if (msg) msg.textContent = ''; }, 2200);
    }
    btn.addEventListener('click', function () {
      var text = pre.textContent;
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(text).then(function () { done(true); }, function () { fallback(); });
      } else { fallback(); }
      function fallback() {
        try {
          var ta = document.createElement('textarea');
          ta.value = text; ta.setAttribute('readonly', '');
          ta.style.position = 'fixed'; ta.style.opacity = '0';
          document.body.appendChild(ta); ta.select();
          var ok = document.execCommand('copy');
          document.body.removeChild(ta); done(ok);
        } catch (e) { done(false); }
      }
    });
  });
})();
</script>'''


def section(anchor, title, desc, path):
    text = io.open(path, encoding='utf-8').read().rstrip('\n') + '\n'
    return ('<section class="prompt-wrap" id="%s">'
            '<h2>%s</h2><p class="byline">%s</p>'
            '<div class="prompt-actions">'
            '<button class="copy-btn" type="button">⧉ 複製%s</button>'
            '<span class="copy-msg" role="status" aria-live="polite"></span></div>'
            '<pre class="prompt-box">%s</pre></section>' %
            (anchor, html.escape(title), html.escape(desc), html.escape(title), html.escape(text)))


def build():
    body = [
        '<h1>提示詞</h1>',
        '<p class="byline">公開純文字版；可整份複製給 AI 或他人使用。內部 JSONL 輸出格式版不上網站。</p>',
        '<p class="prompt-nav"><a href="#review">校閱提示詞</a> · '
        '<a href="#translate">翻譯提示詞</a></p>',
        section('review', '校閱提示詞', '檢查已譯白話、提出修正與「存疑待查」；材料格式為每段 '
                '## 書名／代號＋原文＋白話。', os.path.join(SRC, 'review_prompt_public.md')),
        section('translate', '翻譯提示詞', '把原文直接翻成白話；材料格式為每段 '
                '## 書名／代號＋原文。', os.path.join(SRC, 'translate_prompt_public.md')),
        COPY_JS,
    ]
    out = SA.page('提示詞｜南山律典', '\n'.join(body), prefix='',
                  book_label='提示詞', book_short='提示詞',
                  body_class='page-prompt',
                  description='南山律典白話提示詞：校閱提示詞與翻譯提示詞，可查看與複製。')
    io.open(os.path.join(DOCS, 'prompt.html'), 'w', encoding='utf-8', newline='\n').write(out)
    print('prompt.html')


if __name__ == '__main__':
    build()
