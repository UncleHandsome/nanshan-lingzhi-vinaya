# -*- coding: utf-8 -*-
"""把最終 units 的羯磨文（第01–06、09、10篇）插入定稿/yeshu.jsonl。

- 07/08 篇已有羯磨文（26 段，含白話），不重插。
- 新插入的羯磨文 translation 留空；row/translation 依現有慣例由 segments 串接。
用法：
  python -X utf8 _src/insert_all_yeshu_jm.py --dry-run
  python -X utf8 _src/insert_all_yeshu_jm.py --apply
"""
import argparse
import io
import json
import os
import re
import shutil
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mk_yeshu_hebian_materials as H

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D = os.path.join(B, '定稿')
UNITS = os.path.join(B, '材料', '03_業疏羯磨文/合編重編材料', '最終units')
FILES = ['01_第01篇_units.json', '02_第02篇_units.json', '03_第03篇_units.json',
         '04-06_第04-06篇_units.json', '09_第09篇_units.json', '10_第10篇_units.json']
BACKUP = os.path.join(B, '_備份_羯磨文入定稿_20261201')


def norm(s):
    return re.sub(r'\s', '', s or '')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--apply', action='store_true')
    args = ap.parse_args()
    rows = [json.loads(l) for l in io.open(os.path.join(D, 'yeshu.jsonl'),
                                           encoding='utf-8')]
    row_by_key = {str(r['key']): r for r in rows}
    # S → (key, seg index)
    segs_s, _ = H.build_ys()
    s_pos = {}
    for i, (key, si, lab, txt) in enumerate(segs_s, 1):
        s_pos['S%04d' % i] = (str(key), int(si))
    # J 原文
    jm = H.parse_jm()
    jtext = {}
    for pi, (name, paras) in enumerate(jm, 1):
        cl = [p for p in paras if len(H.han(p)) >= 4]
        for j, p in enumerate(cl, 1):
            jtext['J%02d%02d' % (pi, j)] = p

    inserts = {}   # (key, target_idx) -> [(order, code, seg)]
    done = set()
    order = 0
    for fn in FILES:
        d = json.load(io.open(os.path.join(UNITS, fn), encoding='utf-8'))
        units = d.get('units') or []
        file_segs = d.get('segs') or {}
        for ui, u in enumerate(units):
            codes = [str(x) for x in (u.get('jm') or [])]
            if not codes:
                continue
            shu = [str(x) for x in (u.get('shu') or [])]
            anchor = None
            if shu:
                for s in shu:
                    if s in s_pos:
                        anchor = s_pos[s]
                        break
            else:
                # 找下一個有 shu 的 unit
                for u2 in units[ui + 1:]:
                    shu2 = [str(x) for x in (u2.get('shu') or [])]
                    for s in shu2:
                        if s in s_pos:
                            anchor = s_pos[s]
                            break
                    if anchor:
                        break
            for code in codes:
                if code in done:
                    continue
                done.add(code)
                base = code.rsplit('-', 1)[0] if re.match(r'^J\d{4}-\d+$', code) else code
                txt = None
                if '-' in code and base in file_segs and isinstance(file_segs[base], list):
                    k = int(code.rsplit('-', 1)[1]) - 1
                    if 0 <= k < len(file_segs[base]):
                        txt = file_segs[base][k]
                if txt is None:
                    txt = jtext.get(base) or jtext.get(code) or ''
                if not txt.strip():
                    continue
                seg = dict(label='羯磨文', source=txt, display_source=txt,
                           translation='', note='')
                order += 1
                if anchor:
                    key, si = anchor
                else:
                    key, si = str(rows[-1]['key']), len(rows[-1].get('segments') or [])
                inserts.setdefault((key, si), []).append((order, code, seg))
    n_seg = sum(len(v) for v in inserts.values())
    print('將插入 %d 個羯磨文段，涉及 %d 個位置，J codes %d' % (n_seg, len(inserts), len(done)))
    if not args.apply:
        # 預覽幾個
        for (key, si), arr in list(inserts.items())[:5]:
            print(' ', key, 'before seg', si, [x[1] for x in arr])
        return
    if args.apply:
        if os.path.isdir(BACKUP):
            shutil.rmtree(BACKUP)
        os.makedirs(BACKUP)
        shutil.copy2(os.path.join(D, 'yeshu.jsonl'),
                     os.path.join(BACKUP, 'yeshu.jsonl'))
        # 逐 row 插入
        for (key, si), arr in inserts.items():
            r = row_by_key[key]
            segs = list(r.get('segments') or [])
            arr.sort(key=lambda x: x[0])
            segs[si:si] = [x[2] for x in arr]
            r['segments'] = segs
            r['source'] = ''.join(s.get('source') or '' for s in segs)
            r['display_source'] = ''.join(
                (s.get('display_source') or s.get('source') or '') for s in segs)
            r['translation'] = ''.join(s.get('translation') or '' for s in segs)
        io.open(os.path.join(D, 'yeshu.jsonl'), 'w', encoding='utf-8',
                newline='\n').write('\n'.join(
                    json.dumps(r, ensure_ascii=False) for r in rows) + '\n')
        cnt = sum(1 for r in rows for s in (r.get('segments') or [])
                  if s.get('label') == '羯磨文')
        print('已寫入；定稿羯磨文段數', cnt, '備份', BACKUP)


if __name__ == '__main__':
    main()
