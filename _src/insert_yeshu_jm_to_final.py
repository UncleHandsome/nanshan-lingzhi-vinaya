# -*- coding: utf-8 -*-
"""把業疏羯磨文（07/08 篇）插入 定稿/yeshu.jsonl：每個 base J 段一個【羯磨文】segment，
原文＝《隨機羯磨》該段全文；白話＝re.txt 各切段白話串接；補註＝re.txt 補註串接。
插入位置：依 rt units 的 shu 第一個 S 段之前（無 shu 者接下一個 unit 位置）。
"""
import io
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mk_yeshu_hebian_materials as H

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RT = os.path.join(B, '材料', '03_業疏羯磨文/合編重編材料', 'rt.txt')
RE = os.path.join(B, '三大部_ARCHIVE_20261122', '材料_20261201歸檔', '業疏羯磨文_已完成', '12_業疏羯磨文審閱材料', 're.txt')
YS = os.path.join(B, '定稿', 'yeshu.jsonl')


def parse_arr(t):
    arrs = []
    depth = 0
    start = None
    instr = esc = False
    for i, ch in enumerate(t):
        if instr:
            if esc:
                esc = False
            elif ch == '\\':
                esc = True
            elif ch == '"':
                instr = False
            continue
        if ch == '"':
            instr = True
            continue
        if ch == '[':
            if depth == 0:
                start = i
            depth += 1
        elif ch == ']':
            depth -= 1
            if depth == 0 and start is not None:
                arrs.append(t[start:i + 1])
                start = None
    return arrs


def parse_re():
    t = io.open(RE, encoding='utf-8').read()
    parts = re.split(r'(?m)^##\s+(\S+)\s*$', t)
    out = {}
    for i in range(1, len(parts), 2):
        code = parts[i].strip()
        body = parts[i + 1].strip()
        note = ''
        mm = re.search(r'\*\*補註\*\*[：:]\s*(.*)$', body, re.S)
        if mm:
            note = mm.group(1).strip()
            body = body[:mm.start()].strip()
        body = re.sub(r'^\s*白話[：:]\s*', '', body)
        out[code] = dict(white=body.strip(), note=note)
    return out


def main():
    reps = parse_re()
    scopes = []
    for a in parse_arr(io.open(RT, encoding='utf-8').read()):
        scopes += json.loads(a)
    jm = H.parse_jm()
    jtext = {}
    for pi, (name, paras) in enumerate(jm, 1):
        clean = [p for p in paras if len(H.han(p)) >= 4]
        for j, p in enumerate(clean, 1):
            jtext['J%02d%02d' % (pi, j)] = p
    segs, idx = H.build_ys()
    s2loc = {'S%04d' % (k + 1): (key, si) for k, (key, si, lab, txt) in enumerate(segs)}

    rows = [json.loads(l) for l in io.open(YS, encoding='utf-8') if l.strip()]
    if any((s2.get('label') == '羯磨文')
           for r in rows for s2 in (r.get('segments') or [])):
        raise SystemExit('定稿 yeshu 已有【羯磨文】段，中止（避免重複插入）')
    rowmap = {str(r['key']): r for r in rows}

    # ── 收集 base 段與白話 ─────────────────────────────────
    bases = []   # (pi, base, original, white, note, shu_first)
    for obj in scopes:
        scope = obj.get('scope') or ''
        pi = None
        for p in (7, 8):
            if scope.startswith('第%02d篇' % p):
                pi = p
                break
        if pi is None:
            continue
        units = obj.get('units') or []
        seen_base = set()
        for ui, u in enumerate(units):
            jml = u.get('jm') or []
            shu = u.get('shu') or []
            if not jml:
                continue
            anchor = None
            for s in shu:
                if s in s2loc:
                    anchor = s2loc[s]
                    break
            for code in jml:
                base = code.rsplit('-', 1)[0] if '-' in code else code
                if base not in jtext or base in seen_base:
                    continue
                seen_base.add(base)
                ws = []
                notes = []
                k = 0
                while True:
                    cand = '%s-%d' % (base, k + 1)
                    if cand in reps:
                        ws.append(reps[cand]['white'])
                        if reps[cand]['note']:
                            notes.append(reps[cand]['note'])
                        k += 1
                    else:
                        break
                if base in reps:
                    ws = [reps[base]['white']]
                    notes = [reps[base]['note']] if reps[base]['note'] else []
                white = '\n'.join(x for x in ws if x.strip())
                note = '\n'.join(x for x in notes if x.strip())
                white = white.replace('**', '').replace('`', '')
                note = note.replace('**', '').replace('`', '')
                bases.append(dict(pi=pi, base=base, original=jtext[base],
                                  white=white, note=note, anchor=anchor))

    # 無 anchor 者：借用下一個有 anchor 的段（插在其前）
    for i in range(len(bases) - 1, -1, -1):
        if bases[i]['anchor'] is None:
            nxt = None
            for j2 in range(i + 1, len(bases)):
                if bases[j2]['anchor']:
                    nxt = bases[j2]['anchor']
                    break
            bases[i]['anchor'] = nxt

    # ── 每 row 的插入計畫 ─────────────────────────────────
    plan = {}
    for order, b in enumerate(bases):
        if not b['anchor']:
            print('SKIP 無 anchor', b['base'])
            continue
        key, si = b['anchor']
        plan.setdefault(str(key), []).append((si, order, b))

    inserted = 0
    missing_white = []
    for key, items in plan.items():
        r = rowmap.get(str(key))
        if not r:
            print('SKIP 缺 row', key)
            continue
        segs_list = r.get('segments') or []
        items.sort(key=lambda x: (x[0], x[1]))
        # 由後往前插，避免位移
        for si, order, b in sorted(items, key=lambda x: (-x[0], -x[1])):
            if not b['white'].strip():
                missing_white.append(b['base'])
            seg = dict(label='羯磨文', source=b['original'],
                       display_source=b['original'],
                       translation=b['white'] or '（待補白話）')
            if b['note'].strip():
                seg['note'] = b['note']
            segs_list.insert(si, seg)
            inserted += 1
        # row 欄位重組
        r['segments'] = segs_list
        r['source'] = ''.join((s.get('source') or '') for s in segs_list)
        r['display_source'] = ''.join((s.get('display_source') or '') for s in segs_list)
        r['translation'] = ''.join((s.get('translation') or '') for s in segs_list)

    if missing_white:
        print('缺白話 base', missing_white)
    out = os.path.join(B, '定稿', '_舊_yeshu_before_jm_20261201.jsonl')
    if not os.path.isfile(out):
        io.open(out, 'w', encoding='utf-8', newline='\n').write(
            '\n'.join(json.dumps(r, ensure_ascii=False) for r in
                      [json.loads(l) for l in io.open(YS, encoding='utf-8') if l.strip()]) + '\n')
    io.open(YS, 'w', encoding='utf-8', newline='\n').write(
        '\n'.join(json.dumps(r, ensure_ascii=False) for r in rows) + '\n')
    print('插入羯磨文段', inserted, '| bases', len(bases), '| 白話缺', len(missing_white))


if __name__ == '__main__':
    main()
