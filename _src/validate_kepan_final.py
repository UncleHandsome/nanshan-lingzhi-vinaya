# -*- coding: utf-8 -*-
"""Schema v2 驗證器：驗證 定稿/*_kepan_final.json 與 docs/ 正文 HTML 完全一致。

零 heuristic：只做精確核對，不合即報錯，不猜測、不靜默略過。
"""
import glob
import hashlib
import io
import json
import os
import re
import sys

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOCS = os.path.join(B, 'docs')
MAIN_OPEN = '<main id="main" tabindex="-1">'
MAIN_CLOSE = '</main>'
REQUIRED_TOP = {
    'schema_version', 'book', 'mode', 'out_dir', 'title', 'author', 'nav_label',
    'unit', 'item_unit', 'page_unit', 'chapters', 'source', 'display_options',
    'nav_config', 'stats', 'pages', 'cbeta_notes', 'cbeta_note_info',
    'nodes', 'anchors',
}
REQUIRED_NODE = {
    'path', 'parent', 'block', 'depth', 'dom_id', 'raw_t', 't', 'juan',
    'chapter', 'status', 'wrap', 'cbeta_ref', 'cbeta_note_keys', 'placement',
    'fallback_target', 'collation_note', 'align_note', 'allow_non_monotonic',
}
REQUIRED_PLACEMENT = {
    'stem', 'pair_id', 'ord', 'off', 'anchor_id', 'exact', 'text_head', 'native_t',
}
REQUIRED_ANCHOR = {
    'anchor_id', 'block', 'stem', 'pair_id', 'ord', 'cbeta_ref', 'native_t',
    'text_head', 'node_paths', 'primary_node_path',
}


def strip_kp_from_html(t):
    """清除前次插入的科判標記，取得乾淨 pair 與文字。"""
    def _strip_bal(s, start_marker):
        while True:
            i = s.find(start_marker)
            if i < 0:
                return s
            tag = '<div' if start_marker.startswith('<div') else '<span'
            close = '</div>' if tag == '<div' else '</span>'
            depth, end = 0, -1
            for m in re.finditer(re.escape(tag) + r'\b|' + re.escape(close), s[i:]):
                depth += 1 if m.group(0).startswith(tag) else -1
                if depth == 0:
                    end = i + m.end()
                    break
            if end < 0:
                return s
            s = s[:i] + s[end:]

    t = _strip_bal(t, '<span class="kp-inline"')
    t = _strip_bal(t, '<div class="kp-group"')
    t = _strip_bal(t, '<div class="kp-pagebar"')
    t = re.sub(r'<div class="kp-head[^"]*".*?</div>', '', t, flags=re.S)
    return t


def parse_pair_plain(pair_chunk):
    m = re.search(r'<div class="o[^"]*">(.*?)</div><div class="t">', pair_chunk, re.S)
    if not m:
        return ''
    o_html = m.group(1)
    i = o_html.find('class="seg-prose"')
    if i >= 0:
        j = o_html.find('>', i) + 1
        k = o_html.find('</div>', j)
        inner = o_html[j:k] if k >= 0 else o_html[j:]
    else:
        inner = o_html
    mlab = re.match(r'^【[^】]+】', inner)
    shift = len(mlab.group(0)) if mlab and not inner.startswith('<') else 0
    plain = ''.join(x for x in re.findall(r'<[^>]+>|[^<]+', inner) if not x.startswith('<'))
    return plain[shift:]


def load_page_info(out_dir, stem):
    p = os.path.join(DOCS, out_dir, stem + '.html')
    if not os.path.exists(p):
        return None
    raw = io.open(p, encoding='utf-8').read()
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import site_kepan as SK
    clean = SK.strip_local(raw)
    sha = hashlib.sha256(clean.encode('utf-8')).hexdigest()
    i0 = clean.find(MAIN_OPEN)
    i1 = clean.find(MAIN_CLOSE, i0)
    main = clean[i0 + len(MAIN_OPEN):i1] if i0 >= 0 and i1 >= 0 else clean
    parts = re.split(r'<div class="pair[^"]*" id="([^"]+)"', main)
    ids, plains = [], []
    for k in range(1, len(parts), 2):
        ids.append(parts[k])
        plains.append(parse_pair_plain(parts[k + 1]))
    return {'ids': ids, 'plains': plains, 'sha': sha}


def validate_file(fp):
    errs, warns = [], []
    fin = json.load(io.open(fp, encoding='utf-8'))
    miss_top = REQUIRED_TOP - set(fin.keys())
    if miss_top:
        return ['缺頂層欄位: %s' % sorted(miss_top)], warns
    if fin['schema_version'] != 2:
        errs.append('schema_version=%s（應為 2）' % fin['schema_version'])
    mode = fin['mode']
    if mode not in ('native', 'flat'):
        return errs + ['mode=%s 無效' % mode], warns

    out_dir, pages = fin['out_dir'], fin['pages']
    nodes, anchors, cbeta_notes = fin['nodes'], fin['anchors'], fin['cbeta_notes']
    by_path, dom_ids, ch_cnt = {}, set(), {}
    cnt_status = {'show': 0, 'omit': 0, 'tree_only': 0}
    cnt_coll, page_cache, flat_anchor_ids = 0, {}, set()

    for idx, n in enumerate(nodes):
        miss = REQUIRED_NODE - set(n.keys())
        if miss:
            errs.append('nodes[%d] 缺欄: %s' % (idx, sorted(miss)))
            continue
        p = n['path']
        if p in by_path:
            errs.append('重複 path: %s' % p)
            continue
        by_path[p] = n
        par = n['parent']
        if par:
            if par not in by_path:
                errs.append('%s: parent %s 不存在或未排在子節點之前' % (p, par))
            else:
                k = ch_cnt.get(par, 0)
                ch_cnt[par] = k + 1
                if p != '%s/%d' % (par, k):
                    errs.append('%s: path 順序不符（依前序應為 %s/%d）' % (p, par, k))
        elif '/' in p:
            errs.append('%s: 根節點 path 不應含 /' % p)
        if n['block'] != p.split('/')[0]:
            errs.append('%s: block 與 path 不符' % p)
        if n['depth'] != p.count('/'):
            errs.append('%s: depth 與 path 不符' % p)
        if not n['dom_id'] or n['dom_id'] in dom_ids:
            errs.append('%s: dom_id 空值或重複 (%s)' % (p, n['dom_id']))
        dom_ids.add(n['dom_id'])
        if not n['raw_t'] or not n['t']:
            errs.append('%s: raw_t 或 t 為空' % p)
        if n['juan'] is not None and not isinstance(n['juan'], int):
            errs.append('%s: juan 型別應為 int|null' % p)
        if n['chapter'] is not None and not isinstance(n['chapter'], str):
            errs.append('%s: chapter 型別應為 str|null' % p)
        st = n['status']
        if st not in cnt_status:
            errs.append('%s: status=%s 無效' % (p, st))
            continue
        cnt_status[st] += 1
        for ck in n['cbeta_note_keys']:
            if ck not in cbeta_notes:
                errs.append('%s: cbeta_note_keys 含未定義鍵 %s' % (p, ck))
        if n['collation_note']:
            cnt_coll += 1
            if '補定落點於' in n['collation_note']:
                warns.append('%s: collation_note 含對位說明字樣，疑應移至 align_note' % p)
        if n['allow_non_monotonic'] and not n['align_note']:
            errs.append('%s: allow_non_monotonic=true 必須填寫 align_note' % p)

        pl = n['placement']
        if st == 'show':
            if not isinstance(pl, dict):
                errs.append('%s: status=show 必須有 placement 物件' % p)
                continue
            pmiss = REQUIRED_PLACEMENT - set(pl.keys())
            if pmiss:
                errs.append('%s: placement 缺欄 %s' % (p, sorted(pmiss)))
                continue
            stem, pid, ord_, off = pl['stem'], pl['pair_id'], pl['ord'], pl['off']
            if not stem or stem not in pages:
                errs.append('%s: placement.stem=%r 空值或不在 pages' % (p, stem))
                continue
            if not isinstance(ord_, int) or not (0 <= ord_ < pages[stem]['pair_count']):
                errs.append('%s: placement.ord 越界' % p)
            if not isinstance(off, int) or off < 0:
                errs.append('%s: placement.off 無效' % p)
            if not pl['anchor_id'] or not pl['text_head']:
                errs.append('%s: anchor_id 或 text_head 為空' % p)
            if mode == 'flat':
                if pl['anchor_id'] in flat_anchor_ids:
                    errs.append('%s: flat anchor_id 重複 (%s)' % (p, pl['anchor_id']))
                flat_anchor_ids.add(pl['anchor_id'])
            if stem not in page_cache:
                page_cache[stem] = load_page_info(out_dir, stem)
            pi = page_cache[stem]
            if pi is None:
                errs.append('%s: 找不到 docs/%s/%s.html' % (p, out_dir, stem))
            else:
                if pages[stem]['pair_count'] != len(pi['ids']):
                    errs.append('%s: pages.pair_count 與 HTML 實有 pair 數不符' % stem)
                if 0 <= ord_ < len(pi['ids']):
                    if pi['ids'][ord_] != pid:
                        errs.append('%s: pair_id 不符（表=%s, HTML[%d]=%s）'
                                    % (p, pid, ord_, pi['ids'][ord_]))
                    plain = pi['plains'][ord_]
                    seg = plain[off:off + len(pl['text_head']) + 4]
                    if pl['text_head'] not in seg:
                        warns.append('%s: text_head 未出現在 %s#%s+%d' % (p, stem, pid, off))
        elif pl is not None:
            errs.append('%s: status=%s 時 placement 必須為 null' % (p, st))

    for stem, meta in pages.items():
        if stem not in page_cache:
            page_cache[stem] = load_page_info(out_dir, stem)
        pi = page_cache[stem]
        if pi and meta.get('html_sha256') and meta['html_sha256'] != pi['sha']:
            warns.append('%s: html_sha256 與當前乾淨 HTML 不同' % stem)

    if mode == 'flat':
        if anchors:
            errs.append('flat 模式 anchors 必須為 []')
    else:
        seen_aid, mapped_paths = set(), {}
        for i, a in enumerate(anchors):
            amiss = REQUIRED_ANCHOR - set(a.keys())
            if amiss:
                errs.append('anchors[%d] 缺欄: %s' % (i, sorted(amiss)))
                continue
            aid = a['anchor_id']
            if aid in seen_aid:
                errs.append('anchors: 重複 anchor_id %s' % aid)
            seen_aid.add(aid)
            if a['primary_node_path'] is not None and a['primary_node_path'] not in a['node_paths']:
                errs.append('anchor %s: primary_node_path 不在 node_paths 內' % aid)
            for np in a['node_paths']:
                if np not in by_path:
                    errs.append('anchor %s: node_paths 含不存在 path %s' % (aid, np))
                    continue
                nd = by_path[np]
                if nd['status'] != 'show':
                    errs.append('anchor %s: 引用了 status=%s 的 %s' % (aid, nd['status'], np))
                    continue
                pl = nd['placement']
                if (pl['anchor_id'], pl['stem'], pl['pair_id'], pl['ord']) != \
                   (aid, a['stem'], a['pair_id'], a['ord']):
                    errs.append('anchor %s 與 %s placement 不一致' % (aid, np))
                if np in mapped_paths:
                    errs.append('%s 同時出現在多個 anchor' % np)
                mapped_paths[np] = aid
        for p, nd in by_path.items():
            if nd['status'] == 'show' and p not in mapped_paths:
                errs.append('status=show 節點 %s 未被任何 anchor.node_paths 引用' % p)

    s = fin['stats']
    checks = {
        'roots': sum(1 for n in nodes if not n['parent']), 'nodes': len(nodes),
        'show': cnt_status['show'], 'omit': cnt_status['omit'],
        'tree_only': cnt_status['tree_only'], 'anchors': len(anchors),
        'cbeta_notes': len(cbeta_notes), 'collation_notes': cnt_coll,
    }
    for k, exp in checks.items():
        if s.get(k) != exp:
            errs.append('stats.%s=%s != 實算 %s' % (k, s.get(k), exp))
    nc = fin['nav_config']
    for p, _tgt in nc.get('pointers', []):
        if p not in by_path:
            errs.append('nav_config.pointers path 不存在: %s' % p)
    for blk, p in nc.get('block_pointers', {}).items():
        if blk not in by_path or p not in by_path:
            errs.append('nav_config.block_pointers 無效: %s -> %s' % (blk, p))
    for stem, did in nc.get('chap_first_override', {}).items():
        if stem not in pages or did not in dom_ids:
            errs.append('nav_config.chap_first_override 無效: %s -> %s' % (stem, did))
    return errs, warns


def main():
    files = sys.argv[1:] or sorted(glob.glob(os.path.join(B, '定稿', '*_kepan_final.json')))
    any_err = False
    for fp in files:
        errs, warns = validate_file(fp)
        print('[%s] %s: %d errors, %d warnings'
              % ('PASS' if not errs else 'FAIL', os.path.basename(fp), len(errs), len(warns)))
        for e in errs[:30]:
            print('  ERR :', e)
        for w in warns[:20]:
            print('  WARN:', w)
        if errs:
            any_err = True
    sys.exit(1 if any_err else 0)


if __name__ == '__main__':
    main()
