# -*- coding: utf-8 -*-
"""套用 s0.txt 的句級重編結果：寫回 segments＋段級→key 對位（卷首1/2、第01篇、第02篇）。"""
import io
import json
import os
import shutil

B = '.'
D = os.path.join(B, '行事鈔資持記_句級重編材料_卷首_第30篇_20261130')
XS = os.path.join(B, '定稿', 'xingshichao.jsonl')
ZC = os.path.join(B, '定稿', 'zhichi.jsonl')
PAIRS = os.path.join(B, '定稿', '對位結果_20261125', 'pairs_v2_index.json')


def load(p):
    return [json.loads(l) for l in io.open(p, encoding='utf-8') if l.strip()]


def backup(p, tag):
    q = os.path.join(B, '定稿', '_舊_%s_before_s0apply_20261130.jsonl' % tag)
    if not os.path.isfile(q):
        shutil.copyfile(p, q)
        print('backup', q)


def main():
    results = [json.load(io.open(os.path.join(D, f), encoding='utf-8'))
               for f in ('卷首_句級_結果.json', '第01篇_句級_結果.json', '第02篇_句級_結果.json')]
    xs_rows = load(XS)
    xs = {str(r['key']): r for r in xs_rows}
    backup(XS, 'xingshichao')
    backup(PAIRS, 'pairs')

    # 1) 寫回 segments / translation
    nk = 0
    for res in results:
        for k, segs in (res.get('segs') or {}).items():
            r = xs.get(str(k))
            if not r:
                print('WARN 找不到鈔文', k)
                continue
            out = []
            for s in segs:
                o = (s.get('o') or '').strip()
                t = (s.get('t') or '').strip()
                out.append(dict(label='鈔文', source=o, translation=t, display_source=o))
            r['segments'] = out
            r['translation'] = ''.join(s['translation'] for s in out)
            nk += 1
    io.open(XS, 'w', encoding='utf-8', newline='\n').write(
        '\n'.join(json.dumps(r, ensure_ascii=False) for r in xs_rows) + '\n')
    print('寫回鈔文 segments', nk, '筆')

    # 2) 對位：unit → chao key / ji key（6000+P）
    idx = json.load(io.open(PAIRS, encoding='utf-8'))
    c2j, j2c = idx['chao2ji'], idx['ji2chao']
    covered, all_j = set(), set()
    units = []
    for res in results:
        units += res.get('units') or []
    for u in units:
        bases = [c.rsplit('-', 1)[0] for c in (u.get('chao') or [])]
        jis = [str(6000 + int(p[1:])) for p in (u.get('ji') or [])]
        covered |= set(bases)
        all_j |= set(jis)
        units_record = (bases, jis)
        # accumulate later
    # 清掉舊對位
    for b in covered:
        c2j.pop(b, None)
    for j in all_j:
        j2c.pop(j, None)
    for b, lst in list(c2j.items()):
        c2j[b] = [x for x in lst if str(x) not in all_j]
    # 重建
    tmp = {}
    for u in units:
        bases = [c.rsplit('-', 1)[0] for c in (u.get('chao') or [])]
        jis = [str(6000 + int(p[1:])) for p in (u.get('ji') or [])]
        if not bases or not jis:
            continue
        for b in bases:
            tmp.setdefault(b, [])
            for j in jis:
                if j not in tmp[b]:
                    tmp[b].append(j)
        for j in jis:
            j2c[j] = sorted(set(j2c.get(j, []) + bases))
    for b, jl in tmp.items():
        c2j.setdefault(b, [])
        for j in jl:
            if j not in c2j[b]:
                c2j[b].append(j)
    io.open(PAIRS, 'w', encoding='utf-8', newline='\n').write(
        json.dumps(idx, ensure_ascii=False) + '\n')
    print('對位：covered chao keys', len(covered), '、ji keys', len(all_j),
          '、c2j 有記文', sum(1 for b in covered if c2j.get(b)))
    # 3) 檢查 zhichi 新 row 都在
    zc = {str(r['key']): r for r in load(ZC)}
    miss = [j for j in all_j if j not in zc]
    print('缺 zhichi row:', len(miss), miss[:5])


if __name__ == '__main__':
    main()
