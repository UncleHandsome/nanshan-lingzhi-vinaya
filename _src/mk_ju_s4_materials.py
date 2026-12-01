# -*- coding: utf-8 -*-
"""用 s4.txt 產生第07/11/15/18篇重翻材料（含夾註原文），並檢查第14篇缺哪幾份。

沿用 `mk_ju_unproduced_materials.py` 的驗證與組裝函式；輸出到
`材料/01_行事鈔資持記_句級重編/重翻材料/`（與第一批同目錄）。

用法：
  python -X utf8 _src/mk_ju_s4_materials.py --dry-run
  python -X utf8 _src/mk_ju_s4_materials.py --apply
"""
import argparse
import io
import os
import re
import sys
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mk_ju_unproduced_materials as U

B = U.B
D = U.D
OUT = U.OUT
PROMPT = U.PROMPT
LIMIT = U.LIMIT
han = U.han
norm = U.norm

S4 = os.path.join(D, 's4.txt')
TARGETS = (7, 11, 15, 18)


def load_merged():
    log = []
    objs = U.load_objects(S4, log)
    merged = {}
    for o in objs:
        nums = [int(x) for x in re.findall(r'第(\d+)篇', o.get('scope', ''))]
        if not nums:
            continue
        n = nums[0]
        m = merged.setdefault(n, dict(scope=o.get('scope', ''), segs={}, units=[], parts=0))
        m['segs'].update(o.get('segs') or {})
        m['units'].extend(o.get('units') or [])
        m['parts'] += 1
    return merged, log


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--apply', action='store_true')
    args = ap.parse_args()
    merged, log = load_merged()
    print('s4 scopes：', {k: (v['parts'], len(v['segs']), len(v['units'])) for k, v in merged.items()})
    for rec in log:
        print('  repair:', rec)

    bad = []
    details = []
    for n, obj in sorted(merged.items()):
        chao_txt, ji_txt = U.parse_material(n)
        segs, units = obj['segs'], obj['units']
        miss = set(chao_txt) - set(segs)
        extra = set(segs) - set(chao_txt)
        print('\n第%02d篇：parts=%d 鈔key=%d（材料 %d）缺 %d 多 %d units=%d'
              % (n, obj['parts'], len(segs), len(chao_txt), len(miss), len(extra), len(units)))
        if miss:
            print('  缺 key：', sorted(miss)[:20])
        if extra:
            print('  多 key：', sorted(extra)[:10])
        if n not in TARGETS:
            continue
        if miss or extra:
            bad.append((n, 'key 不符'))
            continue
        for k, arr in segs.items():
            want = norm(''.join(arr))
            if norm(U.body_without_notes(chao_txt[k], k)) != want:
                bad.append((n, '鈔%s 句段串接≠原文' % k))
                break
        codes = ['%s-%d' % (k, i) for k, arr in segs.items() for i in range(1, len(arr) + 1)]
        ucodes = [c for u in units for c in (u.get('chao') or [])]
        if Counter(codes) != Counter(ucodes):
            bad.append((n, 'units 鈔段不符'))
        up = [str(p).lstrip('P') for u in units for p in (u.get('ji') or [])]
        if len(up) != len(set(up)) or set(up) - set(ji_txt):
            bad.append((n, 'units 記文 P 異常'))
        if bad:
            continue
        new_segs, key_detail = {}, []
        for k, arr in segs.items():
            det = U.build_annotated_segs(k, arr, chao_txt)
            new_segs[k] = U.compose_segs(det, [])
            key_detail.append(det)
        blocks = U.unit_blocks(units, new_segs, chao_txt, ji_txt, key_detail)
        files, cur, curhan = [], [], 0
        for kind, code, txt in blocks:
            h = han(txt)
            if cur and curhan + h > LIMIT:
                files.append(cur)
                cur, curhan = [], 0
            cur.append((kind, code, txt))
            curhan += h
        if cur:
            files.append(cur)
        for i, blk in enumerate(files, 1):
            name = '第%02d篇_重翻材料' % n
            if len(files) > 1:
                name += '_%d' % i
            lines = ['# 行事鈔資持記 第%02d篇 重翻材料（%d／%d）' % (n, i, len(files)),
                     '', '## 提示詞', '', PROMPT, '', '---', '']
            for kind, code, txt in blk:
                label = '鈔文' if kind == '鈔' else '記文'
                lines += ['## %s' % code, '', '【%s】%s' % (label, txt), '']
            data = '\n'.join(lines).rstrip() + '\n'
            if args.apply:
                os.makedirs(OUT, exist_ok=True)
                io.open(os.path.join(OUT, name + '.md'), 'w', encoding='utf-8',
                        newline='\n').write(data)
            print('  →', name, 'blocks', len(blk), 'han', han(data))
        note_count = sum(txt.count('〔') for _k, _c, txt in blocks)
        details.append(dict(pian=n, files=len(files), blocks=len(blocks),
                            notes=note_count, han=sum(han(t) for _k, _c, t in blocks)))
    if bad:
        print('\n驗證失敗：', bad[:10])
        return 1
    if args.apply:
        L = ['# 行事鈔資持記：第三批重翻材料（s4：第07/11/15/18篇）', '',
             '- 產生日：2026-12-01', '- 來源：`s4.txt`（句級重編回覆）',
             '- 原文：定稿含〔夾註〕，只取鈔/記原文；提示詞照舊 `%s`。' % PROMPT, '',
             '| 篇 | 檔數 | blocks | 夾註 |', '|:--|--:|--:|--:|']
        for d in details:
            L.append('| %d | %d | %d | %d |' % (d['pian'], d['files'], d['blocks'], d['notes']))
        L += ['', '第14篇 s4 只有 3/6 份（缺 1/6、4/6、5/6），尚未產生。']
        io.open(os.path.join(OUT, 'README_第三批_07_11_15_18篇.md'), 'w',
                encoding='utf-8', newline='\n').write('\n'.join(L) + '\n')
    print('\n', 'APPLY' if args.apply else 'DRY-RUN', '完成')
    return 0


if __name__ == '__main__':
    sys.exit(main())
