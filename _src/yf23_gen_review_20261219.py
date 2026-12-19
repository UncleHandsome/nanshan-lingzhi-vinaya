# -*- coding: utf-8 -*-
"""重生 _src/補譯審閱_20261219.md（yf21 修正後版）：4 段補譯＋32 條按語，皆從定稿即時取。"""
import io
import json
import os
import re

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
Y = [json.loads(x) for x in io.open(os.path.join(B, '定稿', 'yeshu.jsonl'), encoding='utf-8') if x.strip()]
J = [json.loads(x) for x in io.open(os.path.join(B, '定稿', 'jieshu.jsonl'), encoding='utf-8') if x.strip()]


def find(key):
    for rows in (Y, J):
        for r in rows:
            if r['key'] == key:
                return r
    raise KeyError(key)


def note_of(r):
    for s in r['segments']:
        t = s.get('translation') or ''
        m = re.search(r'（按：.*$', t, re.S)
        if m:
            return s, m.group(0).strip()
    return None, None


out = ['# AI 補譯與新增校註 審閱材料（2026-12-19，yf21 修正版）\n',
       '範圍：yf9–yf12 由 AI 助手自行補寫的譯文與新增「（按：…）」校註。譯文其餘修改（措辭、標點、標籤）不列。本版已依 REVIEW 修正：補譯 2 段（`17b_0089`、`09b_0089`）、按語 16 條（必改 6、建議修訂 10）。\n',
       '## 一、AI 自行補譯（4 段）\n']
for key, why in [
    ('09b_卷二下之二_0089', '疏文漏譯，yf10 依原文全段補譯；yf21 依 REVIEW 改譯（「三時」釋、三、四聚）'),
    ('14a_卷三之三_0054', '原文「餘解如下。」四字漏列，yf11 補段'),
    ('17b_卷三之六_0089', '原文「厭禱如前。」四字漏列，yf11 補段；yf21 依 REVIEW 改譯（殺戒方便罪相，非開緣）'),
    ('21a_卷四之四_0000', '卷題列 yf10 補卷題段'),
]:
    r = find(key)
    s = r['segments'][0]
    out.append('### %s `%s`（%s）\n' % ('戒疏' if key.startswith('09b') else '業疏', key, s.get('label', '')))
    out.append('- 事由：%s\n' % why)
    out.append('- 原文：%s\n' % (s.get('source') or '').strip().replace('\n', ' '))
    out.append('- 譯文：%s\n' % (s.get('translation') or '').strip().replace('\n', ' '))
out.append('')

KEYS = [
    ('yeshu', '22a_卷四之五_0001'), ('yeshu', '22a_卷四之五_0011'), ('yeshu', '20b_卷四之三_0025'),
    ('yeshu', '22b_卷四之五_0005'), ('yeshu', '20a_卷四之三_0032'), ('yeshu', '20b_卷四之三_0063'),
    ('yeshu', '業疏-G20'),
    ('jieshu', '22b_卷四之五_0026'), ('jieshu', '22b_卷四之五_0017'), ('jieshu', '09a_卷二下之二_0041'),
    ('jieshu', '09b_卷二下之二_0001'), ('jieshu', '09b_卷二下之二_0048'), ('jieshu', '09a_卷二下之二_0023'),
    ('jieshu', '09d_卷二下之二_0016'), ('jieshu', '09d_卷二下之二_0017'), ('jieshu', '09c_卷二下之二_0021'),
    ('jieshu', '09c_卷二下之二_0023'), ('jieshu', '09d_卷二下之二_0007'), ('jieshu', '09b_卷二下之二_0065'),
    ('jieshu', '21c_卷四下之三_0049'), ('jieshu', '21b_卷四下之三_0004'), ('jieshu', '21c_卷四下之三_0053'),
    ('jieshu', '20c_卷四下之二_0153'), ('jieshu', '21a_卷四下之三_0077'), ('yeshu', '15a_卷三之四_0040'),
    ('yeshu', '15b_卷三之四_0003'), ('jieshu', '18a_卷四上之三_0018'), ('jieshu', '18c_卷四上之三_0025'),
    ('yeshu', '03a_卷一之三_0027'), ('yeshu', '03a_卷一之三_0036'), ('yeshu', '22b_卷四之五_0079'),
    ('jieshu', '10c_卷三上之一_0006'),
]
out.append('## 二、AI 新增的校註按語（32 條，依 REVIEW 編號排序）\n')
out.append('每條附所在段原文與段別；按語已寫入該段譯文末尾。\n')
for n, (book, key) in enumerate(KEYS, 1):
    r = find(key)
    s, note = note_of(r)
    out.append('### %d. `%s`（%s，%s）\n' % (n, key, '戒疏' if book == 'jieshu' else '業疏', s.get('label', '')))
    out.append('- 原文：%s\n' % (s.get('source') or '').strip().replace('\n', ' '))
    out.append('- 按語：%s\n' % note)
s = '\n'.join(out) + '\n'
io.open(os.path.join(B, '_src', '補譯審閱_20261219.md'), 'w', encoding='utf-8', newline='\n').write(s)
print('written', len(s), 'notes', len(KEYS))
