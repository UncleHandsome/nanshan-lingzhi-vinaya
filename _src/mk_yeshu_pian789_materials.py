# -*- coding: utf-8 -*-
"""業疏 第八・九・十篇 重翻材料（與第七篇放同一 翻譯材料 資料夾）。

- 來源：定稿/yeshu.jsonl（display_source）
- 範圍：諸分衣法篇第八、釋懺六聚篇（第九）、雜法住持篇第十
- 每檔 ≤2000 漢字；每段 `## <key>（label）`＋【label】原文
"""
import io
import json
import os
import re

B = '.'
YS = os.path.join(B, '定稿', 'yeshu.jsonl')
OUT = os.path.join(B, '材料', '03_業疏_自恣法篇第七', '翻譯材料')
LIMIT = 2000
PROMPT = '''## 提示詞

翻成白話文　沒把握的地方去查母本經律與南山宗疏記

原文不可改、標籤照錄。
'''
HAN = re.compile(r'[\u4e00-\u9fff]')


def han(s):
    return len(HAN.findall(s or ''))


def load(p):
    return [json.loads(l) for l in io.open(p, encoding='utf-8') if l.strip()]


def find(rows, kw, start=0):
    for i in range(start, len(rows)):
        t = (rows[i].get('display_source') or rows[i].get('source') or '')
        if kw in t:
            return i
    return None


def segs_of(row):
    ss = row.get('segments') or []
    out = []
    if ss:
        for sg in ss:
            lab = (sg.get('label') or row.get('label') or '').strip()
            tx = (sg.get('display_source') or sg.get('source') or '').strip()
            if tx:
                out.append((row['key'], lab, tx))
    else:
        lab = (row.get('label') or '').strip()
        tx = (row.get('display_source') or row.get('source') or '').strip()
        if tx:
            out.append((row['key'], lab, tx))
    return out


def build(tag, title, rows, part):
    segs = []
    for r in part:
        segs += segs_of(r)
    files, cur, curh = [], [], 0
    for key, lab, tx in segs:
        blk = ['## %s（%s）' % (key, lab), '', '【%s】%s' % (lab or '原文', tx), '']
        bh = han(tx) + han('## %s（%s）【%s】' % (key, lab, lab))
        if cur and curh + bh > LIMIT:
            files.append(cur)
            cur, curh = [], 0
        cur += blk
        curh += bh
    if cur:
        files.append(cur)
    names = []
    for i, blk in enumerate(files, 1):
        fn = '業疏第%s篇_%03d.md' % (tag, i)
        lines = ['# 業疏・%s 翻譯材料（%02d／%02d）' % (title, i, len(files)), '',
                 PROMPT, '---', ''] + blk
        io.open(os.path.join(OUT, fn), 'w', encoding='utf-8', newline='\n').write(
            '\n'.join(lines).rstrip() + '\n')
        names.append((fn, sum(1 for x in blk if x.startswith('## '))))
    print('pian %s rows %d segs %d files %d han %d' % (
        tag, len(part), len(segs), len(files), sum(han(x[2]) for x in segs)))
    return names


def main():
    rows = load(YS)
    s7 = find(rows, '諸眾自恣法篇第七')
    s8 = find(rows, '諸分衣法篇第八', s7)
    s9 = find(rows, '釋懺六聚篇', s8)
    s10 = find(rows, '雜法住持篇第十', s9)
    if None in (s7, s8, s9, s10):
        raise SystemExit('boundary not found: %r' % ((s7, s8, s9, s10),))
    print('bounds', s7, s8, s9, s10, len(rows))

    os.makedirs(OUT, exist_ok=True)
    out = []
    out.append((u'八', u'諸分衣法篇第八', rows[s8:s9]))
    out.append((u'九', u'諸罪懺法篇第九（懺六聚）', rows[s9:s10]))
    out.append((u'十', u'雜法住持篇第十', rows[s10:]))
    readme = ['# 業疏・第七～十篇 翻譯材料', '',
              '- 範圍：業疏卷四之四後半～卷四之五（諸眾自恣法篇第七、諸分衣法篇第八、諸罪懺法篇第九、雜法住持篇第十）',
              '- 每檔 ≤2000 漢字；每段 `## <key>（label）`＋【label】原文；標籤照錄',
              '- 第七篇：`業疏第七篇_001.md`～`002.md`（沿用）', '']
    for tag, title, part in out:
        names = build(tag, title, rows, part)
        readme.append('- %s' % title)
        for fn, n in names:
            readme.append('  - `%s`（%d 段）' % (fn, n))
    io.open(os.path.join(OUT, 'README.md'), 'w', encoding='utf-8', newline='\n').write(
        '\n'.join(readme) + '\n')
    print('README ok')


if __name__ == '__main__':
    main()
