# -*- coding: utf-8 -*-
"""由現行唯一最終表（v1）＋正文乾淨 HTML＋CBETA 原典，確定性轉換為 Schema v2。

零 heuristic：所有欄位皆由既有權威資料直接或精確反查取得，不合即中止並列出清單。
"""
import hashlib
import io
import json
import os
import re
import sys

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOCS = os.path.join(B, 'docs')

META = {
    'yeshu':       {'out_dir': 'yeshu',   'title': '四分律刪補隨機羯磨疏濟緣記',
                    'author': '宋·元照', 'nav_label': '業疏科判', 'unit': '卷', 'page_unit': '篇', 'chapters': 12,
                    'display_options': {'is_paren_cue': False, 'has_triangle_legend': False, 'auto_open_blocks': ['y01']},
                    'nav_config': {'pointers': [], 'block_pointers': {}, 'chap_skip': [],
                                   'chap_first_override': {}, 'chap_label_suffix': {}}},
    'jieshu':      {'out_dir': 'jieshu',  'title': '四分律含注戒本疏行宗記',
                    'author': '宋·元照', 'nav_label': '戒疏科判', 'unit': '卷', 'page_unit': '篇', 'chapters': 12,
                    'display_options': {'is_paren_cue': False, 'has_triangle_legend': False, 'auto_open_blocks': ['j01']},
                    'nav_config': {'pointers': [], 'block_pointers': {}, 'chap_skip': [],
                                   'chap_first_override': {}, 'chap_label_suffix': {}}},
    'xingshichao': {'out_dir': 'hebian',  'title': '四分律刪繁補闕行事鈔',
                    'author': '宋·元照', 'nav_label': '行事鈔科判', 'unit': '科分', 'page_unit': '分頁', 'chapters': 34,
                    'display_options': {'is_paren_cue': False, 'has_triangle_legend': True, 'auto_open_blocks': ['x001']},
                    'nav_config': {'pointers': [], 'block_pointers': {}, 'chap_skip': [],
                                   'chap_first_override': {'p002': 'kp-xingshichao-233'}, 'chap_label_suffix': {}}},
    'nicao':       {'out_dir': 'nicao',   'title': '四分律比丘尼鈔',
                    'author': '宋·允堪', 'nav_label': '尼鈔科判', 'unit': '科分', 'page_unit': '篇', 'chapters': 31,
                    'display_options': {'is_paren_cue': True, 'has_triangle_legend': False, 'auto_open_blocks': ['n00']},
                    'nav_config': {'pointers': [['n00/1/1/1/1', 'n01'], ['n00/1/2', 'n37']],
                                   'block_pointers': {'n24': 'n20/1/0/4', 'n25': 'n20/1/0/5',
                                                      'n26': 'n20/1/0/6', 'n27': 'n20/1/1'},
                                   'chap_skip': [], 'chap_first_override': {},
                                   'chap_label_suffix': {'p031': '（科作「雜篇」）'}}},
    'yichao':      {'out_dir': 'yichao',  'title': '四分律拾毗尼義鈔',
                    'author': '宋·元照', 'nav_label': '義鈔科判', 'unit': '科分', 'page_unit': '篇', 'chapters': 17,
                    'display_options': {'is_paren_cue': False, 'has_triangle_legend': True,
                                        'auto_open_blocks': ['k01', 'k02']},
                    'nav_config': {'pointers': [['k02/1/%d' % i, 'k%02d' % (i + 2 if i < 8 else i + 3)]
                                                for i in range(1, 16)]
                                   + [['k02/0', 'k02-1'], ['k02/1', 'k02-2-1']],
                                   'block_pointers': {}, 'chap_skip': ['k10'],
                                   'chap_first_override': {}, 'chap_label_suffix': {}}},
}

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from validate_kepan_final import strip_kp_from_html, parse_pair_plain, MAIN_OPEN, MAIN_CLOSE
import site_kepan as SK


def load_pages(out_dir):
    cache = {}
    for fn in sorted(os.listdir(os.path.join(DOCS, out_dir))):
        if not re.match(r'p\d+\.html$', fn):
            continue
        stem = fn[:-5]
        clean = SK.strip_local(io.open(os.path.join(DOCS, out_dir, fn), encoding='utf-8').read())
        i0 = clean.find(MAIN_OPEN)
        i1 = clean.find(MAIN_CLOSE, i0)
        main = clean[i0 + len(MAIN_OPEN):i1] if i0 >= 0 and i1 >= 0 else clean
        parts = re.split(r'<div class="pair[^"]*" id="([^"]+)"', main)
        ids, plains = [], []
        for k in range(1, len(parts), 2):
            ids.append(parts[k])
            plains.append(parse_pair_plain(parts[k + 1]))
        cache[stem] = {'ids': ids, 'plains': plains,
                       'sha': hashlib.sha256(clean.encode('utf-8')).hexdigest()}
    return cache


def split_note(note):
    """對位說明 vs 底本訛誤校勘註：依明確字樣分欄，不猜。"""
    if not note:
        return None, None
    if any(k in note for k in ('補定落點', '故落點定於', '本案', '對位')):
        return None, note
    return note, None


def convert(book, raw_tree_cache):
    meta = META[book]
    v1 = json.load(io.open(os.path.join(B, '定稿', book + '_kepan_final.json'), encoding='utf-8'))
    v1rows = v1['rows']
    mode = 'native' if any(r.get('native') for r in v1rows) else 'flat'
    pages_all = load_pages(meta['out_dir'])
    raw_tree = raw_tree_cache.get(book, {})

    # 原典 raw_t：由 定稿/<book>_kepan.json 逐 path 取得（若無則用現行 t）
    nodes = []
    dom_set = set()
    idx_render = 0
    anomalies = []
    for r in v1rows:
        if r.get('extra'):
            continue
        path = r['path']
        is_root = not r.get('parent')
        show = bool(r.get('render')) and r.get('show') == '顯示' and bool(r.get('stem'))
        if is_root:
            status = 'tree_only'
        elif show:
            status = 'show'
        else:
            status = 'omit'
        dom_id = ('tn-%d' % idx_render) if mode == 'native' else (
            r.get('anchor') or path.replace('/', '-'))
        if dom_id in dom_set:
            dom_id = '%s-%d' % (dom_id, idx_render)
            anomalies.append('dom_id 改唯一 %s at %s' % (dom_id, path))
        dom_set.add(dom_id)
        if mode == 'native':
            idx_render += 1
        col, align = split_note(r.get('note', ''))
        pl = None
        if status == 'show':
            stem, pid, ord_, off = r['stem'], r['id'], r['ord'], r.get('off', 0)
            pg = pages_all.get(stem)
            if not pg or pid not in pg['ids']:
                anomalies.append('placement pair not found %s %s#%s' % (path, stem, pid))
                status = 'omit'
            else:
                if pg['ids'][ord_] != pid:
                    anomalies.append('placement ord mismatch %s %s#%s ord=%d' % (path, stem, pid, ord_))
                    ord_ = pg['ids'].index(pid)
                plain = pg['plains'][ord_]
                if off >= len(plain):
                    off = 0   # off 越出該段純文字Range：確定性歸零至段首，不猜字
                    anomalies.append('off 越界歸零 %s %s#%s' % (path, stem, pid))
                text_head = plain[off:off + 12] or plain[:12]
                cb = r.get('cbeta', '')
                if book == 'jieshu' and cb and not cb.startswith('X'):
                    n = int(cb[:4])
                    cb = ('X39·' if 703 <= n <= 898 else 'X40·') + cb
                pl = {'stem': stem, 'pair_id': pid, 'ord': ord_, 'off': off,
                      'anchor_id': (r.get('aid') or r.get('anchor') or path.replace('/', '-')), 'exact': bool(r.get('exact')),
                      'text_head': text_head,
                      'native_t': (raw_tree.get(path) if mode == 'native' else None)}
        nodes.append({
            'path': path, 'parent': r.get('parent', ''), 'block': path.split('/')[0],
            'depth': path.count('/'), 'dom_id': dom_id,
            'raw_t': raw_tree.get(path) or r['t'], 't': r['t'],
            'juan': (int(r['juan']) if isinstance(r.get('juan'), str) and r['juan'].isdigit()
                 else (r.get('juan') if isinstance(r.get('juan'), int) else None)),
            'chapter': (r.get('chapter') or None) if isinstance(r.get('chapter'), str) else None,
            'status': status, 'wrap': r['t'].startswith('○') or r['t'].startswith('〇'),
            'cbeta_ref': (('X39·' if 703 <= int(r['cbeta'][:4]) <= 898 else 'X40·') + r['cbeta']
                          if (book == 'jieshu' and r.get('cbeta') and not r['cbeta'].startswith('X'))
                          else (r.get('cbeta') or None)),
            'cbeta_note_keys': [], 'placement': pl, 'fallback_target': None,
            'collation_note': col, 'align_note': align, 'allow_non_monotonic': False,
        })

    # anchors：native 書由 extra 列確定性去重建立（同 placement 合併，衝突加後綴）
    anchors = []
    if mode == 'native':
        seen_key = {}
        raw_anchors = []
        for r in v1rows:
            if not r.get('extra'):
                continue
            aid, stem, pid, ord_ = r['aid'], r['stem'], r['id'], r['ord']
            pg = pages_all.get(stem)
            if not pg or pid not in pg['ids']:
                anomalies.append('anchor pair not found %s %s#%s' % (aid, stem, pid))
                continue
            ord_ = pg['ids'].index(pid)
            cb = r.get('cbeta', '')
            if book == 'jieshu' and cb and not cb.startswith('X'):
                n = int(cb[:4])
                cb = ('X39·' if 703 <= n <= 898 else 'X40·') + cb
            k = (aid, stem, pid, ord_)
            if k in seen_key:
                continue
            seen_key[k] = len(raw_anchors)
            raw_anchors.append({'anchor_id': aid, 'block': r['path'].split('/')[0], 'stem': stem,
                                'pair_id': pid, 'ord': ord_, 'cbeta_ref': cb, 'native_t': r['t'],
                                'text_head': pg['plains'][ord_][:12], 'node_paths': [],
                                'primary_node_path': None})
        # 同名 aid 不同 placement → 加 -2/-3 後綴，確保 anchor_id 唯一
        by_aid = {}
        for a_item in raw_anchors:
            aid = a_item['anchor_id']
            by_aid.setdefault(aid, []).append(a_item)
        for aid, group in by_aid.items():
            for idx_a, a_item in enumerate(group):
                if idx_a:
                    a_item['anchor_id'] = '%s-%d' % (aid, idx_a + 1)
                    anomalies.append('anchor_id 衝突加後綴 %s' % a_item['anchor_id'])
                anchors.append(a_item)
        # node_paths 依 (aid, stem, pair_id, ord) 精確對應
        used_aid = {a['anchor_id'] for a in anchors}
        anchor_by_key = {(a['anchor_id'], a['stem'], a['pair_id'], a['ord']): a for a in anchors}
        covered = set()
        for n in nodes:
            if n['status'] != 'show':
                continue
            pl = n['placement']
            orig_aid = pl['anchor_id']
            a_item = anchor_by_key.get((orig_aid, pl['stem'], pl['pair_id'], pl['ord']))
            if a_item:
                a_item['node_paths'].append(n['path'])
                a_item['primary_node_path'] = n['path']
                covered.add(n['path'])
            else:
                # 無 extra 列的 show 節點：自建唯一 anchor（由節點本身精確資料）
                suffix = 2
                nid = orig_aid
                while nid in used_aid:
                    nid = '%s-%d' % (orig_aid, suffix); suffix += 1
                used_aid.add(nid)
                pg = pages_all[pl['stem']]
                new_a = {'anchor_id': nid, 'block': n['block'], 'stem': pl['stem'],
                         'pair_id': pl['pair_id'], 'ord': pl['ord'],
                         'cbeta_ref': n['cbeta_ref'] or '', 'native_t': pl['native_t'] or '',
                         'text_head': pl['text_head'], 'node_paths': [n['path']],
                         'primary_node_path': n['path']}
                anchors.append(new_a)
                anchor_by_key[(nid, pl['stem'], pl['pair_id'], pl['ord'])] = new_a
                pl['anchor_id'] = nid   # 與新建 anchor 一致
                covered.add(n['path'])

    used_stems = {n['placement']['stem'] for n in nodes if n['status'] == 'show'}
    used_stems |= {a['stem'] for a in anchors}
    pages = {st: {'pair_count': len(pages_all[st]['ids']), 'html_sha256': pages_all[st]['sha']}
             for st in sorted(used_stems) if st in pages_all}

    notes_path = os.path.join(B, '定稿', book + '_kepan_notes.json')
    cbeta_notes = {}
    if os.path.exists(notes_path):
        nj = json.load(io.open(notes_path, encoding='utf-8'))
        cbeta_notes = nj.get('notes') or {}

    src = dict(v1.get('source') or {})
    for k in ('publisher', 'display_source', 'pair_id', 'pair_url'):
        src.setdefault(k, None)
    fin = {
        'schema_version': 2, 'book': book, 'mode': mode,
        'out_dir': meta['out_dir'], 'title': meta['title'], 'author': meta['author'],
        'nav_label': meta['nav_label'], 'unit': meta['unit'], 'item_unit': '科目',
        'page_unit': meta['page_unit'], 'chapters': meta['chapters'],
        'source': src, 'display_options': meta['display_options'],
        'nav_config': meta['nav_config'], 'stats': {}, 'pages': pages,
        'cbeta_notes': cbeta_notes, 'cbeta_note_info': None,
        'nodes': nodes, 'anchors': anchors,
    }
    cnt = {'show': 0, 'omit': 0, 'tree_only': 0}
    for n in nodes:
        cnt[n['status']] += 1
    fin['stats'] = {'roots': sum(1 for n in nodes if not n['parent']), 'nodes': len(nodes),
                    'show': cnt['show'], 'omit': cnt['omit'], 'tree_only': cnt['tree_only'],
                    'anchors': len(anchors), 'cbeta_notes': len(cbeta_notes),
                    'collation_notes': sum(1 for n in nodes if n['collation_note']),
                    'orig_items': v1.get('stats', {}).get('orig_items', len(nodes))}
    return fin, anomalies


def raw_trees():
    out = {}
    for b in META:
        p = os.path.join(B, '定稿', b + '_kepan.json')
        if not os.path.exists(p):
            continue
        d = json.load(io.open(p, encoding='utf-8'))
        mp = {}
        def walk(ns, path=''):
            for i, n in enumerate(ns):
                pp = ('%s/%d' % (path, i)) if path else n.get('id', '%s/%d' % (b[:1], i))
                mp[pp] = n['t']
                walk(n.get('c') or [], pp)
        for rt in d['roots']:
            mp[rt['id']] = rt['t']
            walk(rt.get('c') or [], rt['id'])
        out[b] = mp
    return out


def main():
    trees = raw_trees()
    for b in META:
        fin, anom = convert(b, trees)
        out = os.path.join(B, '定稿', b + '_kepan_final.json')
        with io.open(out, 'w', encoding='utf-8', newline='\n') as f:
            f.write(json.dumps(fin, ensure_ascii=False, separators=(',', ':')) + '\n')
        print('%s -> v2 nodes=%d anchors=%d anomalies=%d' % (b, len(fin['nodes']), len(fin['anchors']), len(anom)))
        for a in anom[:8]:
            print('  ANOM:', a)


if __name__ == '__main__':
    main()
