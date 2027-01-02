# -*- coding: utf-8 -*-
"""把 AI 極簡回覆（樹路徑<TAB>at）直接寫回 定稿/<book>_kepan_tree.json。

零猜測：只接受真實存在於 docs/<out_dir>/<stem>.html 的 pair_id；不改 t／不增刪節點／不改 c。
用法：
  python scripts/apply_at_reply.py --file <多篇彙總大檔>            # dry-run
  python scripts/apply_at_reply.py --file <多篇彙總大檔> --apply     # 寫回（先備份）
"""
import argparse
import io
import json
import os
import re
import shutil
import sys
import time
from functools import lru_cache

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
S = os.path.join(B, '_src')
sys.path.insert(0, S)
import site_kepan as SK  # noqa: E402

OUT_DIRS = {'yichao': 'yichao', 'nicao': 'nicao', 'yeshu': 'yeshu',
            'jieshu': 'jieshu', 'xingshichao': 'hebian'}


def nodes_with_paths(roots):
    out = {}
    def walk(ns, pre=''):
        for i, n in enumerate(ns):
            p = ('%s/%d' % (pre, i)) if pre else n['id']
            out[p] = n
            walk(n.get('c', ()), p)
    for rt in roots:
        walk([rt])
    return out


@lru_cache(maxsize=128)
def pair_ids(d, stem):
    fp = os.path.join(B, 'docs', d, stem + '.html')
    if not os.path.exists(fp):
        return set()
    clean = SK.strip_local(io.open(fp, encoding='utf-8').read())
    return set(re.findall(r'<div class="pair[^"]*" id="([^"]+)"', clean))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--file', required=True)
    ap.add_argument('--apply', action='store_true')
    ap.add_argument('--skip-bad-path', action='store_true', help='明確排除找不到路徑的回覆列（仍列出供人工核對）')
    ap.add_argument('--skip-bad-at', action='store_true', help='明確排除不合法 at 的回覆列（仍列出供人工核對）')
    a = ap.parse_args()

    data = {}
    root2book = {}
    for b in OUT_DIRS:
        data[b] = json.load(io.open(os.path.join(B, '定稿', b + '_kepan_tree.json'), encoding='utf-8'))
        for rt in data[b]['roots']:
            root2book[rt['id']] = b
    byp = {b: nodes_with_paths(data[b]['roots']) for b in OUT_DIRS}

    changes, errs = [], []
    for ln in io.open(a.file, encoding='utf-8-sig'):
        ln = ln.rstrip('\r\n')
        if not ln.strip() or ln.startswith('#'):
            continue
        c = ln.split('\t')
        if len(c) != 2:
            errs.append('欄數不是 2：%r' % ln[:80]); continue
        path, at = c[0].strip(), c[1].strip()
        root = path.split('/')[0]
        if root not in root2book:
            errs.append('未知樹根：%s' % path); continue
        bk = root2book[root]
        nd = byp[bk].get(path)
        if nd is None:
            if a.skip_bad_path:
                print('SKIP 找不到樹路徑：%s %s' % (path, at)); continue
            errs.append('找不到樹路徑：%s' % path); continue
        kind, val = 'at', at
        if at.startswith('split:'):
            kind, val = 'split', at[len('split:'):].strip()
            try:
                sp = json.loads(val)
                if 'at' not in sp or '#' not in sp['at']:
                    raise ValueError('split 須含合法 at')
                stem, pid = sp['at'].split('#', 1)
                if pid not in pair_ids(OUT_DIRS[bk], stem):
                    errs.append('split pair 不存在：%s %s' % (path, sp['at'])); continue
            except Exception as e:
                errs.append('split 格式錯誤：%s %r (%s)' % (path, val, e)); continue
        elif at.startswith('unsure:'):
            kind, val = 'unsure', at[len('unsure:'):].strip().strip('"')
            if not val:
                errs.append('unsure 空白：%s' % path); continue
        elif at == 'omit':
            kind, val = 'omit', ''
        elif at:
            if '#' not in at:
                errs.append('at 格式須為 pNNN#pair_id：%s %r' % (path, at)); continue
            stem, pid = at.split('#', 1)
            if pid not in pair_ids(OUT_DIRS[bk], stem):
                if a.skip_bad_at:
                    print('SKIP pair 不存在：%s %s' % (path, at)); continue
                errs.append('pair 不存在：%s %s' % (path, at)); continue
        changes.append((bk, nd, kind, val))

    if errs:
        for e in errs[:30]:
            print('ERR', e)
        sys.exit('中止：%d 筆錯誤' % len(errs))

    print('可回填 %d 筆（%s）' % (len(changes), '實作' if a.apply else 'dry-run'))
    if not a.apply or not changes:
        return
    bak = '_備份_at回填_' + time.strftime('%Y%m%d_%H%M%S')
    os.makedirs(bak, exist_ok=True)
    touched = set()
    for root, nd, kind, val in changes:
        if root not in touched:
            shutil.copy2(os.path.join(B, '定稿', root + '_kepan_tree.json'),
                         os.path.join(bak, root + '_kepan_tree.json'))
            touched.add(root)
        nd.pop('at', None); nd.pop('split', None); nd.pop('unsure', None)
        if kind == 'at' and val:
            nd['at'] = val
        elif kind == 'split':
            nd['split'] = json.loads(val)
        elif kind == 'unsure':
            nd['unsure'] = val
    for root in touched:
        with io.open(os.path.join(B, '定稿', root + '_kepan_tree.json'), 'w', encoding='utf-8', newline='\n') as f:
            f.write(json.dumps(data[root], ensure_ascii=False, indent=1) + '\n')
    print('已寫回', sorted(touched), '備份', bak)


if __name__ == '__main__':
    main()
