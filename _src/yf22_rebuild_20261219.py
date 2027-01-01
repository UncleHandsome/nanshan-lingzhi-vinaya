# -*- coding: utf-8 -*-
"""yf22：兩書重建（render → split → site_chapters），最後一次重建兩書搜尋索引並驗證全站。"""
import io
import json
import os
import subprocess
import sys

from retire_files import retire

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOCS = os.path.join(B, 'docs')
NAV = os.path.join(DOCS, 'nav.json')
BOOKS = {
    'yeshu': ['卷一', '卷二', '卷三', '卷四'],
    'jieshu': ['卷一', '卷二', '卷三', '卷四'],
    'nicao': ['卷上', '卷中', '卷下'],
    'yichao': ['卷上', '卷中'],
    'beilan': ['全書'],
    't1895': ['全書'],
    'hebian': [],  # 合編由 export_hebian_books 產生，這裡只重建章節頁與索引
}


def run(*args):
    cmd = [sys.executable, '-X', 'utf8'] + list(args)
    r = subprocess.run(cmd, cwd=B, capture_output=True, text=True, encoding='utf-8', errors='replace')
    print('$', ' '.join(args))
    print((r.stdout or '').strip()[-500:])
    if r.returncode != 0:
        print((r.stderr or '')[-800:])
        raise SystemExit('FAIL ' + ' '.join(args))


def main(books=('yeshu', 'jieshu', 'nicao', 'yichao', 'beilan', 't1895', 'hebian')):
    for book in books:
        vols = BOOKS[book]
        if vols:
            run('_src/render_canonical_cb.py', '--book', book, '--apply')
            d = os.path.join(DOCS, book)
            for f in os.listdir(d):
                if (f.startswith('p0') or f == 'index.html') and f.endswith('.html'):
                    retire(os.path.join(d, f), 'yf22_' + book)
            nav = json.load(io.open(NAV, encoding='utf-8'))
            if not any(x.get('out') == book for x in nav.get('books', [])):
                nav.setdefault('books', []).append(
                    {'out': book, 'title': {'beilan': '南山律在家備覽略編',
                                            't1895': '量處輕重儀'}.get(book, book)})
            for x in nav['books']:
                if x.get('out') == book:
                    x.pop('chapters', None)
                    x['vols'] = [{'v': v, 'secs': []} for v in vols]
            json.dump(nav, io.open(NAV, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
            run('_src/split_by_section.py', book)
        run('_src/site_chapters.py', '--book', book)
    run('_src/build_search_index.py', '--only', *books)


if __name__ == '__main__':
    main(tuple(sys.argv[1:]) or ('yeshu', 'jieshu', 'nicao', 'yichao', 'beilan', 't1895', 'hebian'))
