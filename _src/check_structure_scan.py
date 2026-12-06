# -*- coding: utf-8 -*-
"""四書結構掃描（v3）：目錄項數 vs 序文宣稱、接縫真漏字（raw 邊界）、篇名 vs 網站章節、異常資料。

只讀。用法：python -X utf8 _src/check_structure_scan.py [--book 業疏]
輸出：_tmp/diag/structure_scan_YYYYMMDD_HHMM.md
"""
import argparse
import datetime
import glob
import io
import json
import os
import re

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HAN = re.compile(r'[\u4e00-\u9fff]')
BOOKS = {'業疏': [('yeshu', '業疏')], '義鈔': [('yichao', '義鈔')],
         '尼鈔': [('nicao', '尼鈔')], '合編': [('xingshichao', '合編-鈔'), ('zhichi', '合編-記')]}
CN2OUT = {'業疏': 'yeshu', '義鈔': 'yichao', '尼鈔': 'nicao', '合編': 'hebian'}
END_OK = set('。！？；：」』”’）〕】…')
CONNECT = ['然', '而', '又', '故', '今', '此', '是', '若', '其', '乃', '即', '且', '但', '所', '以', '因', '遂', '則', '惟', '唯', '復', '并', '竝', '亦', '斯', '蓋', '葢', '夫', '何者', '何以']
SECT = re.compile(r'(篇第[一二三四五六七八九十]+|第[一二三四五六七八九十]+篇|第[一二三四五六七八九十]+門)$')
SKIP_NAME = ('序', '卷', '底本', '說明', '沙門', '撰', '述', '終南', '校勘', '餘杭', '五大部', '目次', '篇目')
NUM = {'一': 1, '二': 2, '三': 3, '四': 4, '五': 5, '六': 6, '七': 7, '八': 8, '九': 9, '十': 10}


def han(s):
    return ''.join(HAN.findall(s or ''))


def load_rows(bid):
    return [json.loads(l) for l in io.open(os.path.join(B, '定稿', bid + '.jsonl'), encoding='utf-8') if l.strip()]


def norm_name(s):
    s = han(s)
    s = re.sub(r'篇?第[一二三四五六七八九十]+$', '', s)
    s = re.sub(r'第[一二三四五六七八九十]+篇$', '', s)
    s = re.sub(r'（[^）]*）', '', s)
    return s


def nav_names(book):
    nav = json.load(io.open(os.path.join(B, 'docs', 'nav.json'), encoding='utf-8'))
    nb = next(b for b in nav['books'] if b.get('out') == CN2OUT[book])
    out = []
    for c in nb['chapters']:
        lab = re.sub(r'第\d+篇[\u3000_ ]?', '', c[1])
        lab = re.sub(r'（[^）]*）', '', lab)
        out.append((c[1], han(lab)))
    return out


def num_of(tok):
    if tok.isdigit():
        return int(tok)
    if '十' in tok:
        parts = tok.split('十')
        tens = NUM.get(parts[0], 1) if parts[0] else 1
        ones = NUM.get(parts[1], 0) if len(parts) > 1 and parts[1] else 0
        return tens * 10 + ones
    return NUM.get(tok, 0)


def check_catalog(rows):
    for i, r in enumerate(rows[:80]):
        src = (r.get('display_source') or r.get('source') or '')
        tr = (r.get('translation') or '')
        m = re.search(r'總\s*([一二三四五六七八九十百]+|\d+)\s*(段|篇|門|章|軸)', src + tr)
        if not m:
            continue
        need = num_of(m.group(1))
        # 往後找第一段「連續 >=3 個短篇名」的區塊（可跳過長文 row）
        run, run_start = [], None
        for j, r2 in enumerate(rows[i + 1:i + 40]):
            s2 = (r2.get('display_source') or r2.get('source') or '').strip()
            h2 = han(s2)
            ok = (2 <= len(h2) <= 12 and not re.search(r'[。！？；：]', s2)
                  and not any(x in s2 for x in ('底本', '說明', '卷', '沙門', '終南', '撰', '述', '將講', '序'))
                  and not SECT.search(s2))
            if ok:
                if run_start is None:
                    run_start = j
                run.append((str(r2['key']), s2))
            else:
                if len(run) >= 3:
                    break
                run, run_start = [], None
        return need, m.group(0), run
    return None


TXT_CACHE = {}


def txt_for(bid):
    if bid in TXT_CACHE:
        return TXT_CACHE[bid]
    pats = {
        'yeshu': ['*業疏*'], 'yichao': ['*義鈔*'], 'nicao': ['*尼鈔*'],
        'xingshichao': ['*行事鈔*', '*行事鈔*'], 'zhichi': ['*資持記*'],
    }.get(bid, [])
    path = None
    for pat in pats:
        fs = sorted(glob.glob(os.path.join(B, 'TXT', pat + '.txt')))
        if fs:
            path = fs[0]
            break
    TXT_CACHE[bid] = io.open(path, encoding='utf-8').read() if path else None
    return TXT_CACHE[bid]


def check_seams(rows, bid):
    """回傳 (真漏字清單, raw 邊界不一致清單)。"""
    txt = txt_for(bid)
    bad_boundary = []
    for a in rows:
        sa = (a.get('source') or '')
        try:
            s0, s1 = int(a.get('raw_start')), int(a.get('raw_end'))
        except (TypeError, ValueError):
            continue
        if not txt or s0 < 0 or s1 > len(txt) or s0 >= s1:
            continue
        if bid != 'yeshu':
            continue  # yichao/nicao/xsc 的 raw 偏移是卷內基準，不能用單一 TXT 驗證
        if han(txt[s0:s1]) != han(sa):
            bad_boundary.append((str(a['key']), s0, s1, han(sa)[:20], han(txt[s0:s1])[:20]))
    issues = []
    for a, b in zip(rows, rows[1:]):
        try:
            ae, bs = int(a.get('raw_end')), int(b.get('raw_start'))
        except (TypeError, ValueError):
            continue
        gap = bs - ae
        sa = (a.get('display_source') or a.get('source') or '').strip()
        sb = (b.get('display_source') or b.get('source') or '').strip()
        if gap <= 0 or not sa or not sb:
            continue
        if sa[-1] in END_OK or SECT.search(sa) or len(han(sa)) <= 12:
            continue
        hit = [c for c in CONNECT if sb.startswith(c)]
        if not hit:
            continue
        # 若任一 row 的 raw 邊界已與 source 不符，不能判定為漏字
        ka, kb = str(a['key']), str(b['key'])
        stale = any(x[0] in (ka, kb) for x in bad_boundary)
        issues.append((ka, kb, gap, sa[-22:], sb[:22], hit[0], '邊界已變動，不可判定' if stale else '待核'))
    return issues, bad_boundary


def check_anomaly(rows):
    """異常資料：大量孤立單字堆疊（如掃描錯誤的異體字表）或超短句夾雜。"""
    bad = []
    for r in rows:
        src = (r.get('display_source') or r.get('source') or '')
        h = han(src)
        if len(h) < 20:
            continue
        # 以非漢字分隔的孤立單字比例
        tokens = re.findall(r'[\u4e00-\u9fff]', src)
        groups = re.findall(r'[\u4e00-\u9fff]+', src)
        if len(groups) >= 12 and len(tokens) / max(1, len(groups)) <= 1.6:
            bad.append((str(r['key']), src[:40]))
    return bad


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--book', default=None)
    args = ap.parse_args()
    books = [args.book] if args.book else list(BOOKS)
    out = ['# 四書結構掃描報告（v3）', '',
           '產生時間：%s' % datetime.datetime.now().strftime('%Y-%m-%d %H:%M'), '',
           '①目錄項數 vs 序文宣稱 ②接縫真漏字（raw 缺口） ③篇名清單 vs 網站章節 ④異常資料', '']
    rows_sum = []
    for book in books:
        out += ['## %s' % book, '']
        for bid, label in BOOKS[book]:
            rows = load_rows(bid)
            out += ['### %s（%s，%d row）' % (label, bid, len(rows)), '']
            # ①
            cat = check_catalog(rows)
            out += ['#### ① 目錄項數 vs 序文宣稱', '']
            if not cat:
                out.append('- 未偵測「總N段/篇/門」宣稱 → 略（以 ③ 檢查篇名）')
                rows_sum.append((book, label, '目錄', '-', '無宣稱'))
            else:
                need, claim, run = cat
                ok = (need == len(run))
                out.append('- 宣稱 `%s`（%d）→ 宣稱後找到連續短項 **%d 項** %s'
                           % (claim, need, len(run), '✅' if ok else '⚠️'))
                if run:
                    out.append('- 項目：' + '、'.join('%s(%s)' % (s, k) for k, s in run[:20]))
                rows_sum.append((book, label, '目錄', need, len(run)))
            out.append('')
            # ②
            seams, bad_boundary = check_seams(rows, bid)
            out += ['#### ② 接縫真漏字（raw 缺口 > 0）', '',
                    '- 真漏字候選：**%d 處**' % len([x for x in seams if x[6] == '待核']),
                    '- raw 邊界與 source 不一致：**%d row**' % len(bad_boundary)]
            for x in bad_boundary[:8]:
                out.append('  - 邊界不一致 %s：source=%s｜raw=%s' % (x[0], x[3], x[4]))
            for s in seams[:20]:
                out.append('  - %s → %s（gap %d 字，%s）：…%s｜%s…（%s）' % (s[0], s[1], s[2], s[6], s[3], s[4], s[5]))
            if len(seams) > 20:
                out.append('  - …餘 %d 處' % (len(seams) - 20))
            out.append('')
            rows_sum.append((book, label, '接縫', '-', '%d（邊界不一致 %d）' % (len([x for x in seams if x[6] == '待核']), len(bad_boundary))))
            # ③
            navs = nav_names(book)
            names = []
            for r in rows:
                src = (r.get('display_source') or r.get('source') or '').strip()
                h = han(src)
                if 2 <= len(h) <= 10 and not re.search(r'[。！？；：]', src) and not any(x in src for x in SKIP_NAME):
                    names.append(norm_name(src))
            core_nav = [(raw, core) for raw, core in navs if not raw.startswith('卷')]
            missing = [core for _, core in core_nav if core and core not in names]
            run = 0
            has_catalog = (bid != 'zhichi')  # 記文沒有獨立篇名清單
            for r in ([] if bid == 'zhichi' else rows):
                src = (r.get('display_source') or r.get('source') or '').strip()
                h = han(src)
                ok = (2 <= len(h) <= 12 and not re.search(r'[。！？；：]', src)
                      and not any(x in src for x in SKIP_NAME) and not SECT.search(src))
                if ok:
                    run += 1
                    if run >= 3:
                        has_catalog = True
                        break
                else:
                    run = 0
            out += ['#### ③ 篇名清單 vs 網站章節', '',
                    '- 網站章節 %d；定稿短篇名 %d' % (len(navs), len(names))]
            if has_catalog and len(missing) >= max(3, len(core_nav) // 2):
                has_catalog = False  # 缺過半 → 無完整篇名清單，改列 N/A
            if not has_catalog:
                out.append('- 此書卷首無獨立篇名清單（篇名散在科判/正文）→ **不適用**')
                rows_sum.append((book, label, '篇名', len(core_nav), 'N/A'))
            elif missing:
                out.append('- ⚠️ 網站章節找不到：' + '、'.join(missing))
                rows_sum.append((book, label, '篇名缺', len(core_nav), len(missing)))
            else:
                out.append('- ✅ 網站章節皆可在定稿篇名中找到')
                rows_sum.append((book, label, '篇名缺', len(core_nav), 0))
            out.append('')
            # ④
            bad = check_anomaly(rows)
            out += ['#### ④ 異常資料（大量孤立單字堆疊）', '', '- 疑似：**%d row**' % len(bad)]
            for k, s in bad[:10]:
                out.append('  - %s：%s' % (k, s))
            out.append('')
            rows_sum.append((book, label, '異常資料', '-', len(bad)))
    out += ['## 彙總', '', '| 書 | 子書 | 項目 | 宣稱/網站 | 偵測/缺/異常 |', '|:--|:--|:--|--:|--:|']
    for s in rows_sum:
        out.append('| %s | %s | %s | %s | %s |' % s)
    path = os.path.join(B, '_tmp', 'diag', 'structure_scan_%s.md' % datetime.datetime.now().strftime('%Y%m%d_%H%M%S'))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    io.open(path, 'w', encoding='utf-8', newline='\n').write('\n'.join(out) + '\n')
    print('報告：', path)


if __name__ == '__main__':
    main()
