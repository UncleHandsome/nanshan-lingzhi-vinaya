# -*- coding: utf-8 -*-
"""清理業疏 21b_卷四之四_0042 記文譯文內誤植的重複區塊，並把其中的補註併回 0043–0051 對應段；
同時修正 21b_卷四之四_0046 疏文「《五分》」書名號誤植（TXT 底本作「五分中與一分者」）。
"""
import io
import json
import os
import re

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
YS = os.path.join(B, '定稿', 'yeshu.jsonl')
HDR = re.compile(r'(?m)^(21b_卷四之四_00\d\d)（(疏文|記文)）\s*$')


def main():
    rows = [json.loads(l) for l in io.open(YS, encoding='utf-8') if l.strip()]
    rm = {str(r['key']): r for r in rows}

    # A) 取出污染區塊
    r42 = rm['21b_卷四之四_0042']
    seg = r42['segments'][2]
    tr = seg.get('translation') or ''
    pos = tr.find('21b_卷四之四_0043（疏文）')
    if pos < 0:
        raise SystemExit('找不到重複區塊起點，中止')
    block = tr[pos:]
    seg['translation'] = tr[:pos].strip()
    print('0042 記文譯文', len(tr), '→', len(seg['translation']))

    # B) 解析區塊內的 18 段與補註
    ms = list(HDR.finditer(block))
    units = []
    for i, m in enumerate(ms):
        end = ms[i + 1].start() if i + 1 < len(ms) else len(block)
        body = block[m.end():end].strip()
        note = ''
        mm = re.search(r'補註：\s*(.*)$', body, re.S)
        if mm:
            note = mm.group(1).strip()
            body = body[:mm.start()].strip()
        units.append(dict(key=m.group(1), label=m.group(2), note=note))
    print('區塊段數', len(units))

    merged = 0
    for u in units:
        if not u['note']:
            continue
        r = rm.get(u['key'])
        if not r:
            print('SKIP 缺 row', u['key'])
            continue
        target = None
        for s in r.get('segments') or []:
            if (s.get('label') or '') == u['label']:
                target = s
                break
        if target is None:
            print('SKIP 缺段', u['key'], u['label'])
            continue
        old = (target.get('note') or '').strip()
        if u['note'][:30] in old:
            print('已有補註，略', u['key'], u['label'])
            continue
        target['note'] = (old + '\n' if old else '') + u['note']
        merged += 1
    print('併入補註', merged)

    # C) 修正 0046 疏文書名號
    r46 = rm['21b_卷四之四_0046']
    fixed = 0
    for s in r46.get('segments') or []:
        for f in ('source', 'display_source'):
            v = s.get(f) or ''
            nv = v.replace('乃至《五分》中與一分者', '乃至五分中與一分者')
            if nv != v:
                s[f] = nv
                fixed += 1
    print('0046 書名號修正欄位', fixed)

    # D) 重算受影響 row 的 translation
    for key in ['21b_卷四之四_0042'] + ['21b_卷四之四_%04d' % i for i in range(43, 52)]:
        r = rm.get(key)
        if r and r.get('segments'):
            r['translation'] = ''.join((s.get('translation') or '') for s in r['segments'])
            r['source'] = ''.join((s.get('source') or '') for s in r['segments'])
            r['display_source'] = ''.join((s.get('display_source') or '') for s in r['segments'])

    backup = os.path.join(B, '定稿', '_備份_yeshu_before_dupfix_20261201.jsonl')
    if not os.path.isfile(backup):
        io.open(backup, 'w', encoding='utf-8', newline='\n').write(
            '\n'.join(json.dumps(x, ensure_ascii=False) for x in
                      [json.loads(l) for l in io.open(YS, encoding='utf-8') if l.strip()]) + '\n')
    io.open(YS, 'w', encoding='utf-8', newline='\n').write(
        '\n'.join(json.dumps(x, ensure_ascii=False) for x in rows) + '\n')

    # 驗證
    bad = [str(x['key']) for x in rows
           if '21b_卷四之四_' in ((x.get('translation') or '')
                                  + ''.join((s.get('translation') or '') for s in x.get('segments') or []))]
    print('驗證：殘留區塊 rows', bad)


if __name__ == '__main__':
    main()
