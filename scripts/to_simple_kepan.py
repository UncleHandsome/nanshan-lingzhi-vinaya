# -*- coding: utf-8 -*-
"""無損搬運 Schema v2 _kepan_final.json -> 極簡科判樹 _kepan_tree.json（零猜測、零 heuristic）。

輸出：
  定稿/<book>_kepan_tree.json     只含 t / at / c（及選填 id / omit / split / cbeta / note / align_note）
  定稿/<book>_kepan_issues.json   唯讀稽核清單（不修改、不自動補寫任何欄位）

鐵律：原值照搬，不補 stem、不換 id、不切 quote、不改 cbeta、不分類 note。
      off > 0 者不填 at，原樣記 split 回報，等切完定稿拿到新 pair_id 再補 at。

用法：
  python scripts/to_simple_kepan.py --book yeshu
  python scripts/to_simple_kepan.py --all
"""
import argparse
import io
import json
import os
import re
import sys

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
S = os.path.join(B, '_src')
sys.path.insert(0, S)
import site_kepan as SK  # noqa: E402  （只用 strip_local 唯讀掃乾淨正文）

MAIN_OPEN = '<main id="main" tabindex="-1">'
MAIN_CLOSE = '</main>'
OUT_DIRS = {
    'yichao': 'yichao',
    'nicao': 'nicao',
    'yeshu': 'yeshu',
    'jieshu': 'jieshu',
    'xingshichao': 'hebian',
}
TOP_COPY = ('book', 'source', 'out_dir', 'title', 'author', 'nav_label',
            'unit', 'item_unit', 'page_unit', 'chapters', 'display_options',
            'nav_config', 'cbeta_note_info')


def plain_raw(s):
    return ''.join(m.group(0) for m in re.finditer(r'<[^>]+>|[^<]+', s)
                   if not m.group(0).startswith('<'))


def scan_html(out_dir):
    """唯讀掃描乾淨正文頁，僅供稽核報告，絕不回寫任何欄位。"""
    pdir = os.path.join(B, 'docs', out_dir)
    pages, id2locs = {}, {}
    for fn in sorted(os.listdir(pdir)):
        if not re.match(r'^p\d+\.html$', fn):
            continue
        stem = fn[:-5]
        clean = SK.strip_local(io.open(os.path.join(pdir, fn), encoding='utf-8').read())
        i0 = clean.find(MAIN_OPEN)
        i1 = clean.find(MAIN_CLOSE, i0)
        if i0 < 0 or i1 < 0:
            continue
        chunks = clean[i0 + len(MAIN_OPEN):i1].split('<div class="pair')[1:]
        id2ords, plains = {}, []
        for idx, c in enumerate(chunks):
            mid = re.search(r'\bid="([^"]+)"', c[:240])
            pid = mid.group(1) if mid else ''
            mo = re.search(r'<div class="o[^"]*">(.*?)</div><div class="t', c, re.S)
            plain = ''
            if mo:
                o_html = mo.group(1)
                ip = o_html.find('class="seg-prose"')
                if ip >= 0:
                    j = o_html.find('>', ip) + 1
                    k = o_html.find('</div>', j)
                    inner = o_html[j:k] if k >= 0 else o_html[j:]
                else:
                    inner = o_html
                mlab = re.match(r'^【[^】]+】', inner)
                shift = len(mlab.group(0)) if mlab and not inner.startswith('<') else 0
                plain = plain_raw(inner)[shift:]
            if pid:
                id2ords.setdefault(pid, []).append(idx)
                id2locs.setdefault(pid, []).append((stem, idx))
            plains.append(plain)
        pages[stem] = {'id2ords': id2ords, 'plains': plains}
    return pages, id2locs


def audit_at(nd, r, at, pages, id2locs, issues, kind_prefix):
    stem, pid = at.split('#', 1)
    if len(id2locs.get(pid, ())) > 1:
        issues.append({'kind': kind_prefix + 'dup_id', 'path': r['path'], 't': r['t'],
                       'at': at, 'all_hits': id2locs[pid]})
    if stem not in pages:
        issues.append({'kind': kind_prefix + 'stem_not_in_html', 'path': r['path'],
                       't': r['t'], 'at': at})
        return
    ords = pages[stem]['id2ords'].get(pid, [])
    if not ords:
        issues.append({'kind': kind_prefix + 'id_not_in_stem_html', 'path': r['path'],
                       't': r['t'], 'at': at, 'html_hits': id2locs.get(pid, [])})
        return
    if len(ords) == 1:
        real_ord = ords[0]
        if isinstance(r['placement']['ord'], int) and real_ord != r['placement']['ord']:
            issues.append({'kind': kind_prefix + 'ord_mismatch', 'path': r['path'],
                           't': r['t'], 'at': at, 'table_ord': r['placement']['ord'],
                           'html_ord': real_ord})
        off = r['placement']['off']
        plen = len(pages[stem]['plains'][real_ord])
        if not isinstance(off, int) or off < 0 or off > plen:
            issues.append({'kind': kind_prefix + 'off_out_of_range', 'path': r['path'],
                           't': r['t'], 'at': at, 'off': off, 'plain_len': plen})


def convert_book(book):
    out_dir = OUT_DIRS[book]
    src_path = os.path.join(B, '定稿', book + '_kepan_final.json')
    dst_path = os.path.join(B, '定稿', book + '_kepan_tree.json')
    iss_path = os.path.join(B, '定稿', book + '_kepan_issues.json')
    fin = json.load(io.open(src_path, encoding='utf-8'))
    if fin.get('schema_version') != 2:
        raise SystemExit('%s：需 Schema v2 表，請先執行 _src/build_kepan_final_v2.py' % src_path)
    pages, id2locs = scan_html(out_dir)

    stat = {'total': 0, 'with_at': 0, 'split': 0, 'omit': 0, 'unplaced': 0}
    issues = []
    nodes_by_path = {}
    roots = []

    for n in fin['nodes']:
        stat['total'] += 1
        nd = {'t': n['t']}
        if not n['parent']:
            nd['id'] = n['path']
        st = n['status']
        pl = n.get('placement')

        if st == 'show' and isinstance(pl, dict):
            stem, pid = pl['stem'], pl['pair_id']
            off = pl.get('off') or 0
            if stem and pid:
                at = '%s#%s' % (stem, pid)
                if off == 0:
                    nd['at'] = at
                    stat['with_at'] += 1
                    audit_at(nd, n, at, pages, id2locs, issues, '')
                else:
                    # 段中起科：不硬填段首，原樣回報 split，等切定稿後補新 pair_id
                    nd['split'] = {'at': at, 'before': pl.get('text_head') or ''}
                    stat['split'] += 1
                    issues.append({'kind': 'off_requires_split', 'path': n['path'],
                                   't': n['t'], 'at': at, 'off': off,
                                   'before': pl.get('text_head') or ''})
                    audit_at(nd, n, at, pages, id2locs, issues, 'split_')
            else:
                stat['unplaced'] += 1
                issues.append({'kind': 'show_missing_location', 'path': n['path'],
                               't': n['t'], 'stem': stem, 'pair_id': pid})
        elif st == 'omit':
            nd['omit'] = True
            stat['omit'] += 1
        elif st == 'tree_only':
            pass
        else:
            issues.append({'kind': 'unknown_status', 'path': n['path'],
                           't': n['t'], 'status': st})

        # cbeta / note / align_note 原樣搬運，不改寫、不分類
        if n.get('cbeta_ref'):
            nd['cbeta'] = n['cbeta_ref']
        if n.get('collation_note'):
            nd['note'] = n['collation_note']
        if n.get('align_note'):
            nd['align_note'] = n['align_note']

        nodes_by_path[n['path']] = nd
        par = n['parent']
        if par:
            if par not in nodes_by_path:
                raise SystemExit('%s：%s 的 parent %r 不存在或順序錯' % (book, n['path'], par))
            nodes_by_path[par].setdefault('c', []).append(nd)
        else:
            roots.append(nd)

    out = {k: fin[k] for k in TOP_COPY if k in fin}
    out['orig_items'] = (fin.get('stats') or {}).get('orig_items') or stat['total']
    if fin.get('cbeta_notes'):
        out['notes'] = fin['cbeta_notes']
    out['roots'] = roots
    with io.open(dst_path, 'w', encoding='utf-8', newline='\n') as f:
        f.write(json.dumps(out, ensure_ascii=False, indent=1) + '\n')
    with io.open(iss_path, 'w', encoding='utf-8', newline='\n') as f:
        f.write(json.dumps({'book': book, 'stat': stat, 'issues': issues},
                           ensure_ascii=False, indent=1) + '\n')
    by_kind = {}
    for it in issues:
        by_kind[it['kind']] = by_kind.get(it['kind'], 0) + 1
    print('%s: %d 科 | at=%d, split=%d, omit=%d, 未填=%d | 稽核異常 %d 筆 %s'
          % (book, stat['total'], stat['with_at'], stat['split'], stat['omit'],
             stat['unplaced'], len(issues), by_kind))


def main():
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument('--book', choices=sorted(OUT_DIRS))
    g.add_argument('--all', action='store_true')
    a = ap.parse_args()
    for bk in (sorted(OUT_DIRS) if a.all else [a.book]):
        convert_book(bk)


if __name__ == '__main__':
    main()
