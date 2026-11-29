# -*- coding: utf-8 -*-
"""產出卷首～第03篇的「對位材料」：用資持記 CBETA 段落去對舊版分段鈔文。"""
import io
import json
import os

B = '.'
S01 = os.path.join(B, '行事鈔資持記_分段材料_卷首_第01篇_20261129')
S23 = os.path.join(B, '行事鈔資持記_原文重編材料_第02_03篇_20261129')
OUT = os.path.join(B, '行事鈔資持記_對位材料_卷首_第03篇_20261130')
PROMPT = '''## 提示詞（把本檔整份交給 AI，照下面做）

請把《資持記》記文（CBETA 段落）編到《行事鈔》鈔文（舊版分段）之間，形成翻譯單元：
一個單元＝鈔文（可多筆）＋它所解釋的記文（可多段），照合編閱讀順序排列。

規則：
1. 鈔文照原文順序（鈔號遞增，GAP 補段排在原位）；記文照 P 編號遞增；兩邊都不得回頭。
2. 記文一段（P）就是一個單位：不可切斷、不可跨段合併、不可改字。
3. 每段記文放在它所解釋的鈔文之後；同時解釋多段鈔文時，放在最後一段之後。
4. 卷首序文、釋篇名的記文放在該篇第一筆鈔文之前。
5. 對應關係以文意為準；每段記文附的「現對鈔」是舊對位，僅供參考，可修正。
6. 沒有對應記文的鈔文（題名、目次、科文）可單獨成單元，note 註明。
7. 每一筆鈔文與每一個 P 段都必須正好出現一次，不可漏、不可重複。

只輸出 JSON（勿加 code fence）：
{"scope":"...","units":[{"id":"u001","chao":["1"],"ji":["9"],"note":""}]}
'''


def load(p):
    return json.load(io.open(p, encoding='utf-8'))


def emit(scope, chao, ji, pairs):
    lines = ['# %s 對位材料（舊版鈔文 × CBETA 記文）' % scope, '', PROMPT, '---', '',
             '## 一、鈔文原文（行事鈔・舊版分段）', '']
    for r in chao:
        label = '鈔' + r['key'] + ('（GAP 補段）' if not r['key'].isdigit() else '')
        lines += ['### %s' % label, '', '【鈔文】' + (r.get('source') or '').strip(), '']
    lines += ['## 二、記文分段（資持記・CBETA 段落）', '']
    for u in ji:
        cand = '、'.join(pairs.get(str(u['p'])) or []) or '—'
        lines += ['### P%s　現對鈔：%s' % (u['p'], cand), '',
                  '【記文】' + (u.get('source') or '').strip(), '']
    return '\n'.join(lines).rstrip() + '\n'


def main():
    if not os.path.isdir(OUT):
        os.makedirs(OUT)
    readme = ['# 卷首～第03篇 對位材料（舊版鈔文 × CBETA 記文）', '',
              '- 每檔：對位提示詞＋鈔文（舊版分段）＋記文（CBETA 段落，附現對鈔參考）。',
              '- 給 AI 重編對位用；輸出 JSON（chao/ji 單元）。', '']
    # 卷首/篇1
    for scope, mat_f, al_f in (('卷首', '卷首_分段對照.json', '卷首_對位.json'),
                               ('第01篇', '第01篇_分段對照.json', '第01篇_對位.json')):
        mat = load(os.path.join(S01, mat_f))
        al = load(os.path.join(S01, al_f))
        pairs = {}
        for u in al['units']:
            for p in u['ji']:
                pairs.setdefault(str(p), []).extend(str(c) for c in u['chao'])
        chao = mat['chao']
        ji = mat['ji']
        txt = emit(scope, chao, ji, pairs)
        fn = '%s_對位材料.md' % scope
        io.open(os.path.join(OUT, fn), 'w', encoding='utf-8', newline='\n').write(txt)
        readme += ['## %s' % scope, '- 鈔文 %d 筆、記文 %d 段 → `%s`' % (len(chao), len(ji), fn), '']
        print(scope, len(chao), len(ji), fn)
    # 篇2/3
    mat = load(os.path.join(S23, '材料對照.json'))
    for no, scope in ((2, '第02篇'), (3, '第03篇')):
        ch = [c for c in mat['chapters'] if c['no'] == no][0]
        al = load(os.path.join(S23, '對位_第%02d篇.json' % no))
        pairs = {}
        for u in al['units']:
            for p in u['ji']:
                pairs.setdefault(str(p), []).extend(str(c) for c in u['chao'])
        txt = emit(scope, ch['chao'], ch['ji'], pairs)
        fn = '%s_對位材料.md' % scope
        io.open(os.path.join(OUT, fn), 'w', encoding='utf-8', newline='\n').write(txt)
        readme += ['## %s' % scope, '- 鈔文 %d 筆、記文 %d 段 → `%s`'
                   % (len(ch['chao']), len(ch['ji']), fn), '']
        print(scope, len(ch['chao']), len(ch['ji']), fn)
    io.open(os.path.join(OUT, 'README.md'), 'w', encoding='utf-8',
            newline='\n').write('\n'.join(readme))


if __name__ == '__main__':
    main()
