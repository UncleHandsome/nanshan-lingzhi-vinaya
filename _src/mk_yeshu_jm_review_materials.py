# -*- coding: utf-8 -*-
"""產出業疏羯磨文「審閱材料」：合併材料/10 的羯磨文原文＋tr.txt 白話。

輸出：材料/12_業疏羯磨文審閱材料/
格式比照專案既有審閱版：
  提示詞 → ## 代號 → 原文 → **【白話】** → 白話（→ **補註**：…）
"""
import io
import os
import re
import glob

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(B, '材料', '03_業疏羯磨文/翻譯材料')
TR = os.path.join(B, '三大部_ARCHIVE_20261122', '材料_20261201歸檔', '業疏羯磨文_已完成', '10_已完成_07-08篇', 'tr.txt')
OUT = os.path.join(B, '三大部_ARCHIVE_20261122', '材料_20261201歸檔', '業疏羯磨文_已完成', '12_業疏羯磨文審閱材料')
PROMPT = ('審核校閱 把備註併回各段後直接照此格式輸出：\n\n'
          '## 代號\n\n白話譯文\n\n**補註**：只留必要考證或存疑處（無則略）')


def parse_tr():
    t = io.open(TR, encoding='utf-8').read()
    parts = re.split(r'(?m)^##\s+(\S+)\s*$', t)
    out = {}
    for i in range(1, len(parts), 2):
        code = parts[i].strip()
        body = parts[i + 1].strip()
        body = re.sub(r'^\s*白話[：:]\s*', '', body)
        if code.startswith('J'):
            out[code] = body
    return out


def main():
    trmap = parse_tr()
    files = sorted(glob.glob(os.path.join(SRC, '第*翻譯材料*.md')))
    files = [f for f in files if '審閱' not in f and '來源' not in f]
    os.makedirs(OUT, exist_ok=True)
    for f in os.listdir(OUT):
        os.remove(os.path.join(OUT, f))

    readme = ['# 業疏羯磨文 審閱材料（材料/10 原文＋tr.txt 白話）', '',
              '由 `_src/mk_yeshu_jm_review_materials.py` 產生。', '',
              '- 一段＝羯磨文原文＋白話，供審核校閱。',
              '- 格式同專案審閱版：`## 代號`→原文→`**【白話】**`→白話（有考證者 `**【補註】**`）。', '',
              '| 檔 | 段數 | 有白話 |', '|:--|--:|--:|']
    for f in files:
        t = io.open(f, encoding='utf-8').read()
        secs = re.split(r'\n## ', t)[1:]
        base = os.path.basename(f).replace('翻譯材料', '審閱材料')
        title = base.replace('.md', '')
        lines = ['# 業疏羯磨文 審閱材料 — %s' % title, '',
                 '## 提示詞', '', PROMPT, '', '---', '']
        n = has = 0
        for sec in secs:
            lines_s = sec.split('\n')
            head = lines_s[0].strip()
            m = re.match(r'(J\d\S*?)(?:（.*）)?$', head)
            if not m:
                continue
            code = m.group(1)
            txt = ''
            for l in lines_s:
                if l.startswith('【羯磨文】'):
                    txt = l[len('【羯磨文】'):].strip()
                    break
            if not txt:
                continue
            white = trmap.get(code, '')
            lines += ['## ' + code, '', txt, '', '**【白話】**', '']
            lines += [white if white else '（尚未翻譯）', '']
            n += 1
            has += 1 if white else 0
        if has == 0:
            print('跳過（無白話）', base)
            continue
        io.open(os.path.join(OUT, base), 'w', encoding='utf-8', newline='\n').write(
            '\n'.join(lines).rstrip() + '\n')
        readme.append('| `%s` | %d | %d |' % (base, n, has))
        print('→', base, '段', n, '有白話', has, flush=True)
    readme += ['', '## 說明', '',
               '- 目前 `tr.txt` 只有 07＋08 篇（64 段）白話；09＋10 尚無白話，暫不產審閱材料。']
    io.open(os.path.join(OUT, 'README.md'), 'w', encoding='utf-8',
            newline='\n').write('\n'.join(readme) + '\n')


if __name__ == '__main__':
    main()
