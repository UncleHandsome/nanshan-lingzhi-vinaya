# -*- coding: utf-8 -*-
"""由 prompt_modules.py 的積木組裝四份提示詞成品（共用核心 100% 相同）。

  OPEN_REVIEW    ＋ CORE ＋ OUT_REVIEW_HEAD    ＋ JSONL／純文字結尾 → review_prompt_universal.md／review_prompt_public.md
  OPEN_TRANSLATE ＋ CORE ＋ OUT_TRANSLATE_HEAD ＋ JSONL／純文字結尾 → translate_prompt_universal.md／translate_prompt_public.md

用法：python -X utf8 _src/build_prompts.py
"""
import io
import os

import prompt_modules as M

SRC = os.path.dirname(os.path.abspath(__file__))


def assemble(open_part, head, tail):
    return '\n\n'.join([open_part, M.CORE, head]) + '\n' + tail + '\n'


def main():
    review_jsonl = assemble(M.OPEN_REVIEW, M.OUT_REVIEW_HEAD, M.OUT_REVIEW_JSONL)
    review_plain = assemble(M.OPEN_REVIEW, M.OUT_REVIEW_HEAD, M.OUT_REVIEW_PLAIN)
    translate_jsonl = assemble(M.OPEN_TRANSLATE, M.OUT_TRANSLATE_HEAD, M.OUT_TRANSLATE_JSONL)
    translate_plain = assemble(M.OPEN_TRANSLATE, M.OUT_TRANSLATE_HEAD, M.OUT_TRANSLATE_PLAIN)

    # 檢查：前兩塊（開頭＋共用核心）在四份成品中完全一致；只有（三）分岔。
    assert M.CORE in review_jsonl and M.CORE in review_plain
    assert M.CORE in translate_jsonl and M.CORE in translate_plain
    assert review_jsonl.startswith(M.OPEN_REVIEW + '\n\n' + M.CORE)
    assert review_plain.startswith(M.OPEN_REVIEW + '\n\n' + M.CORE)
    assert translate_jsonl.startswith(M.OPEN_TRANSLATE + '\n\n' + M.CORE)
    assert translate_plain.startswith(M.OPEN_TRANSLATE + '\n\n' + M.CORE)

    files = [
        ('review_prompt_universal.md', review_jsonl),
        ('review_prompt_public.md', review_plain),
        ('translate_prompt_universal.md', translate_jsonl),
        ('translate_prompt_public.md', translate_plain),
    ]
    for name, text in files:
        io.open(os.path.join(SRC, name), 'w', encoding='utf-8', newline='\n').write(text)
        print('%-32s %5d chars' % (name, len(text)))
    print('共用核心：%d chars（四份成品同一份）' % len(M.CORE))


if __name__ == '__main__':
    main()
