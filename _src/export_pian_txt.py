# -*- coding: utf-8 -*-
"""戒疏／業疏各篇 TXT（由定稿＋章節頁產生，修正舊 P0 檔名錯位）。

用法：
  python -X utf8 _src/export_pian_txt.py
  python -X utf8 _src/export_pian_txt.py --out 戒疏業疏各篇TXT_20261220

各篇檔名取自 docs/nav.json 的 chapters 標籤；每段順序取自該章節頁的 pair id，
不再用舊的篇號推算法（該算法曾把 20b 眾學篇誤寫成「第8篇 滅諍」）。
"""
import argparse
import io
import json
import os
import re

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOCS = os.path.join(B, 'docs')
PAIR_RE = re.compile(r'<div class="pair[^>]*\bid="u([^"]+)"')


def rows_of(book):
    p = os.path.join(B, '定稿', book + '.jsonl')
    return [json.loads(x) for x in io.open(p, encoding='utf-8')]


def key_of(rows, uid):
    """u20b-0084-2 → 20b_卷四下之二_0084-2"""
    if '-' not in uid:
        return None
    pre, rest = uid.split('-', 1)
    for r in rows:
        k = str(r.get('key'))
        if k.startswith(pre + '_') and k.rsplit('_', 1)[-1] == rest:
            return k
    return None


def block(r):
    out = ['## ' + str(r.get('key')), '']
    segs = r.get('segments') or []
    if segs:
        for i, s in enumerate(segs):
            lab = '【%s】' % (s.get('label') or r.get('label') or '疏文')
            head = '【原文】' if i == 0 else ''
            out.append(head + lab + (s.get('display_source') or s.get('source') or '').strip())
        out.append('')
        for i, s in enumerate(segs):
            lab = '【%s】' % (s.get('label') or r.get('label') or '疏文')
            head = '【白話】' if i == 0 else ''
            out.append(head + lab + (s.get('translation') or '').strip())
    else:
        out.append('【原文】%s' % (r.get('display_source') or r.get('source') or '').strip())
        out.append('【白話】%s' % (r.get('translation') or '').strip())
    out.append('')
    return '\n'.join(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', default='戒疏業疏各篇TXT_20261220')
    args = ap.parse_args()
    out_dir = os.path.join(B, args.out)
    os.makedirs(out_dir, exist_ok=True)
    nav = json.load(io.open(os.path.join(DOCS, 'nav.json'), encoding='utf-8'))
    made = 0
    for book, prefix in (('jieshu', '戒疏'), ('yeshu', '業疏')):
        rows = rows_of(book)
        by_key = {str(r.get('key')): r for r in rows}
        cfg = next(b for b in nav['books'] if b.get('out') == book)
        for _sid, label, stem in cfg['chapters']:
            html = io.open(os.path.join(DOCS, book, stem + '.html'), encoding='utf-8').read()
            keys = []
            for uid in PAIR_RE.findall(html):
                k = key_of(rows, uid)
                if k and k not in keys:
                    keys.append(k)
            name = prefix + '_' + label.replace('\u3000', '_').replace(' ', '_') + '.txt'
            with io.open(os.path.join(out_dir, name), 'w', encoding='utf-8', newline='\n') as f:
                for k in keys:
                    f.write(block(by_key[k]))
            made += 1
            print('%s  %d 段' % (name, len(keys)))
    print('共 %d 檔 → %s' % (made, out_dir))


if __name__ == '__main__':
    main()
