# -*- coding: utf-8 -*-
"""重新產生各篇txt審閱稿（2026-12-20）：沿用 _mk_txt_site.py v4 邏輯（網站 pair 順序 +
pair id 對定稿代號 + 內容驗證 + fallback），擴及五書，上限改 HIGH=6000 / LOW=5000 漢字。
未被網站 pair 覆蓋的定稿列依定稿順序補遺插入（比照 _mk_txt_review.py 的補遺邏輯）。

用法：
  python -X utf8 _src/mk_gepian_txt.py --dry-run
  python -X utf8 _src/mk_gepian_txt.py            # 實作（先備份舊檔至 _備份_<書>txt_before_regen6000_20261219/）
"""
import argparse
import html
import io
import json
import os
import re
import shutil

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROMPT = ('檢查看看有沒有甚麼問題 反覆確認直到沒有問題為止 照下面格式輸出\n\n'
          '## 代號\n\n'
          '【原文】修正後的完整原文(無修正輸出"無修正")\n\n'
          '【白話】修正後的完整白話(無修正輸出"無修正")')
OUT = os.path.join(B, '各篇審閱稿6000_20261220')
LOW, HIGH = 5000, 6000
HAN = re.compile(r'[\u4e00-\u9fff]')
nav = json.load(io.open(os.path.join(B, 'docs', 'nav.json'), encoding='utf-8'))
BOOKS = {b['out']: b for b in nav['books']}
ROWS = {}
for b in ('yeshu', 'nicao', 'yichao', 'xingshichao', 'zhichi', 'jieshu'):
    d = {}
    for line in io.open(os.path.join(B, '定稿', '%s.jsonl' % b), encoding='utf-8'):
        if line.strip():
            r = json.loads(line)
            d[str(r['key'])] = r
    ROWS[b] = d
CN = {'yeshu': '業疏', 'jieshu': '戒疏', 'nicao': '尼鈔', 'yichao': '義鈔', 'hebian': '合編'}
# (prefix,num) -> key（業疏/戒疏）
PN = {}
for bk in ('yeshu', 'jieshu'):
    d = {}
    for k in ROWS[bk]:
        parts = k.split('_')
        if len(parts) >= 3:
            d[(parts[0], parts[-1])] = k
            m = re.match(r'^L?(\d{4})$', parts[-1])
            if m:
                d[(parts[0], m.group(1))] = k
    PN[bk] = d


def hn(s):
    return ''.join(HAN.findall(s or ''))


def clean(x):
    x = re.sub(r'<br\s*/?>', '\n', x)
    x = re.sub(r'<[^>]+>', '', x)
    return html.unescape(x).strip()


def _chapter_list(book):
    entry = BOOKS[book]
    def from_vols():
        seq = []
        for vol in entry.get('vols', []):
            for sec in vol['secs']:
                stem = sec[2] if len(sec) > 2 else '%s__%s' % (vol['v'], sec[0])
                seq.append((sec[1], stem))
        return seq

    def existing(seq):
        return all(os.path.exists(os.path.join(B, 'docs', book, stem + '.html')) for _l, stem in seq)

    if 'chapters' in entry:
        seq = [(label, stem) for _sid, label, stem in entry['chapters']]
        if seq and existing(seq):
            return seq
        if 'vols' in entry:
            vseq = from_vols()
            if vseq and existing(vseq):
                return vseq
            # mixed state (rebuild in progress): keep whichever stems exist, vols order first
            seen = set()
            merged = []
            for lab, stem in vseq + seq:
                if stem not in seen and os.path.exists(os.path.join(B, 'docs', book, stem + '.html')):
                    seen.add(stem)
                    merged.append((lab, stem))
            return merged
        return seq
    return from_vols()


def docs_pairs(book):
    out = []
    for label, stem in _chapter_list(book):
        path = os.path.join(B, 'docs', book, stem + '.html')
        if not os.path.exists(path):
            print('  WARN missing docs page skipped: %s/%s.html' % (book, stem))
            continue
        t = io.open(path, encoding='utf-8').read()
        for m in re.finditer(r'<div class="pair([^"]*)" id="([^"]+)"[^>]*>(.*?)(?=<div class="pair|$)', t, re.S):
            cls = m.group(1).strip()
            pid = m.group(2)
            block = m.group(3)
            srcs = [clean(x) for x in re.findall(r'<div class="o[^"]*"[^>]*>(.*?)</div>', block, re.S)]
            tm = re.search(r'<div class="t"[^>]*>(.*?)</div></div>', block, re.S)
            white = clean(tm.group(1)) if tm else ''
            out.append(dict(cls=cls, srcs=[s for s in srcs if s], white=white, label=label, pid=pid))
    return out


def _strip_seg_suffix(cands, rows):
    for cand in cands:
        if cand in rows:
            return cand
        mm = re.match(r'^(.*)-\d+$', cand)
        while mm:
            if mm.group(1) in rows:
                return mm.group(1)
            mm = re.match(r'^(.*)-\d+$', mm.group(1))
    return None


def _variants(body):
    vs = [body]
    for v in (re.sub(r'-g\d+$', '', body),
              re.sub(r'(-\d{4})[a-z]$', r'\1', body),
              re.sub(r'(-\d{4})[a-z]$', r'\1', re.sub(r'-g\d+$', '', body))):
        if v not in vs:
            vs.append(v)
    return vs


def _all_hits(cands, rows):
    hits = []
    for cand in cands:
        c = cand
        while True:
            if c in rows:
                hits.append(c)
                break
            mm = re.match(r'^(.*)-\d+$', c)
            if not mm:
                break
            c = mm.group(1)
    return hits


def resolve_candidates(book, pid):
    body = pid[1:] if pid.startswith('u') else pid
    out = []

    def add(bk, key):
        if key and (bk, key) not in out:
            out.append((bk, key))

    if book == 'hebian':
        if body.startswith('c-'):
            bk, rest = 'xingshichao', body[2:]
        elif body.startswith('j-'):
            bk, rest = 'zhichi', body[2:]
        else:
            return out
        rest = re.sub(r'-h$', '', rest)
        hit = _strip_seg_suffix([rest], ROWS[bk])
        add(bk, hit)
        return out
    if book in ('yeshu', 'jieshu'):
        pn = PN[book]
        # letter-aware PN first (e.g. u06a-0001a -> 06a_..._0001a, not stripped 0001)
        m = re.match(r'^([0-9]{2}[a-z]?)-([0-9]{4}[a-z]?(?:-\d+)?)$', body)
        if m and (m.group(1), m.group(2)) in pn:
            add(book, pn[(m.group(1), m.group(2))])
        for var in _variants(body):
            m = re.match(r'^([0-9]{2}[a-z]?)-([0-9]{4}(?:-\d+)?)$', var)
            if m:
                if (m.group(1), m.group(2)) in pn:
                    add(book, pn[(m.group(1), m.group(2))])
                mm = re.match(r'^(\d{4})(?:-\d+)?$', m.group(2))
                if mm and (m.group(1), mm.group(1)) in pn:
                    add(book, pn[(m.group(1), mm.group(1))])
            cands = [var]
            if book == 'yeshu':
                cands.append('業疏-' + var)
                if var.startswith('AA-'):
                    cands.append('AA-業疏-' + var[3:])
                if var.startswith('YE-'):
                    cands.append('業疏-' + var[3:])
            else:
                # GAP ambiguity (uG05 could be JE-G05 or 戒疏-G05): both candidates,
                # build_items disambiguates by content verification
                cands += ['戒疏-' + var, 'JE-' + var]
            for hit in _all_hits(cands, ROWS[book]):
                add(book, hit)
        return out
    # nicao / yichao：u1 / uGAP01-2 / uBLIND-G01-1-2 等
    cands = [body]
    if body.startswith('BLIND-G'):
        cands.append('BLIND-尼鈔-' + body[len('BLIND-'):])
    for hit in _all_hits(cands, ROWS[book]):
        add(book, hit)
    return out


def resolve(book, pid):
    c = resolve_candidates(book, pid)
    return c[0] if c else None


def row_block(bk, key):
    r = ROWS[bk].get(key)
    if not r:
        return None, 0, ''
    segs = r.get('segments') or []
    parts = []
    if segs:
        for s in segs:
            a = s.get('display_source') or s.get('source') or ''
            parts.append((s.get('label') or r.get('label') or '文', a, s.get('translation') or ''))
    else:
        parts.append((r.get('label') or '文', r.get('display_source') or r.get('source') or '',
                      r.get('translation') or ''))
    rowtr = (r.get('translation') or '').strip()
    all_empty = all(not (t or '').strip() for _l, _s, t in parts)
    if all_empty and rowtr and parts:
        lab0, src0, _t0 = parts[0]
        parts[0] = (lab0, src0, rowtr)
    lines = ['## %s' % key, '', '【原文】']
    chars = 0
    hs = ''
    for lab, src, tr in parts:
        lines.append('【%s】%s' % (lab, src))
        chars += len(hn(src)) + len(hn(tr))
        hs += hn(src)
    lines += ['', '【白話】']
    for lab, src, tr in parts:
        if tr and tr.strip():
            lines.append('【%s】%s' % (lab, tr))
    return '\n'.join(lines).rstrip(), chars, hs


def fname_safe(l):
    return l.replace('\u3000', '_').replace(' ', '').replace('/', '・')


def build_items(book):
    pairs = docs_pairs(book)
    items = []
    used = set()
    used_pid = set()
    fallback = 0
    trusted = 0
    skipped_title = 0
    for p in pairs:
        raw = '\n'.join(p['srcs'])
        raw = re.sub(r'^【[^】]*】', '', raw)
        psrc = hn(raw)
        chosen = None
        first = None
        saw_used = False
        for bk, key in resolve_candidates(book, p['pid']):
            if (bk, key) in used:
                saw_used = True
                continue
            block, chars, hs = row_block(bk, key)
            if not block:
                continue
            if first is None:
                first = (bk, key, block, chars)
            ok = (not psrc or psrc[:24] in hs or hs[:24] in psrc or psrc in hs)
            if ok:
                chosen = (bk, key, block, chars)
                break
        if chosen is None and saw_used and first is None:
            continue  # subsequent segment pair of an already-used row
        if chosen is None and first is not None:
            # exact-id candidate exists but docs text drifted (variant chars /
            # post-docs定稿修正): trust the定稿 row over stale website text
            chosen = first
            trusted += 1
        block = chars = None
        r = None
        if chosen is not None:
            bk, key, block, chars = chosen
            used.add((bk, key))
            r = (bk, key)
        if block is None and psrc and len(psrc) <= 20 and re.search(r'篇第[一二三四五六七八九十]+$', psrc):
            # chapter-title pair emitted by renderer, no定稿 row
            skipped_title += 1
            continue
        if block is None:
            if p['pid'] in used_pid:
                continue
            used_pid.add(p['pid'])
            fallback += 1
            body = '\n'.join(p['srcs'])
            if p['white']:
                body = body + '\n\n' + p['white']
            if not body.strip():
                continue
            block = '## %s\n%s' % (p['pid'], body)
            chars = len(hn(body))
        items.append(dict(label=p['label'], text=block, chars=chars, ref=(r if r and block and '## %s' % r[1] in block[:40] else None)))
    # 補遺：定稿列未被任何 pair 命中者，依定稿順序插入前一已用列之後
    books_here = {'yeshu': ['yeshu'], 'jieshu': ['jieshu'], 'nicao': ['nicao'],
                  'yichao': ['yichao'], 'hebian': ['xingshichao', 'zhichi']}[book]
    # 已用列在 items 中的位置（以 ref 記錄）
    pos_of = {}
    for i, it in enumerate(items):
        if it.get('ref'):
            pos_of[it['ref']] = i
    extras = 0
    for bk in books_here:
        keys = list(ROWS[bk].keys())
        for ki, key in enumerate(keys):
            if (bk, key) in used:
                continue
            blk, ch, _hs = row_block(bk, key)
            if not blk:
                continue
            # 前一已用列位置
            ins = len(items)
            lab = items[-1]['label'] if items else '補遺'
            for kj in range(ki - 1, -1, -1):
                if (bk, keys[kj]) in pos_of:
                    ins = pos_of[(bk, keys[kj])] + 1
                    lab = items[pos_of[(bk, keys[kj])]]['label']
                    break
            items.insert(ins, dict(label=lab, text=blk, chars=ch, ref=(bk, key)))
            # 後續 pos_of 位移
            for kk in list(pos_of.keys()):
                if pos_of[kk] >= ins:
                    pos_of[kk] += 1
            pos_of[(bk, key)] = ins
            extras += 1
    return items, fallback, extras, len(pairs), trusted, skipped_title


def pack(items):
    groups, cur, chars = [], [], 0
    for it in items:
        if cur and chars + it['chars'] > HIGH:
            groups.append(cur)
            cur, chars = [], 0
        cur.append(it)
        chars += it['chars']
        if chars >= LOW:
            groups.append(cur)
            cur, chars = [], 0
    if cur:
        groups.append(cur)
    return groups


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--dry-run', action='store_true')
    args = ap.parse_args()
    for book, cn in (('yeshu', '業疏'), ('jieshu', '戒疏'), ('nicao', '尼鈔'), ('yichao', '義鈔'), ('hebian', '合編')):
        items, fallback, extras, npairs, trusted, skipped_title = build_items(book)
        groups = pack(items)
        cnts = [sum(it['chars'] for it in g) for g in groups]
        print('%s pairs=%d items=%d fallback=%d trusted=%d skipTitle=%d 補遺=%d files=%d 字數 han=%s' % (
            cn, npairs, len(items), fallback, trusted, skipped_title, extras, len(groups),
            ('%d–%d' % (min(cnts), max(cnts))) if cnts else '-'))
        if args.dry_run:
            continue
        bdir = os.path.join(OUT, cn)
        old = [f for f in (os.listdir(bdir) if os.path.isdir(bdir) else []) if f.endswith('.txt')]
        if old:
            bakdir = os.path.join(B, '_備份_%stxt_before_regen6000_20261219' % cn)
            os.makedirs(bakdir, exist_ok=True)
            for f in old:
                shutil.copy2(os.path.join(bdir, f), os.path.join(bakdir, f))
                os.remove(os.path.join(bdir, f))
            print('  backup+cleared old %d files -> %s' % (len(old), os.path.basename(bakdir)))
        os.makedirs(bdir, exist_ok=True)
        for gi, g in enumerate(groups, 1):
            labs = []
            for it in g:
                if it['label'] not in labs:
                    labs.append(it['label'])
            chap = '～'.join(fname_safe(l) for l in labs)
            fn = '%s_%03d_%s.txt' % (cn, gi, chap)
            text = PROMPT + '\n\n' + '\n\n'.join(it['text'] for it in g) + '\n'
            io.open(os.path.join(bdir, fn), 'w', encoding='utf-8', newline='\n').write(text)
    print('done')


if __name__ == '__main__':
    main()
