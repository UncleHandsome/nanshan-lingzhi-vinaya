# -*- coding: utf-8 -*-
"""行事鈔資持記 卷首＋第01篇：分段材料（給 AI 重編）。

分段原則（依使用者指示）：
* 記文（資持記）＝ CBETA 段落 P1–P204，一段一單位，不用舊的 row 分段。
* 鈔文（行事鈔）＝ 舊分段（鈔1–鈔110，定稿的鈔文對位單位）。
* 只有原文，沒有白話。
"""
import io
import json
import os

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(B, '行事鈔資持記_分段材料_卷首_第01篇_20261129')
JI = os.path.join(B, '定稿', 'zhichi_cbeta.jsonl')
CHAO = os.path.join(B, '定稿', 'xingshichao.jsonl')
MAXU = 204          # 卷首＋第01篇的記文 CBETA 段落上限（P1–P204）
CHAO_MAX = 110      # 卷首＋第01篇的鈔文舊分段上限（鈔1–鈔110）

PROMPT = '''## 提示詞（把本檔整份交給 AI，照下面做）

【任務】

這份材料是《行事鈔資持記》卷首＋第01篇（標宗顯德篇）的原文，分成兩部分：
- 一、鈔文（行事鈔）：鈔1–鈔110，照舊分段。
- 二、記文（資持記）：CBETA 段落 P1–P204，一段一單位（不可切、不可併）。

請把記文編到鈔文之間：一個「翻譯單元」＝鈔文（可多筆）＋它所解釋的記文（可多段），照合編閱讀順序排列。

【編排規則】

1. 鈔文照鈔編號由小到大；記文照 P 編號由小到大；兩邊都不得回頭、不得打亂原順序。
2. 記文一段（P）就是一個單位：不可切斷、不可跨段合併、不可改字。
3. 每段記文放在它所解釋的鈔文之後；若同時解釋多段鈔文，放在最後一段之後。
4. 卷首序文、釋篇名的記文（P1 起）排在最前面，放在第一筆鈔文之前。
5. 對應關係以文意為準；每段記文附的「現對鈔」是舊對位，可參考、也可修正。
6. 沒有對應記文的鈔文（如目次、科文）可單獨成單元，在 note 註明。
7. 每一筆鈔文（1–110）與每一個 P 段（1–204）都必須正好出現一次，不可漏、不可重複。
8. 不翻譯、不改字，只決定順序與分組。

【輸出格式】

只輸出一個 JSON 區塊（```json ... ```），不要其他說明：

```json
{
  "scope": "卷首+第01篇",
  "units": [
    {"id": "u001", "chao": ["1", "2"], "ji": ["1"], "note": ""},
    {"id": "u002", "chao": ["3"], "ji": [], "note": ""},
    {"id": "u003", "chao": [], "ji": ["2", "3"], "note": ""}
  ]
}
```

- id：依輸出順序 u001、u002…
- chao：此單元包含的鈔文編號（可空陣列）
- ji：此單元包含的記文 P 編號（可空陣列）
- 一個單元至少要有一個 chao 或 ji；沒有要說明時 note 寫空字串。

【輸出前自我檢查】

- 鈔文共 110 筆、記文共 204 段，全部都要出現且各只出現一次。
- 鈔文與記文都照編號遞增，沒有回頭。
- 記文段落完整，沒有被切開。
- 最後補一行：`units 共 N 個；鈔文 110/110；記文 204/204`
'''


def main():
    units = [json.loads(x) for x in io.open(JI, encoding='utf-8') if x.strip()]
    units = sorted([u for u in units if 1 <= int(u['key']) <= MAXU], key=lambda u: int(u['key']))
    chao = [json.loads(x) for x in io.open(CHAO, encoding='utf-8') if x.strip()]
    chao = [r for r in chao if str(r.get('key', '')).isdigit() and int(r['key']) <= CHAO_MAX]
    chao.sort(key=lambda r: int(r['key']))

    if os.path.isdir(OUT):
        for fn in os.listdir(OUT):
            if fn.endswith('.md') or fn.endswith('.json'):
                os.remove(os.path.join(OUT, fn))
    else:
        os.makedirs(OUT)

    head_common = [
        '- 記文（資持記）＝ CBETA 段落 P1–P%d，一段一單位（不用舊分段）。' % MAXU,
        '- 鈔文（行事鈔）＝ 舊分段 鈔1–鈔%d。' % CHAO_MAX,
        '- 只有原文，沒有白話；不改字。',
    ]

    # 一、鈔文原文（舊分段）
    lines = ['# 行事鈔資持記 卷首＋第01篇 分段材料（原文）', ''] + head_common + ['',
             '---', '', '## 一、鈔文原文（行事鈔・舊分段）', '']
    chao_body = lines[:]
    for r in chao:
        lines += ['### 鈔%s　%s／%s' % (r['key'], r.get('vol') or '', r.get('chunk') or ''), '',
                  '【鈔文】' + (r.get('source') or '').strip(), '']
    io.open(os.path.join(OUT, '鈔文_原文.md'), 'w', encoding='utf-8', newline='\n').write(
        '\n'.join(lines).rstrip() + '\n')

    # 二、記文分段（CBETA 段落）
    lines = ['# 行事鈔資持記 卷首＋第01篇 分段材料（原文）', ''] + head_common + ['',
             '---', '', '## 二、記文分段（資持記・CBETA 段落）', '']
    ji_body = lines[:]
    for u in units:
        cand = '、'.join(str(x) for x in (u.get('chao') or [])) or '—'
        lines += ['### P%s　現對鈔：%s' % (u['key'], cand), '',
                  '【記文】' + (u.get('source') or '').strip(), '']
    io.open(os.path.join(OUT, '記文_分段材料.md'), 'w', encoding='utf-8', newline='\n').write(
        '\n'.join(lines).rstrip() + '\n')

    # 三、AI 重編材料（提示詞＋鈔文＋記文）
    io.open(os.path.join(OUT, '提示詞_重編.md'), 'w', encoding='utf-8', newline='\n').write(
        PROMPT + '\n')
    comb = ['# 行事鈔資持記 卷首＋第01篇 重編材料（給 AI）', '', PROMPT, '---', '',
            '## 材料說明（勿輸出）', '',
            '- 本檔＝提示詞＋鈔文舊分段（110 筆）＋記文 CBETA 段落（204 段）；整份貼給 AI 即可重編。',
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
    io.open(os.path.join(OUT, 'AI重編材料_卷首第01篇.md'), 'w', encoding='utf-8',
            newline='\n').write('\n'.join(comb).rstrip() + '\n')

    data = dict(book='行事鈔資持記', scope='卷首＋第01篇',
                rule='記文用CBETA段落（P），鈔文用舊分段（鈔）',
                ji=[dict(p=u['key'], chao=u.get('chao') or [], source=u['source']) for u in units],
                chao=[dict(key=r['key'], vol=r.get('vol'), chunk=r.get('chunk'),
                           source=(r.get('source') or '').strip()) for r in chao])
    io.open(os.path.join(OUT, '分段對照.json'), 'w', encoding='utf-8',
            newline='\n').write(json.dumps(data, ensure_ascii=False, indent=1))

    readme = ['# 行事鈔資持記 卷首＋第01篇 分段材料（原文，供重編）', '',
              '- 記文（資持記）：**CBETA 段落 P1–P%d**，一段一單位（不用舊的 row 分段）。' % MAXU,
              '- 鈔文（行事鈔）：**舊分段 鈔1–鈔%d**。' % CHAO_MAX,
              '- 只有原文，沒有白話。',
              '',
              '## 檔案', '',
              '- `記文_分段材料.md`：記文 P1–P204 原文（附「現對鈔」舊對位供參考）。',
              '- `鈔文_原文.md`：鈔文 1–110 原文（舊分段）。',
              '- `AI重編材料_卷首第01篇.md`：提示詞＋鈔文＋記文，整份貼給 AI 就能重編。',
              '- `提示詞_重編.md`：單獨的提示詞。',
              '- `分段對照.json`：機器可讀版（P 段、舊對位候選、鈔文）。']
    io.open(os.path.join(OUT, 'README.md'), 'w', encoding='utf-8', newline='\n').write(
        '\n'.join(readme) + '\n')
    print('WROTE', OUT, 'ji', len(units), 'chao', len(chao))


if __name__ == '__main__':
    main()
