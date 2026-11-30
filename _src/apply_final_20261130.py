# -*- coding: utf-8 -*-
"""套用 final.txt（審閱定稿）：合編第08/09/12/16/17篇＋業疏第七～十篇。

- final.txt 段別：
  * 鈔段代號 `360-1`／`GAP09-1-1`（可帶（篇目）等括號註）→ 鈔文 segments 的白話
  * `P684`（可帶（篇頭））→ 資持記 CBETA 段（zhichi row key 不變）
  * `21b_卷四之四_0009（疏文）` → 業疏 row 的該 label 段（同 label 依出現順序）
  * 段內 `**補註**：…` → 該定稿 row 的 note
- 鈔文切段先用 ss.txt（segs+units）；表現寫回 定稿／pairs。
- 產生備份：定稿/_舊_*_before_finalapply_20261130.*
"""
import argparse
import glob
import io
import json
import os
import re
import shutil
from collections import Counter, defaultdict

B = '.'
D = os.path.join(B, '材料', '03_業疏_自恣法篇第七')
FINAL = os.path.join(D, 'final.txt')
SS = os.path.join(D, 'ss.txt')
XS = os.path.join(B, '定稿', 'xingshichao.jsonl')
ZC = os.path.join(B, '定稿', 'zhichi.jsonl')
ZCB = os.path.join(B, '定稿', 'zhichi_cbeta.jsonl')
YS = os.path.join(B, '定稿', 'yeshu.jsonl')
PAIRS = os.path.join(B, '定稿', '對位結果_20261125', 'pairs_v2_index.json')

HEAD = re.compile(r'^## (.+?)\s*$', re.M)
NOTE_RE = re.compile(r'\*\*(補註|補注|附註|附注)\*\*\s*[:：]', re.M)
HAN = re.compile(r'[\u4e00-\u9fff]')


def han(s):
    return len(HAN.findall(s or ''))


def clean_note(s):
    s = (s or '').replace('\r\n', '\n')
    s = s.replace('**', '').replace('`', '')
    s = re.sub(r'(?m)^\s*-{3,}\s*$', '', s)
    s = re.sub(r'(?m)^\s*>\s?', '', s)
    s = re.sub(r'\n{3,}', '\n\n', s)
    return s.strip()


def parse_final():
    """→ (fin{keycode: dict}, ys_entries[業疏段 list])；業疏同 key+label 會重複，保序存 list。"""
    t = io.open(FINAL, encoding='utf-8').read()
    ms = list(HEAD.finditer(t))
    out = {}
    ys_entries = []
    for i, m in enumerate(ms):
        head = m.group(1).strip()
        end = ms[i + 1].start() if i + 1 < len(ms) else len(t)
        body = t[m.end():end].strip()
        nm = NOTE_RE.search(body)
        if nm:
            white = body[:nm.start()].strip()
            note = clean_note(body[nm.end():])
        else:
            white = body
            note = ''
        # 剝括號註（（篇目）（科文）（篇頭）…），業疏（疏文/記文/序文）要保留
        paren = ''
        core = head
        pm = re.match(r'^(.*?)（(.+?)）$', head)
        if pm:
            core, inner = pm.group(1).strip(), pm.group(2).strip()
            if inner in ('疏文', '記文', '序文', '註文', '律文'):
                ys_entries.append(dict(head=head, key=core, label=inner,
                                       white=white, note=note, seq=i))
                continue
            paren = inner
        out.setdefault(core, {'head': head, 'key': core, 'label': '',
                              'paren': paren, 'white': white, 'note': note, 'seq': i})
    return out, ys_entries


def load_objs(p):
    dec = json.JSONDecoder()
    txt = io.open(p, encoding='utf-8').read().lstrip('\ufeff')
    i, out = 0, []
    while i < len(txt):
        while i < len(txt) and txt[i] in ' \t\r\n':
            i += 1
        if i >= len(txt):
            break
        o, j = dec.raw_decode(txt, i)
        out.append(o)
        i = j
    return out


def backup(src, dstname):
    dst = os.path.join(B, '定稿', dstname)
    if not os.path.isfile(dst):
        shutil.copyfile(src, dst)
        print('backup', dstname)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--dry-run', action='store_true')
    args = ap.parse_args()
    fin, ys_entries = parse_final()
    print('final 段數', len(fin) + len(ys_entries))
    ss = load_objs(SS)

    xs_rows = [json.loads(l) for l in io.open(XS, encoding='utf-8') if l.strip()]
    zc_rows = [json.loads(l) for l in io.open(ZC, encoding='utf-8') if l.strip()]
    zcb = {str(r['key']): r for r in (json.loads(l) for l in io.open(ZCB, encoding='utf-8') if l.strip())}
    ys_rows = [json.loads(l) for l in io.open(YS, encoding='utf-8') if l.strip()]
    xs = {str(r['key']): r for r in xs_rows}
    zc = {str(r['key']): r for r in zc_rows}
    ys = {str(r['key']): r for r in ys_rows}

    miss = Counter()

    # ── 1) 鈔文（ss 切段＋final 白話） ────────────────────────────────
    chao_notes = {}
    units = []
    n_seg = n_tr = 0
    for o in ss:
        for u in o['units']:
            units.append(dict(chao=list(u.get('chao') or []),
                              ji=[6000 + int(str(p).lstrip('P')) for p in (u.get('ji') or [])],
                              note=(u.get('note') or '')))
    for o in ss:
        for base, arr in o['segs'].items():
            row = xs.get(str(base))
            if not row:
                miss['鈔row'] += 1
                continue
            segs, notes = [], []
            for i, sentence in enumerate(arr, 1):
                code = '%s-%d' % (base, i)
                ent = fin.get(code)
                if not ent:
                    miss['鈔seg'] += 1
                    white = ''
                else:
                    white = ent['white']
                    if ent['note']:
                        notes.append(ent['note'])
                n_seg += 1
                n_tr += 1 if white else 0
                segs.append(dict(label='鈔文', source=sentence, translation=white,
                                 display_source=sentence))
            row['segments'] = segs
            row['display_source'] = ''.join(s['display_source'] for s in segs)
            row['translation'] = ''.join(s['translation'] for s in segs)
            if notes:
                row['note'] = '\n'.join(notes)
                chao_notes[str(base)] = row['note']
    print('鈔：段 %d、有白話 %d、缺 %s' % (n_seg, n_tr, dict(miss)))

    # ── 2) 記文：以 CBETA 段落整批換掉舊 zhichi row（新 key 6000+P） ────
    P_KEYS = sorted((k for k in zcb if fin.get('P' + k)), key=lambda k: int(zcb[k]['raw_start']))
    if not P_KEYS:
        raise SystemExit('記文 P 段對不到')
    # 只刪「與 P 段落範圍重疊」的舊 zhichi row（同一段落的舊切分）
    import bisect
    ivs = sorted((int(zcb[k]['raw_start']), int(zcb[k]['raw_end'])) for k in P_KEYS)
    merged = []
    for a, b in ivs:
        if merged and a <= merged[-1][1] + 1:
            merged[-1] = (merged[-1][0], max(merged[-1][1], b))
        else:
            merged.append((a, b))
    mstarts = [x[0] for x in merged]

    def fully_inside(r):
        a = int(r.get('raw_start') or 0)
        b = int(r.get('raw_end') or 0)
        i = bisect.bisect_right(mstarts, a) - 1
        for j in (i, i + 1):
            if 0 <= j < len(merged):
                s2, e2 = merged[j]
                if s2 <= a and b <= e2:
                    return True
        return False

    def overlaps(r):
        a = int(r.get('raw_start') or 0)
        b = int(r.get('raw_end') or 0)
        i = bisect.bisect_right(mstarts, a) - 1
        for j in (i, i + 1):
            if 0 <= j < len(merged):
                s2, e2 = merged[j]
                if a < e2 and b > s2:
                    return True
        return False

    to_del = [r for r in zc_rows if fully_inside(r)]
    # 跨界 row：只刪「含本批 5 篇篇題」者；其餘保留（代表前/後未替換段落）
    TSET = {8, 9, 12, 16, 17}
    TITLE0 = re.compile(r'(\d{1,2})\s*釋[\u4e00-\u9fff]{1,6}篇')
    for r in zc_rows:
        if r in to_del or not overlaps(r):
            continue
        m = TITLE0.search(r.get('source') or '')
        if m and int(m.group(1)) in TSET:
            to_del.append(r)
    del_keys = {str(r['key']) for r in to_del}
    keep = [r for r in zc_rows if str(r['key']) not in del_keys]
    new_rows = []
    n_ji = 0
    for k in P_KEYS:
        u = zcb[k]
        ent = fin['P' + k]
        src = u.get('source') or ''
        page = ''
        mm = re.search(r'篇\(([^)]+)\)', src)
        if mm:
            page = mm.group(1).split('-')[0].strip()
        chunk = u.get('chunk') or ''
        if page:
            prefix = chunk.split('_', 1)[0] if '_' in chunk else '00a'
            chunk = '%s_%s' % (prefix, page)
        vol = ('卷上' if page.startswith('上') else
               '卷中' if page.startswith('中') else
               '卷下' if page.startswith('下') else u.get('vol'))
        new_rows.append(dict(
            book='資持記', book_id='zhichi', key=str(6000 + int(k)), label='記文',
            source=src, translation=ent['white'], revised=True,
            segments=[dict(label='記文', source=src, translation=ent['white'],
                           display_source=src)],
            raw_start=u['raw_start'], raw_end=u['raw_end'],
            vol=vol, chunk=chunk, loc_kind='cbeta_para',
            tr_source='final_20261130', display_source=src,
            note=ent['note'],
        ))
        u['translation'] = ent['white']
        if u.get('segments'):
            u['segments'][0]['translation'] = ent['white']
        n_ji += 1
    zc_new = sorted(keep + new_rows,
                    key=lambda r: (int(r['raw_start']), int(r['key'])))
    # 去掉重複篇題：同一篇號連續出現時，留下新的 CBETA row，丟舊 row
    NEWK = {r['key'] for r in new_rows}
    TITLE = re.compile(r'(\d{1,2})\s*釋[\u4e00-\u9fff]{1,6}篇')
    dedup, last_num = [], None
    for r in zc_new:
        m = TITLE.search(r.get('source') or '')
        num = int(m.group(1)) if m else None
        if num is not None and last_num == num and r['key'] not in NEWK:
            continue
        dedup.append(r)
        if num is not None:
            last_num = num
    zc_new = dedup
    print('記文：刪舊 row %d、新增 CBETA row %d → 共 %d' % (
        len(del_keys), len(new_rows), len(zc_new)))
    print('  刪除 key 樣本', sorted(del_keys, key=lambda x: int(x))[:5], '…')

    # ── 3) 業疏第七～十篇 ────────────────────────────────────────────
    ys_final = defaultdict(list)
    for ent in ys_entries:
        ys_final[(ent['key'], ent['label'])].append(ent)
    n_ys = n_ys_tr = 0
    for r in ys_rows:
        k = str(r.get('key'))
        segs = r.get('segments') or []
        notes = []
        changed = False
        for s in segs:
            lab = (s.get('label') or '').strip()
            lst = ys_final.get((k, lab))
            if not lst:
                continue
            ent = lst.pop(0)
            s['translation'] = ent['white']
            if ent['note']:
                notes.append(ent['note'])
            changed = True
            n_ys += 1
            if ent['white']:
                n_ys_tr += 1
        if changed:
            r['translation'] = ''.join((s.get('translation') or '') for s in segs)
            if notes:
                r['note'] = '\n'.join(notes)
    left_ys = [(k, v) for k, lst in ys_final.items() for v in lst]
    print('業疏：段 %d、有白話 %d；final 剩 %d' % (n_ys, n_ys_tr, len(left_ys)))

    # ── 4) pairs units（5 篇） ────────────────────────────────────────
    idx = json.load(io.open(PAIRS, encoding='utf-8'))
    scope_of = {}
    for o in ss:
        no = int(''.join(ch for ch in o['scope'][:5] if ch.isdigit()))
        scope_of.setdefault(no, []).extend(o['units'])
    for no, ulist in scope_of.items():
        skey = '第%02d篇' % no
        out = []
        for u in ulist:
            chao = [str(c) for c in (u.get('chao') or [])]
            ji = [6000 + int(str(p).lstrip('P')) for p in (u.get('ji') or [])]
            out.append(dict(chao=chao, ji=ji, note=(u.get('note') or '')))
        idx['units'][skey] = out
    # chao2ji / ji2chao 重建（只動這 5 篇涵蓋的 key）
    covered = set()
    allj = set()
    for no in scope_of:
        skey = '第%02d篇' % no
        for u in idx['units'][skey]:
            covered |= {str(c).rpartition('-')[0] for c in u['chao']}
            allj |= {str(j) for j in u['ji']}
    for b in covered:
        idx['chao2ji'].pop(b, None)
    for j in allj:
        idx['ji2chao'].pop(j, None)
    for no in scope_of:
        skey = '第%02d篇' % no
        for u in idx['units'][skey]:
            bases = sorted({str(c).rpartition('-')[0] for c in u['chao']})
            jis = [str(j) for j in u['ji']]
            if not bases or not jis:
                continue
            for b in bases:
                idx['chao2ji'].setdefault(b, [])
                for j in jis:
                    if j not in idx['chao2ji'][b]:
                        idx['chao2ji'][b].append(j)
            for j in jis:
                idx['ji2chao'].setdefault(j, [])
                for b in bases:
                    if b not in idx['ji2chao'][j]:
                        idx['ji2chao'][j].append(b)
    print('units', {k: len(v) for k, v in idx['units'].items()})

    # ── 5) 寫檔 ─────────────────────────────────────────────────────
    if args.dry_run:
        print('DRY-RUN：不寫檔')
        return
    backup(XS, '_舊_xingshichao_before_finalapply_20261130.jsonl')
    backup(ZC, '_舊_zhichi_before_finalapply_20261130.jsonl')
    backup(ZCB, '_舊_zhichi_cbeta_before_finalapply_20261130.jsonl')
    backup(YS, '_舊_yeshu_before_finalapply_20261130.jsonl')
    backup(PAIRS, os.path.join('對位結果_20261125', 'pairs_v2_index_before_finalapply_20261130.json'))
    io.open(XS, 'w', encoding='utf-8', newline='\n').write(
        '\n'.join(json.dumps(r, ensure_ascii=False) for r in xs_rows) + '\n')
    io.open(ZC, 'w', encoding='utf-8', newline='\n').write(
        '\n'.join(json.dumps(r, ensure_ascii=False) for r in zc_new) + '\n')
    io.open(ZCB, 'w', encoding='utf-8', newline='\n').write(
        '\n'.join(json.dumps(r, ensure_ascii=False) for r in zcb.values()) + '\n')
    io.open(YS, 'w', encoding='utf-8', newline='\n').write(
        '\n'.join(json.dumps(r, ensure_ascii=False) for r in ys_rows) + '\n')
    io.open(PAIRS, 'w', encoding='utf-8', newline='\n').write(
        json.dumps(idx, ensure_ascii=False) + '\n')
    print('DONE')


if __name__ == '__main__':
    main()
