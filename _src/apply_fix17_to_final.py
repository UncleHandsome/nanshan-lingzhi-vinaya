# -*- coding: utf-8 -*-
"""把 fix.txt（第17篇 1/2＋2/2）的原文／白話修正同步回 定稿（xingshichao、zhichi）。

段號對應：與 `_src/mk_simple_txt_1708.py` 產 txt 的順序一致（unit 依鈔 row 位置重排）。
結構註記（2 項）屬 txt 的 unit 註記 → 改 `對位結果_20261125/pairs_v2_index.json` 的 note。
用法：python -X utf8 _src/apply_fix17_to_final.py --dry
      python -X utf8 _src/apply_fix17_to_final.py --apply
"""
import io
import json
import os
import sys

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(B, '_src'))
import apply_fix_txt_17 as AF

IDX = os.path.join(B, '定稿', '對位結果_20261125', 'pairs_v2_index.json')
XS = os.path.join(B, '定稿', 'xingshichao.jsonl')
ZC = os.path.join(B, '定稿', 'zhichi.jsonl')


def load_rows(p):
    return [json.loads(l) for l in io.open(p, encoding='utf-8') if l.strip()]


def build_seq():
    idx = json.load(io.open(IDX, encoding='utf-8'))
    units = list(idx['units']['第17篇'])
    xs = load_rows(XS)
    pos = {}
    for i, r in enumerate(xs):
        pos[str(r['key'])] = i
    ordered, last = [], 0.0
    for ui, u in enumerate(units):
        ps = [pos[str(c).rpartition('-')[0]]
              for c in (u.get('chao') or []) if str(c).rpartition('-')[0] in pos]
        if ps:
            order = float(min(ps))
            last = order
        else:
            order = last + 0.25
            last = order
        ordered.append((order, ui, u))
    ordered.sort(key=lambda x: (x[0], x[1]))
    units = [u for _o, _i, u in ordered]

    xs_m = {str(r['key']): r for r in xs}
    zc = load_rows(ZC)
    zc_m = {str(r['key']): r for r in zc}
    seq = []
    for u in units:
        for code in u.get('chao') or []:
            base, _, i = str(code).rpartition('-')
            r = xs_m.get(base)
            if not r:
                continue
            segs = r.get('segments') or []
            si = int(i) - 1 if i.isdigit() else -1
            if segs and 0 <= si < len(segs):
                seq.append(dict(book='xingshichao', key=base, si=si,
                                seg=segs[si], row=r, label=segs[si].get('label') or ''))
            else:
                seq.append(dict(book='xingshichao', key=base, si=None,
                                seg=r, row=r, label=r.get('label') or ''))
        for j in u.get('ji') or []:
            r = zc_m.get(str(j))
            if not r:
                continue
            segs = r.get('segments') or []
            if segs:
                for si, s in enumerate(segs):
                    seq.append(dict(book='zhichi', key=str(j), si=si, seg=s,
                                    row=r, label=s.get('label') or ''))
            else:
                seq.append(dict(book='zhichi', key=str(j), si=None, seg=r,
                                row=r, label=r.get('label') or ''))
    return idx, units, seq, xs, zc


def main():
    dry = '--dry' in sys.argv
    items = AF.parse()
    structure = [it for it in items if it['kind'] == '結構']
    body = [it for it in items if it['kind'] in ('原文', '白話') and it['num']]
    idx, units, seq, xs, zc = build_seq()
    print('修正項', len(items), '| 結構', len(structure), '| 段', len(seq))
    if len(seq) != 662:
        print('WARN 段數不是 662：', len(seq))

    # 依段號分組（同段長字串優先）
    by_num = {}
    for it in body:
        by_num.setdefault(it['num'], []).append(it)
    applied, unmatched = 0, []
    touched_rows = set()
    for num in sorted(by_num):
        if not (1 <= num <= len(seq)):
            unmatched.extend([(num, it['old'][:40], 'no-map') for it in by_num[num]])
            continue
        e = seq[num - 1]
        for it in sorted(by_num[num], key=lambda x: -len(x['old'])):
            fields = ('source', 'display_source') if it['kind'] == '原文' else ('translation', 'note')
            done = False
            for f in fields:
                v = e['seg'].get(f) if e['seg'] is not e['row'] else e['row'].get(f)
                if v and it['old'] in v:
                    if not dry:
                        e['seg'][f] = v.replace(it['old'], it['new'], 1)
                    done = True
            if not done:
                # 回退：同一 row 任一欄位；再回退：該書全檔唯一
                cands = []
                if e['seg'] is not e['row']:
                    for s in e['row'].get('segments') or []:
                        cands.append(s)
                cands.append(e['row'])
                for obj in cands:
                    for f in fields:
                        v = obj.get(f) or ''
                        if it['old'] in v:
                            if not dry:
                                obj[f] = v.replace(it['old'], it['new'], 1)
                            done = True
            if not done:
                unmatched.append((num, it['old'][:40], it['new'][:20]))
            else:
                applied += 1
                touched_rows.add(id(e['row']))

    # 重算受影響 row 的合併欄位
    # 最終回退：全檔唯一字串（含「原注→原夾注」變體）
    all_fields = []
    for r in xs + zc:
        if r.get('segments'):
            for sg in r['segments']:
                all_fields.append((r, sg))
        else:
            all_fields.append((r, r))
    still = []
    for num, old_short, new_short in unmatched:
        # 從原 items 取完整字串
        cands = [it for it in body if it['num'] == num and it['old'].startswith(old_short[:20])]
        done = False
        for it in cands:
            variants = [it['old']]
            if '，' in it['old']:
                variants.append(it['old'].replace('，', '。'))
            if '。' in it['old']:
                variants.append(it['old'].replace('。', '，'))
            if '（原注：' in it['old']:
                variants.append(it['old'].replace('（原注：', '（原夾注：'))
            if '（原註：' in it['old']:
                variants.append(it['old'].replace('（原註：', '（原夾註：'))
            fields = ('source', 'display_source') if it['kind'] == '原文' else ('translation', 'note')
            for v in variants:
                hits = [(r, sg, f) for r, sg in all_fields for f in fields
                        if v in (sg.get(f) or '')]
                if len(hits) > 1:
                    hits = [h for h in hits if h[2] == fields[0]]
                if len(hits) > 1:
                    seg_hits = [h for h in hits if h[1] is not h[0]]
                    if seg_hits:
                        hits = seg_hits
                # 去重（同一物件）
                uniq = {}
                for h in hits:
                    uniq[(id(h[1]), h[2])] = h
                hits = list(uniq.values())
                if len(hits) == 1:
                    r, sg, f = hits[0]
                    if not dry:
                        for ff in fields:
                            vv = sg.get(ff) or ''
                            if v in vv:
                                sg[ff] = vv.replace(v, it['new'], 1)
                    applied += 1
                    touched_rows.add(id(sg if sg is not r else r))
                    done = True
                    break
            if done:
                break
        if not done:
            still.append((num, old_short, new_short))
    unmatched = still

    if not dry:
        rows_by_id = {}
        for e in seq:
            rows_by_id[id(e['row'])] = e['row']
        for rid in touched_rows:
            r = rows_by_id.get(rid)
            if not r:
                continue
            segs = r.get('segments') or []
            if segs:
                r['source'] = ''.join((s.get('source') or '') for s in segs)
                r['display_source'] = ''.join((s.get('display_source') or '') for s in segs)
                r['translation'] = ''.join((s.get('translation') or '') for s in segs)

        # 結構註記：更新 pairs index 的 unit note
        s_applied = 0
        for it in structure:
            for sc in idx['units'].values():
                for u in sc:
                    note = u.get('note') or ''
                    variants = [it['old']]
                    if it['old'].startswith('（') and it['old'].endswith('）'):
                        variants.append(it['old'][1:-1])
                    for vv in variants:
                        if vv in note:
                            u['note'] = note.replace(vv, it['new'], 1)
                            s_applied += 1
                            break
        print('結構註記更新', s_applied)

        # 用修改後的 rows 覆寫（seq 內的 row 物件即 xs/zc 的元素，已就地修改）
        io.open(XS, 'w', encoding='utf-8', newline='\n').write(
            '\n'.join(json.dumps(r, ensure_ascii=False) for r in xs) + '\n')
        io.open(ZC, 'w', encoding='utf-8', newline='\n').write(
            '\n'.join(json.dumps(r, ensure_ascii=False) for r in zc) + '\n')
        io.open(IDX, 'w', encoding='utf-8', newline='\n').write(
            json.dumps(idx, ensure_ascii=False, indent=1) + '\n')

    print('套用', applied, '未套用', len(unmatched))
    for u in unmatched[:15]:
        print('  ✗', u)


if __name__ == '__main__':
    main()
