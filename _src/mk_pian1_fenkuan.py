# -*- coding: utf-8 -*-
"""行事鈔資持記 卷首＋第01篇：分段材料（原文，供重編）。

* 依 CBETA 段落（zhichi_cbeta 單位 P1–P204）為現行分段
* 每段的原文照「長段切碎的舊 row 片段」切開顯示（〔舊N〕〔舊N·seg〕…），
  讓使用者可以按片段重編／重切
* 另出「長段切碎原文」平地清單、鈔文原文（鈔1–鈔110）、對照 JSON
"""
import io
import json
import os
import re
import sys

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(B, '_src'))
from zhichi_cut import cut_source  # noqa: E402

OUT = os.path.join(B, '行事鈔資持記_分段材料_卷首_第01篇_20261129')
JI = os.path.join(B, '定稿', 'zhichi_cbeta.jsonl')
OLD = os.path.join(B, '定稿', 'zhichi.jsonl')
CHAO = os.path.join(B, '定稿', 'xingshichao.jsonl')
MAXU = 204          # 卷首＋第01篇的記文單位上限
CHAO_MAX = 110      # 卷首＋第01篇的鈔文 key 上限
FILESIZE = 80000    # 每個 md 檔字元上限

PROMPT = '''## 提示詞（把本檔整份交給 AI，照下面做）

【任務】

這份材料是《行事鈔資持記》卷首＋第01篇（標宗顯德篇）的原文，分成兩部分：
- 一、記文分段（資持記）：CBETA 段落 P1–P204；每段原文再按「長段切碎的舊段」切成〔舊N〕片段。
- 二、鈔文（行事鈔）：鈔1–鈔110。

請把記文重編成「合編的翻譯單元」，並把每個單元對到它所解釋的鈔文。

【重編規則】

1. 記文片段照原順序，不可打亂、不可改字；一個單元可含多個連續片段。
2. 原本一個 P 段若太大或含不同主題，可切成多個單元；切點只能落在〔舊N〕片段之間，不可切斷片段內文。
3. 每個單元標明對應鈔文（可 0～多筆）：記文放在它所解釋的鈔文之後；卷首序文、釋篇名的記文放最前面。
4. 鈔文照鈔編號由小到大排；記文片段照原順序，不得回頭。
5. 每一筆鈔文（1–110）與每一個片段都必須正好出現一次，不可漏、不可重複。
6. 不翻譯、不改字，只決定分段與對位。

【輸出格式】

只輸出一個 JSON 區塊（```json ... ```），不要其他說明：

```json
{
  "scope": "卷首+第01篇",
  "units": [
    {"id": "u001", "chao": ["1", "2"], "pieces": ["舊1", "舊2"], "note": ""},
    {"id": "u002", "chao": ["3"], "pieces": ["舊5·1", "舊5·2"], "note": ""},
    ...
  ]
}
```

- id：依輸出順序 u001、u002…
- chao：此單元對應的鈔文編號（可空陣列）
- pieces：此單元包含的片段代號（照原文順序，如「舊15」「舊19·2」；可空陣列）
- 一個單元至少要有一個 chao 或 pieces；沒有要說明時 note 寫空字串。

【輸出前自我檢查】

- 片段共 NP 個、鈔文共 110 筆，全部都要出現且各只出現一次。
- 鈔文照編號遞增、記文片段照原文順序，都沒有回頭。
- 最後補一行：`units 共 N 個；片段 NP/NP；鈔文 110/110`
'''

HAN = re.compile(r'[\u4e00-\u9fff]')


def h(s):
    return len(HAN.findall(s or ''))


def build_pieces(units, rows):
    for u in units:
        rs, re_ = u['raw_start'], u['raw_end']
        out = []
        for r in rows:
            if r['raw_end'] <= rs:
                continue
            if r['raw_start'] >= re_:
                break
            a, b = max(r['raw_start'], rs), min(r['raw_end'], re_)
            if a >= b:
                continue
            src = r.get('source') or ''
            segs = r.get('segments') or []
            tot = h(src)
            if len(segs) > 1 and tot == r['raw_end'] - r['raw_start'] \
                    and sum(h(s.get('source')) for s in segs) == tot:
                acc = 0
                for si, s in enumerate(segs):
                    k1, k2 = acc, acc + h(s.get('source'))
                    acc = k2
                    oa, ob = max(k1, a - r['raw_start']), min(k2, b - r['raw_start'])
                    if oa < ob:
                        out.append(dict(old=str(r['key']), seg=si + 1,
                                        text=cut_source(src, oa, ob)))
            else:
                out.append(dict(old=str(r['key']), seg=0,
                                text=cut_source(src, a - r['raw_start'], b - r['raw_start'])))
        assert ''.join(p['text'] for p in out) == (u.get('source') or ''), u['key']
        u['pieces'] = out
    return units


def label(p):
    return '舊%s' % p['old'] + ('·%d' % p['seg'] if p['seg'] else '')


def write_chunks(prefix, lines, header_lines):
    """把 lines 依 FILESIZE 切成數檔；回傳寫出的檔名。"""
    parts, cur, size = [], [], 0
    for ln in lines:
        if size + len(ln) > FILESIZE and cur:
            parts.append(cur)
            cur, size = [], 0
        cur.append(ln)
        size += len(ln) + 1
    if cur:
        parts.append(cur)
    names = []
    for i, part in enumerate(parts, 1):
        fn = '%s_%02d.md' % (prefix, i) if len(parts) > 1 else '%s.md' % prefix
        io.open(os.path.join(OUT, fn), 'w', encoding='utf-8', newline='\n').write(
            '\n'.join(header_lines + part).rstrip() + '\n')
        names.append(fn)
    return names


def main():
    rows = [json.loads(x) for x in io.open(OLD, encoding='utf-8') if x.strip()]
    rows.sort(key=lambda r: r['raw_start'])
    units = [json.loads(x) for x in io.open(JI, encoding='utf-8') if x.strip()]
    units = sorted([u for u in units if 1 <= int(u['key']) <= MAXU], key=lambda u: int(u['key']))
    build_pieces(units, rows)

    chao = [json.loads(x) for x in io.open(CHAO, encoding='utf-8') if x.strip()]
    chao = [r for r in chao if str(r.get('key', '')).isdigit() and int(r['key']) <= CHAO_MAX]
    chao.sort(key=lambda r: int(r['key']))

    if os.path.isdir(OUT):
        for fn in os.listdir(OUT):
            if fn.endswith('.md') or fn.endswith('.json'):
                os.remove(os.path.join(OUT, fn))
    else:
        os.makedirs(OUT)

    total_h = sum(h(u['source']) for u in units)
    head = ['# 行事鈔資持記 卷首＋第01篇 分段材料（原文）', '',
            '- 記文：CBETA 段落 P1–P%d（%d 段、原文 %d 字）；每段照「長段切碎的舊 row 片段」切開，'
            '片段以〔舊N〕標示，方便重編／重切。' % (MAXU, len(units), total_h),
            '- 鈔文：鈔1–鈔%d（行事鈔卷首＋標宗顯德篇）。' % CHAO_MAX,
            '- 只有原文，沒有白話；不改字。', '', '---', '']

    # 一、記文分段材料（依 P 段，內含切碎片段）
    lines = ['## 一、記文分段（CBETA 段落 → 長段切碎片段）', '']
    for u in units:
        lines += ['### P%s　現對鈔：%s　舊 row %s–%s　%d 字'
                  % (u['key'], '、'.join(str(x) for x in (u.get('chao') or [])) or '—',
                     u['pieces'][0]['old'], u['pieces'][-1]['old'], h(u['source'])), '']
        for p in u['pieces']:
            lines += ['〔%s〕%s' % (label(p), p['text']), '']
    ji_files = write_chunks('記文_分段材料', lines, head)
    ji_body = lines[:]
    print('ji files', ji_files)

    # 二、記文長段切碎原文（平地清單）
    lines = ['## 二、記文長段切碎原文（依序，可自行重編）', '']
    for u in units:
        for p in u['pieces']:
            lines += ['〔%s〕%s' % (label(p), p['text']), '']
    flat_files = write_chunks('記文_長段切碎原文', lines, head)
    print('flat files', flat_files)

    # 三、鈔文原文
    lines = ['## 三、鈔文原文（行事鈔 卷首＋第01篇）', '']
    for r in chao:
        lines += ['### 鈔%s　%s／%s' % (r['key'], r.get('vol') or '', r.get('chunk') or ''), '',
                  '【鈔文】' + (r.get('source') or '').strip(), '']
    chao_files = write_chunks('鈔文_原文', lines, head)
    chao_body = lines[:]
    print('chao files', chao_files)

    # 四、AI 重編材料（提示詞＋記文分段＋鈔文原文，單檔即可整份貼給 AI）
    npieces = sum(len(u['pieces']) for u in units)
    prompt = PROMPT.replace('NP', str(npieces))
    io.open(os.path.join(OUT, '提示詞_重編.md'), 'w', encoding='utf-8', newline='\n').write(
        prompt + '\n')
    comb = ['# 行事鈔資持記 卷首＋第01篇 重編材料（給 AI）', '', prompt, '---', '',
            '## 材料說明（勿輸出）', '',
            '- 本檔＝提示詞＋記文分段＋鈔文原文；整份貼給 AI 即可做重編。',
            '- 記文 P1–P%d（%d 段、%d 字、%d 個〔舊N〕片段）；鈔文 鈔1–鈔%d。'
            % (MAXU, len(units), total_h, npieces, CHAO_MAX),
            '- 只有原文，沒有白話；不改字。', '', '---', '']
    comb += ji_body + [''] + ['## 二、鈔文原文（行事鈔 卷首＋第01篇）', ''] + chao_body[1:]
    io.open(os.path.join(OUT, 'AI重編材料_卷首第01篇.md'), 'w', encoding='utf-8',
            newline='\n').write('\n'.join(comb).rstrip() + '\n')
    print('AI material written')

    data = dict(book='行事鈔資持記', scope='卷首＋第01篇',
                ji=[dict(p=u['key'], chao=u.get('chao') or [], source=u['source'],
                         pieces=[dict(old=p['old'], seg=p['seg'], text=p['text']) for p in u['pieces']])
                    for u in units],
                chao=[dict(key=r['key'], vol=r.get('vol'), chunk=r.get('chunk'),
                           source=(r.get('source') or '').strip()) for r in chao])
    io.open(os.path.join(OUT, '分段對照.json'), 'w', encoding='utf-8',
            newline='\n').write(json.dumps(data, ensure_ascii=False, indent=1))

    readme = ['# 行事鈔資持記 卷首＋第01篇 分段材料（原文，供重編）', '',
              '- 記文：P1–P%d（%d 段、%d 字），每段照「長段切碎的舊 row 片段」切開，片段以〔舊N〕標示。' % (MAXU, len(units), total_h),
              '- 鈔文：鈔1–鈔%d。' % CHAO_MAX,
              '- 只有原文，沒有白話；片段拼回去與現行定稿逐字相同（程式已驗證 204/204）。',
              '',
              '## 檔案', '',
              '- `記文_分段材料_*.md`：照現行 CBETA 段落（P）列，段內再切成〔舊N〕片段。',
              '- `記文_長段切碎原文_*.md`：全部片段依原文順序平列，方便自己重編、重切。',
              '- `鈔文_原文.md`：鈔文 1–110 原文，可和記文對照。',
              '- `分段對照.json`：同一份資料的機器可讀版（P 段、片段、對應舊 row、鈔文）。',
              '',
              '## 給 AI 重編', '',
              '- `AI重編材料_卷首第01篇.md`：提示詞＋記文分段＋鈔文原文，整份貼給 AI 就能重編。',
              '- `提示詞_重編.md`：單獨的提示詞（要自己配材料時用）。']
    io.open(os.path.join(OUT, 'README.md'), 'w', encoding='utf-8', newline='\n').write(
        '\n'.join(readme) + '\n')
    print('WROTE', OUT, 'units', len(units), 'pieces', sum(len(u['pieces']) for u in units))


if __name__ == '__main__':
    main()
