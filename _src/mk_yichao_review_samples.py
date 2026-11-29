# -*- coding: utf-8 -*-
"""從《義鈔》翻譯材料抽 3 個檔，套上審閱提示詞＋目前定稿譯文，做成審閱抽樣材料。"""
import io
import json
import os
import re

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(B, '義鈔_翻譯材料_20261129')
OUT = os.path.join(B, '義鈔_審閱抽樣3_20261129')
PROMPT = io.open(os.path.join(B, '校閱提示詞_內部版_JSONL.md'), encoding='utf-8').read().strip()
YI = os.path.join(B, '定稿', 'yichao.jsonl')


def main():
    rows = {str(r['key']): r for r in
            (json.loads(x) for x in io.open(YI, encoding='utf-8') if x.strip())}
    files = []
    for fn in sorted(os.listdir(SRC)):
        if not re.match(r'^義鈔_\d+\.md$', fn):
            continue
        t = io.open(os.path.join(SRC, fn), encoding='utf-8').read()
        ks = [k for k in re.findall(r'^## (\S+)\s*$', t, re.M) if k != '材料說明（勿輸出）']
        if any(k not in rows for k in ks):
            continue  # 跳過含大段切回舊段（無單獨譯文）的檔
        files.append((fn, ks))

    picks = [files[0], files[len(files) // 2], files[-1]]
    if os.path.isdir(OUT):
        for fn in os.listdir(OUT):
            if fn.endswith('.md'):
                os.remove(os.path.join(OUT, fn))
    else:
        os.makedirs(OUT)

    made = []
    for i, (fn, ks) in enumerate(picks, 1):
        lines = ['# 義鈔 審閱材料（抽樣 %d／3；來源：%s）' % (i, fn), '',
                 '## 審閱提示詞', '', PROMPT, '---', '',
                 '## 材料說明（勿輸出）', '',
                 '- 本檔從《義鈔》翻譯材料抽樣：%s，共 %d 段，依原順序。' % (fn, len(ks)),
                 '- 每段先列【原文】（定稿 display_source），再列【現行白話】（定稿目前譯文）。',
                 '- 請照上面審閱提示詞檢查白話，並依 JSONL 格式輸出；`## <key>` 的 key 就是 JSONL 的 key。',
                 '']
        for k in ks:
            src = (rows[k].get('display_source') or rows[k].get('source') or '').strip()
            tr = (rows[k].get('translation') or '').strip()
            lines += ['## %s' % k, '', '【原文】', '【鈔文】' + src, '', '【現行白話】', tr, '']
        name = '審閱_%02d_%s' % (i, fn)
        io.open(os.path.join(OUT, name), 'w', encoding='utf-8', newline='\n').write(
            '\n'.join(lines).rstrip() + '\n')
        made.append((name, len(ks)))
        print(name, 'segments', len(ks))

    readme = ['# 義鈔 審閱抽樣材料（3 檔）', '',
              '- 從 `義鈔_翻譯材料_20261129/` 抽 3 檔（首、中、末），套上最新審閱提示詞與目前定稿譯文。',
              '- 抽樣檔：%s。' % '、'.join(fn for fn, _ in picks),
              '- 只抽不含「大段切回舊段」的檔（那些舊段沒有各自譯文）。',
              '- 每檔結構：審閱提示詞 → 材料說明 → 每段【原文】＋【現行白話】。',
              '', '| 檔 | 段數 |', '|:--|--:|']
    for name, n in made:
        readme.append('| %s | %d |' % (name, n))
    io.open(os.path.join(OUT, 'README.md'), 'w', encoding='utf-8', newline='\n').write(
        '\n'.join(readme) + '\n')
    print('picks', [fn for fn, _ in picks], 'WROTE', OUT)


if __name__ == '__main__':
    main()
