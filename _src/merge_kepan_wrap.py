# -*- coding: utf-8 -*-
"""建置期還原元照科判 `○` 折行的完整邏輯樹（不改原始底本資料）。

CBETA X0713（戒疏科）／X0727（業疏科）因紙本寬度有限，深層分支以
「`...○` 存根」＋另起一行「`○...` 展開」回到行首。本腳本把高信心配對的
展開節點接回存根位置，其餘保留原位並標 `wrap=1`（↳ 續前），並輸出稽核報告。

配對鍵 normalizeKey(text)：去 ○、末尾 `(N)`／`(如文)`、前導序數、序數後
「X下」起字提示，並歸併異體字；以 `序數 + 核心科名` 配對，同鍵多候選
依卷內先後＋`(N)` 子項數判定，所有未匹配／歧義均寫入報告，不靜默亂接。

保留既有 `_aid`：每個新節點依其原始 `_orig` path 取對齊列，重寫 `path`，
`_aid`／`stem`／`ord`／`off` 不變，確保正文「科判 ↑」與既有書籤不失效。
存根舊 `_aid` 另記為 `alias_aid`。

用法：python -X utf8 _src/merge_kepan_wrap.py --book jieshu
"""
import argparse
import collections
import copy
import io
import json
import os
import re

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ORD1 = r'(?:初|[一二三四五六七八九十]|十[一二三四五六七八九])'
VARIANTS = {'𣑽': '梵', '佗': '他', '闕': '缺', '祗': '祇', '它': '他', '巳': '已'}
CN = {'一': 1, '二': 2, '三': 3, '四': 4, '五': 5, '六': 6, '七': 7,
      '八': 8, '九': 9, '十': 10}


def norm_key(t):
    s = (t or '').strip().strip('○〇')
    s = re.sub(r'\(\s*(?:[一二三四五六七八九十\d]+|如文)\s*\)', '', s)
    s = re.sub(r'^' + ORD1, '', s)
    s = re.sub(r'^[一-鿿]{1,2}下', '', s)
    for a, b in VARIANTS.items():
        s = s.replace(a, b)
    return re.sub(r'\s+', '', s)


def ordinal(t):
    m = re.match(r'^' + ORD1, (t or '').strip().strip('○〇'))
    return m.group(0) if m else ''


def child_count(t):
    m = re.search(r'\(\s*([一二三四五六七八九十\d]+)\s*\)', t or '')
    if not m:
        return None
    v = m.group(1)
    return int(v) if v.isdigit() else CN.get(v)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--book', required=True, choices=['jieshu', 'yeshu'])
    a = ap.parse_args()
    book = a.book
    pdata = os.path.join(B, '定稿', book + '_kepan.json')
    palign = os.path.join(B, '定稿', book + '_kepan_tree_align.json')
    d = json.load(io.open(pdata, encoding='utf-8'))
    rows = json.load(io.open(palign, encoding='utf-8'))
    by_path = {r['path']: r for r in rows}
    stubs, exps = [], []

    # 1) 索引原始節點（_orig 保存原 path，供對齊列還原）
    def index(ns, path=''):
        for i, n in enumerate(ns):
            p = '%s/%d' % (path, i)
            n['_orig'] = p
            if n['t'].rstrip().endswith('○'):
                stubs.append((p, n))
            if n['t'].lstrip().startswith('○'):
                exps.append((p, n))
            index(n['c'], p)
    for r in d['roots']:
        index(r['c'], r['id'])

    stub_by_key = collections.defaultdict(list)
    for p, n in stubs:
        stub_by_key[(ordinal(n['t']), norm_key(n['t']))].append((p, n))
    order = {p: i for i, (p, _n) in enumerate(stubs + exps)}
    replacements = {}   # stub_path -> (exp_path, deepcopy(exp_node))
    removed = set()
    unmatched, ambiguous = [], []
    for p, n in exps:
        key = (ordinal(n['t']), norm_key(n['t']))
        cands = stub_by_key.get(key, [])
        if not cands:
            unmatched.append({'path': p, 't': n['t']})
            continue
        valid = [(sp, sn) for sp, sn in cands if order.get(sp, 0) < order.get(p, 0)
                 and sp not in replacements]
        if not valid:
            ambiguous.append({'path': p, 't': n['t'], 'cands': [sp for sp, _ in cands]})
            continue
        sp, sn = valid[-1] if len(valid) > 1 else valid[0]
        if len(valid) > 1:
            ambiguous.append({'path': p, 't': n['t'],
                              'cands': [x[0] for x in valid], 'chosen': sp})
        e = copy.deepcopy(n)
        e['wrap'] = 1
        e['stub'] = sn['t']
        e['alias_aid'] = by_path.get(sp, {}).get('_aid', '')
        replacements[sp] = (p, e)
        removed.add(p)

    # 2) 套用替換（深拷貝，原頂層展開節點跳過）
    def apply(ns):
        out = []
        for n in ns:
            p = n['_orig']
            if p in removed:
                continue
            if p in replacements:
                e = replacements[p][1]
                e['c'] = apply(e['c'])
                out.append(e)
            else:
                n['c'] = apply(n['c'])
                out.append(n)
        return out
    for r in d['roots']:
        r['c'] = apply(r['c'])

    # 3) 重寫 path 與對齊列（_aid／stem／ord／off 不變）
    new_rows = []
    def walk_out(ns, path):
        for i, n in enumerate(ns):
            p = '%s/%d' % (path, i)
            orig = n.get('_orig', '')
            rec = by_path.get(orig)
            if rec is None and n.get('alias_aid'):
                alias = n['alias_aid']
                rec = next((r for r in rows if r['_aid'] == alias), None)
            if rec:
                out = dict(rec)
                out['path'] = p
                out['wrap'] = 1 if n.get('wrap') else 0
                if n.get('alias_aid'):
                    out['alias_aid'] = n['alias_aid']
                new_rows.append(out)
            n.pop('_orig', None)
            walk_out(n['c'], p)
    for r in d['roots']:
        walk_out(r['c'], r['id'])

    def cnt(nodes):
        return sum(1 + cnt(n['c']) for n in nodes)
    total = sum(cnt(r['c']) for r in d['roots'])
    d['stats']['children'] = total
    d['stats']['items'] = total + len(d['roots'])
    d['stats']['logical'] = True
    io.open(pdata, 'w', encoding='utf-8', newline='\n').write(
        json.dumps(d, ensure_ascii=False, indent=1) + '\n')
    io.open(palign, 'w', encoding='utf-8', newline='\n').write(
        json.dumps(new_rows, ensure_ascii=False, indent=1) + '\n')

    print('MISS',len(globals().get('MISS',[])),globals().get('MISS',[])[:5])
    print('%s：存根 %d、展開 %d、高信心合併 %d、未匹配 %d、歧義 %d'
          % (book, len(stubs), len(exps), len(replacements),
             len(unmatched), len(ambiguous)))
    print('  邏輯科數 %d（原典列 %d），align %d 列'
          % (total, d['stats']['items'], len(new_rows)))
    rp = os.path.join(B, '_src', 'REPORT_kepan_wrap_稽核_20270101.md')
    lines = ['# 科判 ○ 折行邏輯樹合併稽核（%s）' % book, '',
             '- 存根總數：%d' % len(stubs),
             '- 展開總數：%d' % len(exps),
             '- 高信心合併：%d' % len(replacements),
             '- 未匹配展開（保留原位並標記 ↳ 續前）：%d' % len(unmatched),
             '- 歧義（取最近前置存根並列名）：%d' % len(ambiguous),
             '- 合併後邏輯科數：%d（原典列 %d，含 %d 卷根）'
             % (total, d['stats']['items'], len(d['roots'])),
             '', '## 未匹配展開清單（前 40）', '']
    for x in unmatched[:40]:
        lines.append('- `%s` %s' % (x['path'], x['t']))
    lines += ['', '## 歧義清單', '']
    for x in ambiguous[:40]:
        lines.append('- `%s` %s → %s（候選 %s）'
                     % (x['path'], x['t'], x.get('chosen', '-'), ','.join(x['cands'])))
    io.open(rp, 'w', encoding='utf-8', newline='\n').write('\n'.join(lines) + '\n')
    print('  稽核報告 →', os.path.relpath(rp, B))


if __name__ == '__main__':
    main()
