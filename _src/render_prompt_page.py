# -*- coding: utf-8 -*-
"""docs/prompt.html：校閱／翻譯提示詞（共用主體只列一次，附差異區與複製鈕）。

網站只放公開純文字版；內部 JSONL 版不上站。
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
  document.querySelectorAll('.prompt-wrap').forEach(function (box) {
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
        navigator.clipboard.writeText(text).then(function () { done(true); }, fallback);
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


def split_prompt(text):
    i = text.find('【體裁與檢索原則】')
    j = text.find('【輸出格式】')
    return text[:i].strip(), text[i:j].strip(), text[j:].strip()


def block(anchor, title, desc, text, copy_label):
    return ('<section class="prompt-wrap" id="%s">'
            '<h2>%s</h2><p class="byline">%s</p>'
            '<div class="prompt-actions">'
            '<button class="copy-btn" type="button">⧉ %s</button>'
            '<span class="copy-msg" role="status" aria-live="polite"></span></div>'
            '<pre class="prompt-box">%s</pre></section>' %
            (anchor, title, desc, copy_label, html.escape(text)))


def build():
    rv = io.open(os.path.join(SRC, 'review_prompt_public.md'), encoding='utf-8').read()
    tv = io.open(os.path.join(SRC, 'translate_prompt_public.md'), encoding='utf-8').read()
    r_open, r_core, r_end = split_prompt(rv)
    t_open, t_core, t_end = split_prompt(tv)

    body = [
        '<h1>校閱／翻譯提示詞</h1>',
        '<p class="byline">兩版約 85% 相同：共用主體只列一次，下面再列各自的開頭與輸出格式差異。'
        '網站只放公開純文字版；JSONL 版不上站。</p>',
        '<p class="prompt-nav"><a href="#shared">共用主體</a> · '
        '<a href="#review">校閱差異</a> · <a href="#translate">翻譯差異</a></p>',
        block('shared', '一、共用主體（兩版相同）',
              '校閱與翻譯都使用同一個核心規範；貼提示詞時先貼這段。', t_core, '複製共用主體'),
        block('review', '二、校閱版：開頭＋輸出格式差異',
              '把這段接在共用主體前面與後面，即為完整的校閱提示詞。',
              r_open + '\n\n' + r_end, '複製校閱差異'),
        block('translate', '三、翻譯版：開頭＋輸出格式差異',
              '把這段接在共用主體前面與後面，即為完整的翻譯提示詞。',
              t_open + '\n\n' + t_end, '複製翻譯差異'),
        COPY_JS,
    ]
    out = SA.page('校閱／翻譯提示詞｜南山律典', '\n'.join(body), prefix='',
                  book_label='提示詞', book_short='提示詞',
                  body_class='page-prompt',
                  description='南山律典白話提示詞：共用主體、校閱差異、翻譯差異，可分別複製。')
    io.open(os.path.join(DOCS, 'prompt.html'), 'w', encoding='utf-8', newline='\n').write(out)
    print('prompt.html')


if __name__ == '__main__':
    build()
