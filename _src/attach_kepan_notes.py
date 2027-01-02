# -*- coding: utf-8 -*-
"""由 CBETA 科判 HTML 抽取全部校注錨點，對回科判樹並產 定稿/<book>_kepan_notes.json。

根源：X0713／X0727／X0723／X0746 的 <a id='cb_note_anchorN'>[A#]</a> 嵌在 <li>
科名之中，先前抽取科判樹時只留下 <div class='footnote'> 的定義、丟了錨點，
導致 kepan.html 的「CBETA 校注」完全沒有回連（且多卷書只留最後一卷的注）。

本腳本只讀 CBETA 快取／官網與 定稿/<book>_kepan.json，輸出附屬對照檔，
不更動科判樹與定稿 jsonl；site_kepan.py 載入後自動補回 d['notes'] 與 node['note']。

用法：python -X utf8 _src/attach_kepan_notes.py [--book yeshu ...]
"""
import argparse
import html
import io
import json
import os
import re
import urllib.request
import zipfile
from html.parser import HTMLParser

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DING = os.path.join(B, '定稿')
CACHE = os.path.join(B, '_src', '_cbeta_cache')
API = 'https://cbdata.dila.edu.tw/stable/download/html/%s.html.zip'

BOOKS = {
    'jieshu': 'X0713',
    'yeshu': 'X0727',
    'nicao': 'X0723',
    'yichao': 'X0746',
}


def norm(s):
    s = html.unescape(s or '')
    s = re.sub(r'[（(][^）)]*[）)]', '', s)
    return re.sub(r'[○〇▲\s\u3000]', '', s)


class NoteTree(HTMLParser):
    """還原 <ul>/<li> 科名，同時記下每列的 [A#] 校注標記與頁尾註文。"""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.roots, self.stack = [], []
        self.notes = {}
        self.in_back = False
        self.note_id, self.note_buf, self.note_label = None, '', None
        self.anchor_label = None
        self.in_anchor = False
        self.file_idx = 0
        self.orphan_notes = []

    def start_file(self, idx):
        self.file_idx = idx
        self.in_back = False
        self.roots, self.stack, self.notes = [], [], {}
        self.note_id, self.note_buf, self.note_label = None, '', None
        self.orphan_notes = []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == 'div' and a.get('id') == 'back':
            self.in_back = True
        if self.in_back:
            if tag == 'div' and a.get('class') == 'footnote':
                self.note_id = a.get('id')
                self.note_buf = ''
                self.note_label = self.note_id.replace('cb_note_', '')
            return
        if tag == 'ul':
            node = []
            if self.stack and self.stack[-1][0] == 'li':
                li = self.stack[-1][1]
                if li['c'] is None:
                    li['c'] = node
                else:
                    li['c'].extend(node)
            elif self.stack and self.stack[-1][0] == 'ul':
                self.stack[-1][1].append(node)
            else:
                self.roots.append(node)
            self.stack.append(('ul', node))
        elif tag == 'li':
            if not self.stack or self.stack[-1][0] != 'ul':
                return
            li = {'t': '', 'notes': [], 'c': None}
            self.stack[-1][1].append(li)
            self.stack.append(('li', li))
        elif tag == 'a' and 'noteAnchor' in a.get('class', '').split():
            m = re.search(r'#cb_note_(\d+)$', a.get('href', ''))
            if m:
                self.note_label = m.group(1)
                if self.stack and self.stack[-1][0] == 'li':
                    self.stack[-1][1]['notes'].append(m.group(1))
                else:
                    self.orphan_notes.append(m.group(1))
            self.in_anchor = True

    def handle_endtag(self, tag):
        if self.in_back:
            if tag == 'div' and self.note_id:
                txt = re.sub(r'\s+', ' ', html.unescape(self.note_buf)).strip()
                key = 'A%s-%d' % (self.note_label or self.note_id.replace('cb_note_', ''),
                                  self.file_idx)
                self.notes[key] = '[%s] %s' % (
                    key, re.sub(r'^\[[^\]]+\]\s*', '', txt))
                self.note_id, self.note_buf = None, ''
            return
        if tag == 'a' and self.in_anchor:
            self.in_anchor = False
        elif tag in ('li', 'ul'):
            while self.stack and self.stack[-1][0] != tag:
                self.stack.pop()
            if self.stack:
                kind, obj = self.stack.pop()
                if kind == 'li':
                    obj['t'] = re.sub(r'\s+', '', obj['t'])

    def handle_data(self, data):
        if self.in_back:
            if self.note_id:
                self.note_buf += data
            return
        if self.in_anchor:
            return
        if self.stack and self.stack[-1][0] == 'li':
            self.stack[-1][1]['t'] += data


def fetch(wid):
    os.makedirs(CACHE, exist_ok=True)
    cache = os.path.join(CACHE, '%s.html.zip' % wid)
    if not os.path.exists(cache):
        req = urllib.request.Request(API % wid, headers={'User-Agent': 'Mozilla/5.0'})
        with urllib.request.urlopen(req, timeout=30) as r:
            data = r.read()
        with io.open(cache, 'wb') as f:
            f.write(data)
    z = zipfile.ZipFile(cache)
    return [(n, z.read(n).decode('utf-8', errors='replace')) for n in sorted(z.namelist())]


def walk_tree(roots):
    """以 site_kepan 的路徑口徑（root id 開頭，如 j01/0/1）走訪整棵科判樹。"""
    for rt in roots:
        yield rt['id'], rt
        yield from _walk_children(rt['c'], rt['id'])


def _walk_children(ns, path):
    for i, n in enumerate(ns):
        p = '%s/%d' % (path, i)
        yield p, n
        yield from _walk_children(n['c'], p)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--book', choices=sorted(BOOKS), action='append')
    a = ap.parse_args()
    books = a.book or sorted(BOOKS)
    for book in books:
        wid = BOOKS[book]
        d = json.load(io.open(os.path.join(DING, book + '_kepan.json'), encoding='utf-8'))
        tree = list(walk_tree(d['roots']))
        tnorm = [(norm(n['t']), p) for p, n in tree]
        parser = NoteTree()
        all_notes, matches = {}, {}
        files = fetch(wid)
        suffix = (lambda i: '' if len(files) == 1 else '-%d' % i)
        for idx, (_name, html_text) in enumerate(files, 1):
            parser.start_file(idx)
            parser.feed(html_text)
            # 單卷書沿用原典 A<n> 編號；多卷書加卷檔後綴 A<n>-<檔>，避免跨卷撞號
            for k, v in parser.notes.items():
                m = re.match(r'^A(\d+)(?:-\d+)?$', k)
                nk = 'A%s%s' % (m.group(1), suffix(idx)) if m else k
                all_notes[nk] = '[%s] %s' % (nk, re.sub(r'^\[[^\]]+\]\s*', '', v))
            # 依閱讀順序收集錨點：(學名, 科名)
            anchors = []
            def scan(uls):
                for nd in uls:
                    if nd.get('notes'):
                        nt = norm(nd['t'])
                        for label in nd['notes']:
                            anchors.append((label, nt))
                    if nd['c']:
                        scan(nd['c'])
            scan([nd for ul in parser.roots for nd in ul])
            for label in parser.orphan_notes:
                anchors.append((label, ''))
            if not anchors:
                continue

            # 每筆錨點先取精確同名候選，次取包含候選；再以「檔內單調不減＋間距最小」
            # 的動態規劃解重名科（如 X0727 卷四「初五人已上僧法」出現兩次）。
            cands = []
            for _label, nt in anchors:
                ex = [j for j, (tt, _tp) in enumerate(tnorm) if tt == nt and nt]
                if ex:
                    cands.append([(j, 0) for j in ex])
                else:
                    fz = [(j, 1) for j, (tt, _tp) in enumerate(tnorm)
                          if nt and (nt in tt or (tt in nt and len(tt) >= 3))]
                    cands.append(fz or [(-1, 2)])
            dp = []
            for i, cs in enumerate(cands):
                cur = []
                for j, q in cs:
                    if i == 0:
                        cur.append((q * 100, -1, j))
                    else:
                        prev = [(c + q * 100 + (j - pj) * 0.001, pi, j)
                                for pi, (c, _pj, pj) in enumerate(dp[-1]) if pj <= j]
                        if prev:
                            cur.append(min(prev))
                        else:
                            cur.append((q * 100 + 50, -1, j))
                if not cur and i > 0:
                    cur = [(c, pi, dp[-1][pi][2]) for pi, (c, _pj, _pjj) in enumerate(dp[-1])]
                dp.append(cur)
            chosen = []
            if dp:
                best = min(range(len(dp[-1])), key=lambda k: dp[-1][k][0])
                k = best
                for i in range(len(dp) - 1, -1, -1):
                    c, pi, j = dp[i][k]
                    chosen.append(j)
                    k = pi
                chosen.reverse()
            for i, (label, nt) in enumerate(anchors):
                key = 'A%s%s' % (label, suffix(idx))
                if i < len(chosen) and chosen[i] >= 0 and nt:
                    matches[key] = tnorm[chosen[i]][1]
                elif not nt:
                    # 卷題上的游離錨點：掛至該卷最後一筆已定位科，或該卷根
                    prior = [matches['A%s%s' % (lb, suffix(idx))] for lb, _ in anchors[:i]
                             if 'A%s%s' % (lb, suffix(idx)) in matches]
                    if prior:
                        matches[key] = prior[-1]
                    elif idx - 1 < len(d['roots']) and d['roots'][idx - 1]['c']:
                        matches[key] = '%s/0' % d['roots'][idx - 1]['id']
        out = {'source': wid, 'notes': all_notes, 'paths': matches}
        op = os.path.join(DING, book + '_kepan_notes.json')
        with io.open(op, 'w', encoding='utf-8', newline='\n') as f:
            f.write(json.dumps(out, ensure_ascii=False, indent=1) + '\n')
        print('%s (%s): 校注 %d 條、已定位 %d 條%s'
              % (book, wid, len(all_notes), len(matches),
                 '' if len(matches) == len(all_notes)
                 else '、未定位 %s' % sorted(set(all_notes) - set(matches))))


if __name__ == '__main__':
    main()
