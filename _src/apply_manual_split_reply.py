# -*- coding: utf-8 -*-
"""套用人工拆段回覆到 定稿/<book>.jsonl（只拆回覆指定之 segments，不改任何文字）。

用法：
  python -X utf8 _src/apply_manual_split_reply.py --reply <回覆檔>          # 只檢查
  python -X utf8 _src/apply_manual_split_reply.py --reply <回覆檔> --apply   # 寫回

回覆格式：
  <案號> | 確認
  <案號> | 不拆（理由）
  <案號> | 拆至第N行：<該新段白話起首片語>

「確認」＝原文行數＝白話段數，照既有 L#→T# 分行界切開（不切斷任何句子）。
「拆至第N行：<片語>」＝原文第 N 行前切開；白話在 <片語> 唯一出現處切開。
「不拆」＝維持現狀，列入 ⚠ 覆核清單。
"""
import argparse
import collections
import io
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mk_manual_split_material as M

B = M.B
LINE_RE = re.compile(r'[^\n]+')
REPLY_RE = re.compile(r'^(\S+)\s*\|\s*(.+?)\s*$')
NUM_REPLY_RE = re.compile(r'^(\d{3})\s*\|\s*(.+?)\s*$')
NUM_ID_REPLY_RE = re.compile(r'^\d{3}\.\s*(\S+)\s*\|\s*(.+?)\s*$')
CUT_RE = re.compile(r'^拆至第(\d+)行[：:]\s*(.+)$')
RAWCUT_RE = re.compile(r'^連原文切開[：:]\s*原文[「"](.+?)[」"]\s*[/／]\s*白話[：:]\s*(.+)$')


def starts(text):
    """[(起點字元索引, 該行／段內容), ...]（只收非空白行／段）。"""
    return [(m.start(), m.group(0)) for m in LINE_RE.finditer(text or '') if m.group(0).strip()]


def load_cases():
    out, per_stem = {}, collections.defaultdict(list)
    for b in ('yeshu', 'jieshu'):
        for c in M.build(b):
            out[c['id']] = (b, c)
            per_stem[(b, c['stem'])].append(c)
    return out, per_stem


def parse_reply(path, per_stem):
    """回傳 [(case_id, kind, payload, lineno), ...]；kind = confirm / keep / cut / rawcut。"""
    out = []
    stem, book = None, 'jieshu'
    for lineno, raw in enumerate(io.open(path, encoding='utf-8'), 1):
        s = raw.strip()
        if not s:
            continue
        mh = re.match(r'^###\s+(p\d+)', s)
        if mh:
            stem = mh.group(1)
            continue
        if s.startswith(('#', '---', '讀法', '回覆格式', '〔', '- **', '共 ')):
            continue
        cid, act = None, None
        m = NUM_ID_REPLY_RE.match(s)
        if m:
            cid, act = m.group(1), m.group(2)
        else:
            m = NUM_REPLY_RE.match(s)
            if m:
                if not stem:
                    raise ValueError('第 %d 行短案號但無篇章標題：%s' % (lineno, s))
                lst = per_stem.get((book, stem), [])
                n = int(m.group(1))
                if not (1 <= n <= len(lst)):
                    raise ValueError('第 %d 行短案號 %s 超出 %s 的 %d 案' % (lineno, m.group(1), stem, len(lst)))
                cid, act = lst[n - 1]['id'], m.group(2)
            else:
                m = REPLY_RE.match(s)
                if not m:
                    continue
                cid, act = m.group(1), m.group(2)
        if act == '確認':
            out.append((cid, 'confirm', None, lineno))
        elif act.startswith('不拆'):
            out.append((cid, 'keep', act, lineno))
        else:
            cm = CUT_RE.match(act)
            if cm:
                out.append((cid, 'cut', (int(cm.group(1)), cm.group(2).strip()), lineno))
                continue
            rm = RAWCUT_RE.match(act)
            if rm:
                out.append((cid, 'rawcut', (rm.group(1).strip(), rm.group(2).strip()), lineno))
                continue
            raise ValueError('第 %d 行無法解析：%s' % (lineno, s))
    return out


def locate_phrase(text, para_starts, phrase):
    """回傳 (切點, 註記, 錯誤)。片語唯一時取其起點（段首 6 字內則切段界）；
    否則取與片語前綴最長共同的唯一段落起首。"""
    hits = [m.start() for m in re.finditer(re.escape(phrase), text)]
    if len(hits) == 1:
        pos = hits[0]
        para_start = max([p[0] for p in para_starts if p[0] <= pos] or [0])
        return (para_start if pos - para_start <= 6 else pos), '', None
    def common(a, b):
        n = 0
        while n < min(len(a), len(b)) and a[n] == b[n]:
            n += 1
        return n
    best = max(((common(txt.strip(), phrase), p) for p, txt in para_starts), default=(0, 0))
    same = [p for p, txt in para_starts if common(txt.strip(), phrase) == best[0]]
    if best[0] < 4 or len(same) != 1:
        return 0, '', '片語「%s」出現 %d 次，且無唯一段落前綴' % (phrase, len(hits))
    return best[1], '片語「%s」按最長前綴(%d字)定位至段首' % (phrase, best[0]), None


def plan(book, case, entries, rows):
    """回傳 (src_cuts, tr_cuts, disp_cuts, notes, errors)。"""
    row = next((r for r in rows if r['key'] == case['key']), None)
    if row is None:
        return [], [], [], [], ['找不到定稿列 %s' % case['key']]
    seg = row['segments'][case['seg']]
    src, tr, dsp = seg.get('source') or '', seg.get('translation') or '', seg.get('display_source') or ''
    sl, tl, dl = starts(src), starts(tr), starts(dsp)
    src_cuts, tr_cuts, disp_cuts, notes, errs = [], [], [], [], []
    for kind, payload, lineno in entries:
        if kind == 'confirm':
            if len(sl) != len(tl):
                errs.append('%s：確認但原文%d行≠白話%d段（第%d行）' % (case['id'], len(sl), len(tl), lineno))
                continue
            src_cuts.extend(p[0] for p in sl[1:])
            tr_cuts.extend(p[0] for p in tl[1:])
        elif kind == 'cut':
            n, phrase = payload
            if not (2 <= n <= len(sl)):
                errs.append('%s：拆至第%d行超出 1..%d（第%d行）' % (case['id'], n, len(sl), lineno))
                continue
            src_cuts.append(sl[n - 1][0])
            pos, note, err = locate_phrase(tr, tl, phrase)
            if err:
                errs.append('%s：%s（第%d行）' % (case['id'], err, lineno))
                continue
            if note:
                notes.append('%s：%s' % (case['id'], note))
            tr_cuts.append(pos)
        elif kind == 'rawcut':
            sp, tp = payload
            sh = [m.start() for m in re.finditer(re.escape(sp), src)]
            if len(sh) != 1:
                errs.append('%s：連原文切開「%s」在原文出現 %d 次（第%d行）' % (case['id'], sp, len(sh), lineno))
                continue
            src_cuts.append(sh[0])
            pos, note, err = locate_phrase(tr, tl, tp)
            if err:
                errs.append('%s：%s（第%d行）' % (case['id'], err, lineno))
                continue
            if note:
                notes.append('%s：%s' % (case['id'], note))
            tr_cuts.append(pos)
            if dsp:
                dh = [m.start() for m in re.finditer(re.escape(sp), dsp)]
                if len(dh) == 1:
                    disp_cuts.append(dh[0])
        elif kind == 'keep':
            notes.append('%s（第%d行）' % (payload, lineno))
    src_cuts = sorted(set(src_cuts))
    tr_cuts = sorted(set(tr_cuts))
    if len(src_cuts) != len(tr_cuts):
        errs.append('%s：原文切點 %d ≠ 白話切點 %d' % (case['id'], len(src_cuts), len(tr_cuts)))
    # display_source 依原文相同行界切
    if dsp and not disp_cuts:
        if len(dl) == len(sl):
            disp_cuts = [dl[i][0] for i, p in enumerate(sl[1:], 1) if p[0] in src_cuts]
        elif dsp == src:
            disp_cuts = list(src_cuts)
        else:
            errs.append('%s：display_source 行數 %d ≠ 原文 %d' % (case['id'], len(dl), len(sl)))
    disp_cuts = sorted(set(disp_cuts))
    if dsp and len(disp_cuts) != len(src_cuts):
        errs.append('%s：display_source 切點 %d ≠ 原文 %d' % (case['id'], len(disp_cuts), len(src_cuts)))
    return src_cuts, tr_cuts, disp_cuts, notes, errs


def split_at(text, cuts):
    pts = [0] + list(cuts) + [len(text)]
    return [text[pts[i]:pts[i + 1]] for i in range(len(pts) - 1)]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--reply', required=True, nargs='+')
    ap.add_argument('--apply', action='store_true')
    a = ap.parse_args()

    cases, per_stem = load_cases()
    all_rows = {b: [json.loads(l) for l in io.open(os.path.join(B, '定稿', b + '.jsonl'), encoding='utf-8')]
                for b in ('yeshu', 'jieshu')}
    grouped = collections.defaultdict(list)
    n_entries = 0
    for rp in a.reply:
        entries = parse_reply(rp, per_stem)
        n_entries += len(entries)
        for cid, kind, payload, lineno in entries:
            if cid not in cases:
                raise SystemExit('%s：回覆案號不在材料內：%s（第 %d 行）' % (rp, cid, lineno))
            grouped[cid].append((kind, payload, lineno))

    plans = {}
    errs, keeps = [], []
    for cid, es in grouped.items():
        book, case = cases[cid]
        sc, tc, dc, notes, e = plan(book, case, es, all_rows[book])
        errs.extend(e)
        keeps.extend(notes)
        if not e:
            plans[(book, case['key'], case['seg'])] = (cid, sc, tc, dc, len(es))
    print('回覆 %d 行／%d 案；不分項 %d；預計切開 %d 段；錯誤 %d' % (
        n_entries, len(grouped), len(keeps), sum(len(sc) for _, sc, _, _, _ in plans.values()), len(errs)))
    for e in errs[:30]:
        print('  ERR', e)
    if errs:
        raise SystemExit('檢查未通過，未寫入任何資料')
    for k in keeps:
        print('  ⚠', k)
    if not a.apply:
        print('（dry-run，未寫入；加 --apply 正式寫回）')
        return

    # 依書分組寫回
    by_book = collections.defaultdict(dict)
    for (book, key, si), v in plans.items():
        by_book[book][(key, si)] = v
    for book, pmap in by_book.items():
        path = os.path.join(B, '定稿', book + '.jsonl')
        lines = io.open(path, encoding='utf-8').read().splitlines()
        out, changed = [], 0
        for l in lines:
            r = json.loads(l)
            segs = r.get('segments') or []
            hit = False
            for si, s in enumerate(segs):
                pv = pmap.get((r['key'], si))
                if not pv:
                    continue
                cid, sc, tc, dc, _ = pv
                src_parts = split_at(s.get('source') or '', sc)
                tr_parts = split_at(s.get('translation') or '', tc)
                dsp_raw = s.get('display_source')
                dsp_parts = split_at(dsp_raw or '', dc) if (dsp_raw and dc) else [dsp_raw] * len(src_parts)
                if len(src_parts) != len(tr_parts) or len(src_parts) != len(dsp_parts):
                    raise SystemExit('%s 切分數不一致：%d/%d/%d' % (cid, len(src_parts), len(tr_parts), len(dsp_parts)))
                new_segs = []
                for sp, tp, dp in zip(src_parts, tr_parts, dsp_parts):
                    ns = dict(s)
                    ns['source'] = sp
                    ns['translation'] = tp
                    if dsp_raw is not None:
                        ns['display_source'] = dp
                    new_segs.append(ns)
                segs[si:si + 1] = new_segs
                changed += 1
                hit = True
            if hit:
                r['segments'] = segs
            out.append(json.dumps(r, ensure_ascii=False))
        io.open(path, 'w', encoding='utf-8', newline='\n').write('\n'.join(out) + '\n')
        print('%s：已切開 %d 段 → %s' % (book, changed, os.path.relpath(path, B)))


if __name__ == '__main__':
    main()
