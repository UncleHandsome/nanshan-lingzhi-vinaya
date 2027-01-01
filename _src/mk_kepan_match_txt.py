# -*- coding: utf-8 -*-
"""產生三鈔「科判配對＋雙欄同步拆段」四欄制材料檔與 manifest.json。

依 _src/三鈔科判人工配對規劃_20270101.md §6–§7A 實作：
* 適用：yichao（義鈔）、nicao（尼鈔）、xingshichao（行事鈔，僅鈔文排除記文）。
* 不改定稿、不帶舊 DP 的 ord/off 猜測進材料，避免模型被錯誤錨點帶偏。
* 以漢字序列精確建立 P<ord> ↔ (row_key, seg_idx) 1:1 映射並寫入 manifest.json，
  同時記錄 src_sha1 / tr_sha1，供 apply_kepan_split_match.py 嚴格驗收。

用法：
  python -X utf8 _src/mk_kepan_match_txt.py --book yichao --dry-run
  python -X utf8 _src/mk_kepan_match_txt.py --book yichao --out 科判配對拆段材料_yichao_20270101
  python -X utf8 _src/mk_kepan_match_txt.py --book nicao --only p022 --out 科判配對拆段材料_nicao_p022
"""
import argparse
import datetime
import hashlib
import html
import io
import json
import os
import re
import sys

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOCS = os.path.join(B, 'docs')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import site_kepan as SK  # noqa: E402
import align_xia_dp as AX  # noqa: E402

BOOKS = {
    'yichao': {'dir': 'yichao', 'chapters': 17, 'stream': 'all'},
    'nicao': {'dir': 'nicao', 'chapters': 31, 'stream': 'all'},
    'xingshichao': {'dir': 'hebian', 'chapters': 34, 'stream': 'chao'},
}

PROMPT_HEADER = """請將下方【待配科判】逐條對齊到【正文段落】（含原文與白話），並在需要處標出「原文與白話同步拆段切點」，反覆確認語義無誤直到沒有問題為止，嚴格照下方格式輸出。

輸出規則：
1. 每行一科，不可增刪、合併、拆分或更改 [代號]。
2. 格式固定為四欄：代號 | P段號 | 原文起首片語 | 白話起首片語
   - 段號：直接照抄下方【正文段落】的 P 編號（例如 P0001）。
   - 落在段首（不拆段）：後兩欄皆填 HEAD（例：kp-xingshichao-573 | P0001 | HEAD | HEAD）。
   - 落在段中（需要拆段，使該科變成獨立新段）：
     * 原文起首片語：抄該科開始處原文的 4～10 個連續字（保留原字，不可改寫，不可切在《》或「」中間）。
     * 白話起首片語：抄右欄白話中對應同一句開頭的 4～10 個連續字（保留原字，必須從句首開始）。
   - 多條連續母科／子科落在同一句起點時，全部填寫完全相同的 P段號、原文起首片語與白話起首片語（程式只切 1 刀，絕不產生空段）。
   - 若該科為純結構母科且無獨立文字，與其第一個實際子科填完全相同四欄。
   - 若段中白話因倒裝／意譯確實無法切出對應句界，第 4 欄填 NO_SPLIT（仍須填第 3 欄原文起首片語）。
   - 不可跳回前面段落（全批須單調遞進；若有標註「跨枝例外」，依例外說明處理）。
3. 只輸出結果行，不加任何說明文字。

範例輸出：
kp-xingshichao-573 | P0001 | HEAD | HEAD
kp-xingshichao-576 | P0001 | 初中有三：一制意 | 「初」這一科裡分三點
kp-xingshichao-577 | P0001 | 初中有三：一制意 | 「初」這一科裡分三點
kp-xingshichao-578 | P0001 | 初中有三：一制意 | 「初」這一科裡分三點
"""


def han_only(s):
    return re.sub(r'[^\u4e00-\u9fff]', '', s or '')


def han_count(s):
    return len(re.findall(r'[\u4e00-\u9fff]', s or ''))


def sha1(s):
    return hashlib.sha1((s or '').encode('utf-8')).hexdigest()


def strip_html_text(inner):
    s = SK.strip_inline(inner)
    s = re.sub(r'<br\s*/?>', '\n', s)
    return html.unescape(re.sub(r'<[^>]+>', '', s)).strip()


def load_jsonl_segments(book):
    """回傳 (rows_by_key, han_index, ordered_segs)。seg_idx=0 表原本無 segments 欄位之單列。"""
    path = os.path.join(B, '定稿', book + '.jsonl')
    rows_by_key = {}
    han_index = {}
    ordered = []
    with io.open(path, encoding='utf-8') as f:
        for r_idx, line in enumerate(f):
            if not line.strip():
                continue
            r = json.loads(line)
            k = str(r['key'])
            rows_by_key[k] = r
            segs = r.get('segments')
            if not segs:
                src = r.get('source') or ''
                dsp = r.get('display_source') or src
                tr = r.get('translation') or ''
                rec = {'row_order': r_idx, 'row_key': k, 'seg_idx': 0,
                       'source': src, 'display_source': dsp, 'translation': tr}
                han_index.setdefault(han_only(dsp), []).append(rec)
                if han_only(src) != han_only(dsp):
                    han_index.setdefault(han_only(src), []).append(rec)
                ordered.append(rec)
            else:
                for si, s in enumerate(segs, 1):
                    src = s.get('source') or ''
                    dsp = s.get('display_source') or src
                    tr = s.get('translation') or ''
                    rec = {'row_order': r_idx, 'row_key': k, 'seg_idx': si,
                           'source': src, 'display_source': dsp, 'translation': tr}
                    han_index.setdefault(han_only(dsp), []).append(rec)
                    if han_only(src) != han_only(dsp):
                        han_index.setdefault(han_only(src), []).append(rec)
                    ordered.append(rec)
    return rows_by_key, han_index


def load_chapter_pairs(book, cfg, stem, han_index, last_pos_ref):
    """讀單篇 HTML `.pair`（行事鈔以 `^ j\\b` 排除所有記文含 `pair j stack`），精確映射至 jsonl segment。"""
    p = os.path.join(DOCS, cfg['dir'], stem + '.html')
    t = io.open(p, encoding='utf-8').read()
    i0 = t.find('<main id="main"')
    i1 = t.find('<div class="kp-pagebar"', i0)
    if i1 < 0:
        i1 = t.find('</main>', i0)
    body = t[i0:i1]
    out = []
    unmatched = []
    for ord_, c in enumerate(body.split('<div class="pair')[1:]):
        if cfg['stream'] == 'chao' and re.match(r'^ j\b', c[:16]):
            continue
        o = AX.first_div(c, 'o')
        if o is None:
            continue
        raw_o = re.sub(r'^【[^】]+】', '', strip_html_text(o)).strip()
        h = han_only(raw_o)
        idm = re.search(r'\bid="([^"]+)"', c[:140])
        html_id = idm.group(1) if idm else ''
        cands = han_index.get(h, [])
        chosen = None
        if len(cands) == 1:
            chosen = cands[0]
        elif len(cands) > 1:
            # 重複短句（如〔三說〕）：優先取單調進度後的第一個候選
            after = [x for x in cands if (x['row_order'], x['seg_idx']) >= last_pos_ref[0]]
            chosen = after[0] if after else cands[0]
        if chosen is None:
            unmatched.append((stem, ord_, html_id, raw_o[:40]))
            continue
        last_pos_ref[0] = (chosen['row_order'], chosen['seg_idx'])
        out.append({
            'ord': ord_,
            'html_id': html_id,
            'row_key': chosen['row_key'],
            'seg_idx': chosen['seg_idx'],
            'source': chosen['source'],
            'display_source': chosen['display_source'],
            'translation': chosen['translation'],
            'src_sha1': sha1(chosen['source']),
            'tr_sha1': sha1(chosen['translation']),
            'han': han_count(chosen['source']) + han_count(chosen['translation']),
        })
    return out, unmatched


def index_has_children(kepan_json):
    """建立 path -> has_children（供標示 `(母科)` 提示）。"""
    out = {}

    def walk(ns, prefix):
        for i, n in enumerate(ns):
            p = '%s/%d' % (prefix, i)
            out[p] = bool(n.get('c'))
            walk(n.get('c') or [], p)

    for r in kepan_json['roots']:
        out[r['id']] = bool(r.get('c'))
        walk(r.get('c') or [], r['id'])
    return out


def split_chapter_batches(pairs, kp_rows, max_han, overlap=4):
    """單篇超過 max_han 時，依原文＋白話累計漢字均分切批；±6 段內優先對齊 depth<=2 科界。"""
    tot_han = sum(p['han'] for p in pairs)
    if tot_han <= max_han or len(pairs) <= 8 or len(kp_rows) <= 4:
        return [(pairs, kp_rows, 0)]
    n_parts = max(2, (tot_han + max_han - 1) // max_han)
    target = tot_han / float(n_parts)
    cum = []
    acc = 0
    for p in pairs:
        acc += p['han']
        cum.append(acc)
    batches = []
    p_start = 0
    k_start = 0
    for part in range(1, n_parts):
        if p_start + 3 >= len(pairs) - 3 or k_start + 1 >= len(kp_rows) - 1:
            break
        goal = target * part
        p_cut = min(range(p_start + 3, len(pairs) - 3), key=lambda pi: abs(cum[pi] - goal))
        # 在 p_cut 附近 ±6 段找適合切開的科判索引（優先 depth <= 2）
        ord_lo = pairs[max(p_start + 1, p_cut - 6)]['ord']
        ord_hi = pairs[min(len(pairs) - 2, p_cut + 6)]['ord']
        mid_ord = pairs[p_cut]['ord']
        cands = [ki for ki in range(k_start + 1, len(kp_rows) - 1)
                 if ord_lo <= kp_rows[ki]['ord'] <= ord_hi]
        if cands:
            deep_pref = [ki for ki in cands if kp_rows[ki]['depth'] <= 2]
            pool = deep_pref if deep_pref else cands
            k_cut = min(pool, key=lambda ki: abs(kp_rows[ki]['ord'] - mid_ord))
        else:
            # 附近無科界時，取 ord >= mid_ord 的第一個（否則跳過本次切點，不造空批）
            k_cut = next((ki for ki in range(k_start + 1, len(kp_rows) - 1)
                          if kp_rows[ki]['ord'] >= mid_ord), None)
            if k_cut is None:
                continue
        cut_ord = kp_rows[k_cut]['ord']
        p_end = p_start + 1
        while p_end < len(pairs) and pairs[p_end]['ord'] < cut_ord:
            p_end += 1
        # 若這刀會令本批或剩餘批空掉，直接合併
        if p_end <= p_start + 1 or p_end >= len(pairs) - 1:
            continue
        batches.append((p_start, p_end, k_start, k_cut, overlap if p_start > 0 else 0))
        p_start = p_end
        k_start = k_cut
    batches.append((p_start, len(pairs), k_start, len(kp_rows), overlap if p_start > 0 else 0))
    out = []
    for ps, pe, ks, ke, ov in batches:
        ov_pairs = pairs[max(0, ps - ov):ps] if ov > 0 else []
        out.append((ov_pairs + pairs[ps:pe], kp_rows[ks:ke], len(ov_pairs)))
    return out


def format_batch(stem, part_label, kp_rows, batch_pairs, n_overlap, has_ch, post_clamp_paths):
    lines = [PROMPT_HEADER.rstrip(), '']
    lines.append('=== 【待配科判】（%s%s，共 %d 科，依科判樹順序） ===' % (stem, part_label, len(kp_rows)))
    for r in kp_rows:
        indent = '  ' * max(0, min(r.get('depth', 1), 8))
        tags = []
        if has_ch.get(r['path']):
            tags.append('(母科)')
        if r['path'] in post_clamp_paths:
            tags.append('(跨枝例外：正文在 p022 篇末)')
        tag_s = (' ' + ' '.join(tags)) if tags else ''
        lines.append('[%s] %s%s%s' % (r['_aid'], indent, r['t'], tag_s))
    lines.append('')
    lines.append('=== 【正文段落】（共 %d 段，P 編號即真實段號） ===' % len(batch_pairs))
    for idx, p in enumerate(batch_pairs):
        ov_mark = '（前批界線參考）' if idx < n_overlap else ''
        lines.append('[P%04d]%s' % (p['ord'], ov_mark))
        lines.append('原文：%s' % p['source'].replace('\n', ' '))
        lines.append('白話：%s' % p['translation'].replace('\n', ' '))
        lines.append('')
    return '\n'.join(lines).rstrip() + '\n'


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--book', required=True, choices=sorted(BOOKS))
    ap.add_argument('--out', default='', help='輸出資料夾（非 dry-run 必填）')
    ap.add_argument('--max-han', type=int, default=7000, help='每批目標原文＋白話漢字數（預設 7000，約原文 2500 字）')
    ap.add_argument('--only', default='', help='僅處理指定 stem（逗號分隔，如 p022,p028）')
    ap.add_argument('--dry-run', action='store_true')
    a = ap.parse_args()

    cfg = BOOKS[a.book]
    if not a.dry_run and not a.out:
        ap.error('非 --dry-run 時必須指定 --out')

    _rows_by_key, han_index = load_jsonl_segments(a.book)
    align_rows = json.load(io.open(os.path.join(B, '定稿', a.book + '_kepan_align.json'), encoding='utf-8'))
    kepan_json = json.load(io.open(os.path.join(B, '定稿', a.book + '_kepan.json'), encoding='utf-8'))
    has_ch = index_has_children(kepan_json)
    ov_path = os.path.join(B, '定稿', a.book + '_kepan_overrides.json')
    overrides = json.load(io.open(ov_path, encoding='utf-8')) if os.path.exists(ov_path) else {}
    post_clamp_paths = {k for k, v in overrides.items() if v.get('post_clamp')}

    only = {x.strip() for x in a.only.split(',') if x.strip()} if a.only else None
    by_stem = {}
    for r in align_rows:
        by_stem.setdefault(r['stem'], []).append(r)

    last_pos_ref = [(-1, -1)]
    all_unmatched = []
    manifest_batches = []
    total_pairs = 0
    total_aids = 0
    seq = 0
    out_dir = os.path.join(B, a.out) if a.out else ''
    if not a.dry_run:
        os.makedirs(out_dir, exist_ok=True)

    for ci in range(1, cfg['chapters'] + 1):
        stem = 'p%03d' % ci
        pairs, unm = load_chapter_pairs(a.book, cfg, stem, han_index, last_pos_ref)
        all_unmatched.extend(unm)
        if only and stem not in only:
            continue
        total_pairs += len(pairs)
        kp_rows = by_stem.get(stem, [])
        if not kp_rows:
            continue
        parts = split_chapter_batches(pairs, kp_rows, a.max_han)
        for pi, (bp, bk, n_ov) in enumerate(parts, 1):
            seq += 1
            part_sfx = ('_part%d' % pi) if len(parts) > 1 else ''
            part_lbl = (' part%d/%d' % (pi, len(parts))) if len(parts) > 1 else ''
            fn = '%s_%02d_%s%s.txt' % (a.book, seq, stem, part_sfx)
            bh = sum(p['han'] for p in bp[n_ov:])
            total_aids += len(bk)
            if a.dry_run:
                print('  %s  pairs=%d(+%dov)  kp=%d  han=%d' % (fn, len(bp) - n_ov, n_ov, len(bk), bh))
            else:
                txt = format_batch(stem, part_lbl, bk, bp, n_ov, has_ch, post_clamp_paths)
                io.open(os.path.join(out_dir, fn), 'w', encoding='utf-8', newline='\n').write(txt)
            manifest_batches.append({
                'file': fn,
                'stem': stem,
                'part': pi,
                'total_parts': len(parts),
                'aids': [r['_aid'] for r in bk],
                'post_clamp_aids': [r['_aid'] for r in bk if r['path'] in post_clamp_paths],
                'pairs': [
                    {
                        'ord': p['ord'],
                        'html_id': p['html_id'],
                        'row_key': p['row_key'],
                        'seg_idx': p['seg_idx'],
                        'src_sha1': p['src_sha1'],
                        'tr_sha1': p['tr_sha1'],
                        'overlap': idx < n_ov,
                    }
                    for idx, p in enumerate(bp)
                ],
            })

    if all_unmatched:
        print('ERROR: %d HTML .pair 無法對應定稿 jsonl：' % len(all_unmatched), all_unmatched[:10], file=sys.stderr)
        sys.exit(1)

    if not a.dry_run:
        mf = {
            'book': a.book,
            'date': datetime.date.today().isoformat(),
            'max_han': a.max_han,
            'only': sorted(only) if only else None,
            'total_batches': len(manifest_batches),
            'total_aids': total_aids,
            'full_book': (only is None and total_aids == len(align_rows)),
            'batches': manifest_batches,
        }
        io.open(os.path.join(out_dir, 'manifest.json'), 'w', encoding='utf-8', newline='\n').write(
            json.dumps(mf, ensure_ascii=False, indent=1) + '\n')
        print('%s 材料已產出：%d 批、%d 科、%d 段（0 未對應）→ %s'
              % (a.book, len(manifest_batches), total_aids, total_pairs, a.out))
    else:
        print('%s dry-run：%d 批、%d 科、%d 段（0 未對應，期待總科數 %d）'
              % (a.book, len(manifest_batches), total_aids, total_pairs, len(align_rows)))


if __name__ == '__main__':
    main()
