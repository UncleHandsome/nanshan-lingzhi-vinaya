# -*- coding: utf-8 -*-
"""篇4–30 對位材料：舊版分段鈔文 × CBETA 記文（附現對鈔）。"""
import io
import json
import os
import re

B = '.'
CB = os.path.join(B, '定稿', 'zhichi_cbeta.jsonl')
XS = os.path.join(B, '定稿', 'xingshichao.jsonl')
OUT = os.path.join(B, '行事鈔資持記_對位材料_第04_30篇_20261130')
PROMPT = '''## 提示詞（把本檔整份交給 AI，照下面做）

請把《資持記》記文（CBETA 段落）編到《行事鈔》鈔文（舊版分段）之間，形成翻譯單元：
一個單元＝鈔文（可多筆）＋它所解釋的記文（可多段），照合編閱讀順序排列。

規則：
1. 鈔文照原文順序（鈔號遞增，GAP 補段排在原位）；記文照 P 編號遞增；兩邊都不得回頭。
2. 記文一段（P）就是一個單位：不可切斷、不可跨段合併、不可改字。
3. 每段記文放在它所解釋的鈔文之後；同時解釋多段鈔文時，放在最後一段之後。
4. 篇首「釋○篇」記文放在該篇第一筆鈔文之前。
5. 對應關係以文意為準；每段記文附的「現對鈔」是舊對位，僅供參考，可修正。
6. 沒有對應記文的鈔文（題名、目次、科文）可單獨成單元，note 註明。
7. 每一筆鈔文與每一個 P 段都必須正好出現一次，不可漏、不可重複。

只輸出 JSON（勿加 code fence）：
{"scope":"第XX篇","units":[{"id":"u001","chao":["180"],"ji":["322"],"note":""}]}
'''
NAME2P = {'標宗': 1, '集僧': 2, '足數': 3, '受欲': 4, '羯磨': 5, '結界': 6,
          '僧網': 7, '受戒': 8, '師資': 9, '說戒': 10, '安居': 11, '自恣': 12,
          '篇聚': 13, '釋相': 14, '持犯': 15, '懺六聚法': 16, '二衣': 17,
          '四藥': 18, '鉢器': 19, '對施': 20, '頭陀': 21, '僧像': 22, '訃請': 23,
          '導俗': 24, '主客': 25, '瞻病': 26, '諸雜': 27, '沙彌': 28, '尼眾': 29,
          '諸部': 30}
MARK = re.compile(r'釋([\u4e00-\u9fff]{1,6}?)篇')


def load(p):
    return [json.loads(l) for l in io.open(p, encoding='utf-8') if l.strip()]


def main():
    cb = [u for u in load(CB) if 322 <= int(u['key']) <= 4506]
    xs = [r for r in load(XS)]
    xs = [r for r in xs if not (str(r['key']).isdigit() and int(r['key']) <= 179)
          and not str(r['key']).startswith('GAP01') and str(r['key']) != 'GAP02']
    xs.sort(key=lambda r: (r.get('raw_start') or 0))
    row = {str(r['key']): r for r in xs}
    # 鈔：用篇題 row 分篇
    chao_p = {}
    cur = None
    for r in xs:
        src = (r.get('source') or '').strip()
        m = re.match(r'^(\d+)\s*(\S+?)篇', src)
        if m:
            try:
                cur = int(m.group(1))
            except Exception:
                pass
        if cur:
            chao_p.setdefault(cur, []).append(r)
    # 記：用「釋○篇」標記分篇
    ji_p, cur = {}, None
    for u in cb:
        src = (u.get('source') or '')
        m = re.search(r'釋([\u4e00-\u9fff]{1,6}?)篇\(', src[:80])
        if m:
            n = NAME2P.get(m.group(1))
            if n:
                cur = n
        if cur:
            ji_p.setdefault(cur, []).append(u)
    if not os.path.isdir(OUT):
        os.makedirs(OUT)
    readme = ['# 第04–30篇 對位材料（舊版鈔文 × CBETA 記文）', '']
    total = 0
    for p in range(4, 31):
        chao = chao_p.get(p, [])
        ji = ji_p.get(p, [])
        lines = ['# 第%02d篇 對位材料（舊版鈔文 × CBETA 記文）' % p, '', PROMPT,
                 '---', '', '## 一、鈔文原文（行事鈔・舊版分段）', '']
        for r in chao:
            k = str(r['key'])
            label = '鈔' + k + ('（GAP 補段）' if not k.isdigit() else '')
            lines += ['### %s' % label, '', '【鈔文】' + (r.get('source') or '').strip(), '']
        lines += ['## 二、記文分段（資持記・CBETA 段落）', '']
        for u in ji:
            cand = '、'.join(str(c) for c in (u.get('chao') or [])) or '—'
            lines += ['### P%s　現對鈔：%s' % (u['key'], cand), '',
                      '【記文】' + (u.get('source') or '').strip(), '']
        txt = '\n'.join(lines).rstrip() + '\n'
        if len(txt) > 60000:
            # 過大篇章：鈔文、記文各依累積字數切成同數份，每份兩側都保留
            import bisect
            N = max(2, (len(txt) + 44999) // 45000)
            def cut_list(items):
                tot = sum(len((it.get('source') or '')) for it in items)
                parts, acc, start = [], 0, 0
                for idx, it in enumerate(items):
                    acc += len((it.get('source') or ''))
                    if acc >= tot * (len(parts) + 1) / N and idx + 1 < len(items):
                        parts.append(items[start:idx + 1])
                        start = idx + 1
                parts.append(items[start:])
                return parts
            cp, jp = cut_list(chao), cut_list(ji)
            while len(jp) < len(cp):
                jp.append([])
            while len(cp) < len(jp):
                cp.append([])
            for pi, (cs, js) in enumerate(zip(cp, jp), 1):
                ls = ['# 第%02d篇 對位材料（%d／%d）（舊版鈔文 × CBETA 記文）'
                      % (p, pi, len(cp)), '', PROMPT, '---', '',
                      '## 一、鈔文原文（行事鈔・舊版分段）', '']
                for r in cs:
                    k = str(r['key'])
                    label = '鈔' + k + ('（GAP 補段）' if not k.isdigit() else '')
                    ls += ['### %s' % label, '', '【鈔文】' + (r.get('source') or '').strip(), '']
                ls += ['## 二、記文分段（資持記・CBETA 段落）', '']
                for u in js:
                    cand = '、'.join(str(c) for c in (u.get('chao') or [])) or '—'
                    ls += ['### P%s　現對鈔：%s' % (u['key'], cand), '',
                           '【記文】' + (u.get('source') or '').strip(), '']
                fn = '第%02d篇_對位材料_%d.md' % (p, pi)
                io.open(os.path.join(OUT, fn), 'w', encoding='utf-8',
                        newline='\n').write('\n'.join(ls).rstrip() + '\n')
            readme += ['- 第%02d篇：鈔 %d 筆、記 %d 段 → 分 %d 檔（每檔兩側都有）'
                       % (p, len(chao), len(ji), len(cp)), '']
            print(p, len(chao), len(ji), 'split', len(cp))
            total += len(txt)
            continue
        fn = '第%02d篇_對位材料.md' % p
        io.open(os.path.join(OUT, fn), 'w', encoding='utf-8', newline='\n').write(txt)
        readme += ['- 第%02d篇：鈔 %d 筆、記 %d 段 → `%s`（%dKB）'
                   % (p, len(chao), len(ji), fn, len(txt) // 1024), '']
        total += len(txt)
        print(p, len(chao), len(ji), len(txt) // 1024, 'KB')
    io.open(os.path.join(OUT, 'README.md'), 'w', encoding='utf-8',
            newline='\n').write('\n'.join(readme))
    print('total', total // 1024, 'KB')


if __name__ == '__main__':
    main()
