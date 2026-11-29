# -*- coding: utf-8 -*-
"""把 CBETA T40n1805 的 <p> 段落定位到 TXT/資持記 的漢字流（H），
產出每段的 H 起訖，供「定稿重組＝一段一個單位」使用。"""
import io
import json
import os
import re

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
XML = os.path.join(B, '_src', 'xml', 'T40n1805.xml')
TXT = os.path.join(B, 'TXT', '資持記')
OUT = os.path.join(B, '定稿', '資持記_CBETA段落對照_20261129.json')
HAN = re.compile(r'[\u4e00-\u9fff]')


def han(s):
    return ''.join(HAN.findall(s))


def load_h():
    raw = ''
    for f in sorted(os.listdir(TXT)):
        if f.endswith('.txt'):
            raw += io.open(os.path.join(TXT, f), encoding='utf-8').read()
    return han(raw)


def parse_paragraphs():
    s = io.open(XML, encoding='utf-8').read()
    i_body = s.find('<body')
    i_back = s.find('<back')
    body = s[i_body:i_back if i_back > 0 else len(s)]
    paras = []
    cur, in_p, depth = [], False, 0
    pos = 0
    for m in re.finditer(r'<[^>]*>', body):
        text = body[pos:m.start()]
        if text:
            cur.append(text)
        tag = m.group(0)
        if re.match(r'<p[\s>]', tag):
            in_p, cur = True, []
        elif tag.startswith('</p>'):
            txt = ''.join(cur)
            paras.append(txt)
            in_p = False
            cur = []
        pos = m.end()
    return paras


def main():
    H = load_h()
    paras = parse_paragraphs()
    print('paragraphs:', len(paras))
    recs = []
    ptr = 0
    miss = 0
    for idx, ptext in enumerate(paras, 1):
        hp = han(ptext)
        if not hp:
            recs.append(dict(pid=idx, start=-1, end=-1, han=0, exact=False, text=ptext[:40]))
            continue
        j = H.find(hp, ptr)
        if j >= 0:
            recs.append(dict(pid=idx, start=j, end=j + len(hp), han=len(hp),
                             exact=True, text=ptext[:40]))
            ptr = j + len(hp)
            continue
        # 退化：用前 12 字找起點，長度照 han 數推定
        probe = hp[:12]
        j = H.find(probe, ptr)
        if j < 0:
            j = H.find(probe)
        miss += 1
        recs.append(dict(pid=idx, start=j, end=(j + len(hp)) if j >= 0 else -1,
                         han=len(hp), exact=False, text=ptext[:40]))
        if j >= 0:
            ptr = j + len(hp)
    exact = sum(1 for r in recs if r['exact'])
    print('located exact:', exact, '| fallback:', miss, '| unlocated:',
          sum(1 for r in recs if r['start'] < 0))
    print('H len:', len(H), '| covered han:', sum(r['han'] for r in recs if r['start'] >= 0))
    # 檢查段落重疊
    bad = 0
    last = -1
    for r in recs:
        if r['start'] >= 0:
            if r['start'] < last:
                bad += 1
            last = max(last, r['end'])
    print('overlaps:', bad)
    io.open(OUT, 'w', encoding='utf-8', newline='\n').write(
        json.dumps(recs, ensure_ascii=False, indent=0))
    print('WROTE', OUT)


if __name__ == '__main__':
    main()
