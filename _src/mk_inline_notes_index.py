# -*- coding: utf-8 -*-
"""夾註索引正式化：把 CBETA XML 的 `<note place="inline">`（雙行夾註）
對位到定稿 row／段，輸出 `定稿/_夾註/<book>.json`。

狀態：
  in_source         定稿該段文字裡已有這條夾註（不需再補）
  mapped            已定位到 key／seg／pos_han，尚未寫進定稿（材料可依此插入）
  skipped_structural 卷題／卷末標記（之二、之三、終…），不譯
  unmapped          自動對位失敗（人工待處理；README 列清單）

位置定義：pos_han = 該段（segments[i]）中，夾註應插入位置之前的「漢字」數量。
"""
import io
import json
import os
import re
from bisect import bisect_right

from lxml import etree

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUTDIR = os.path.join(B, '定稿', '_夾註')
HAN = re.compile(r'[\u3400-\u4dbf\u4e00-\u9fff\U00020000-\U0002ebef]')

BOOKS = {
    'xingshichao': dict(jsonl='定稿/xingshichao.jsonl', xml=['T40n1804']),
    'zhichi':      dict(jsonl='定稿/zhichi.jsonl', xml=['T40n1805']),
    'yeshu':       dict(jsonl='定稿/yeshu.jsonl', xml=['X41n0728']),
    'jieshu':      dict(jsonl='定稿/jieshu.jsonl', xml=['X39n0714', 'X40n0714']),
    'nicao':       dict(jsonl='定稿/nicao.jsonl', xml=['X40n0724']),
    'yichao':      dict(jsonl='定稿/yichao.jsonl', xml=['X44n0747']),
}
STRUCT_RE = re.compile(r'^(之[一二三四五六七八九十]|[一二三四五六七八九十]終?|終|上|中|下|一|二|三|四|五|六|七|八|九|十)$')

# 人工定位（自動對位失敗的內容夾註）：(book, note, anchor_text, 位置)
# 位置：'after' = 插在 anchor_text 該次出現之後
MANUAL = [
    ('xingshichao', '稠粥亦是', '乾飯。', 'after'),
    ('xingshichao', '此云正食', '五種蒲闍尼', 'after'),
    ('xingshichao', '謂先捉比丘惡觸食者', '淨人持不淨手', 'after'),
]


def ishan(c):
    return bool(HAN.match(c))


def hanlen(s):
    return sum(1 for c in s if ishan(c))


def parse_xml(fname):
    """→ (M, notes[(pos_in_M, text, note_id)])"""
    root = etree.parse(os.path.join(B, '_src', 'xml', fname + '.xml')).getroot()
    main = []
    notes = []

    def add(s):
        if not s:
            return
        for c in s:
            if ishan(c):
                main.append(c)

    def walk(el):
        add(el.text)
        for ch in el:
            if not isinstance(ch.tag, str):
                continue
            tag = etree.QName(ch).localname
            if tag == 'note':
                place = ch.get('place') or ''
                ntype = ch.get('type') or ''
                if place == 'inline' and ntype not in ('cf1', 'cf2', 'cf3', 'cf4', 'mod'):
                    nt = re.sub(r'\s+', '', ch.text or '')
                    if nt:
                        notes.append((len(main), nt, '%s:%d' % (fname, len(notes) + 1)))
            elif tag == 'rdg':
                pass
            elif tag == 'app':
                lem = None
                for sub in ch:
                    if isinstance(sub.tag, str) and etree.QName(sub).localname == 'lem':
                        lem = sub
                        break
                walk(lem if lem is not None else ch)
            else:
                walk(ch)
            add(ch.tail)

    walk(root)
    return ''.join(main), notes


def build_doc(jsonl):
    rows = [json.loads(l) for l in io.open(os.path.join(B, jsonl), encoding='utf-8') if l.strip()]
    segs = []
    D = []
    for ri, r in enumerate(rows):
        sl = r.get('segments') or []
        if not sl:
            sl = [dict(label=r.get('label') or '', source=r.get('source') or '',
                       display_source=r.get('display_source') or '', translation='')]
        for si, s in enumerate(sl):
            text = s.get('display_source') or s.get('source') or ''
            hchars = [c for c in text if ishan(c)]
            segs.append(dict(ri=ri, si=si, text=text, row=r, seg=s,
                             start=len(D), n=len(hchars)))
            D.extend(hchars)
    return rows, segs, ''.join(D)


def row_of(segs, pos):
    starts = [s['start'] for s in segs]
    k = bisect_right(starts, pos) - 1
    if k < 0:
        return None
    s = segs[k]
    if pos >= s['start'] + s['n']:
        if k + 1 < len(segs):
            s = segs[k + 1]
        else:
            s = segs[k]
    return s, pos - s['start']


def char_offset(text, han_off):
    if han_off <= 0:
        return 0
    cnt = 0
    for i, c in enumerate(text):
        if ishan(c):
            cnt += 1
            if cnt == han_off:
                return i
    return len(text)


def map_book(name, cfg):
    old = {}
    op = os.path.join(OUTDIR, name + '.json')
    if os.path.isfile(op):
        try:
            od = json.load(io.open(op, encoding='utf-8'))
            old = {e.get('id'): e for e in od.get('entries', [])}
        except Exception:
            old = {}
    M, notes = parse_xml_files(cfg['xml'])
    rows, segs, D = build_doc(cfg['jsonl'])
    entries = []
    for pos, ntext, nid in notes:
        e = dict(id=nid, note=ntext, key=None, seg=None, label=None,
                 pos_han=None, status='unmapped', method='', reason='',
                 xml_ctx=M[max(0, pos - 20):pos + 20])
        if STRUCT_RE.match(ntext) or ntext.endswith('附'):
            e['status'] = 'skipped_structural'
            e['reason'] = '卷題／卷末標記'
            entries.append(e)
            continue
        dp = None
        method = ''
        # 分開比對「前文」與「後文」：夾註若已存在 D 中（in_source），
        # 前後文仍可各自命中，中間隔著 note 文字。
        for w in (12, 10, 8, 6, 5):
            prev = M[max(0, pos - w):pos]
            nxt = M[pos:min(len(M), pos + w)]
            if len(prev) < 4 or len(nxt) < 4:
                continue
            hits = []
            starti = 0
            while True:
                i = D.find(prev, starti)
                if i < 0:
                    break
                hits.append(i)
                starti = i + 1
                if len(hits) >= 4:
                    break
            found = None
            for h in hits:
                tail = D[h:h + len(nxt) + 120]
                j = tail.find(nxt)
                if j >= 0:
                    found = h
                    break
            if found is not None:
                dp = found + len(prev)
                method = 'split%d' % w
                if len(hits) > 1:
                    method += '+multi'
                break
        if dp is None:
            # 退化：合併前後文（夾註在 D 裡不存在的情況）
            for w in (10, 8, 6, 5, 4):
                a = max(0, pos - w)
                b = min(len(M), pos + w)
                ctx = M[a:b]
                if len(ctx) < 8:
                    continue
                i = D.find(ctx)
                if i >= 0:
                    dp = i + (pos - a)
                    method = 'context%d' % w
                    break
        if dp is None:
            e['reason'] = '找不到上下文'
            entries.append(e)
            continue
        got = row_of(segs, dp)
        if not got:
            e['reason'] = '超出段範圍'
            entries.append(e)
            continue
        s, hoff = got
        text = s['text']
        e['key'] = str(s['row'].get('key'))
        e['seg'] = s['si']
        e['label'] = s['seg'].get('label') or s['row'].get('label') or ''
        e['pos_han'] = hoff
        e['method'] = method
        # in_source：dp 位置的後方緊鄰就是這條夾註文字（或該段已含）
        near = D[dp:dp + len(ntext) + 8]
        if ntext in near or ntext in text:
            e['status'] = 'in_source'
            e['reason'] = '定稿文內已有'
        else:
            e['status'] = 'mapped'
        entries.append(e)

    # 文字救援：定稿全文唯一出現該夾註文字 → in_source_text
    for e in entries:
        if e['status'] != 'unmapped':
            continue
        nt = e['note']
        hn = hanlen(nt)
        if hn < 2:
            continue
        dp = None
        if D.count(nt) == 1:
            dp = D.find(nt)
            method = 'text_unique'
        else:
            for form in ('〔%s〕' % nt, '（%s）' % nt, '(%s)' % nt):
                if D.count(form) == 1:
                    dp = D.find(form) + (1 if form.startswith('〔') else 0)
                    method = 'text_bracket_unique'
                    break
        if dp is None:
            continue
        got = row_of(segs, dp)
        if not got:
            continue
        s2, hoff = got
        e.update(dict(key=str(s2['row'].get('key')), seg=s2['si'],
                      label=s2['seg'].get('label') or s2['row'].get('label') or '',
                      pos_han=hoff, status='in_source',
                      method=method, reason='定稿全文唯一出現（文字救援）'))

    # 人工定位
    by_note = {}
    for i, e in enumerate(entries):
        if e['status'] == 'unmapped':
            by_note.setdefault(e['note'], []).append(i)
    for book, note, anchor, where in MANUAL:
        if book != name:
            continue
        idxs = by_note.get(note) or []
        for i in idxs:
            found = False
            for s in segs:
                t = s['text']
                p = t.find(anchor)
                if p < 0:
                    continue
                pos = p + len(anchor)
                hoff = hanlen(t[:pos])
                entries[i].update(dict(
                    key=str(s['row'].get('key')), seg=s['si'],
                    label=s['seg'].get('label') or s['row'].get('label') or '',
                    pos_han=hoff, status='mapped', method='manual',
                    reason='人工定位（anchor: %s）' % anchor))
                found = True
                break
            if found:
                break

    # 保留 AI／manual 的判定（重跑生成器不覆蓋人工/AI 結果）
    merged = []
    for e in entries:
        o = old.get(e.get('id'))
        if o and ('ai' in (o.get('method') or '') or 'manual' in (o.get('method') or '')):
            merged.append(o)
        else:
            merged.append(e)
    entries = merged
    # in_source 位置校正（含 AI 保留條目）：把 pos_han 指到 note 文字實際所在的那一段位置
    row_segs = {}
    for sg in segs:
        row_segs.setdefault(str(sg['row'].get('key')), []).append(sg)
    for e in entries:
        if e['status'] != 'in_source' or e.get('key') is None:
            continue
        nt = e['note']
        nhn = ''.join(c for c in nt if ishan(c))
        if not nhn:
            continue
        rowlist = row_segs.get(str(e['key'])) or []
        # 目前段優先，其次同 row 其他段
        ordered = sorted(rowlist, key=lambda sg: 0 if sg['si'] == e.get('seg') else 1)
        for sg in ordered:
            seg_han = ''.join(c for c in sg['text'] if ishan(c))
            k = seg_han.find(nhn)
            if k >= 0:
                e['seg'] = sg['si']
                e['label'] = sg['seg'].get('label') or sg['row'].get('label') or e.get('label') or ''
                e['pos_han'] = k
                break

    counts = {}
    for e in entries:
        counts[e['status']] = counts.get(e['status'], 0) + 1
    out = dict(book=name, xml=[x + '.xml' for x in cfg['xml']],
               total_inline=len(entries), counts=counts,
               schema=dict(pos_han='夾註插入位置前、該段已有的漢字數',
                           status='in_source|mapped|skipped_structural|unmapped'),
               entries=entries)
    os.makedirs(OUTDIR, exist_ok=True)
    io.open(os.path.join(OUTDIR, name + '.json'), 'w', encoding='utf-8',
            newline='\n').write(json.dumps(out, ensure_ascii=False, indent=1) + '\n')
    return out


def parse_xml_files(names):
    M, notes = '', []
    off = 0
    for fn in names:
        m, ns = parse_xml(fn)
        M += m
        for pos, nt, nid in ns:
            notes.append((pos + off, nt, nid))
        off += len(m)
    return M, notes


def main():
    os.makedirs(OUTDIR, exist_ok=True)
    summary = []
    for name, cfg in BOOKS.items():
        out = map_book(name, cfg)
        summary.append((name, out['total_inline'], out['counts']))
        print('%-12s inline %5d  %s' % (name, out['total_inline'], out['counts']), flush=True)

    # README
    lines = ['# 定稿/_夾註 — 雙行夾註索引', '',
             '由 `_src/mk_inline_notes_index.py` 從 `_src/xml/*.xml` 的',
             '`<note place="inline">`（排除 cf1–cf4／mod 校注）對位到 `定稿/<book>.jsonl` 產生。',
             '', '## 欄位', '',
             '- `key`：定稿 row key；`seg`：段 index（segments[i]）。',
             '- `pos_han`：夾註應插在該段「第 pos_han 個漢字之前」（0 = 段首）。',
             '  註：2026-11-30 修正舊版 split/context 對位的 pos_han 偏早（未加前文長度）問題，',
             '  重跑本生成器時會保留 method 含 `ai`／`manual` 的人工判定。',
             '- `status`：',
             '  - `in_source`：定稿該段文字已含此夾註（不需補）。',
             '  - `mapped`：已定位，材料／網站／txt 可依 key/seg/pos_han 插入。',
             '  - `skipped_structural`：卷題／卷末標記（之二、之三、終…），不譯。',
             '  - `unmapped`：自動對位失敗（未能定位清單見下）。',
             '- `method`：context10/8/6/5（含 multi）、manual（人工定位）。',
             '- `reason`：狀態說明。', '', '## 統計', '',
             '| book | XML | inline 數 | in_source | mapped | skipped | unmapped |',
             '|:--|:--|--:|--:|--:|--:|--:|']
    for name, total, c in summary:
        lines.append('| `%s` | %s | %d | %d | %d | %d | %d |' % (
            name, '、'.join(BOOKS[name]['xml']), total,
            c.get('in_source', 0), c.get('mapped', 0),
            c.get('skipped_structural', 0), c.get('unmapped', 0)))
    lines += ['', '## 未定位（unmapped）', '']
    for name, _t, _c in summary:
        obj = json.load(io.open(os.path.join(OUTDIR, name + '.json'), encoding='utf-8'))
        un = [e for e in obj['entries'] if e['status'] == 'unmapped']
        lines.append('### %s（%d 條）' % (name, len(un)))
        lines.append('')
        for e in un[:60]:
            lines.append('- `%s`　（%s）' % (e['note'], e.get('reason') or ''))
        if len(un) > 60:
            lines.append('- …其餘 %d 條見 `%s.json`' % (len(un) - 60, name))
        lines.append('')
    io.open(os.path.join(OUTDIR, 'README.md'), 'w', encoding='utf-8',
            newline='\n').write('\n'.join(lines) + '\n')
    print('→', OUTDIR)


if __name__ == '__main__':
    main()
