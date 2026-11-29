# -*- coding: utf-8 -*-
"""第02、03 篇「重作」用：行事鈔＋資持記 原文重編材料（只有原文）。

記文 = 定稿/zhichi_cbeta.jsonl（CBETA 段落，一段一單位，P 編號）
鈔文 = 定稿/xingshichao.jsonl（鈔文 key）
"""
import io
import json
import os
import re

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CHAO = os.path.join(B, '定稿', 'xingshichao.jsonl')
JI = os.path.join(B, '定稿', 'zhichi_cbeta.jsonl')
OUT = os.path.join(B, '行事鈔資持記_原文重編材料_第02_03篇_20261129')

HEAD_RE = re.compile(r'^(\d+\s*)?釋[\u4e00-\u9fff]{1,8}篇(?:\([^)]*\))?\s*釋[\u4e00-\u9fff]{1,8}篇\s*')


def prompt(no, title, ckeys, jkeys):
    """放在材料最前面的提示詞：叫 AI 把鈔文＋記文編成合編翻譯單元。"""
    cn, jn = len(ckeys), len(jkeys)
    c1, c2, c3, cend = ckeys[0], ckeys[1], ckeys[2], ckeys[-1]
    gaps = [k for k in ckeys if not k.isdigit()]
    crange_txt = '%s–%s' % (c1, cend) + ('＋' + '、'.join(gaps) if gaps else '')
    j1, jend = jkeys[0], jkeys[-1]
    return [
        '## 提示詞（把本檔整份交給 AI，照下面做）', '',
        '【任務】', '',
        '這份材料是《行事鈔資持記》第%02d篇%s的原文，分成兩部分：' % (no, title),
        '- 一、鈔文（行事鈔）：每段以「鈔<編號>」開頭。',
        '- 二、記文（資持記）：每段以「P<編號>」開頭，一段＝一個 CBETA 段落。',
        '',
        '請把兩部分編成「合編的翻譯單元」：照合編閱讀順序，把記文排進鈔文之間，',
        '讓每一段記文緊接在它所解釋的鈔文後面。',
        '',
        '【編排規則】', '',
        '1. 鈔文照鈔編號由小到大排；記文照 P 編號由小到大排；兩邊都不得回頭、不得打亂原順序。',
        '2. 記文一段（P）就是一個單位：不可切斷、不可跨段合併、不可改字。',
        '3. 每段記文放在它所解釋的鈔文之後；若同時解釋多段鈔文，放在最後一段之後。',
        '4. 對應關係以文意為準；每段記文附的「現對鈔」是舊對位，可參考、也可修正。',
        '5. 記文開頭釋篇名、科文的段落（P 段內含「釋××篇」者）排在本篇最前面，放在第一筆鈔文之前。',
        '6. 沒有對應鈔文的記文，依原順序放在最接近的位置，並在 note 註明。',
        '7. 不翻譯、不改字、不增刪；只決定順序與分組。',
        '8. 每個「鈔<編號>」與每個「P<編號>」都必須正好出現一次，不可漏、不可重複。',
        '',
        '【輸出格式】', '',
        '只輸出一個 JSON 區塊（```json ... ```），不要其他說明：', '',
        '```json',
        '{',
        '  "chapter": %d,' % no,
        '  "units": [',
        '    {"id": "%02d-001", "chao": ["%s", "%s"], "ji": ["%s"], "note": ""},' % (no, c1, c2, j1),
        '    {"id": "%02d-002", "chao": ["%s"], "ji": [], "note": ""},' % (no, c3),
        '    ...',
        '  ]',
        '}',
        '```',
        '',
        '- id：依輸出順序 %02d-001、%02d-002…' % (no, no),
        '- chao：這個單元包含的鈔文編號（可空陣列）',
        '- ji：這個單元包含的記文 P 編號（可空陣列）',
        '- 一個單元至少要有一個 chao 或 ji；沒有要說明的話 note 寫空字串。',
        '',
        '【輸出前自我檢查】', '',
        '- 鈔文共 %d 筆（%s）、記文共 %d 段（%s–%s），全部都要出現且各只出現一次。' % (cn, crange_txt, jn, j1, jend),
        '- 鈔文與記文都各自照編號遞增，沒有回頭。',
        '- 記文段落完整，沒有被切開。',
        '- 最後補一行：`units 共 N 個；鈔文 %d/%d；記文 %d/%d`' % (cn, cn, jn, jn),
        '']


def load(path):
    return [json.loads(x) for x in io.open(path, encoding='utf-8') if x.strip()]


def main():
    allrows = [r for r in load(CHAO) if (r.get('source') or '').strip()]
    chao = [r for r in allrows if str(r.get('key', '')).isdigit()]
    chao.sort(key=lambda r: int(r['key']))
    ji = load(JI)

    # 鈔文篇界：科文列「2 集僧通局篇(上一)」「3 足數眾相篇(上一)」「4 受欲是非篇(上一)」
    def chao_start(pat):
        for i, r in enumerate(chao):
            if re.match(pat, (r.get('source') or '').strip()):
                return i
        raise SystemExit('找不到鈔文篇界 %s' % pat)

    c2 = chao_start(r'^2\s*集僧通局篇')
    c3 = chao_start(r'^3\s*足數眾相篇')
    c4 = chao_start(r'^4\s*受欲是非篇')

    # 記文篇界
    def ji_start(name):
        for i, u in enumerate(ji):
            if ('釋%s篇' % name) in (u.get('source') or ''):
                return i
        raise SystemExit('找不到記文篇界 釋%s篇' % name)

    j2, j3, j4 = ji_start('集僧'), ji_start('足數'), ji_start('受欲')
    assert c2 < c3 < c4 and j2 < j3 < j4

    if not os.path.isdir(OUT):
        os.makedirs(OUT)

    def crange(ckeys):
        nums = [k for k in ckeys if k.isdigit()]
        gaps = [k for k in ckeys if not k.isdigit()]
        out = '鈔%s–鈔%s' % (nums[0], nums[-1])
        if gaps:
            out += '＋' + '、'.join('鈔' + g for g in gaps)
        return out

    chapters = []
    for no, name, title, ci, cj, ji_units in (
            (2, '集僧通局', '〈集僧通局〉', c2, c3, ji[j2:j3]),
            (3, '足數眾相', '〈足數眾相〉', c3, c4, ji[j3:j4])):
        base = chao[ci:cj]
        lo, hi = base[0]['raw_start'], base[-1]['raw_end']
        extra = [r for r in allrows
                 if not str(r.get('key', '')).isdigit() and lo <= r['raw_start'] < hi]
        cs = sorted(base + extra, key=lambda r: r['raw_start'])

        # 記文：篇題（科文）從第一段抽出，另列一行
        head = ''
        units = []
        for n, u in enumerate(ji_units):
            src = (u.get('source') or '').strip()
            if n == 0:
                m = HEAD_RE.match(src)
                if m:
                    head = m.group(0).strip()
                    src = src[m.end():].strip()
            units.append(dict(p=u['key'], old=list(u.get('old_keys') or []),
                              chao=[str(x) for x in (u.get('chao') or [])],
                              source=src,
                              full=u.get('source') or ''))

        lines = ['# 第0%d篇%s：行事鈔＋資持記 原文重編材料' % (no, title), '',
                 '- 鈔文：%d 筆（%s，含科文、篇題、補段）' % (len(cs), crange([r['key'] for r in cs])),
                 '- 記文：%d 段（P%s–P%s；CBETA 段落，一段一單位）' % (len(units), units[0]['p'], units[-1]['p']),
                 '- 全檔只有原文。`鈔…`、`P…` 是座標，之後切翻譯單元直接用。',
                 '']
        if head:
            lines += ['- 記文篇首科文（另列，不列入 P%s）：%s' % (units[0]['p'], head), '']
        lines += ['---', '']
        lines += prompt(no, title, [r['key'] for r in cs], [u['p'] for u in units])
        lines += ['---', '', '## 一、鈔文（行事鈔）', '']
        for r in cs:
            s = (r.get('source') or '').strip()
            kind = ''
            if re.match(r'^\d+\s*[^\s]{2,10}篇', s):
                kind = '｜科文'
            elif s.endswith('篇第%s' % '一二三四五六七八九十'[no - 1]):
                kind = '｜篇題'
            lines += ['### 鈔%s%s' % (r['key'], kind), '', s, '']
        lines += ['---', '', '## 二、記文（資持記）', '']
        if head:
            lines += ['篇題：%s' % head, '']
        for u in units:
            note = '舊 row %s' % '、'.join(u['old']) if u['old'] else '舊 row —'
            cc = '、'.join(u['chao']) if u['chao'] else '—'
            lines += ['### P%s｜%s｜現對鈔 %s' % (u['p'], note, cc), '', u['source'], '']

        fname = '第0%d篇_%s_原文重編材料.md' % (no, name)
        io.open(os.path.join(OUT, fname), 'w', encoding='utf-8',
                newline='\n').write('\n'.join(lines).rstrip() + '\n')
        chapters.append(dict(no=no, title=name, mark=title,
                             chao=[dict(key=r['key'], source=(r.get('source') or '').strip()) for r in cs],
                             ji=units))
        print(fname, 'chao', len(cs), 'ji', len(units))

    data = dict(book='行事鈔資持記', kind='原文重編材料', chapters=chapters)
    io.open(os.path.join(OUT, '材料對照.json'), 'w', encoding='utf-8',
            newline='\n').write(json.dumps(data, ensure_ascii=False, indent=1))

    tips = ['# 提示詞（把材料交給 AI 時用）', '',
            '把「第02篇…md」「第03篇…md」整份貼給 AI 即可：兩份的開頭都已經內嵌同一段提示詞，數字也填好了。',
            '若只想單獨複製提示詞，用下面對應篇的那一份。', '']
    for ch in chapters:
        tips += ['---', '']
        tips += prompt(ch['no'], ch['mark'], [c['key'] for c in ch['chao']], [u['p'] for u in ch['ji']])
    io.open(os.path.join(OUT, '提示詞.md'), 'w', encoding='utf-8',
            newline='\n').write('\n'.join(tips).rstrip() + '\n')

    readme = ['# 行事鈔資持記 原文重編材料（第02、03篇）', '',
              '第02篇、第03篇「重作」用的原文材料：只有原文，沒有白話。',
              '鈔文（行事鈔）與記文（資持記）分開列，座標是 `鈔<n>`（鈔文 key）與 `P<n>`（記文 CBETA 段落 key）。',
              '',
              '**每份材料開頭都已經放好提示詞**，整份貼給 AI 就能直接做；提示詞另存一份在 `提示詞.md`。',
              '',
              '| 檔 | 篇 | 鈔文 | 記文 |', '|:--|:--|--:|--:|']
    for ch in chapters:
        readme.append('| 第%02d篇_%s_原文重編材料.md | %s | %d | %d |'
                      % (ch['no'], ch['title'], ch['mark'], len(ch['chao']), len(ch['ji'])))
    readme += ['',
               '## 用法', '',
               '1. 記文一段＝一個 CBETA `<p>` 段落（P 編號）；鈔文一段＝一個鈔文 key（鈔編號）。',
               '2. 之後切翻譯單元，直接報座標，例如「鈔113～鈔114」「P208」；需要細切就報「P208 從〈上明布薩時〉切開」。',
               '3. 每段附的「舊 row」「現對鈔」只是座標參考，不是譯文。',
               '4. `材料對照.json` 是同一份內容的機器可讀版（含完整原文，含 P205 篇首科文）。',
               '',
               '## 說明', '',
               '- 篇首科文篇題（記文「2 釋集僧篇(上一下)釋集僧篇」等）另列為「篇題：…」，不列入 P 段。',
               '- 鈔文篇首另有科文列（「2 集僧通局篇(上一)」）與篇題列（「集僧通局篇第二」），照原樣保留。']
    io.open(os.path.join(OUT, 'README.md'), 'w', encoding='utf-8',
            newline='\n').write('\n'.join(readme) + '\n')
    print('WROTE', OUT)


if __name__ == '__main__':
    main()
