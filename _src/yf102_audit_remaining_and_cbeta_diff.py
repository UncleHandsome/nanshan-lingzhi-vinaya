# -*- coding: utf-8 -*-
"""義鈔收尾稽核：REVIEW 58/59 殘留項 + CBETA X44n0747 逐字 diff（只讀）。"""
import collections
import difflib
import html
import io
import json
import os
import re
from html.parser import HTMLParser

B = r'C:\Users\lionc\OneDrive\桌面\XW\三大部'
Y = os.path.join(B, '定稿', 'yichao.jsonl')
OUT = os.path.join(B, '_src', 'yf102_audit_out.txt')


class TextCollector(HTMLParser):
    """取出 CBETA HTML 中正文 t span 與 gaijiAnchor 的文字，略過 lb/footnote。"""

    def __init__(self):
        HTMLParser.__init__(self)
        self.buf = []
        self.t_depth = 0
        self.g_depth = 0

    def handle_starttag(self, tag, attrs):
        d = dict(attrs)
        cls = (d.get('class') or '').split()
        if tag == 'span' and 't' in cls:
            self.t_depth += 1
        if tag == 'a' and 'gaijiAnchor' in cls:
            self.g_depth += 1

    def handle_endtag(self, tag):
        if tag == 'span' and self.t_depth:
            self.t_depth -= 1
        if tag == 'a' and self.g_depth:
            self.g_depth -= 1

    def handle_data(self, data):
        if self.t_depth or self.g_depth:
            self.buf.append(data)


def load_rows():
    with io.open(Y, encoding='utf-8') as f:
        return [json.loads(x) for x in f if x.strip()]


def cbeta_plain(juan):
    p = os.path.join(B, '_src', 'cbeta_X44n0747_juan%d.json' % juan)
    with io.open(p, encoding='utf-8') as f:
        doc = json.load(f)
    parser = TextCollector()
    parser.feed(doc['results'][0])
    return html.unescape(''.join(parser.buf))


def han(s):
    out = []
    for ch in s:
        o = ord(ch)
        if 0x3400 <= o <= 0x9FFF or 0xF900 <= o <= 0xFAFF:
            out.append(ch)
    return ''.join(out)


def all_text(r):
    vals = [r.get('source') or '', r.get('display_source') or '', r.get('translation') or '']
    for s in (r.get('segments') or []):
        vals.extend([s.get('source') or '', s.get('display_source') or '', s.get('translation') or ''])
    return '\n'.join(vals)


def main():
    rows = load_rows()
    blob = '\n'.join(all_text(r) for r in rows)
    lines = []

    lines.append('== REVIEW 58/59 殘留項稽核 ==')
    residual = [
        ('吡', 'p.73 吡/毀呰短註'),
        ('未受具成人', '未受具戒人'),
        ('垃', '竝'),
        ('樹椿', '樹樁'),
        ('案：', '按：'),
        ('(云云)', '（云云）'),
        ('南山五大部之五', '五大部序次'),
        ('標楷體', '內部建置資訊'),
        ('commit', '內部建置資訊'),
        ('05:11', '內部建置資訊'),
        ('撰／述', '撰'),
        ('嚮賺帳慢', '嚮㡘帳幔'),
        ('線餅', '綿絣'),
        ('綿擇', '綿絣'),
        ('染辯毛', '染擗毛'),
        ('過量衣服', '過量衣房'),
        ('尼悉厚重', '尼惑厚重'),
        ('其他食', '共他食'),
        ('得作地數', '地敷'),
        ('往徵僧者名言', '往徹僧者名言'),
        ('伏待御狀', '伏侍御狀'),
        ('［自相］', '底本方括號人名'),
        ('〔自相〕', '底本方括號人名（需按語）'),
        ('〔玄靈〕', '底本方括號人名（需按語）'),
        ('此處原典文字殘缺', '附錄殘損按語'),
        ('校勘體例', '凡例'),
        ('異體', '凡例'),
    ]
    for pat, name in residual:
        lines.append('%-24s %-20s %d' % (pat, name, blob.count(pat)))

    lines.append('')
    lines.append('== CBETA X44n0747 逐字 diff（正規化：只留漢字）==')
    cb = cbeta_plain(1) + cbeta_plain(2)
    yc = ''.join(r.get('source') or '' for r in rows[3:])  # 略去前三筆編輯說明，由題署開始對齊
    cbn = han(cb)
    ycn = han(yc)
    lines.append('CBETA 漢字數 %d；定稿 source 漢字數 %d' % (len(cbn), len(ycn)))

    spans = []
    off = 0
    for r in rows[3:]:
        n = len(han(r.get('source') or ''))
        spans.append((off, off + n, r.get('key')))
        off += n

    def key_at(pos):
        for a, b, k in spans:
            if a <= pos < b:
                return k
        return '?'

    sm = difflib.SequenceMatcher(None, cbn, ycn, autojunk=False)
    ops = [op for op in sm.get_opcodes() if op[0] != 'equal']
    lines.append('差異區段數 %d' % len(ops))
    lines.append('差異類型 %s' % dict(collections.Counter(op[0] for op in ops)))
    for tag, i1, i2, j1, j2 in ops:
        c0 = cbn[max(0, i1 - 18):min(len(cbn), i2 + 18)]
        y0 = ycn[max(0, j1 - 18):min(len(ycn), j2 + 18)]
        lines.append('%s key=%s CB[%d:%d]=%r YC[%d:%d]=%r' %
                     (tag, key_at(j1), i1, i2, cbn[i1:i2], j1, j2, ycn[j1:j2]))
        lines.append('  CB上下文 %s' % c0)
        lines.append('  YC上下文 %s' % y0)

    with io.open(OUT, 'w', encoding='utf-8') as f:
        f.write('\n'.join(lines) + '\n')
    print('已寫出 %s' % OUT)
    print('CBETA 漢字數 %d；定稿 source 漢字數 %d；差異區段 %d' % (len(cbn), len(ycn), len(ops)))
    print('殘留項：')
    for line in lines[2:2 + len(residual)]:
        print(line)


if __name__ == '__main__':
    main()
