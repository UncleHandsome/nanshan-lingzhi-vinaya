# -*- coding: utf-8 -*-
"""行事鈔第14篇「鈔文拆段 → 記文判定」審閱回覆逐案套用（2027-01-01）。

權威輸入：行事鈔記文拆段判斷材料_20270101/審閱回覆_20270101.txt（83 條記文，82 案）
  * 留首段（22）：維持原 units 對應。
  * 拆至第2段（6）：記文列於 定稿/zhichi.jsonl 拆為 <key>-1 / <key>-2（不帶 segments），
    前半掛首段鈔文、後半掛第二段鈔文；同步 chao2ji／ji2chao／units。
  * 維持並加⚠（55）：
      - 有「宜整段移至<新段>」者（50）：只改 units 對應，首段拆成 ji=[] unit，
        記文改掛目標正文段，並在 note 加 ⚠ 備註；不拆記文文本。
      - 無明確移位目標者（5，跨段／倒序／交織）：units 不變，僅加 ⚠ 備註。
    其中 GAP39-11／記文11846 已先拆正為 GAP39-12→11846、GAP39-11→11845，僅加 ⚠。

用法：python -X utf8 _src/apply_ji_unit_remap.py [--apply]
"""
import collections
import io
import json
import os
import re
import shutil
import sys

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MAT = os.path.join(B, '行事鈔記文拆段判斷材料_20270101')
REPLY = os.path.join(MAT, '審閱回覆_20270101.txt')
IDX = os.path.join(MAT, 'index.json')
DEC = os.path.join(MAT, '改掛判定_20270101.json')
P2 = os.path.join(B, '定稿', '對位結果_20261125', 'pairs_v2_index.json')
BASE = os.path.join(B, '定稿', '對位結果_20261125',
                    '備份_pairs_v2_index_ji改掛_20270101.json')
ZC = os.path.join(B, '定稿', 'zhichi.jsonl')

# 6 條「拆至第2段」的原文／白話切點（均唯一且落在句界）
SPLIT_CUTS = {
    '11530': ('初解中。', '在第一種解釋中：'),
    '11547': ('相須中，', '在「互顯相須」'),
    '11557': ('初緣，先示犯相', '在第一套因緣'),
    '11569': ('初科，上句徵覈何故先明。', '第一科裡，上一句'),
    '11740': ('第一戒。', '第一戒：（緣起'),
    '12677': ('前戒委明求用時節。', '前面（三十捨墮）'),
}


def parse_reply():
    out = []
    for line in io.open(REPLY, encoding='utf-8'):
        line = line.strip()
        if not line:
            continue
        p = [x.strip() for x in line.split('|')]
        assert len(p) == 3, line
        tok, jif, d = p
        m = re.match(r'^記文(\d+)$', jif)
        assert m, line
        jk = m.group(1)
        if d == '留首段':
            act, note, tgt, phrase = 'keep', '', None, None
        elif d.startswith('拆至第2段：'):
            act, note, tgt, phrase = 'split', '', None, d.split('：', 1)[1]
        elif d.startswith('維持並加⚠'):
            note = d[len('維持並加⚠'):].strip('（）')
            act = 'warn'
            mt = re.search(r'移至([\w-]+)', note)
            tgt, phrase = (mt.group(1), None) if mt else (None, None)
        else:
            raise SystemExit('無法解析判定：%s' % line)
        out.append(dict(tok=tok, ji=jk, act=act, note=note,
                        target=tgt, phrase=phrase))
    return out


def main():
    apply = '--apply' in sys.argv
    parsed = parse_reply()
    cases = json.load(io.open(IDX, encoding='utf-8'))
    assert len(parsed) == 83 and len(cases) == 82
    bytok = collections.defaultdict(list)
    for e in cases:
        bytok['%s-%d' % (e['key'], e['old_seg'])].append(e)
    # 每條回覆對應到 index 案，且記文 key 應在該案的 ji 中
    for p in parsed:
        es = bytok.get(p['tok'])
        assert es, '找不到案：%s' % p['tok']
        assert p['ji'] in es[0]['ji'], '記文不符：%s / %s' % (p['tok'], p['ji'])
        p['case'] = es[0]['no']
        p['key'] = es[0]['key']
        p['old_seg'] = es[0]['old_seg']
        p['new_segs'] = es[0]['new_segs']
        if p['act'] == 'split':
            assert p['phrase'] == SPLIT_CUTS[p['ji']][1], '白話片語不符：%s' % p['ji']

    # 以改掛前備份為基準（冪等：重跑不疊加）
    p2 = json.load(io.open(BASE, encoding='utf-8'))
    zc_rows = [json.loads(l) for l in io.open(ZC, encoding='utf-8')]
    zc_by_key = {str(r['key']): r for r in zc_rows}
    assert all(k in zc_by_key for k in SPLIT_CUTS), 'zhichi 缺待拆記文'
    assert all(k + '-1' not in zc_by_key for k in SPLIT_CUTS), 'zhichi 已拆，請先還原'

    # ── 1. 拆 6 條記文列 ────────────────────────────────────────────
    zc_out = []
    for r in zc_rows:
        k = str(r['key'])
        if k not in SPLIT_CUTS:
            zc_out.append(r)
            continue
        sp, tp = SPLIT_CUTS[k]
        src, tr, dsp = r['source'], r['translation'], r['display_source']
        assert src.count(sp) == 1 and tr.count(tp) == 1, '%s 切點不唯一' % k
        si, ti = src.find(sp), tr.find(tp)
        assert ti == 0 or tr[ti - 1] in '。〕）\n', '%s 白話切點非句首' % k
        # display_source 與 source 同文（zhichi 記文無底本夾注移位）
        assert dsp == src, '%s display_source 與 source 不同，須另行對位' % k
        a, b = dict(r), dict(r)
        a['key'] = k + '-1'
        b['key'] = k + '-2'
        a['source'], b['source'] = src[:si], src[si:]
        a['display_source'], b['display_source'] = dsp[:si], dsp[si:]
        a['translation'], b['translation'] = tr[:ti], tr[ti:]
        a['segments'], b['segments'] = [], []
        assert a['source'] + b['source'] == src
        assert a['translation'] + b['translation'] == tr
        zc_out.extend([a, b])

    # ── 2. 更新 chao2ji / ji2chao（6 條拆列）─────────────────────────
    for k in SPLIT_CUTS:
        ck = p2['ji2chao'].pop(k)
        p2['ji2chao'][k + '-1'] = list(ck)
        p2['ji2chao'][k + '-2'] = list(ck)
        for c, jl in p2['chao2ji'].items():
            if k in jl:
                i = jl.index(k)
                p2['chao2ji'][c] = jl[:i] + [k + '-1', k + '-2'] + jl[i + 1:]

    # ── 3. 更新 units ──────────────────────────────────────────────
    jmap = {}
    for sc, us in p2['units'].items():
        for ui, u in enumerate(us):
            for j in u['ji']:
                jmap.setdefault(str(j), []).append((sc, ui))
    new_units = {sc: list(us) for sc, us in p2['units'].items()}
    # 依「記文所在 unit」分組（GAP39-11 兩條記文已分掛兩段）
    by_unit = collections.defaultdict(list)
    for p in parsed:
        loc = jmap.get(p['ji'])
        assert loc and len(loc) == 1, '%s 記文定位失敗：%s' % (p['tok'], loc)
        by_unit[loc[0]].append(p)

    moves, warns, splits, keeps = [], [], [], []
    for (sc, ui), ps in sorted(by_unit.items(), key=lambda kv: -kv[0][1]):
        assert len(ps) == 1, '同 unit 多案：%s %s' % ((sc, ui), ps)
        p = ps[0]
        u = new_units[sc][ui]
        chao = list(u['chao'])
        ji = list(u['ji'])
        note = u.get('note', '')
        assert p['ji'] in ji, '%s 記文與 unit 不符：%s vs %s' % (p['tok'], ji, p['ji'])
        if p['act'] == 'keep':
            keeps.append(p)
            continue
        wnote = '⚠（%s）%s' % (p['tok'], p['note']) if p['note'] else ''
        if p['act'] == 'warn':
            if p['target'] is None:
                u['note'] = (wnote + ' ' + note).strip()
                warns.append(p)
                continue
            valid_targets = {'%s-%d' % (p['key'], s) for s in p['new_segs'][1:]}
            target = p['target']
            assert target in valid_targets, '%s 目標與 new_segs 不符：%s vs %s' % (
                p['tok'], target, sorted(valid_targets))
            ti = chao.index(target)
            if ti == 0:
                # 已先拆正（GAP39-12→11846），只補 ⚠ 備註
                u['note'] = (wnote + ' ' + note).strip()
                warns.append(p)
                continue
            head, rest = chao[:ti], chao[ti:]
            parts = [dict(chao=head[:1], ji=[], note='')]
            if len(head) > 1:
                parts.append(dict(chao=head[1:], ji=[], note=''))
            parts.append(dict(chao=rest, ji=ji,
                              note=(wnote + ' ' + note).strip()))
            new_units[sc][ui:ui + 1] = parts
            warns.append(p)
        elif p['act'] == 'split':
            first = '%s-%d' % (p['key'], p['new_segs'][0])
            assert chao[0] == first and len(chao) >= 2, '%s 首段不符：%s' % (p['tok'], chao)
            parts = [
                dict(chao=[chao[0]], ji=[p['ji'] + '-1'], note=note),
                dict(chao=chao[1:], ji=[p['ji'] + '-2'], note=note),
            ]
            new_units[sc][ui:ui + 1] = parts
            splits.append(p)

    # ── 4. 不變量檢查 ──────────────────────────────────────────────
    base_chao = collections.Counter(str(c) for us in p2['units'].values()
                                    for u in us for c in u['chao'])
    base_ji = collections.Counter(str(j) for us in p2['units'].values()
                                  for u in us for j in u['ji'])
    after_chao = collections.Counter(str(c) for us in new_units.values()
                                     for u in us for c in u['chao'])
    after_ji = collections.Counter(str(j) for us in new_units.values()
                                   for u in us for j in u['ji'])
    expect_ji = base_ji.copy()
    for k in SPLIT_CUTS:
        expect_ji[k] -= 1
        expect_ji[k + '-1'] += 1
        expect_ji[k + '-2'] += 1
    assert base_chao == after_chao, '鈔段代號變動'
    assert expect_ji == after_ji, '記文代號變動'
    for sc, us in new_units.items():
        cs = [str(c) for u in us for c in u['chao']]
        js = [str(j) for u in us for j in u['ji']]
        assert len(cs) == len(set(cs)), 'units %s 鈔段重複' % sc
        assert len(js) == len(set(js)), 'units %s 記文重複' % sc
    assert len(zc_out) == len(zc_rows) + 6

    print('判定：留首段 %d、拆記文 %d、維持並加⚠ %d（其中移位 %d、交織不改 %d）'
          % (len(keeps), len(splits), len(warns),
             sum(1 for p in warns if p['target']),
             sum(1 for p in warns if not p['target'])))
    print('units 數：%d → %d；zhichi 列數：%d → %d'
          % (sum(len(x) for x in p2['units'].values()),
             sum(len(x) for x in new_units.values()),
             len(zc_rows), len(zc_out)))
    print('不變量：鈔段 %d 筆、記文 %d 筆，零遺失零重複'
          % (sum(after_chao.values()), sum(after_ji.values())))
    for p in splits:
        print('  拆記文 %-12s %s | %s → %s-1 / %s-2（白話「%s」）'
              % (p['tok'], p['ji'], p['target'] or '', p['ji'], p['ji'], p['phrase']))

    decisions = [dict(no=p['case'], key=p['key'], tok=p['tok'], ji=p['ji'],
                      action=p['act'], target=p['target'], phrase=p['phrase'],
                      note=p['note']) for p in parsed]
    with io.open(DEC, 'w', encoding='utf-8') as f:
        json.dump(decisions, f, ensure_ascii=False, indent=1)
    print('判定表：%s' % DEC)

    if not apply:
        print('（唯讀檢查完成；加 --apply 寫回 zhichi.jsonl 與 pairs_v2_index.json）')
        return

    bak_zc = os.path.join(B, '定稿', '備份_zhichi_記文拆列_20270101.jsonl')
    if not os.path.exists(bak_zc):
        shutil.copy2(ZC, bak_zc)
        print('備份：%s' % bak_zc)
    tmp = ZC + '.tmp'
    with io.open(tmp, 'w', encoding='utf-8') as f:
        for r in zc_out:
            f.write(json.dumps(r, ensure_ascii=False) + '\n')
    os.replace(tmp, ZC)
    print('寫回：%s' % ZC)

    p2['units'] = new_units
    tmp = P2 + '.tmp'
    with io.open(tmp, 'w', encoding='utf-8') as f:
        json.dump(p2, f, ensure_ascii=False)
    os.replace(tmp, P2)
    print('寫回：%s' % P2)


if __name__ == '__main__':
    main()
