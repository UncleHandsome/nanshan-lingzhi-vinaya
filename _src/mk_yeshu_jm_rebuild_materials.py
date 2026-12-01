# -*- coding: utf-8 -*-
"""業疏合編材料（資持記句級重編格式）：羯磨文↔疏文 對位。

輸出：材料/03_業疏羯磨文/合編重編材料/
  第NN篇_<名>_重編材料(_k).md   （篇太大時分檔）
  README.md
"""
import io
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mk_yeshu_hebian_materials as H

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(B, '材料', '03_業疏羯磨文/合編重編材料')
LIMIT = 22000   # 僅作參考（一篇一檔，不分檔）

PROMPT = '''## 提示詞（把本檔整份交給 AI，照下面做）

任務（只有原文，尚未對位）：
1. 【疏文】是《業疏》定稿已切好的疏文段（含篇題、科文），**不要改字、不要重切、不要重排**。
2. 把【羯磨文】各段（J 編號）依書序排入「合編單位（unit）」：切點以疏文換科、換義處為準；
   可以多段併成一段（`segs` 給合併後原文），也可把一段切成數段。
3. 每個 unit ＝連續羯磨文段群＋連續疏文段群，照書序遞增；1:1、m:1、1:m、m:n 都用同一個 unit 表示。
4. 同一 J、同一 S 只能出現一次；順序單調。
5. 目錄、總標、科文等沒有實質對應者：unit 另一邊留空陣列，`note` 說明（例如「篇首總標」「科文」）。
6. 羯磨文原文不可改字增刪；切段時只放連續原文片段。

只輸出 JSON（勿加 code fence）：
{"scope":"第07篇 諸眾自恣法",
 "segs":{"J0703":["原文段1","原文段2"]},
 "units":[{"jm":["J0702"],"shu":["S2552"],"note":"篇首"},
          {"jm":["J0703-1"],"shu":["S2554","S2555"],"note":""}]}
（不需切段時可省略 `segs`，`jm` 直接放 J 編號。）
'''

SCHEMA_HELP = '''說明：
- `S####`＝《業疏》定稿疏文段（全書順序編號），後面 `key#seg` 供回填定稿用。
- `J####`＝《隨機羯磨》該篇羯磨文段（依書序）。
- 本檔只含部分段落；若某羯磨文段明顯屬於他檔，請在 `note` 寫「屬其他檔」。
'''


def main():
    jm = H.parse_jm()
    segs, idx = H.build_ys()
    ng = [H.ngrams(H.han(x[3])) for x in segs]
    bounds = {}
    for k, (key, si) in H.KNOWN.items():
        if (key, si) in idx:
            bounds[k] = idx[(key, si)]
    bounds[1] = 0
    bounds[11] = len(segs)
    for k in range(1, 11):
        if k in bounds:
            continue
        prev = max(x for x in bounds if x < k)
        nxt = min(x for x in bounds if x > k)
        bounds[k] = bounds[prev] + (bounds[nxt] - bounds[prev]) // (nxt - prev) * (k - prev)

    os.makedirs(OUT, exist_ok=True)
    for f in os.listdir(OUT):
        if f.endswith('.md') and f != 'README.md':
            os.remove(os.path.join(OUT, f))

    readme = ['# 業疏 羯磨文↔疏文 合編重編材料（資持記重編格式）', '',
              '由 `_src/mk_yeshu_jm_rebuild_materials.py` 產生。', '',
              '- 疏文＝《業疏》定稿疏文段（S####，含 key#seg，不重切）。',
              '- 羯磨文＝《隨機羯磨》（T40n1808）十篇 263 段（J####）。',
              '- 每篇一檔（不分檔）；檔大者請用長上下文模型。', '',
              '## 注意（對位前先看）', '',
              '1. 篇界是**估計**：業疏定稿只能確認篇2、4、5、7、8、10 的起點，篇1/3/6/9 用前後中點推估；',
              '   若某羯磨文段明顯屬他篇，請在 `note` 寫「屬其他檔」即可。',
              '2. 業疏底本（CBETA X41n0728）**卷四之五末段可能殘缺**：',
              '   卷四之五的「雜法住持篇第十」只有篇題與開頭，故第10篇的疏文段很少（S2752–S2762）；',
              '   對不上的羯磨文段請留 `shu:[]` 並在 note 說明。',
              '3. 疏文段編號 S#### 是全書順序；`key#seg` 供回填 `定稿/yeshu.jsonl`。', '',
              '| 檔 | 羯磨文段 | 疏文段 | 字數 |', '|:--|--:|--:|--:|']

    files = []
    for pi, (name, paras) in enumerate(jm, 1):
        if not paras:
            continue
        # 過濾垃圾段（純漢字 <4 或空）
        paras = [p for p in paras if len(H.han(p)) >= 4]
        if not paras:
            continue
        s0, s1 = bounds[pi], bounds[pi + 1]
        snums = list(range(s0, s1))
        jitems = [dict(jid='J%02d%02d' % (pi, j), text=p) for j, p in enumerate(paras, 1)]
        suffix = ''
        fn = '第%02d篇_%s_重編材料.md' % (pi, re.sub(r'篇第.*$', '', name))
        lines = ['# 第%02d篇 %s — 羯磨文↔疏文 合編重編材料' % (pi, name), '',
                 PROMPT, '', SCHEMA_HELP, '---', '', '## 一、羯磨文（原文，待切段）', '']
        for it in jitems:
            lines += ['### %s' % it['jid'], '', '【羯磨文】' + it['text'], '']
        lines += ['## 二、疏文（原文，依序；不可改字、不可重切）', '']
        for k in snums:
            key, si, lab, txt = segs[k]
            lines += ['### S%04d｜`%s#%s`（%s）' % (k + 1, key, si, lab), '',
                      '【疏文】' + txt, '']
        data = '\n'.join(lines).rstrip() + '\n'
        io.open(os.path.join(OUT, fn), 'w', encoding='utf-8', newline='\n').write(data)
        files.append((fn, len(jitems), len(snums), len(data)))
        print('→', fn, 'J', len(jitems), 'S', len(snums), '字數', len(data), flush=True)
    for fn, nj, ns, ln in files:
        readme.append('| `%s` | %d | %d | %d |' % (fn, nj, ns, ln))
    io.open(os.path.join(OUT, 'README.md'), 'w', encoding='utf-8',
            newline='\n').write('\n'.join(readme) + '\n')
    print('完成', OUT)


if __name__ == '__main__':
    main()
