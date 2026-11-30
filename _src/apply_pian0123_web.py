# -*- coding: utf-8 -*-
"""卷首＋第01～03篇 定稿上網（2026-11-30）。

輸入
----
* 行事鈔資持記_切段重編材料_卷首_第03篇_20261130/{卷首,第01篇,第02篇,第03篇}_結果.json
  每筆鈔文的新白話切段（segs）＋接在後面的記文 P 編號（ji）；ji_head＝篇頭釋篇名。
* 行事鈔資持記_翻譯材料_卷首_第03篇_20261129/xz01_卷首篇1_合併定稿候選.jsonl
  P1–204 新譯（＋鈔1–10/GAP/41–110；鈔11–40 是合併成一筆的篇名列表）。

工作
----
1) 定稿/xingshichao.jsonl：卷首（鈔1–94）、第01篇（鈔95–110＋GAP01-1..19）、
   第02篇（鈔111–137＋GAP02）、第03篇（鈔138–179）共 199 筆，依結果 segs 重建
   segments（label/source/translation/display_source；source 用舊 segment），整筆
   translation＝segs 串接。鈔11–40 的 segs 在結果中是「（缺）」，改用 xz01 的
   合併譯文「鈔11～鈔40」拆回 30 筆。
2) 定稿/zhichi_cbeta.jsonl：unit 1–204 的 translation 用 xz01 新譯（去 markdown、
   去行首【記文】、同步 segments[0]）；205–321 已存在（xz233 第三輪修訂）不動。
3) 定稿/zhichi.jsonl：把 raw 範圍 [P1.start, P321.end) 內的舊 row（現有 key 1–448
   與 5001–5117）整批換成 CBETA 單位 row（unit 1–321 → key 6001–6321；segments=[]）。
   邊界：舊 row 566 起點已等於 P321 結尾（上次已切好，屬第04篇開頭），保留不動。
4) 定稿/對位結果_20261125/pairs_v2_index.json：重建 199 個 chao key 的 c2j／j2c；
   清掉被替換舊 row key 與舊 5001–5117 的殘留。ji_head／ji_orphan 不入 c2j。
5) 定稿/對位結果_20261125/seg_groups.json：刪掉 199 個 chao key 的舊句段分配
   （舊分配指涉已刪 row key，留著只會失效）。

備份（若不存在才建立；重跑時先還原備份，可重複執行）
----------------------------------------------------
* 定稿/_舊_xingshichao_before_pian012web_20261130.jsonl
* 定稿/_舊_zhichi_before_pian012web_20261130.jsonl
* 定稿/_舊_zhichi_cbeta_before_pian012web_20261130.jsonl
* 定稿/對位結果_20261125/pairs_v2_index_before_pian012web_20261130.json
* 定稿/對位結果_20261125/seg_groups_before_pian012web_20261130.json
"""
import io
import json
import os
import re
import shutil

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D = os.path.join(B, '行事鈔資持記_切段重編材料_卷首_第03篇_20261130')
TRDIR = os.path.join(B, '行事鈔資持記_翻譯材料_卷首_第03篇_20261129')
XZ01 = os.path.join(TRDIR, 'xz01_卷首篇1_合併定稿候選.jsonl')
XS = os.path.join(B, '定稿', 'xingshichao.jsonl')
ZC = os.path.join(B, '定稿', 'zhichi.jsonl')
CB = os.path.join(B, '定稿', 'zhichi_cbeta.jsonl')
PAIRS = os.path.join(B, '定稿', '對位結果_20261125', 'pairs_v2_index.json')
SEGMAP = os.path.join(B, '定稿', '對位結果_20261125', 'seg_groups.json')
STAMP = '20261130'
XS_BAK = os.path.join(B, '定稿', '_舊_xingshichao_before_pian012web_%s.jsonl' % STAMP)
ZC_BAK = os.path.join(B, '定稿', '_舊_zhichi_before_pian012web_%s.jsonl' % STAMP)
CB_BAK = os.path.join(B, '定稿', '_舊_zhichi_cbeta_before_pian012web_%s.jsonl' % STAMP)
PAIRS_BAK = PAIRS[:-5] + '_before_pian012web_%s.json' % STAMP
SEGMAP_BAK = SEGMAP[:-5] + '_before_pian012web_%s.json' % STAMP
NEW_KEY0 = 6000           # unit k -> key 6000+k（6001–6321）
RANGE_UNITS = range(1, 322)  # P1–P321（卷首＋篇1–3）
RESULT_FILES = ['卷首_結果.json', '第01篇_結果.json',
                '第02篇_結果.json', '第03篇_結果.json']


def load_jsonl(p):
    return [json.loads(l) for l in io.open(p, encoding='utf-8') if l.strip()]


def dump_jsonl(rows, p):
    with io.open(p, 'w', encoding='utf-8', newline='\n') as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + '\n')


def clean_xz01(t):
    """xz01 譯文清成網站／Word 用純文字（去 markdown 殘留與行首標籤）。"""
    t = (t or '').replace('\r\n', '\n').replace('\r', '\n')
    t = re.sub(r'^\s*(?:【(?:記文|鈔文|疏文|律文|註文|序文)】\s*)+', '', t)
    t = t.replace('**', '').replace('`', '')
    out = []
    for ln in t.split('\n'):
        s = ln.rstrip()
        if re.match(r'^\s*-{3,}\s*$', s):
            continue
        s = re.sub(r'^\s*#{1,6}\s+', '', s)
        s = re.sub(r'^\s*>\s?', '', s)
        s = re.sub(r'^\s*[-*•]\s+', '', s)
        out.append(s)
    t = '\n'.join(out)
    t = re.sub(r'[ \t]+\n', '\n', t)
    t = re.sub(r'\n{3,}', '\n\n', t)
    return t.strip()


def parse_merged_11_40(t):
    """把 xz01『鈔11～鈔40』的 30 條列表拆回 {key: 譯文}。"""
    pat = re.compile(r'(?m)^\*\s+\*\*鈔(\d+)：([^\n*]*)\*\*\s*\n\s*')
    parts = pat.split(t)
    assert (len(parts) - 1) % 3 == 0, '鈔11～鈔40 格式異常'
    out = {}
    for i in range(1, len(parts), 3):
        n = int(parts[i])
        out[str(n)] = parts[i + 2].strip()
    assert sorted(out, key=int) == [str(i) for i in range(11, 41)], out.keys()
    return out


def backup_and_restore():
    """備份（若無）→ 由備份還原（可重跑）。"""
    for src, bak in ((XS, XS_BAK), (ZC, ZC_BAK), (CB, CB_BAK),
                     (PAIRS, PAIRS_BAK), (SEGMAP, SEGMAP_BAK)):
        if not os.path.isfile(bak):
            shutil.copyfile(src, bak)
            print('備份', os.path.basename(bak))
        else:
            shutil.copyfile(bak, src)
            print('還原自', os.path.basename(bak))


def update_xingshichao():
    res = {}
    for f in RESULT_FILES:
        d = json.load(io.open(os.path.join(D, f), encoding='utf-8'))
        print('結果', f, d.get('scope'), 'chao', len(d['chao']))
        for e in d['chao']:
            k = str(e['key'])
            assert k not in res, '重複 chao key ' + k
            res[k] = e

    xz = {r['key']: r for r in load_jsonl(XZ01)}
    merged = parse_merged_11_40(xz['鈔11～鈔40']['translation'])
    for k, tr in merged.items():
        assert str(k) in res, k
        assert res[str(k)]['segs'] in (['（缺）'], ['(缺)']), (k, res[str(k)]['segs'])
        res[str(k)]['segs'] = [tr]
    n_ov = sum(1 for e in res.values() for s in e['segs'] if '（缺）' in s or '(缺)' in s)
    assert n_ov == 0, '仍有缺譯 seg %d' % n_ov

    rows = load_jsonl(XS)
    rm = {str(r['key']): r for r in rows}
    miss = [k for k in res if k not in rm]
    assert not miss, miss[:10]
    nseg_bad = []
    for k, e in res.items():
        r = rm[k]
        oldsegs = r.get('segments') or []
        segs = e['segs']
        if len(oldsegs) != len(segs):
            nseg_bad.append((k, len(oldsegs), len(segs)))
            continue
        newsegs = []
        for i, tr in enumerate(segs):
            old = oldsegs[i]
            newsegs.append(dict(
                label=old.get('label') or r.get('label') or '鈔文',
                source=old.get('source') or r.get('source') or '',
                translation=tr.strip(),
                display_source=old.get('display_source')))
        r['segments'] = newsegs
        r['translation'] = '\n\n'.join(s['translation'] for s in newsegs)
    assert not nseg_bad, '舊段數不符：%s' % nseg_bad
    dump_jsonl(rows, XS)
    n_seg = sum(len(rm[k]['segments']) for k in res)
    print('行事鈔：更新 %d 筆（%d 段）' % (len(res), n_seg))
    return len(res), n_seg


def update_zhichi_cbeta():
    xz = {r['key']: r for r in load_jsonl(XZ01)}
    cb = load_jsonl(CB)
    cbm = {str(u['key']): u for u in cb}
    assert set('P%d' % k for k in range(1, 205)) <= set(xz), 'xz01 缺 P 段'
    n = 0
    for k in range(1, 205):
        u = cbm[str(k)]
        tr = clean_xz01(xz['P%d' % k]['translation'])
        assert tr, k
        u['translation'] = tr
        u['revised'] = True
        segs = u.get('segments') or []
        if segs:
            segs[0]['translation'] = tr
            segs[0]['source'] = u['source']
        n += 1
    # 205–321 校驗：已有 xz233 定稿譯文，不動
    empty = [k for k in RANGE_UNITS if not (cbm[str(k)].get('translation') or '').strip()]
    assert not empty, 'unit %s 仍無譯文' % empty[:10]
    dump_jsonl(cb, CB)
    print('zhichi_cbeta：填新譯 %d 筆（205–321 沿用 xz233 現值）' % n)


def rebuild_zhichi_rows():
    cb = {str(u['key']): u for u in load_jsonl(CB)}
    units = [cb[str(k)] for k in RANGE_UNITS]
    lo = units[0]['raw_start']
    hi = units[-1]['raw_end']
    old = load_jsonl(ZC)
    to_del = [r for r in old
              if int(r.get('raw_start') or 0) >= lo
              and int(r.get('raw_end') or 0) <= hi]
    del_keys = {str(r['key']) for r in to_del}
    # 現有舊 row：1–448（449–565 上次已刪）＋ 5001–5117（上次 篇2/3 新 row）
    expect = {str(k) for k in range(1, 449)} | {str(k) for k in range(5001, 5118)}
    assert del_keys == expect, ('刪除範圍不符', sorted(del_keys ^ expect, key=int)[:10])
    overlap = [r for r in old
               if r not in to_del
               and int(r.get('raw_start') or 0) < hi
               and int(r.get('raw_end') or 0) > lo]
    assert not overlap, '範圍外 row 跨入：%s' % [(r['key'], r['raw_start'], r['raw_end'])
                                              for r in overlap]
    keep = [r for r in old if str(r['key']) not in del_keys]
    new_rows = []
    key_of_unit = {}
    for k in RANGE_UNITS:
        u = units[k - 1]
        key = str(NEW_KEY0 + k)
        key_of_unit[str(k)] = key
        new_rows.append(dict(
            book=u.get('book') or '資持記', book_id='zhichi', key=key,
            label='記文', source=u['source'], translation=u['translation'],
            revised=True, segments=[],
            raw_start=u['raw_start'], raw_end=u['raw_end'],
            vol=u['vol'], chunk=u['chunk'], loc_kind='cbeta_para',
            tr_source=('xz01_20261130' if k <= 204 else 'xz233_20261130'),
            display_source=u.get('display_source') or u['source']))
    rows = sorted(keep + new_rows, key=lambda r: (int(r['raw_start']), int(r['key'])))
    keys = [str(r['key']) for r in rows]
    assert len(keys) == len(set(keys)), 'key 重複'
    dump_jsonl(rows, ZC)
    print('zhichi：刪舊 row %d、新增 CBETA row %d → 共 %d 筆'
          % (len(del_keys), len(new_rows), len(rows)))
    return key_of_unit, del_keys


def rebuild_pairs(key_of_unit, del_keys):
    idx = json.load(io.open(PAIRS, encoding='utf-8'))
    c2j, j2c = idx['chao2ji'], idx['ji2chao']
    purge = (set(del_keys) | {str(k) for k in range(449, 566)}
             | {str(k) for k in range(5001, 5118)} | set(key_of_unit.values()))
    scope = set()
    for f in RESULT_FILES:
        d = json.load(io.open(os.path.join(D, f), encoding='utf-8'))
        for e in d['chao']:
            scope.add(str(e['key']))

    # 清舊：199 個 chao key 全刪（之後重建）；其他 key 的 list 也濾掉已刪 row key
    for k in list(c2j):
        if k in scope:
            del c2j[k]
        else:
            v = [x for x in c2j[k] if str(x) not in purge]
            if v:
                c2j[k] = v
            else:
                del c2j[k]
    for k in list(j2c):
        if str(k) in purge:
            del j2c[k]

    n_pair = n_head = 0
    for f in RESULT_FILES:
        d = json.load(io.open(os.path.join(D, f), encoding='utf-8'))
        n_head += len(d.get('ji_head') or [])
        for e in d['chao']:
            ck = str(e['key'])
            ji = [str(p) for p in (e.get('ji') or [])]
            if not ji:
                continue
            rkeys = []
            for p in ji:
                u = int(p[1:])
                assert u in RANGE_UNITS, p
                rkeys.append(key_of_unit[str(u)])
                j2c[key_of_unit[str(u)]] = [ck]
            assert ck not in c2j
            c2j[ck] = rkeys
            n_pair += 1
    # 完整性檢查：每筆記文 row（頭段／orphan 除外）都要有 j2c
    heads = set()
    orphans = set()
    for f in RESULT_FILES:
        d = json.load(io.open(os.path.join(D, f), encoding='utf-8'))
        heads |= {int(p[1:]) for p in (d.get('ji_head') or [])}
        orphans |= {int(p[1:]) for p in (d.get('ji_orphan') or [])}
    expect_j2c = {key_of_unit[str(k)] for k in RANGE_UNITS
                  if k not in heads and k not in orphans}
    assert set(j2c).intersection(key_of_unit.values()) == expect_j2c, 'j2c 不完整'
    io.open(PAIRS, 'w', encoding='utf-8', newline='\n').write(
        json.dumps(idx, ensure_ascii=False, indent=1) + '\n')
    print('pairs：重建 chao %d 筆、j2c %d 筆（head %d、orphan %d 不入 c2j）'
          % (n_pair, len(expect_j2c), len(heads), len(orphans)))
    return len(scope), n_pair, heads, orphans


def clean_segmap(scope):
    sg = json.load(io.open(SEGMAP, encoding='utf-8'))
    n0 = len(sg)
    for k in list(sg):
        if k in scope:
            del sg[k]
    io.open(SEGMAP, 'w', encoding='utf-8', newline='\n').write(
        json.dumps(sg, ensure_ascii=False, indent=1) + '\n')
    print('seg_groups：刪舊句段分配 %d 筆（%d → %d）' % (n0 - len(sg), n0, len(sg)))


def main():
    backup_and_restore()
    n_chao, n_seg = update_xingshichao()
    update_zhichi_cbeta()
    key_of_unit, del_keys = rebuild_zhichi_rows()
    n_scope, n_pair, heads, orphans = rebuild_pairs(key_of_unit, del_keys)
    clean_segmap({str(e['key']) for f in RESULT_FILES
                  for e in json.load(io.open(os.path.join(D, f), encoding='utf-8'))['chao']})
    print('TOTAL chao %d 筆 / %d 段；對位 c2j %d 筆；記文 head %d、orphan %d'
          % (n_chao, n_seg, n_pair, len(heads), len(orphans)))


if __name__ == '__main__':
    main()
