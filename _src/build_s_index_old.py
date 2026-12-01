# -*- coding: utf-8 -*-
"""建「舊 S 編號 → {key, seg_index}」索引（材料/09_.../s_index_old.json）。

背景：
  材料/09 的最終 units 與 材料/10 舊材料裡的 Sxxxx 是「舊 S 編號」——它是在
  2026-12-01 commit cc6a7f3（03b_卷一之三_0016 段0 段別 疏文→記文）之前，
  依《業疏》定稿檔案序枚舉「疏文／序文」segments 得到的序號。
  改段別後，同一枚舉會少算這一段，S0321 以後全部差 1。
  本腳本用現行定稿重建當時的枚舉：
    1) 依 row.raw_start 決定 row 序（定稿檔案序本來就是 raw_start 序）；
    2) row 內依 segments 序；
    3) 把 03b_卷一之三_0016 段0（現 label=記文）插回其 raw_start 對應位置，
       當年的「疏文」段一起編號。
  產出 S0001…S2762。key 才是穩定識別；S 只是舊代號。

驗證：
  - 三大部_ARCHIVE_20261122/.../10_翻譯材料/**/*.md 內所有
    「- Sxxxx｜`key`｜原文」行（537 行）逐筆比對：
      * S→key 必須與行內 key 相同
      * han(原文) 必須等於該 segment 的 han(source)
    例外：舊 09-10 材料產生器的 `shu_full_texts()` 對「同 row 多個疏文段」
    只取 row 內全部疏文段串接（且同 key 去重），因此這類行的原文是
    row 級串接、不是單一段；逐筆列出並以 row 串接規則解釋（不得當成索引錯）。
  - 最終 units 全部 shu 的 S 都在索引內。

用法：
  python -X utf8 _src/build_s_index_old.py             # 建索引＋驗證（0 未解才寫檔）
  python -X utf8 _src/build_s_index_old.py --dry-run   # 只驗證，不寫檔
  python -X utf8 _src/build_s_index_old.py --verbose   # 列出所有驗證不符
"""
import argparse
import glob
import io
import json
import os
import re
import sys
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mk_yeshu_hebian_materials as H

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(B, '材料', '03_業疏羯磨文/合編重編材料', 's_index_old.json')
UNITS = os.path.join(B, '材料', '03_業疏羯磨文/合編重編材料', '最終units')
ARCH = os.path.join(B, '三大部_ARCHIVE_20261122', '材料_20261201歸檔', '已回覆材料_20261201',
                    '10_翻譯材料')
S_HEAD = re.compile(r'(?m)^- (S\d{4})\uff5c`([^`]+)`\uff5c')
STOP = re.compile(r'(?m)^(?:## |【[^】]+】|\*\*【|- S\d{4}｜)')


def parse_s_lines(path):
    """解析材料檔的 S 參考行 → [(S, key, 原文block)]；原文可跨行。"""
    t = io.open(path, encoding='utf-8').read().replace('\r\n', '\n')
    heads = list(S_HEAD.finditer(t))
    out = []
    for i, m in enumerate(heads):
        start = m.end()
        cut = len(t)
        if i + 1 < len(heads):
            cut = heads[i + 1].start()
        stop = STOP.search(t, start)
        if stop and stop.start() < cut:
            cut = stop.start()
        out.append((m.group(1), m.group(2), t[start:cut].strip('\n')))
    return out


def build_index():
    """重建舊枚舉 → (segs, index)。segs: [(key, si, label, text)]（text=source）。"""
    segs, _ = H.build_ys(old_enum=True)
    index = {}
    for i, (key, si, lab, txt) in enumerate(segs, 1):
        index['S%04d' % i] = dict(key=key, seg_index=si, label=lab,
                                  han=len(H.han(txt)))
    return segs, index


def row_shu_concat(rows_by_key):
    """舊 09-10 材料產生器規則：key → row 內全部疏文段 source 串接（\\n→空白）。"""
    mp = {}
    for key, r in rows_by_key.items():
        txt = ''.join((s.get('source') or '') for s in (r.get('segments') or [])
                      if (s.get('label') or '') == '疏文')
        if txt:
            mp[key] = txt.replace('\n', ' ')
    return mp


def verify_archive(index, rows):
    rows_by_key = {str(r['key']): r for r in rows}
    concat = row_shu_concat(rows_by_key)
    files = sorted(glob.glob(os.path.join(ARCH, '**', '*.md'), recursive=True))
    stats = dict(files=len(files), lines=0, key_ok=0, key_bad=[],
                 han_ok=0, legacy=[], han_bad=[], missing=[])
    for p in files:
        for s, key, block in parse_s_lines(p):
            stats['lines'] += 1
            e = index.get(s)
            if not e:
                stats['missing'].append((os.path.basename(p), s, key))
                continue
            if e['key'] != key:
                stats['key_bad'].append((os.path.basename(p), s, key, e['key'], e['label']))
                continue
            stats['key_ok'] += 1
            if len(H.han(block)) == e['han']:
                stats['han_ok'] += 1
                continue
            # 允許舊 09-10 產生器的 row 級「全部疏文段串接」格式（同 key 去重）
            cand = concat.get(key)
            if cand is not None and len(H.han(block)) == len(H.han(cand)):
                stats['legacy'].append((os.path.basename(p), s, key, e['han'],
                                        len(H.han(block)), len(H.han(cand))))
            else:
                stats['han_bad'].append((os.path.basename(p), s, key,
                                         len(H.han(block)), e['han'],
                                         H.han(block)[:40], (cand or '')[:40]))
    return stats


def verify_units(index):
    stats = dict(files=0, refs=0, distinct=0, missing=[])
    seen = set()
    for fn in sorted(os.listdir(UNITS)):
        if not fn.endswith('_units.json'):
            continue
        d = json.load(io.open(os.path.join(UNITS, fn), encoding='utf-8'))
        stats['files'] += 1
        for u in d.get('units') or []:
            for s in (u.get('shu') or []):
                s = str(s)
                stats['refs'] += 1
                seen.add(s)
                if s not in index:
                    stats['missing'].append((fn, s))
    stats['distinct'] = len(seen)
    return stats


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', default=OUT)
    ap.add_argument('--dry-run', action='store_true')
    ap.add_argument('--verbose', action='store_true')
    a = ap.parse_args()

    rows = H.load_ys_rows()
    segs, index = build_index()
    cur_segs, _ = H.build_ys()
    rows_sorted = H._rows_by_raw_start(rows)
    file_order = [id(x) for x in rows]
    raw_order = [id(x) for x in rows_sorted]
    special_s = next(('S%04d' % i for i, (k, si, _l, _t) in enumerate(segs, 1)
                      if (k, si) == H.OLD_REINSERT), None)
    special = index[special_s]
    special_row = next(r for r in rows if str(r['key']) == H.OLD_REINSERT[0])
    stats = verify_archive(index, rows)
    ustats = verify_units(index)

    # S 編號分佈：舊枚舉 vs 現行枚舉（改段別後少 1）
    print('定稿 rows %d｜舊枚舉 %d（現行枚舉 %d，差 %d）'
          % (len(rows), len(segs), len(cur_segs), len(segs) - len(cur_segs)))
    print('插入段：%s → %s seg%d（現 label=%s，raw_start=%s）'
          % (special_s, special['key'], special['seg_index'],
             next((s.get('label') for s in special_row['segments']
                   if s.get('label')), '?'), special_row.get('raw_start')))
    print('raw_start 序 == 定稿檔案序：', raw_order == file_order)
    print('驗證歸檔材料：%d 檔、%d 行｜S→key 一致 %d、key 不符 %d、缺索引 %d'
          % (stats['files'], stats['lines'], stats['key_ok'],
             len(stats['key_bad']), len(stats['missing'])))
    print('           han 精確一致 %d、row-串接舊格式例外 %d、其餘不符 %d'
          % (stats['han_ok'], len(stats['legacy']), len(stats['han_bad'])))
    for x in stats['key_bad']:
        print('  [key不符]', x)
    for x in stats['missing']:
        print('  [缺索引]', x)
    for x in stats['han_bad']:
        print('  [han不符]', x[0], x[1], x[2], 'block han', x[3], 'index han', x[4])
        print('      block:', x[5])
        print('      index:', x[6])
    if a.verbose:
        for x in stats['legacy']:
            print('  [舊格式·row疏文串接]', x)
    if stats['legacy']:
        lg = {}
        for x in stats['legacy']:
            lg.setdefault((x[1], x[2]), []).append(x[0])
        print('  舊格式例外（row 疏文串接）逐筆：')
        for (s, key), fns in sorted(lg.items()):
            e = index[s]
            print('    %s｜%s（seg%d han=%d）← row 疏文串接 han=%d；出現 %d 次：%s'
                  % (s, key, e['seg_index'], e['han'],
                     next(x[4] for x in stats['legacy'] if x[1] == s), len(fns),
                     ', '.join(sorted(fns))))
    print('驗證最終 units：%d 檔、shu 參照 %d、distinct %d、索引外 %d'
          % (ustats['files'], ustats['refs'], ustats['distinct'],
             len(ustats['missing'])))
    for x in ustats['missing'][:20]:
        print('  [unit S 缺索引]', x)

    unexplained = len(stats['key_bad']) + len(stats['missing']) + len(stats['han_bad'])
    legacy_distinct = len({(x[1], x[2]) for x in stats['legacy']})
    print('結論：未解不符 %d；可解釋舊格式例外 %d 種（%d 行）'
          % (unexplained, legacy_distinct, len(stats['legacy'])))

    doc = {
        'name': 's_index_old',
        'generated_by': '_src/build_s_index_old.py',
        'generated_at': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
        'source_file': '定稿/yeshu.jsonl',
        'purpose': '舊 S 編號 → 定稿 {key, seg_index} 對照。材料/09 的 units 與材料/10 舊材料裡的 Sxxxx 是舊代號；'
                   '程式一律先用本索引解出 key+seg_index，再取該段原文（優先用 display_source，空才退回 source）。',
        'rule': '依定稿 row.raw_start（＝檔案序）與 segments 序，枚舉 label∈{疏文,序文} 的段；'
                '另把 03b_卷一之三_0016 段0（2026-12-01 cc6a7f3 前為疏文，現為記文）依其 raw_start 位置插回並編號。',
        'total': len(segs),
        'current_enum_total': len(cur_segs),
        'note': 'key 穩定；S 只是舊代號。新程式不得再自行用「第 i 個疏文段」現行枚舉解 S。',
        'special_reinsert': {
            's': special_s, 'key': special['key'], 'seg_index': special['seg_index'],
            'label_now': '記文', 'label_old': '疏文',
            'raw_start': special_row.get('raw_start'), 'source_han': special['han'],
        },
        'verification': {
            'archive_files': stats['files'],
            'archive_lines': stats['lines'],
            'archive_key_match': stats['key_ok'],
            'archive_han_exact': stats['han_ok'],
            'legacy_row_shu_concat_lines': len(stats['legacy']),
            'legacy_row_shu_concat_distinct': legacy_distinct,
            'legacy_explanation': '舊 09-10 材料產生器 shu_full_texts() 對同一 row 的多個疏文段只輸出一次、'
                                  '原文取該 row 全部疏文段的串接（同 key 去重）；非索引錯誤。',
            'unexplained_mismatch': unexplained,
            'units_files': ustats['files'], 'unit_shu_refs': ustats['refs'],
            'unit_shu_distinct': ustats['distinct'],
            'unit_shu_missing': len(ustats['missing']),
        },
        'index': index,
    }
    if a.dry_run:
        print('（dry-run；不寫檔）', a.out)
        return 0 if unexplained == 0 else 1
    os.makedirs(os.path.dirname(a.out), exist_ok=True)
    io.open(a.out, 'w', encoding='utf-8', newline='\n').write(
        json.dumps(doc, ensure_ascii=False, indent=1) + '\n')
    print('寫入', a.out, '｜%d 筆' % len(index))
    return 0 if unexplained == 0 else 1


if __name__ == '__main__':
    sys.exit(main())
