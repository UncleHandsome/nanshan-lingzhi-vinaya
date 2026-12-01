# -*- coding: utf-8 -*-
"""把 tr3 / x1 / je 三份 AAA 回覆，逐塊做成審閱稿，放到各材料目錄的「審閱版」下。

- tr3 → 材料/審閱版/tr3_回覆稿/
- x1  → 材料/審閱版/x1_回覆稿/
- je  → 材料/審閱版/je_回覆稿/
每塊一份：原文（由已歸檔材料反查）＋白話＋審閱提示詞。
"""
import io
import os
import re
import glob

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ARC = os.path.join(B, '三大部_ARCHIVE_20261122', '材料_20261201歸檔', '已回覆材料_20261201')
REPD = os.path.join(B, '材料', '審閱版', '回覆')
PROMPT = ('審核校閱 對照【原文】與【白話】，檢查誤譯、漏譯、增譯、語意不清或格式問題；'
          '只列需要改的地方，格式：\n\n## <代號>\n修改前：<照抄本稿白話>\n修改後：<修正後完整片段>')
TAGS = [
    ('tr3', os.path.join(REPD, '四書_tr3_回覆.txt'),
     os.path.join(B, '材料', '審閱版', 'tr3_回覆稿'),
     '材料/02 四書（業疏、戒疏、尼鈔、義鈔）'),
    ('x1', os.path.join(REPD, '行事鈔資持記_x1_回覆.txt'),
     os.path.join(B, '材料', '審閱版', 'x1_回覆稿'),
     '材料/01 行事鈔資持記（第04–06篇）'),
    ('je', os.path.join(REPD, '業疏羯磨文_je_回覆.txt'),
     os.path.join(B, '材料', '審閱版', 'je_回覆稿'),
     '材料/10 業疏羯磨文（01–06、09–10）'),
]


def split_blocks(path):
    t = io.open(path, encoding='utf-8').read().replace('\r\n', '\n')
    return [p.strip() for p in re.split(r'(?m)^AAA\s*$', t) if p.strip()]


def parse_secs(txt):
    out = []
    ms = list(re.finditer(r'(?m)^##\s+(\S+)(.*)$', txt))
    for i, m in enumerate(ms):
        raw = m.group(1)
        code = re.split(r'[（(【]', raw)[0]
        rest = (raw[len(code):] + m.group(2)).strip()
        end = ms[i + 1].start() if i + 1 < len(ms) else len(txt)
        body = txt[m.end():end].strip()
        out.append((code, rest, body))
    return out


def source_map(tag):
    """回 tag 對應的已歸檔材料，建立 code → 原文。"""
    if tag == 'tr3':
        files = glob.glob(os.path.join(ARC, '02_四書_重翻材料', '**', '*.md'), recursive=True)
    elif tag == 'x1':
        files = glob.glob(os.path.join(ARC, '01_重翻材料', '**', '*.md'), recursive=True)
    else:
        files = glob.glob(os.path.join(ARC, '10_翻譯材料', '**', '*.md'), recursive=True)
    mp = {}
    for f in sorted(files):
        for code, rest, body in parse_secs(io.open(f, encoding='utf-8').read()):
            if code == '提示詞':
                continue
            if code not in mp:
                mp[code] = body
    return mp


def main():
    report = []
    for tag, reply_path, out_dir, label in TAGS:
        if not os.path.isfile(reply_path):
            print('MISS', reply_path)
            continue
        if os.path.isdir(out_dir):
            for f in glob.glob(os.path.join(out_dir, '*.md')):
                os.remove(f)
        os.makedirs(out_dir, exist_ok=True)
        src = source_map(tag)
        blocks = split_blocks(reply_path)
        for bi, b in enumerate(blocks, 1):
            secs = [(c, r, body) for c, r, body in parse_secs(b) if c != '提示詞']
            L = ['# %s 回覆稿（%02d／%02d）' % (tag, bi, len(blocks)), '',
                 '來源回覆：`材料/審閱版/回覆/%s`' % os.path.basename(reply_path), '',
                 '## 提示詞', '', PROMPT, '', '---', '']
            miss = []
            for c, r, body in secs:
                orig = src.get(c)
                if orig is None:
                    miss.append(c)
                    orig = '〈原稿中找不到此代號，請人工核對〉'
                L += ['## %s%s' % (c, (' ' + r) if r else ''), '',
                      '【原文】', orig, '', '【白話】', body, '']
            if miss:
                L += ['## 原文查不到', '', '、'.join(miss), '']
            L += ['## 回覆格式（只列要改的地方）', '', '```',
                  '## <代號>', '修改前：<照抄本稿白話>', '修改後：<修正後完整片段>', '```', '']
            p = os.path.join(out_dir, '%s_回覆%02d.md' % (tag, bi))
            io.open(p, 'w', encoding='utf-8', newline='\n').write('\n'.join(L))
            report.append((tag, bi, len(secs), len(miss), p))
        readme = ['# %s 回覆稿（審閱稿）' % label, '',
                  '- 來源：`材料/審閱版/回覆/%s`（AAA 分段，共 %d 塊）' % (
                      os.path.basename(reply_path), len(blocks)),
                  '- 每塊一份，含【原文】＋【白話】＋審閱提示詞。',
                  '- 回覆格式：`## 代號`＋`修改前：`＋`修改後：`。', '',
                  '| 檔 | 段數 | 原文查不到 |', '|:--|--:|--:|']
        for t, bi, n, miss, _p in report:
            if t == tag:
                readme.append('| `%s_回覆%02d.md` | %d | %d |' % (tag, bi, n, miss))
        io.open(os.path.join(out_dir, 'README.md'), 'w', encoding='utf-8',
                newline='\n').write('\n'.join(readme) + '\n')
        print(tag, 'blocks', len(blocks), '->', out_dir)
    print('DONE', len(report))


if __name__ == '__main__':
    main()
