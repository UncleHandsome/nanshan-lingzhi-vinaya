# -*- coding: utf-8 -*-
"""行事鈔資持記 卷首、第01篇：分段材料（給 AI 重編），拆成兩份。

分段原則：
* 記文（資持記）＝ CBETA 段落（卷首 P1–P145、第01篇 P146–P204），一段一單位，不用舊 row 分段。
* 鈔文（行事鈔）＝ 舊分段（卷首 鈔1–鈔94、第01篇 鈔95–鈔110）。
* 只有原文，沒有白話。
"""
import io
import json
import os

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(B, '行事鈔資持記_分段材料_卷首_第01篇_20261129')
JI = os.path.join(B, '定稿', 'zhichi_cbeta.jsonl')
CHAO = os.path.join(B, '定稿', 'xingshichao.jsonl')

SCOPES = [
    dict(key='卷首', c0=1, c1=94, p0=1, p1=145),
    dict(key='第01篇', c0=95, c1=110, p0=146, p1=204),
]


def prompt(scope, c0, c1, nc, p0, p1, np):
    return '''## 提示詞（把本檔整份交給 AI，照下面做）

【任務】

這份材料是《行事鈔資持記》%s的原文，分成兩部分：
- 一、鈔文（行事鈔）：鈔%d–鈔%d，照舊分段。
- 二、記文（資持記）：CBETA 段落 P%d–P%d，一段一單位（不可切、不可併）。

請把記文編到鈔文之間：一個「翻譯單元」＝鈔文（可多筆）＋它所解釋的記文（可多段），照合編閱讀順序排列。

【編排規則】

1. 鈔文照鈔編號由小到大；記文照 P 編號由小到大；兩邊都不得回頭、不得打亂原順序。
2. 記文一段（P）就是一個單位：不可切斷、不可跨段合併、不可改字。
3. 每段記文放在它所解釋的鈔文之後；若同時解釋多段鈔文，放在最後一段之後。
4. 卷首序文、釋篇名的記文排在最前面，放在第一筆鈔文之前。
5. 對應關係以文意為準；每段記文附的「現對鈔」是舊對位，可參考、也可修正。
6. 沒有對應記文的鈔文（如目次、科文）可單獨成單元，在 note 註明。
7. 每一筆鈔文（%d–%d）與每一個 P 段（%d–%d）都必須正好出現一次，不可漏、不可重複。
8. 不翻譯、不改字，只決定順序與分組。

【輸出格式】

只輸出一個 JSON 區塊（```json ... ```），不要其他說明：

```json
{
  "scope": "%s",
  "units": [
    {"id": "u001", "chao": ["%d"], "ji": ["%d"], "note": ""},
    {"id": "u002", "chao": [], "ji": ["%d"], "note": ""}
  ]
}
```

- id：依輸出順序 u001、u002…
- chao：此單元包含的鈔文編號（可空陣列）
- ji：此單元包含的記文 P 編號（可空陣列）
- 一個單元至少要有一個 chao 或 ji；沒有要說明時 note 寫空字串。

【輸出前自我檢查】

- 鈔文共 %d 筆、記文共 %d 段，全部都要出現且各只出現一次。
- 鈔文與記文都照編號遞增，沒有回頭。
- 記文段落完整，沒有被切開。
- 最後補一行：`units 共 N 個；鈔文 %d/%d；記文 %d/%d`
''' % (scope, c0, c1, p0, p1, c0, c1, p0, p1, scope, c0, p0, p0 + 1, nc, np, nc, nc, np, np)


def main():
    units_all = [json.loads(x) for x in io.open(JI, encoding='utf-8') if x.strip()]
    units_all = {int(u['key']): u for u in units_all}
    chao_all = [json.loads(x) for x in io.open(CHAO, encoding='utf-8') if x.strip()]
    chao_all = {int(r['key']): r for r in chao_all
                if str(r.get('key', '')).isdigit()}

    if not os.path.isdir(OUT):
        os.makedirs(OUT)
    for fn in os.listdir(OUT):
        if fn.endswith('.md') or fn.endswith('.json'):
            os.remove(os.path.join(OUT, fn))

    readme = ['# 行事鈔資持記 卷首、第01篇 分段材料（原文，供重編）', '',
              '- 記文（資持記）＝ **CBETA 段落**，一段一單位（不用舊 row 分段）。',
              '- 鈔文（行事鈔）＝ **舊分段**（鈔文對位單位）。',
              '- 只有原文，沒有白話。',
              '- 已照「卷首」「第01篇」拆成兩份材料。', '']
    summary = []

    for sc in SCOPES:
        k = sc['key']
        units = [units_all[i] for i in range(sc['p0'], sc['p1'] + 1)]
        chao = [chao_all[i] for i in range(sc['c0'], sc['c1'] + 1)]
        np_, nc = len(units), len(chao)
        head = ['# 行事鈔資持記 %s 分段材料（原文）' % k, '',
                '- 記文（資持記）＝ CBETA 段落 P%d–P%d（%d 段）。' % (sc['p0'], sc['p1'], np_),
                '- 鈔文（行事鈔）＝ 舊分段 鈔%d–鈔%d（%d 筆）。' % (sc['c0'], sc['c1'], nc),
                '- 只有原文，沒有白話；不改字。', '', '---', '']

        # 一、鈔文原文
        lines = head + ['## 一、鈔文原文（行事鈔・舊分段）', '']
        for r in chao:
            lines += ['### 鈔%s　%s／%s' % (r['key'], r.get('vol') or '', r.get('chunk') or ''), '',
                      '【鈔文】' + (r.get('source') or '').strip(), '']
        io.open(os.path.join(OUT, '%s_鈔文_原文.md' % k), 'w', encoding='utf-8',
                newline='\n').write('\n'.join(lines).rstrip() + '\n')

        # 二、記文分段（CBETA 段落）
        lines = head + ['## 二、記文分段（資持記・CBETA 段落）', '']
        for u in units:
            cand = '、'.join(str(x) for x in (u.get('chao') or [])) or '—'
            lines += ['### P%s　現對鈔：%s' % (u['key'], cand), '',
                      '【記文】' + (u.get('source') or '').strip(), '']
        io.open(os.path.join(OUT, '%s_記文_分段材料.md' % k), 'w', encoding='utf-8',
                newline='\n').write('\n'.join(lines).rstrip() + '\n')

        # 三、AI 重編材料（提示詞＋鈔文＋記文）
        pr = prompt(k, sc['c0'], sc['c1'], nc, sc['p0'], sc['p1'], np_)
        io.open(os.path.join(OUT, '%s_提示詞_重編.md' % k), 'w', encoding='utf-8',
                newline='\n').write(pr + '\n')
        comb = ['# 行事鈔資持記 %s 重編材料（給 AI）' % k, '', pr, '---', '',
                '## 材料說明（勿輸出）', '',
                '- 本檔＝提示詞＋鈔文舊分段（%d 筆）＋記文 CBETA 段落（%d 段）；整份貼給 AI 即可重編。' % (nc, np_),
                '- 只有原文，沒有白話；不改字。', '', '---', '',
                '## 一、鈔文原文（行事鈔・舊分段）', '']
        for r in chao:
            comb += ['### 鈔%s　%s／%s' % (r['key'], r.get('vol') or '', r.get('chunk') or ''), '',
                     '【鈔文】' + (r.get('source') or '').strip(), '']
        comb += ['## 二、記文分段（資持記・CBETA 段落）', '']
        for u in units:
            cand = '、'.join(str(x) for x in (u.get('chao') or [])) or '—'
            comb += ['### P%s　現對鈔：%s' % (u['key'], cand), '',
                     '【記文】' + (u.get('source') or '').strip(), '']
        io.open(os.path.join(OUT, '%s_AI重編材料.md' % k), 'w', encoding='utf-8',
                newline='\n').write('\n'.join(comb).rstrip() + '\n')

        # 四、機器可讀對照
        data = dict(book='行事鈔資持記', scope=k,
                    rule='記文用CBETA段落（P），鈔文用舊分段（鈔）',
                    ji=[dict(p=u['key'], chao=u.get('chao') or [], source=u['source']) for u in units],
                    chao=[dict(key=r['key'], vol=r.get('vol'), chunk=r.get('chunk'),
                               source=(r.get('source') or '').strip()) for r in chao])
        io.open(os.path.join(OUT, '%s_分段對照.json' % k), 'w', encoding='utf-8',
                newline='\n').write(json.dumps(data, ensure_ascii=False, indent=1))

        readme += ['## %s' % k, '',
                   '- 鈔文：鈔%d–鈔%d（%d 筆）' % (sc['c0'], sc['c1'], nc),
                   '- 記文：P%d–P%d（%d 段）' % (sc['p0'], sc['p1'], np_),
                   '- `%s_鈔文_原文.md`、`%s_記文_分段材料.md`' % (k, k),
                   '- `%s_AI重編材料.md`（提示詞＋材料，整份貼給 AI）、`%s_提示詞_重編.md`、`%s_分段對照.json`'
                   % (k, k, k), '']
        summary.append((k, nc, np_))
        print('%s: chao %d, ji %d' % (k, nc, np_))

    io.open(os.path.join(OUT, 'README.md'), 'w', encoding='utf-8', newline='\n').write(
        '\n'.join(readme) + '\n')
    print('WROTE', OUT)


if __name__ == '__main__':
    main()
