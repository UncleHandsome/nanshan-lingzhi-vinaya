# -*- coding: utf-8 -*-
"""把業疏〈諸眾自恣法篇第七〉單獨做成翻譯材料，並從四書重翻材料中移除該篇。"""
import io
import json
import os

B = '.'
YS = os.path.join(B, '定稿', 'yeshu.jsonl')
D03 = os.path.join(B, '材料', '03_業疏_自恣法篇第七')
OUT = os.path.join(D03, '翻譯材料')
LIMIT = 2000
PROMPT = '''## 提示詞

翻成白話文　沒把握的地方去查母本經律與南山宗疏記

原文不可改、標籤照錄。
'''
HAN = '一二三四五六七八九'


def han(s):
    import re
    return len(re.findall(r'[\u4e00-\u9fff]', s or ''))


def load(p):
    return [json.loads(l) for l in io.open(p, encoding='utf-8') if l.strip()]


def main():
    rows = load(YS)
    # 邊界：諸眾自恣法篇第七 起、諸分衣法篇第八 前
    s = e = None
    for i, r in enumerate(rows):
        t = (r.get('display_source') or r.get('source') or '')
        if s is None and '諸眾自恣法篇第七' in t:
            s = i
        elif s is not None and '諸分衣法篇第八' in t:
            e = i
            break
    part = rows[s:(e if e else len(rows))]
    print('業疏第七篇 rows', len(part), '（index %d–%d）' % (s, (e or len(rows)) - 1))

    os.makedirs(OUT, exist_ok=True)
    for fn in os.listdir(OUT):
        if fn.endswith('.md'):
            os.remove(os.path.join(OUT, fn))

    # 逐段：row 內 segments 拆 label；每段前 ## key（label）
    segs = []
    for r in part:
        ss = r.get('segments') or []
        if ss:
            for sg in ss:
                lab = (sg.get('label') or r.get('label') or '').strip()
                tx = (sg.get('display_source') or sg.get('source') or '').strip()
                if tx:
                    segs.append((r['key'], lab, tx))
        else:
            lab = (r.get('label') or '').strip()
            tx = (r.get('display_source') or r.get('source') or '').strip()
            if tx:
                segs.append((r['key'], lab, tx))
    print('可切段數', len(segs), '漢字', sum(han(x[2]) for x in segs))

    files, cur, curh = [], [], 0
    for key, lab, tx in segs:
        h = han(tx)
        blk = ['## %s（%s）' % (key, lab), '', '【%s】%s' % (lab or '原文', tx), '']
        bh = h + han('## %s（%s）【%s】' % (key, lab, lab))
        if cur and curh + bh > LIMIT:
            files.append(cur)
            cur, curh = [], 0
        cur += blk
        curh += bh
    if cur:
        files.append(cur)
    print('輸出檔數', len(files))
    readme = ['# 業疏・諸眾自恣法篇第七 翻譯材料', '',
              '- 範圍：業疏卷四之四〈諸眾自恣法篇第七〉（「諸眾自恣法篇第七」起至「諸分衣法篇第八」前）',
              '- 每檔≤2000 漢字；每段 `## <key>（label）`＋【label】原文',
              '- rows %d、段 %d、檔 %d' % (len(part), len(segs), len(files)), '']
    for i, blk in enumerate(files, 1):
        lines = ['# 業疏・諸眾自恣法篇第七 翻譯材料（%02d／%02d）' % (i, len(files)), '',
                 PROMPT, '---', ''] + blk
        fn = '業疏第七篇_%03d.md' % i
        io.open(os.path.join(OUT, fn), 'w', encoding='utf-8', newline='\n').write(
            '\n'.join(lines).rstrip() + '\n')
        readme.append('- `%s`（%d 段）' % (fn, blk.count('\n## ') + (1 if blk and blk[0].startswith('## ') else 0)))
    io.open(os.path.join(OUT, 'README.md'), 'w', encoding='utf-8',
            newline='\n').write('\n'.join(readme))


if __name__ == '__main__':
    main()
