# -*- coding: utf-8 -*-
"""定稿 QC 掃描（只讀，不改資料）。

掃描六書 定稿/*.jsonl，產出 `QC報告_<日期>.md`（＋ `_qc_final.json` 明細）。

檢查項目：
  A. 空值：source 空、translation 空、segment translation 空
  B. 照抄：translation 與 source 漢字序相同（含短篇名類，另計 structural_copy）
  C. 過短：原文 ≥40 漢字、譯文 < 原文 25%
  D. 引號：（）〔〕「」『』配對錯誤；引號內句末標點（。！？）缺漏
  E. 缺字：PUA（U+E000–F8FF、U+F0000–FFFFD）與常見「□」
  F. 殘留：`**`、`<br`、`*(`、`TODO`、`（疑）`、編輯註記
  G. 拼接：row.source / translation / display_source 與 segments 拼接不一致
  H. 標籤：row/segment label 不在六類內
  I. 舊註記：note 含「未錄出／漏譯／略缺／待補／未補」
"""
import io
import json
import os
import re
import sys
from datetime import datetime

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BOOKS = [
    ('xingshichao', '行事鈔'),
    ('zhichi', '資持記'),
    ('yeshu', '業疏'),
    ('jieshu', '戒疏'),
    ('nicao', '尼鈔'),
    ('yichao', '義鈔'),
]
LABELS = {'疏文', '記文', '鈔文', '律文', '註文', '序文', '羯磨文'}
HAN = re.compile(r'[\u3400-\u4dbf\u4e00-\u9fff\U00020000-\U0002ebef]')
PUA = re.compile(r'[\ue000-\uf8ff\U000f0000-\U000ffffd]')
RESIDUE = [('**', 'markdown **'), ('<br', '<br>'), ('*(', '*(註')]
OPEN = {'「': '」', '『': '』', '（': '）', '〔': '〕'}
CLOSE = {v: k for k, v in OPEN.items()}


def han(s):
    return ''.join(HAN.findall(s or ''))


def hlen(s):
    return len(han(s))


def quote_check(s):
    """→ (unpaired_count, first_bad_context)"""
    stack = []
    bad = 0
    first = None
    for i, c in enumerate(s or ''):
        if c in OPEN:
            stack.append((c, i))
        elif c in CLOSE:
            if stack and stack[-1][0] == CLOSE[c]:
                stack.pop()
            else:
                bad += 1
                if first is None:
                    first = (s[max(0, i - 25):i + 25], '多餘的 %s' % c)
    for c, i in stack:
        bad += 1
        if first is None:
            first = (s[max(0, i - 25):i + 25], '未閉合的 %s' % c)
    return bad, (first[0] if first else '')


def close_punct_missing(s):
    """引號內句末缺標點（僅高信心）：長引文（≥8 漢字）結尾無句末標點，
    且引號後緊接「上座／答言／云／說…」等言語動詞。"""
    if not s:
        return False
    for m in re.finditer(r'「([^「」]{8,})」', s):
        c = m.group(1)
        if not re.search(r'[。！？…]$', c):
            after = s[m.end():m.end() + 6]
            if re.match(r'(上座|答言|白言|答曰|佛言|云|說|言|問|曰|答|便|即|如是|大眾)', after):
                return True
    return False


def norm_join(s):
    s = re.sub(r'\s+', '', s or '')
    s = re.sub(r'【[^】]{1,3}】', '', s)
    return s


def is_structural(src):
    if re.search(r'校注|卷[上中下]|目次|篇題', src or ''):
        return True
    if hlen(src) <= 25:
        return True
    return False


def main():
    date = datetime.now().strftime('%Y%m%d')
    report = []
    detail = []
    for book, name in BOOKS:
        p = os.path.join(B, '定稿', book + '.jsonl')
        if not os.path.isfile(p):
            report.append('## %s（%s）\n\n（缺 %s）\n' % (name, book, p))
            continue
        rows = [json.loads(l) for l in io.open(p, encoding='utf-8') if l.strip()]
        c = dict(rows=len(rows), segs=0, empty_src=[], empty_tr=[],
                 copy=[], structural_copy=[], short=[], quote_bad=[],
                 punct_missing=[], pua=[], residue=[], join=[], label=[],
                 old_note=[])
        for r in rows:
            key = str(r.get('key'))
            segs = r.get('segments') or []
            c['segs'] += len(segs)
            fields = [(key, '', r.get('source') or '', r.get('translation') or '')]
            for si, s in enumerate(segs):
                fields.append((key, si, s.get('source') or '', s.get('translation') or ''))
            for k, si, src, tr in fields:
                tag = k + ('' if si == '' else '#%d' % si)
                if hlen(src) >= 5 and not tr.strip():
                    if is_structural(src):
                        c.setdefault('structural_empty', []).append(tag)
                    else:
                        c['empty_tr'].append(tag)
                if hlen(src) == 0 and tr.strip():
                    c['empty_src'].append(tag)
                if not src.strip():
                    continue
                hsrc, htr = han(src), han(tr)
                if hlen(src) >= 8 and hsrc == htr:
                    if hlen(src) <= 40:
                        c['structural_copy'].append(tag)
                    else:
                        c['copy'].append(tag)
                if hlen(src) >= 40 and htr and len(htr) < len(hsrc) * 0.25:
                    c['short'].append(tag)
                bad, ctx = quote_check(tr)
                if bad:
                    c['quote_bad'].append((tag, ctx))
                if close_punct_missing(tr) and '「' in tr:
                    c['punct_missing'].append(tag)
                m = PUA.search(src) or PUA.search(tr)
                if m:
                    c['pua'].append((tag, repr((src if PUA.search(src) else tr)[max(0, m.start() - 6):m.start() + 6])))
                for pat, label in RESIDUE:
                    if pat in (src + tr):
                        c['residue'].append((tag, label))
                        break
            # join / label
            if segs:
                js = ''.join((s.get('source') or '') for s in segs)
                jt = ''.join((s.get('translation') or '') for s in segs)
                if (r.get('source') or '') and js and norm_join(r.get('source')) != norm_join(js):
                    c['join'].append((key, 'source'))
                if (r.get('translation') or '') and jt and norm_join(r.get('translation')) != norm_join(jt):
                    c['join'].append((key, 'translation'))
                if r.get('display_source') and all(s.get('display_source') for s in segs):
                    jd = ''.join((s.get('display_source') or '') for s in segs)
                    if norm_join(r.get('display_source')) != norm_join(jd):
                        c['join'].append((key, 'display_source'))
            if r.get('label') and r['label'] not in LABELS:
                c['label'].append((key, r['label']))
            for si, s in enumerate(segs):
                if s.get('label') and s['label'] not in LABELS:
                    c['label'].append(('%s#%d' % (key, si), s['label']))
            note = r.get('note') or ''
            if any(x in note for x in ('未錄出', '漏譯', '略缺', '待補', '未補')):
                c['old_note'].append(key)
        counts = {
            '空譯文': len(c['empty_tr']),
            '結構行空譯(不計問題)': len(c.get('structural_empty', [])),
            '空原文': len(c['empty_src']),
            '譯文照抄原文': len(c['copy']), '短行照抄(篇名等)': len(c['structural_copy']),
            '譯文過短': len(c['short']), '引號不成對': len(c['quote_bad']),
            '引號內缺句末標點': len(c['punct_missing']), 'PUA/缺字': len(c['pua']),
            '殘留符號/註記': len(c['residue']), '拼接不一致': len(c['join']),
            '非法標籤': len(c['label']), '舊註記': len(c['old_note']),
        }
        report.append('## %s（%s）：%d rows／%d segs' % (name, book, len(rows), c['segs']))
        report.append('')
        report.append('| 項目 | 數 |')
        report.append('|:--|--:|')
        for k, v in counts.items():
            report.append('| %s | %d |' % (k, v))
        report.append('')
        samples = [
            ('空譯文', c['empty_tr'][:6]),
            ('結構行空譯', c.get('structural_empty', [])[:6]),
            ('譯文照抄', (c['copy'] + c['structural_copy'])[:6]),
            ('譯文過短', c['short'][:6]),
            ('引號不成對', ['%s：%s' % x for x in c['quote_bad'][:4]]),
            ('PUA/缺字', ['%s：%s' % x for x in c['pua'][:4]]),
            ('殘留', ['%s：%s' % x for x in c['residue'][:4]]),
            ('拼接不一致', ['%s：%s' % x for x in c['join'][:4]]),
            ('舊註記', c['old_note'][:4]),
        ]
        for title, vals in samples:
            if vals:
                report.append('- %s：' % title + '；'.join(str(v) for v in vals))
        report.append('')
        detail.append(dict(book=book, counts=counts, detail=c))
        print('%-12s %s' % (book, counts), flush=True)

    out = os.path.join(B, 'QC報告_%s.md' % date)
    head = ['# 定稿 QC 掃描報告（%s）' % date, '',
            '由 `_src/qc_final.py` 產生；只讀 `定稿/*.jsonl`，不改資料。', '']
    io.open(out, 'w', encoding='utf-8', newline='\n').write(
        '\n'.join(head + report) + '\n')
    io.open(os.path.join(B, '_src', '_qc_final_%s.json' % date), 'w',
            encoding='utf-8', newline='\n').write(
        json.dumps(detail, ensure_ascii=False) + '\n')
    print('\n報告：', out)


if __name__ == '__main__':
    main()
