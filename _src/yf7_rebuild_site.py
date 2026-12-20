# -*- coding: utf-8 -*-
"""yf7 網站重建：render → split_by_section（固定卷序）→ site_chapters → search index。"""
import io
import json
import os
import subprocess
import sys

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOCS = os.path.join(B, 'docs')
NAV = os.path.join(DOCS, 'nav.json')
BOOKS = {'yeshu': ['卷一', '卷二', '卷三', '卷四'], 'jieshu': ['卷一', '卷二', '卷三', '卷四']}


def run(*args):
    cmd = [sys.executable, '-X', 'utf8'] + list(args)
    r = subprocess.run(cmd, cwd=B, capture_output=True, text=True, encoding='utf-8', errors='replace')
    print('$', ' '.join(args))
    print((r.stdout or '').strip()[-600:])
    if r.returncode != 0:
        print((r.stderr or '')[-800:])
        raise SystemExit('FAIL ' + ' '.join(args))


def main(book):
    run('_src/render_canonical_cb.py', '--book', book, '--apply')
    d = os.path.join(DOCS, book)
    for f in os.listdir(d):
        if (f.startswith('p0') or f == 'index.html') and f.endswith('.html'):
            os.remove(os.path.join(d, f))
    nav = json.load(io.open(NAV, encoding='utf-8'))
    for x in nav['books']:
        if x.get('out') == book:
            x.pop('chapters', None)
            x['vols'] = [{'v': v, 'secs': []} for v in BOOKS[book]]
    json.dump(nav, io.open(NAV, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    run('_src/split_by_section.py', book)
    run('_src/site_chapters.py', '--book', book)
    run('_src/build_search_index.py', '--only', book)


if __name__ == '__main__':
    for b in (sys.argv[1:] or ['yeshu', 'jieshu']):
        main(b)
