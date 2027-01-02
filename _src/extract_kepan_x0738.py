# -*- coding: utf-8 -*-
"""由 CBETA X0738《四分律行事鈔科》抽取科判全文樹，並逐科對位至合編頁鈔文。

X0738 為元照《釋四分律行事鈔科》（卍新纂續藏經 第43冊 No.738），
CBETA HTML 以巢狀 <ul class="no-marker"><li> 排科，並在卷界與科文展開處
反覆閉合／重開頂層 <ul>；本腳本以 HTMLParser 還原原書科判樹（257 個科分、
7,732 條科文、20 條校注），與 _src/align_kepan.py 的 X0746 解析口徑完全一致。

逐科對位以合編 34 篇（docs/hebian/pNNN.html）的鈔文 .pair c 為錨：
  1. 篇第<N> → 由 docs/pian_volume_map.json 直接定位到該篇首段；
  2. 「<ordinal><戒名>戒」→ 全書唯一命中鈔文段首（如「別眾食戒三十三」）；
  3. 其餘以「X下」起字／科名核心分卷單調對位，無錨點者由相鄰可信科分內插；
  4. 各科分內再以層次遞迴＋單調約束分配到對應鈔文段，供日後科判網頁嵌入。

輸出：
  定稿/xingshichao_kepan.json        科判全文樹（roots／blocks／source／notes／stats）
  定稿/xingshichao_kepan_align.json  逐科對位（path／_aid／stem／ord／id／anchored／note）

用法：
  python -X utf8 _src/extract_kepan_x0738.py
"""
import html
import io
import json
import os
import re
import urllib.request
import zipfile
from collections import Counter
from html.parser import HTMLParser

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOCS = os.path.join(B, 'docs')
DING = os.path.join(B, '定稿')
WID = 'X0738'
API = 'https://cbdata.dila.edu.tw/stable/download/html/%s.html.zip'
URL = 'https://cbetaonline.dila.edu.tw/zh-tw/X0738'
HAN = re.compile(r'[\u4e00-\u9fff]')
ORD = r'[一二三四五六七八九十百千〇\d]+'
CN = {'一': 1, '二': 2, '三': 3, '四': 4, '五': 5, '六': 6, '七': 7, '八': 8, '九': 9, '十': 10}

SOURCE = {
    'id': WID,
    'title': '四分律行事鈔科',
    'alt_title': '釋四分律行事鈔科文',
    'byline': '餘杭郡沙門釋　元照　錄',
    'canon': '卍新纂大日本續藏經 第43冊 No.738（X43n0738）',
    'url': URL,
    'publisher': 'CBETA 2026.R3',
}


def han(s):
    return ''.join(HAN.findall(s or ''))


def cnum(s):
    if s.isdigit():
        return int(s)
    if s == '十':
        return 10
    if '十' in s:
        a, b = s.split('十', 1)
        return (CN.get(a, 1) if a else 1) * 10 + (CN.get(b, 0) if b else 0)
    return CN.get(s, 0)


class KepanTree(HTMLParser):
    """還原 CBETA 科判 <ul>/<li> 樹，同時記下卷界、校注與行內 [A#] 錨點。"""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack, self.roots = [], []
        self.skip_p, self.in_back = 0, False
        self.juan_seq, self.buf_juan = [], ''
        self.notes, self.notes_order = {}, []
        self.note_id, self.note_buf, self.note_key = None, '', None
        self.file_idx, self.end_mark = 0, ''

    def start_file(self, idx):
        self.file_idx = idx
        self.in_back = False
        self.skip_p = 0
        self.buf_juan = ''

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == 'div' and a.get('id') == 'back':
            self.in_back = True
        if self.in_back and tag == 'div' and a.get('class') == 'footnote':
            self.note_id = a.get('id')
            self.note_buf = ''
        if tag == 'p' and a.get('class') in ('juan', 'byline'):
            self.skip_p += 1
            return
        if tag == 'ul' and not self.in_back:
            node = []
            if self.stack:
                li = self.stack[-1][1]
                if li is not None:
                    if li['c'] is None:
                        li['c'] = node
                    else:
                        li['c'].extend(node)
            else:
                self.roots.append(node)
            self.stack.append([node, None])
        elif tag == 'li' and self.stack and not self.in_back:
            self.stack[-1][1] = {'t': '', 'c': None, 'note': ''}
            self.stack[-1][0].append(self.stack[-1][1])
        elif tag == 'a' and self.stack and self.stack[-1][1] is not None and not self.in_back:
            href = a.get('href', '')
            m = re.match(r'#cb_note_(\d+)$', href)
            if m:
                self.note_key = 'A%s-%d' % (m.group(1), self.file_idx)

    def handle_endtag(self, tag):
        if tag == 'div' and self.note_id:
            txt = re.sub(r'\s+', ' ', html.unescape(self.note_buf)).strip()
            key = 'A%s-%d' % (self.note_id.replace('cb_note_', ''), self.file_idx)
            self.notes[key] = '[%s] %s' % (key, txt)
            self.notes_order.append(key)
            self.note_id, self.note_buf = None, ''
        if tag == 'p' and self.skip_p:
            self.skip_p -= 1
            if self.buf_juan:
                m = re.search(r'([上中下]).{0,6}?([一二三四])', self.buf_juan)
                if m:
                    self.juan_seq.append((len(self.roots), '卷%s之%s' % (m.group(1), m.group(2))))
                if '終' in self.buf_juan:
                    self.end_mark = self.buf_juan
                self.buf_juan = ''
            return
        if tag == 'li' and self.stack and self.stack[-1][1] is not None:
            li = self.stack[-1][1]
            li['t'] = re.sub(r'\s+', '', html.unescape(li['t']))
            if li['c'] is None:
                li['c'] = []
            self.stack[-1][1] = None
        elif tag == 'ul' and self.stack:
            self.stack.pop()

    def handle_data(self, data):
        if self.note_id:
            self.note_buf += data
        elif self.skip_p:
            self.buf_juan += re.sub(r'\s+', '', html.unescape(data))
        elif self.stack and self.stack[-1][1] is not None:
            self.stack[-1][1]['t'] += data
            if self.note_key:
                self.stack[-1][1]['note'] = self.note_key
                self.note_key = None


def fetch_cbeta():
    req = urllib.request.Request(API % WID, headers={'User-Agent': 'Mozilla/5.0'})
    z = zipfile.ZipFile(io.BytesIO(urllib.request.urlopen(req, timeout=90).read()))
    tree = KepanTree()
    for idx, name in enumerate(sorted(z.namelist()), 1):
        t = z.read(name).decode('utf-8')
        tree.start_file(idx)
        tree.feed(t[t.find('<body'):t.find('</body>') + 7])
    tree.close()
    roots = [u[0] for u in tree.roots]
    trans = {}
    for i in range(len(tree.juan_seq) - 1):
        a, b = tree.juan_seq[i], tree.juan_seq[i + 1]
        if b[1] != a[1]:
            trans[b[0]] = b[1]
    cur, vols = tree.juan_seq[0][1], []
    for i in range(len(roots)):
        if i in trans:
            cur = trans[i]
        vols.append(cur)
    return roots, vols, tree.notes, tree.end_mark


def load_chao_pairs():
    """合編 34 篇頁的所有鈔文 .pair c（含 stem／ord／id／原文漢字）。"""
    pm = json.load(io.open(os.path.join(DOCS, 'pian_volume_map.json'), encoding='utf-8'))['hebian']
    vol_chaps, pian_stems = {}, {}
    for e in pm:
        vol_chaps.setdefault(e['vols'][0], []).append(e['stem'])
        m = re.match(r'第(\d+)篇', e['label'])
        if m:
            pian_stems.setdefault(int(m.group(1)), []).append(e['stem'])
    pairs = []
    for vol in sorted(vol_chaps, key=lambda v: '上中下'.index(v[1]) * 10 + '一二三四'.index(v[3])):
        for stem in vol_chaps[vol]:
            t = io.open(os.path.join(DOCS, 'hebian', stem + '.html'), encoding='utf-8').read()
            i0, i1 = t.find('<main id="main"'), t.find('</main>')
            for j, c in enumerate(t[i0:i1].split('<div class="pair')[1:]):
                cm = re.match(r'\s*([^"]*)"', c)
                if not cm or not cm.group(1).startswith('c'):
                    continue
                o = re.search(r'<div class="o[^"]*">(.*?)</div>', c, re.S)
                idm = re.search(r'id="([^"]+)"', c[:120])
                s = han(re.sub(r'^【[^】]+】', '', re.sub(r'<[^>]+>', '', o.group(1)))) if o else ''
                pairs.append({'vol': vol, 'stem': stem, 'ord': j,
                              'id': idm.group(1) if idm else '', 's': s})
    pstart, text = [], ''
    for p in pairs:
        pstart.append(len(text))
        text += p['s'] + '\n'
    vol_span, stem_start = {}, {}
    for i, p in enumerate(pairs):
        v = p['vol']
        if v not in vol_span:
            vol_span[v] = [pstart[i], pstart[i]]
        vol_span[v][1] = pstart[i] + len(p['s']) + 1
        stem_start.setdefault(p['stem'], pstart[i])
    return pairs, pstart, text, vol_span, stem_start, pian_stems


def clean_core(t):
    s = re.sub(r'^[\s○▲]+', '', t)
    s = re.sub(r'\([^)]*\)', '', s)
    s = re.sub(r'^' + ORD, '', s)
    return re.sub(r'[○▲\s]+$', '', s)


def anchors(t):
    """依序回傳 [(候選, 權重)]：篇名／戒名全稱 > 起字後文 > X下起字 > 短文核心。"""
    out = []
    s = re.sub(r'^[\s○▲]+', '', t)
    m = re.match(r'^' + ORD + r'(.)下', s)
    if m:
        out.append((m.group(1), 3))
        rest = clean_core(s[m.end():])
        if len(rest) >= 2:
            out.append((rest, 5))
    om = re.match(r'^(' + ORD + r')', s)
    ordinal = om.group(1) if om else ''
    core = clean_core(s)
    if len(core) >= 2:
        if core.endswith('戒') and ordinal:
            out += [(core + ordinal, 9), (core, 7)]
        elif '篇第' in core:
            out += [(core, 9), (core.split('篇')[0], 6)]
        elif ordinal:
            out.append((core, 7))
        else:
            out.append((core, 5))
        if len(core) > 4:
            out.append((core[:4], 2))
        out.append((core[0], 1))
    seen, res = set(), []
    for c, w in out:
        if c and c not in seen:
            seen.add(c)
            res.append((c, w))
    return sorted(res, key=lambda x: -x[1])


def main():
    roots, vols, notes, end_mark = fetch_cbeta()
    pairs, pstart, text, vol_span, stem_start, pian_stems = load_chao_pairs()

    def pos2pair(q):
        lo, hi = 0, len(pstart) - 1
        while lo < hi:
            mid = (lo + hi + 1) // 2
            if pstart[mid] <= q:
                lo = mid
            else:
                hi = mid - 1
        return lo

    def find_best(cands, lo, hi, cur, global_best=False):
        lo = min(max(lo, 0), max(hi - 1, 0))
        cur = lo if global_best else min(max(cur, lo), hi - 1)
        for cand, w in cands:
            best = None
            for m in re.finditer(re.escape(cand), text[lo:hi]):
                q = lo + m.start()
                if q < cur:
                    continue
                pi = pos2pair(q)
                at_start = (q == pstart[pi])
                at_sent = (q > 0 and text[q - 1] in '\n。；：')
                bonus = (400 if at_start else (100 if at_sent else 0)) + w * 60
                score = (q - cur) - bonus
                if best is None or score < best[0]:
                    best = (score, q, at_start)
            if best and (w >= 3 or best[2]):
                return (best[0], best[1], w)
        return None

    # 1) 科分層級定位
    root_pos, root_conf = [0] * len(roots), [False] * len(roots)
    for i, r in enumerate(roots):
        s = re.sub(r'^[\s○▲]+', '', r['t'])
        m = re.search(r'篇第(' + ORD + r')', s)
        if m:
            n = cnum(m.group(1))
            if n in pian_stems:
                root_pos[i] = stem_start[pian_stems[n][0]]
                root_conf[i] = True
                continue
        om = re.match(r'^(' + ORD + r')', s)
        core = clean_core(s)
        if core.endswith('戒') and om:
            cand = core + om.group(1)
            q = next((m2.start() for m2 in re.finditer(re.escape(cand), text)
                      if m2.start() == pstart[pos2pair(m2.start())]), None)
            if q is not None:
                root_pos[i] = q
                root_conf[i] = True
                continue
        lo, hi = vol_span[vols[i]]
        best = find_best(anchors(r['t']), lo, hi, lo, global_best=True)
        root_pos[i] = best[1] if best else lo
        root_conf[i] = bool(best and best[2] >= 7)
    prev = 0
    for i in range(len(roots)):
        if root_pos[i] < prev:
            root_pos[i] = prev
        prev = root_pos[i]
    conf = [i for i in range(len(roots)) if root_conf[i]]
    for a, b in zip(conf, conf[1:]):
        if vols[a] != vols[b]:
            continue
        pa, pb = root_pos[a], root_pos[b]
        for i in range(a + 1, b):
            if not root_conf[i]:
                root_pos[i] = pa + (pb - pa) * (i - a) // (b - a)
    root_hi = list(root_pos[1:]) + [vol_span[vols[-1]][1]]
    for i in range(len(roots) - 2, -1, -1):
        root_hi[i] = root_pos[i + 1] if vols[i] == vols[i + 1] else vol_span[vols[i]][1]

    # 2) 逐科對位
    def align_subtree(nodes, lo, hi, state, prefix, offset=0):
        for i, n in enumerate(nodes):
            p = '%s/%d' % (prefix, offset + i)
            best = find_best(anchors(n['t']), max(lo, state[0]), hi, state[0])
            own = best[1] if best else None
            if own is not None:
                state[0] = min(own + 1, hi - 1)
            state.append((p, n['t'], own, n.get('note', '')))
            align_subtree(n['c'], lo, hi, state, p)

    results, all_nodes = [], []
    for i, r in enumerate(roots):
        rid = 'x%03d' % (i + 1)
        lo, hi = root_pos[i], max(root_hi[i], root_pos[i] + 1)
        state = [lo]
        align_subtree(r['c'], lo, hi, state, rid)
        recs = {p: {'t': t, 'own': o, 'note': nt, 'c': []} for p, t, o, nt in state[1:]}
        for p, _t, _o, _nt in state[1:]:
            if '/' in p:
                par = p.rsplit('/', 1)[0]
                if par in recs:
                    recs[par]['c'].append(p)

        def resolve(p, parent):
            r = recs[p]
            cps = [resolve(c, r['own'] if r['own'] is not None else parent) for c in r['c']]
            vals = ([r['own']] if r['own'] is not None else []) + [x for x in cps if x is not None]
            r['pos'] = min(vals) if vals else parent
            return r['pos']

        for p, _t, _o, _nt in state[1:]:
            resolve(p, lo)
        prev = lo
        for p, _t, _o, _nt in state[1:]:
            ppos = max(min(max(recs[p]['pos'], prev), hi - 1), lo)
            prev = ppos
            pp = pairs[pos2pair(min(ppos, len(text) - 1))]
            results.append({'block': rid, 'path': p, '_aid': 'kp-%s-%d' % (WID, len(results)),
                            't': recs[p]['t'], 'depth': p.count('/'),
                            'stem': pp['stem'], 'ord': pp['ord'], 'id': pp['id'],
                            'anchored': recs[p]['own'] is not None, 'note': recs[p]['note']})
        all_nodes.append({'id': rid, 't': r['t'], 'juan': vols[i], 'chapter': pairs[pos2pair(root_pos[i])]['stem'],
                          'c': r['c']})

    def iter_nodes(ns):
        for n in ns:
            yield n
            yield from iter_nodes(n['c'])

    total = sum(1 + sum(1 for _ in iter_nodes(n['c'])) for n in all_nodes)

    data = {
        'book': '四分律行事鈔',
        'source': SOURCE,
        'stats': {'blocks': len(all_nodes), 'items': total, 'children': total - len(all_nodes),
                  'notes': len(notes), 'roots': len(all_nodes)},
        'notes': dict(sorted(notes.items())),
        'end_mark': end_mark,
        'blocks': [{'id': n['id'], 'title': n['t'], 'juan': n['juan'],
                    'chapter': n['chapter'], 'tree': n['c']} for n in all_nodes],
        'roots': all_nodes,
    }
    # X0738 原書多科同列造成 <ul> 還原的 3 處父子誤掛，依 fix_xingshichao_kepan.py 同步修復
    import fix_xingshichao_kepan as FX
    data, results, nfix = FX.repair_tree(data, results)
    print('樹狀階層修復：%d 路徑重映射' % nfix)
    io.open(os.path.join(DING, 'xingshichao_kepan.json'), 'w', encoding='utf-8',
            newline='\n').write(json.dumps(data, ensure_ascii=False, indent=1) + '\n')
    io.open(os.path.join(DING, 'xingshichao_kepan_align.json'), 'w', encoding='utf-8',
            newline='\n').write(json.dumps(results, ensure_ascii=False, indent=1) + '\n')
    cnt = Counter(r['stem'] for r in results)
    print('行事鈔科判：%d 科分／%d 條科文／%d 校注；對位 %d 條（有錨點 %d）→ %d 篇'
          % (len(all_nodes), total, len(notes), len(results),
             sum(1 for r in results if r['anchored']), len(cnt)))
    print('篇章分佈：' + ' '.join('%s:%d' % (k, cnt[k]) for k in sorted(cnt)))


if __name__ == '__main__':
    main()
