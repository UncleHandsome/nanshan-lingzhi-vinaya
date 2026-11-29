# -*- coding: utf-8 -*-
"""篇2/3 定稿上網（v2）：
1) 定稿/zhichi.jsonl：舊 row 448–566（119 筆）整段換成 CBETA unit 205–321（117 筆），
   key 改用 5001–5117（render_zhichi 以 raw_start 排序，key 僅識別）。
2) 定稿/對位結果_20261125/pairs_v2_index.json：篇2/3 的 chao↔ji 對位改指新 row。
3) site_hebian.build_ji 改以 raw_start 排序（新 key 不在原數字序列）。
"""
import io
import json
import os
import shutil

B = '.'
D = os.path.join(B, '行事鈔資持記_翻譯材料_卷首_第03篇_20261129')
MAT = os.path.join(B, '行事鈔資持記_原文重編材料_第02_03篇_20261129')
Z = os.path.join(B, '定稿', 'zhichi.jsonl')
CB = os.path.join(B, '定稿', 'zhichi_cbeta.jsonl')
PAIRS = os.path.join(B, '定稿', '對位結果_20261125', 'pairs_v2_index.json')
ZB = os.path.join(B, '定稿', 'zhichi_before_pian23web_20261130.jsonl')
STAMP = '20261130'
OLD_LO, OLD_HI = 448, 566
NEW_KEY0 = 5000


def load_jsonl(p):
    return [json.loads(l) for l in io.open(p, encoding='utf-8') if l.strip()]


def dump_jsonl(rows, p):
    with io.open(p, 'w', encoding='utf-8', newline='\n') as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + '\n')


def char_at_han(s, n):
    """回傳第 n 個漢字之後的字元索引。"""
    c = 0
    for i, ch in enumerate(s):
        if '\u4e00' <= ch <= '\u9fff':
            c += 1
            if c >= n:
                return i + 1
    return len(s)


def cut_trans(tr, ratio):
    """依比例找最近的句末標點位置。"""
    import re as _re
    target = ratio * len(tr)
    cand = [m.end() for m in _re.finditer('[。！？；」』…]', tr)]
    if not cand:
        return int(target)
    return min(cand, key=lambda c: abs(c - target))


def main():
    cb = {str(u['key']): u for u in load_jsonl(CB)}
    # 以「上網前」的 zhichi 為底（保留其他卷原樣）
    z = load_jsonl(ZB if os.path.isfile(ZB) else Z)
    print('底本 rows', len(z))
    zm = {str(r['key']): r for r in z}
    # 448／566 為跨單元邊界的舊 row：只保留屬於相鄰篇的部分
    S205 = cb['205']['raw_start']
    E321 = cb['321']['raw_end']
    keep = {}
    r = zm['448']
    cutc = char_at_han(r['source'], S205 - r['raw_start'])
    keep['448'] = dict(r, segments=[], source=r['source'][:cutc].strip(), raw_end=S205,
                       translation=r['translation'][:cut_trans(
                           r['translation'], (S205 - r['raw_start']) /
                           (r['raw_end'] - r['raw_start']))].strip(),
                       display_source=r['source'][:cutc].strip())
    r = zm['566']
    cutc = char_at_han(r['source'], E321 - r['raw_start'])
    keep['566'] = dict(r, segments=[], source=r['source'][cutc:].strip(), raw_start=E321,
                       translation=r['translation'][cut_trans(
                           r['translation'], (E321 - r['raw_start']) /
                           (r['raw_end'] - r['raw_start'])):].strip(),
                       display_source=r['source'][cutc:].strip())
    kept = [r for r in z if not (OLD_LO < int(r['key']) < OLD_HI)]
    kept = [keep['448'] if str(r['key']) == '448'
            else (keep['566'] if str(r['key']) == '566' else r) for r in kept]
    print('移除舊 row', len(z) - len(kept))

    # 1) 新 row
    new_rows, key_of_unit = [], {}
    for i, uk in enumerate(range(205, 322)):
        u = cb[str(uk)]
        key = str(NEW_KEY0 + i + 1)
        key_of_unit[str(uk)] = key
        new_rows.append(dict(
            book=u['book'], book_id='zhichi', key=key, label='記文',
            source=u['source'], translation=u['translation'],
            revised='True', segments=[],
            raw_start=u['raw_start'], raw_end=u['raw_end'],
            vol=u['vol'], chunk=u['chunk'], loc_kind='cbeta_para',
            tr_source='xz233_20261130', display_source=u['source']))
    rows = sorted(kept + new_rows,
                  key=lambda r: (int(r['raw_start']), int(r['key'])))
    # 檢查 key 唯一
    assert len({r['key'] for r in rows}) == len(rows)
    dump_jsonl(rows, Z)
    print('寫回 zhichi rows', len(rows))

    # 2) pairs_v2：重建篇2/3 對位（先還原到改動前的備份，確保可重跑）
    bak = PAIRS[:-5] + '_before_pian23web_%s.json' % STAMP
    if os.path.isfile(bak):
        shutil.copyfile(bak, PAIRS)
    else:
        shutil.copyfile(PAIRS, bak)
        print('備份 pairs')
    idx = json.load(io.open(PAIRS, encoding='utf-8'))
    c2j, j2c = idx['chao2ji'], idx['ji2chao']
    old_keys = {str(k) for k in range(OLD_LO + 1, OLD_HI)}
    for k in list(j2c):
        if str(k) in old_keys:
            del j2c[k]
    for k, lst in list(c2j.items()):
        c2j[k] = [x for x in lst if str(x) not in old_keys]
        if not c2j[k]:
            del c2j[k]
    units = []
    for f in ('對位_第02篇.json', '對位_第03篇.json'):
        units += json.load(io.open(os.path.join(MAT, f), encoding='utf-8'))['units']
    for u in units:
        newkey = key_of_unit[u['ji'][0]]
        chao = [str(c) for c in u['chao']]
        for c in chao:
            c2j.setdefault(c, [])
            if newkey not in c2j[c]:
                c2j[c].append(newkey)
        j2c[newkey] = chao
    io.open(PAIRS, 'w', encoding='utf-8', newline='\n').write(
        json.dumps(idx, ensure_ascii=False, indent=1) + '\n')
    print('pairs 更新：units', len(units))

    # 3) site_hebian.build_ji 排序改用 raw_start
    hp = os.path.join(B, '_src', 'site_hebian.py')
    s = io.open(hp, encoding='utf-8').read()
    old = ("key=lambda x: int(re.sub(r'\\D', '', str(x.get('key'))) or 0))")
    new = ("key=lambda x: (int(x.get('raw_start') or 0), "
           "int(re.sub(r'\\D', '', str(x.get('key'))) or 0)))")
    if old in s:
        s = s.replace(old, new)
        io.open(hp, 'w', encoding='utf-8', newline='\n').write(s)
        print('site_hebian 排序已改 raw_start')
    else:
        print('site_hebian 排序字串未找到（可能已改）')


if __name__ == '__main__':
    main()
