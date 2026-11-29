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


def load(path):
    return [json.loads(x) for x in io.open(path, encoding='utf-8') if x.strip()]


def main():
    chao = [r for r in load(CHAO)
            if (r.get('source') or '').strip() and str(r.get('key', '')).isdigit()]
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

    chapters = []
    for no, name, title, ci, cj, ji_units in (
            (2, '集僧通局', '〈集僧通局〉', c2, c3, ji[j2:j3]),
            (3, '足數眾相', '〈足數眾相〉', c3, c4, ji[j3:j4])):
        cs = chao[ci:cj]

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
                 '- 鈔文：%d 筆（鈔%s–鈔%s，含科文、篇題）' % (len(cs), cs[0]['key'], cs[-1]['key']),
                 '- 記文：%d 段（P%s–P%s；CBETA 段落，一段一單位）' % (len(units), units[0]['p'], units[-1]['p']),
                 '- 全檔只有原文。`鈔…`、`P…` 是座標，之後切翻譯單元直接用。',
                 '']
        if head:
            lines += ['- 記文篇首科文（另列，不列入 P%s）：%s' % (units[0]['p'], head), '']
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

    readme = ['# 行事鈔資持記 原文重編材料（第02、03篇）', '',
              '第02篇、第03篇「重作」用的原文材料：只有原文，沒有白話。',
              '鈔文（行事鈔）與記文（資持記）分開列，座標是 `鈔<n>`（鈔文 key）與 `P<n>`（記文 CBETA 段落 key）。',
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
