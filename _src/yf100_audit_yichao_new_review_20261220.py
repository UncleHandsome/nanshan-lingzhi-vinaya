# -*- coding: utf-8 -*-
"""新增兩輪拾毗尼義鈔 REVIEW 只讀審計（yf100）。

輸出 _src/yf100_audit_out.txt，逐項列出命中列、欄位與上下文。
"""
import io
import json
import os
import re

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(B, '定稿', 'yichao.jsonl')
OUT = os.path.join(B, '_src', 'yf100_audit_out.txt')

rows = [json.loads(x) for x in io.open(P, encoding='utf-8') if x.strip()]
idx = {r['key']: i for i, r in enumerate(rows)}

PATTERNS = [
    ('缺字組字式', r'［月\*\(臣-巨\)\*辛］|\[月\*\(臣-巨\)\*辛\]'),
    ('滅誤作減', r'減'),
    ('珍應殄', r'無諍珍|正珍於諍'),
    ('撲應揲', r'撲'),
    ('尼薩者', r'尼薩者'),
    ('嚮賺帳慢', r'嚮賺帳慢'),
    ('四分之前十五日', r'四分之[：:]若前十五日|前十五日已過'),
    ('線餅綿擇', r'線餅|綿擇'),
    ('染辯毛', r'染辯毛|辦理羊毛'),
    ('過量衣服', r'過量衣服'),
    ('七日藥有問無答', r'何故畜七日藥亦重'),
    ('觀軍宿戒括註', r'明相未出前'),
    ('不應爾如法治', r'不應爾[、，]如法治|「不應爾」、「如法治」'),
    ('三十捨墮門數', r'略存二門|第三隨難別解者'),
    ('附錄標籤', r'No\. 747-B|唐法寶律師批'),
    ('案號按語', r'案：'),
    ('半形云云', r'\(云云\)'),
    ('垃應竝', r'垃'),
    ('未受具成人', r'未受具成人'),
    ('尼悉厚重', r'尼悉厚重'),
    ('其他食', r'其他食'),
    ('地數', r'得作地數|不得作地數'),
    ('往徵僧者名言', r'往徵僧者名言'),
    ('伏待御狀', r'伏待御狀'),
    ('樹椿', r'樹椿'),
    ('艸淨水淨艸水', r'艸淨水|淨艸水'),
    ('撿校檢校', r'撿校|檢校'),
    ('勿捨勿舍', r'勿捨|勿舍'),
    ('鍼筒針筒', r'鍼筒|針筒'),
    ('五大部序', r'南山五大部[之]?[四五]'),
    ('殘損字跡', r'［自相］|［玄靈］|蒙彼國王城之慧明寺'),
    ('閻王信心', r'閻王信心'),
    ('問縷', r'問縷'),
    ('犯提省稱', r'轉許僧物犯提'),
    ('吡省訛', r'吡、同、欲'),
]

FIELDS = ('source', 'display_source', 'translation')


def contexts(v, pat, w=45):
    out = []
    for m in re.finditer(pat, v):
        out.append(v[max(0, m.start() - w):m.end() + w].replace('\n', '\\n'))
    return out


with io.open(OUT, 'w', encoding='utf-8', newline='\n') as f:
    for name, pat in PATTERNS:
        f.write('\n===== %s (%s) =====\n' % (name, pat))
        total = 0
        for i, r in enumerate(rows):
            for field in FIELDS:
                v = r.get(field) or ''
                ctxs = contexts(v, pat)
                if ctxs:
                    total += len(ctxs)
                    f.write('[%d] %s %s\n' % (i, r['key'], field))
                    for c in ctxs:
                        f.write('  ' + c + '\n')
            for j, s in enumerate(r.get('segments') or []):
                for field in FIELDS[1:]:
                    v = s.get(field) or ''
                    ctxs = contexts(v, pat)
                    if ctxs:
                        total += len(ctxs)
                        f.write('[%d] %s seg%d.%s\n' % (i, r['key'], j, field))
                        for c in ctxs:
                            f.write('  ' + c + '\n')
        f.write('-- TOTAL %d\n' % total)

print('審計結果已寫入', OUT)
