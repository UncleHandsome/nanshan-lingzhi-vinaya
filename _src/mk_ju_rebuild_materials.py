# -*- coding: utf-8 -*-
"""產生「句級重編材料」：
   A. 卷首～第03篇：叫 AI 切鈔文（原文＋白話）做句級匹配。
   B. 第04–30篇：只有原文，叫 AI 切鈔文做原文句級匹配（供日後重翻）。
"""
import io
import json
import os
import re

B = '.'
XS = os.path.join(B, '定稿', 'xingshichao.jsonl')
CB = os.path.join(B, '定稿', 'zhichi_cbeta.jsonl')
OUT03 = os.path.join(B, '行事鈔資持記_句級重編材料_卷首_第03篇_20261130')
OUT30 = os.path.join(B, '行事鈔資持記_句級重編材料_第04_30篇_20261130')

P03 = '''## 提示詞（把本檔整份交給 AI，照下面做）

任務：
1. 先看記文，依「記文所解釋的文意邊界」把每一筆鈔文切成段落（切點以記文換段、換義處為準；
   不要逐句硬切，也不要整筆不動）。每段給「原文段」與「對應白話段」（白話依同一切點切開，
   不可改字、不可增刪）。
2. 把鈔段與記文編成「單位（unit）」：每個 unit＝「連續的鈔段群＋連續的記文群」，
   照書序排列。1:1、m:1（多鈔段對一記）、1:m（一鈔段對多記）、m:n（多對多）都用同一個 unit 表示；
   不要用兩兩配對清單。
3. 鈔段代號用 `鈔<key>-<段號>`（如 `鈔114-1`、`鈔GAP02-1`），記文用 `P` 編號。

規則：
- unit 內兩邊都必須是連續區間、各自遞增；unit 之間順序也遞增；同一鈔段／P 只能出現一次。
- 不是每筆鈔文都有記文：篇名、目次、題名、科文等 `ji` 留空，`note` 說明（如「目次無記文」），不要硬配。
- 篇首「釋○篇」記文自成 unit（`chao` 空、`note` 寫「篇頭」）。
- 一段記文若整體解釋整筆鈔文，該筆鈔文就不切（該 key 只有一段）。
- 原文、白話都不可改字或增刪。

只輸出 JSON（勿加 code fence）：
{"scope":"...",
 "segs":{"114":[{"o":"原文段1","t":"白話段1"},{"o":"原文段2","t":"白話段2"}]},
 "units":[{"chao":["114-1","114-2"],"ji":["P207"],"note":""},
          {"chao":[],"ji":["P205"],"note":"篇頭"}]}
'''

P30 = '''## 提示詞（把本檔整份交給 AI，照下面做）

任務（只有原文，尚未翻譯）：
1. 先看記文，依「記文所解釋的文意邊界」把每一筆鈔文切成段落（切點以記文換段、換義處為準；
   不要逐句硬切，也不要整筆不動），只給「原文段」（不改字）。
2. 把鈔段與記文編成「單位（unit）」：每個 unit＝「連續的鈔段群＋連續的記文群」，
   照書序排列。1:1、m:1、1:m、m:n 都用同一個 unit 表示；不要用兩兩配對清單。
3. 鈔段代號用 `鈔<key>-<段號>`（如 `鈔180-1`、`鈔GAP46-1`），記文用 `P` 編號。

規則：
- unit 內兩邊都必須是連續區間、各自遞增；unit 之間順序也遞增；同一鈔段／P 只能出現一次。
- 不是每筆鈔文都有記文：篇名、目次、題名、科文等 `ji` 留空，`note` 說明，不要硬配。
- 篇首「釋○篇」記文自成 unit（`chao` 空、`note` 寫「篇頭」）。
- 一段記文若整體解釋整筆鈔文，該筆鈔文就不切。
- 原文不可改字增刪。

只輸出 JSON（勿加 code fence）：
{"scope":"...",
 "segs":{"180":["原文段1","原文段2"]},
 "units":[{"chao":["180-1","180-2"],"ji":["P322"],"note":""},
          {"chao":[],"ji":[],"note":""}]}
'''

NAME2P = {'標宗': 1, '集僧': 2, '足數': 3, '受欲': 4, '羯磨': 5, '結界': 6,
          '僧網': 7, '受戒': 8, '師資': 9, '說戒': 10, '安居': 11, '自恣': 12,
          '篇聚': 13, '釋相': 14, '持犯': 15, '懺六聚法': 16, '二衣': 17,
          '四藥': 18, '鉢器': 19, '對施': 20, '頭陀': 21, '僧像': 22, '訃請': 23,
          '導俗': 24, '主客': 25, '瞻病': 26, '諸雜': 27, '沙彌': 28, '尼眾': 29,
          '諸部': 30}


def load(p):
    return [json.loads(l) for l in io.open(p, encoding='utf-8') if l.strip()]


def write(path, txt):
    io.open(path, 'w', encoding='utf-8', newline='\n').write(txt)


def main():
    xs = {str(r['key']): r for r in load(XS)}
    cb = {str(u['key']): u for u in load(CB)}

    # ---------- A. 卷首～篇3 ----------
    if not os.path.isdir(OUT03):
        os.makedirs(OUT03)
    res = {}
    for f in ('卷首_結果.json', '第01篇_結果.json', '第02篇_結果.json', '第03篇_結果.json'):
        d = json.load(io.open(os.path.join(B, '行事鈔資持記_切段重編材料_卷首_第03篇_20261130', f),
                              encoding='utf-8'))
        res[d['scope']] = d
    scopes = [('卷首', 1, 145), ('第01篇', 146, 204), ('第02篇', 205, 260), ('第03篇', 261, 321)]
    readme = ['# 卷首～第03篇 句級重編材料（AI 切鈔文＋句級匹配）', '',
              '- 每檔：提示詞＋逐筆鈔文（原文＋現有白話，待 AI 切段）＋逐段記文原文。', '']
    for name, p0, p1 in scopes:
        d = next(v for k, v in res.items() if k.startswith(name))
        lines = ['# %s 句級重編材料（切鈔文＋句級匹配）' % name, '', P03, '---', '',
                 '## 一、鈔文（原文＋現有白話，待切段）', '']
        for c in d['chao']:
            k = str(c['key'])
            r = xs.get(k)
            if not r:
                continue
            lines += ['### 鈔%s' % k, '',
                      '【鈔文】' + (r.get('source') or '').strip(), '',
                      '【白話】' + (r.get('translation') or '').strip(), '']
        lines += ['## 二、記文（CBETA 原文，待配對）', '']
        for p in range(p0, p1 + 1):
            u = cb.get(str(p))
            if u:
                lines += ['### P%d' % p, '', '【記文】' + (u.get('source') or '').strip(), '']
        txt = '\n'.join(lines).rstrip() + '\n'
        fn = '%s_句級重編材料.md' % name
        write(os.path.join(OUT03, fn), txt)
        readme.append('- %s：鈔 %d 筆、記 %d 段 → `%s`（%dKB）'
                      % (name, len(d['chao']), p1 - p0 + 1, fn, len(txt) // 1024))
        print(name, 'chao', len(d['chao']), 'P', p1 - p0 + 1, len(txt) // 1024, 'KB')
    write(os.path.join(OUT03, 'README.md'), '\n'.join(readme))

    # ---------- B. 第04–30篇（原文句級匹配） ----------
    rows = [r for r in xs.values()
            if not (str(r['key']).isdigit() and int(r['key']) <= 179)
            and not str(r['key']).startswith('GAP01') and str(r['key']) != 'GAP02']
    rows.sort(key=lambda r: r.get('raw_start') or 0)
    chao_p, cur = {}, None
    for r in rows:
        m = re.match(r'^(\d+)\s*(\S+?)篇', (r.get('source') or '').strip())
        if m:
            try:
                cur = int(m.group(1))
            except Exception:
                pass
        if cur:
            chao_p.setdefault(cur, []).append(r)
    units = [cb[str(i)] for i in range(322, 4507)]
    ji_p, cur = {}, None
    for u in units:
        m = re.search(r'釋([\u4e00-\u9fff]{1,6}?)篇\(', (u.get('source') or '')[:80])
        if m:
            n = NAME2P.get(m.group(1))
            if n:
                cur = n
        if cur:
            ji_p.setdefault(cur, []).append(u)
    if not os.path.isdir(OUT30):
        os.makedirs(OUT30)
    readme = ['# 第04–30篇 句級重編材料（原文切段＋句級匹配）', '',
              '- 每檔：提示詞＋逐筆鈔文原文（待 AI 切段）＋逐段記文原文；無白話（尚未翻譯）。', '']
    for p in range(4, 31):
        chao, ji = chao_p.get(p, []), ji_p.get(p, [])
        head = ['# 第%02d篇 句級重編材料（原文句級匹配）' % p, '', P30, '---', '',
                '## 一、鈔文（原文，待切段）', '']
        body_c = []
        for r in chao:
            k = str(r['key'])
            base = '鈔' + k + ('（GAP 補段）' if not k.isdigit() else '')
            body_c += ['### %s' % base, '', '【鈔文】' + (r.get('source') or '').strip(), '']
        body_j = ['## 二、記文（CBETA 原文，待配對）', '']
        for u in ji:
            body_j += ['### P%s' % u['key'], '',
                       '【記文】' + (u.get('source') or '').strip(), '']
        txt = '\n'.join(head + body_c + body_j).rstrip() + '\n'
        if len(txt) > 60000:
            N = max(2, (len(txt) + 44999) // 45000)
            def cut(lst):
                n = len(lst)
                return [lst[int(i * n / N):int((i + 1) * n / N)] for i in range(N)]
            for pi, (cs, js) in enumerate(zip(cut(chao), cut(ji)), 1):
                ls = ['# 第%02d篇 句級重編材料（%d／%d）' % (p, pi, N), '', P30, '---', '',
                      '## 一、鈔文（原文，待切段）', '']
                for r in cs:
                    k = str(r['key'])
                    base = '鈔' + k + ('（GAP 補段）' if not k.isdigit() else '')
                    ls += ['### %s' % base, '', '【鈔文】' + (r.get('source') or '').strip(), '']
                ls += ['## 二、記文（CBETA 原文，待配對）', '']
                for u in js:
                    ls += ['### P%s' % u['key'], '',
                           '【記文】' + (u.get('source') or '').strip(), '']
                write(os.path.join(OUT30, '第%02d篇_句級重編材料_%d.md' % (p, pi)),
                      '\n'.join(ls).rstrip() + '\n')
            readme.append('- 第%02d篇：鈔 %d、記 %d → 分 %d 檔' % (p, len(chao), len(ji), N))
            print(p, 'split', N)
            continue
        write(os.path.join(OUT30, '第%02d篇_句級重編材料.md' % p), txt)
        readme.append('- 第%02d篇：鈔 %d、記 %d → `第%02d篇_句級重編材料.md`（%dKB）'
                      % (p, len(chao), len(ji), p, len(txt) // 1024))
        print(p, 'chao', len(chao), 'ji', len(ji), len(txt) // 1024, 'KB')
    write(os.path.join(OUT30, 'README.md'), '\n'.join(readme))


if __name__ == '__main__':
    main()
