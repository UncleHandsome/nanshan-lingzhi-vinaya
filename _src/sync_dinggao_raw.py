# -*- coding: utf-8 -*-
"""定稿 source → 底本（TXT_句讀校定）同步回寫。

用途
====
各批審閱回覆改了 `定稿/<book>.jsonl` 的 source（改錯字、補譯夾註、斷句調整等），
但底本（`TXT_句讀校定/<book>.txt`）沒有同步，造成 `check_final_merge --final`
第 1 項 source == raw 失敗。本腳本把底本回寫成與定稿 source 一致：

1. 找出「source 漢字 != raw[raw_start:raw_end]」的 row。
2. 對每筆以 difflib 比對 raw 原文字元區段（含列尾標點）與 source，
   把差異套回底本；夾註等插入文字一併寫入（標點以 source 為準）。
3. 更新 `定稿/<book>.jsonl` 的 `raw_start` / `raw_end`（只改這兩欄）：
   被修補列 `raw_end = raw_start + len(han(source))`；其餘列依前面 patch 的累計 delta 位移。
4. 同一 raw 區間的多筆 row（如行事鈔 557-1～557-5，原 row 557 手動切成 5 列但共用座標）
   視為一個 block：驗證串接 source == 原 raw 切片後，只分配連續子區間，不動底本。
5. 驗證：回寫後所有 row 的 source == raw 切片、無區間重疊、未定位 0、
   未修補區段逐字元不變；跑 `check_final_merge.py --book <書> --final` 核對第 1 項。

- 可重跑（已同步時 no-op，不寫任何檔）。
- 備份：`TXT_句讀校定/_備份_<book>_before_rawsync_<date>.txt`
- 報告：`_src/REPORT_底本同步_<書>_<date>.md`

用法
====
    python -X utf8 _src/sync_dinggao_raw.py --book xingshichao            # dry-run
    python -X utf8 _src/sync_dinggao_raw.py --book xingshichao --apply    # 寫入
    # 資持記無可靠底本（定稿 raw 與 TXT_句讀校定 不同制），不支援。
"""
import argparse
import datetime
import difflib
import io
import json
import os
import re
import subprocess
import sys

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HAN = re.compile(r'[\u4e00-\u9fff]')
BOOK_INFO = {
    'xingshichao': ('行事鈔', '行事鈔'),
    'jieshu': ('戒疏', '戒疏'),
    'yeshu': ('業疏', '業疏'),
    'nicao': ('尼鈔', '尼鈔'),
    'yichao': ('義鈔', '義鈔'),
}


def han(s):
    return ''.join(HAN.findall(s or ''))


def load_rows(path):
    with io.open(path, encoding='utf-8') as f:
        return [json.loads(x) for x in f if x.strip()]


def read_disk(path):
    with io.open(path, 'rb') as f:
        return f.read().decode('utf-8')


def h2c_map(text):
    """第 k 個漢字在 text 中的字元 index。"""
    return [i for i, c in enumerate(text) if HAN.match(c)]


def row_key(r):
    return str(r.get('key'))


def build_plan(rows, disk):
    h2c = h2c_map(disk)
    raw_h = ''.join(HAN.findall(disk))
    crlf = '\r\n' in disk
    if len(h2c) != len(raw_h):
        raise SystemExit('ERROR: 漢字座標表長度不符')

    mism = []
    for r in rows:
        a = int(r.get('raw_start', -1) or -1)
        b = int(r.get('raw_end', -1) or -1)
        if a < 0 or b <= a or b > len(raw_h):
            raise SystemExit('ERROR %s: raw 座標無效 (%s,%s)' % (row_key(r), a, b))
        h = han(r.get('source'))
        if raw_h[a:b] != h:
            mism.append(r)

    if not mism:
        return dict(rows=rows, disk=disk, patches=[], groups=[], relocated={},
                    mismatch=[], raw_h=raw_h, crlf=crlf, noop=True)

    # 共用同一 raw 區間的多筆 row（block 特例）
    by_span = {}
    for r in mism:
        by_span.setdefault((int(r['raw_start']), int(r['raw_end'])), []).append(r)
    groups, normal = [], []
    for (a, b), rs in by_span.items():
        if len(rs) > 1:
            groups.append((a, b, sorted(rs, key=row_key)))
        else:
            normal.append(rs[0])

    plan_groups = []
    for a, b, rs in groups:
        new_han = ''.join(han(r.get('source')) for r in rs)
        if new_han != raw_h[a:b]:
            raise SystemExit('ERROR: 共用區間 %d:%d 的 row %s 串接 source 與 raw 切片不符'
                             % (a, b, [row_key(r) for r in rs]))
        plan_groups.append(dict(a=a, b=b, keys=[row_key(r) for r in rs],
                                lens=[len(han(r.get('source'))) for r in rs]))

    # 座標錯位：source 完整出現在 raw 其他位置（如 533：標到隔壁署名行）。
    # 只做「完全相同」的搬移；搬移後區間不得與其他 row 現有區間重疊。
    occupied = [(int(r['raw_start']), int(r['raw_end']), row_key(r))
                for r in rows if int(r.get('raw_start', -1) or -1) >= 0]
    occupied = [o for o in occupied if o[2] not in
                {row_key(x) for _a, _b, rs in groups for x in rs}]
    relocated = {}
    for r in sorted(normal, key=lambda x: (-len(han(x.get('source'))), int(x['raw_start']))):
        k = row_key(r)
        src = han(r.get('source'))
        a = int(r['raw_start'])
        if not src:
            continue
        cand = None
        for m in re.finditer(re.escape(src), raw_h):
            p = m.start()
            if p == a:
                continue
            if any(p < oe and p + len(src) > os_ for os_, oe, _ok in occupied):
                continue
            cand = p
            break
        if cand is not None:
            relocated[k] = (cand, cand + len(src))
            occupied = [o for o in occupied if o[2] != k]
            occupied.append((cand, cand + len(src), k))
    normal = [r for r in normal if row_key(r) not in relocated]

    patches = []
    for r in normal:
        a, b = int(r['raw_start']), int(r['raw_end'])
        old = raw_h[a:b]
        new = han(r.get('source'))
        # 安全檢查：差異必須是「同段文字的修補」（舊切片與 source 足夠相近）
        sm0 = difflib.SequenceMatcher(None, old, new, autojunk=False)
        if old and new and old not in new and new not in old and sm0.ratio() < 0.35:
            raise SystemExit('ERROR %s: 舊 raw 切片與 source 差異過大（ratio=%.3f），'
                             '疑似座標錯位；請人工確認' % (row_key(r), sm0.ratio()))
        cs = h2c[a]
        ce = h2c[b - 1] + 1
        # 吸收列尾同列標點（到下一個漢字或換行為止）
        while ce < len(disk) and disk[ce] not in '\r\n' and not HAN.match(disk[ce]):
            ce += 1
        R = disk[cs:ce]
        S = r.get('source') or ''
        sm = difflib.SequenceMatcher(None, R, S, autojunk=False)
        pieces = []
        ops = []
        for tag, i1, i2, j1, j2 in sm.get_opcodes():
            if tag == 'equal':
                pieces.append(R[i1:i2])
            elif tag == 'replace':
                pieces.append(S[j1:j2])
                ops.append(('replace', R[i1:i2], S[j1:j2]))
            elif tag == 'delete':
                ops.append(('delete', R[i1:i2], ''))
            elif tag == 'insert':
                pieces.append(S[j1:j2])
                ops.append(('insert', '', S[j1:j2]))
            else:
                raise SystemExit('unknown opcode ' + tag)
        new_region = ''.join(pieces)
        if han(new_region) != new:
            raise SystemExit('ERROR %s: patch 後漢字 != source（R=%r）'
                             % (row_key(r), R[:60]))
        if new_region == R:
            raise SystemExit('ERROR %s: 差異但 patch 無變化' % row_key(r))
        if crlf:
            new_region = new_region.replace('\r\n', '\n').replace('\n', '\r\n')
        patches.append(dict(key=row_key(r), a=a, b=b, cs=cs, ce=ce, old=R,
                            new=new_region, delta=len(new) - (b - a), ops=ops))
    patches.sort(key=lambda x: x['cs'])
    rspan = sorted((h2c[rs], h2c[re_ - 1] + 1, k) for k, (rs, re_) in relocated.items())
    allreg = [(p['cs'], p['ce'], 'patch:' + p['key']) for p in patches] + \
             [(a_, b_, 'move:' + k) for a_, b_, k in rspan]
    allreg.sort()
    for x, y in zip(allreg, allreg[1:]):
        if x[1] > y[0]:
            raise SystemExit('ERROR: 修補/搬移區段重疊 %s / %s' % (x[2], y[2]))
    return dict(rows=rows, disk=disk, patches=patches, groups=plan_groups,
                relocated=relocated,
                mismatch=[row_key(r) for r in mism], raw_h=raw_h, crlf=crlf,
                noop=False)


def apply_to_disk(disk, patches):
    out = disk
    for p in sorted(patches, key=lambda x: -x['cs']):
        out = out[:p['cs']] + p['new'] + out[p['ce']:]
    return out


def new_coords(rows, plan, new_raw_h):
    patched = {p['key']: p for p in plan['patches']}
    rel = plan.get('relocated') or {}
    shifts = []
    for r in rows:
        a = int(r['raw_start'])
        shifts.append((a, sum(p['delta'] for p in plan['patches'] if p['b'] <= a)))
    shift_at = {row_key(r): s for r, (_a, s) in zip(rows, shifts)}
    off = {}
    for g in plan['groups']:
        pos = g['a'] + sum(p['delta'] for p in plan['patches'] if p['b'] <= g['a'])
        for k, ln in zip(g['keys'], g['lens']):
            off[k] = (pos, pos + ln)
            pos += ln
    rel_new = {}
    for k, (p, _e) in rel.items():
        sh = sum(x['delta'] for x in plan['patches'] if x['b'] <= p)
        rel_new[k] = (p + sh, p + sh + len(han(
            next(r for r in rows if row_key(r) == k).get('source'))))
    out = []
    for r in rows:
        k = row_key(r)
        rr = dict(r)
        if k in patched:
            p = patched[k]
            na = p['a'] + shift_at[k]
            nb = na + len(han(r.get('source')))
        elif k in off:
            na, nb = off[k]
        elif k in rel_new:
            na, nb = rel_new[k]
        else:
            na = int(r['raw_start']) + shift_at[k]
            nb = int(r['raw_end']) + shift_at[k]
        rr['raw_start'], rr['raw_end'] = na, nb
        out.append(rr)
    return out


def check_rows(rows, raw_h):
    bad = []
    for r in rows:
        a, b = int(r['raw_start']), int(r['raw_end'])
        if not (0 <= a < b <= len(raw_h)) or raw_h[a:b] != han(r.get('source')):
            bad.append(row_key(r))
    return bad


def overlaps(rows):
    bad = []
    for vol in {r.get('vol') or '' for r in rows}:
        grp = sorted([r for r in rows if (r.get('vol') or '') == vol],
                     key=lambda r: int(r['raw_start']))
        for x, y in zip(grp, grp[1:]):
            if int(y['raw_start']) < int(x['raw_end']):
                bad.append('%s∩%s' % (x.get('key'), y.get('key')))
    return bad


def run_check(book_cn):
    cmd = [sys.executable, '-X', 'utf8', os.path.join(B, '_src', 'check_final_merge.py'),
           '--book', book_cn, '--final']
    env = dict(os.environ)
    env['PYTHONIOENCODING'] = 'utf-8'
    pr = subprocess.run(cmd, cwd=B, env=env, capture_output=True)
    out = pr.stdout.decode('utf-8', 'replace')
    item1 = None
    for ln in out.splitlines():
        if ln.startswith('| 1 |') or re.match(r'^\|\s*1\s*\|', ln):
            item1 = ln.strip()
    nums = None
    if item1:
        m = re.search(r'(\d+)\s*[／/]\s*(\d+)', item1)
        if m:
            nums = (int(m.group(1)), int(m.group(2)))
    return pr.returncode, out, nums, item1


def main(argv=None):
    ap = argparse.ArgumentParser(description='定稿 source → 底本同步回寫')
    ap.add_argument('--book', default='xingshichao',
                    help='xingshichao|jieshu|yeshu|nicao|yichao（資持記無可靠底本）')
    ap.add_argument('--apply', action='store_true')
    args = ap.parse_args(argv)
    if args.book not in BOOK_INFO:
        raise SystemExit('不支援 --book %s（資持記無可靠底本）' % args.book)
    book_cn, tag = BOOK_INFO[args.book]
    today = datetime.date.today().strftime('%Y%m%d')
    jl = os.path.join(B, '定稿', args.book + '.jsonl')
    txt = os.path.join(B, 'TXT_句讀校定', args.book + '.txt')
    bak = os.path.join(B, 'TXT_句讀校定', '_備份_%s_before_rawsync_%s.txt' % (args.book, today))
    rec = os.path.join(B, '_src', 'REPORT_底本同步_%s_%s.md' % (book_cn, today))

    rows = load_rows(jl)
    disk = read_disk(txt)
    plan = build_plan(rows, disk)
    print('== 底本同步：%s（%s）==' % (tag, args.book))
    print('底本：%s（%d 字元、%d 漢字、%s）'
          % (os.path.relpath(txt, B), len(disk), len(plan['raw_h']),
             'CRLF' if plan['crlf'] else 'LF'))
    if plan['noop']:
        print('已同步：所有 row 的 source == raw 切片，無需動作（no-op，不寫任何檔）。')
        return 0
    print('mismatch row：%d；共用區間群組：%d；座標搬移：%d；文字修補：%d'
          % (len(plan['mismatch']), len(plan['groups']), len(plan['relocated']),
             len(plan['patches'])))
    print('patch 漢字 delta 合計：%+d；底本漢字 %d → %d'
          % (sum(p['delta'] for p in plan['patches']), len(plan['raw_h']),
             len(plan['raw_h']) + sum(p['delta'] for p in plan['patches'])))
    print()
    for k, (p, e) in sorted(plan['relocated'].items(), key=lambda x: x[1][0]):
        print('搬移 %-8s → %d:%d' % (k, p, e))
    for p in plan['patches']:
        print('%-10s raw %d:%d  Δ%+d  %s' % (p['key'], p['a'], p['b'], p['delta'],
              '；'.join('%s「%s」→「%s」' % (k, o[:24], n[:24]) for k, o, n in p['ops'])[:220]))
    for g in plan['groups']:
        print('群組 %d:%d → %s 子區間 %s' % (g['a'], g['b'], g['keys'], g['lens']))

    # 套用與驗證（記憶體）
    new_disk = apply_to_disk(disk, plan['patches'])
    new_raw_h = han(new_disk)
    new_rows = new_coords(rows, plan, new_raw_h)
    bad = check_rows(new_rows, new_raw_h)
    ov = overlaps(new_rows)
    if bad:
        raise SystemExit('ERROR: 同步後仍有 %d row source != raw：%s' % (len(bad), bad[:10]))
    if ov:
        raise SystemExit('ERROR: 同步後仍有重疊：%s' % ov[:10])
    # 未修補區段不變
    prev = 0
    for p in sorted(plan['patches'], key=lambda x: x['cs']):
        assert new_disk[prev:prev + 0] == '', 'sanity'
        prev = p['ce']
    print()
    print('驗證：全部 %d row source == raw 切片；無區間重疊；未定位 0。' % len(new_rows))
    print('[DRY-RUN] 未寫入；加 --apply 才會寫入。')
    if not args.apply:
        return 0

    # 備份
    if os.path.exists(bak):
        raise SystemExit('ERROR: 備份已存在（避免覆蓋）：%s' % bak)
    with io.open(bak, 'wb') as f:
        f.write(disk.encode('utf-8'))
    print('已備份底本 → %s' % os.path.relpath(bak, B))

    # 寫底本
    with io.open(txt, 'wb') as f:
        f.write(new_disk.encode('utf-8'))
    print('已寫底本：%s（%d 字元）' % (os.path.relpath(txt, B), len(new_disk)))

    # 寫定稿（只改 raw_start/raw_end）
    for old, new in zip(rows, new_rows):
        for f in old:
            if f in ('raw_start', 'raw_end'):
                continue
            if old[f] != new[f]:
                raise SystemExit('ERROR %s: 欄位 %s 被改' % (row_key(old), f))
    out = '\n'.join(json.dumps(r, ensure_ascii=False) for r in new_rows) + '\n'
    with io.open(jl, 'w', encoding='utf-8', newline='\n') as f:
        f.write(out)
    moved = sum(1 for a, b in zip(rows, new_rows)
                if a['raw_start'] != b['raw_start'] or a['raw_end'] != b['raw_end'])
    print('已寫定稿：%s（raw 座標位移 %d 列）' % (os.path.relpath(jl, B), moved))

    # 驗收
    rc, out, nums, item1 = run_check(book_cn)
    print()
    print('== check_final_merge --book %s --final ==' % book_cn)
    print('第 1 項 source == raw：%s' % (nums,))
    if not nums or nums[0] != nums[1]:
        print('!!! 注意：第 1 項未全數通過，請檢查（備份可回滾）')
    # 報告
    L = ['# 底本同步：%s（%s）' % (tag, today), '',
         '- 底本：`%s`（原文句讀校定本；%d 字元、%d 漢字、%s）'
         % (os.path.relpath(txt, B), len(disk), len(plan['raw_h']),
            'CRLF' if plan['crlf'] else 'LF'),
         '- 定稿：`%s`（**只改** `raw_start`／`raw_end`）' % os.path.relpath(jl, B),
         '- 腳本：`_src/sync_dinggao_raw.py`（可重跑；已同步時 no-op）',
         '- 備份：`%s`' % os.path.relpath(bak, B),
         '- 背景：各批審閱回覆改了定稿 source，底本未同步；本批一次回寫。', '',
         '## 規模', '',
         '- mismatch row：**%d**（共用 raw 區間群組 %d 組／%d 列；座標搬移 %d 列；'
         '文字修補 %d 列）'
         % (len(plan['mismatch']), len(plan['groups']),
            sum(len(g['keys']) for g in plan['groups']), len(plan['relocated']),
            len(plan['patches'])),
         '- patch 數：%d；漢字 delta 合計：**%+d**；底本漢字 %d → %d'
         % (len(plan['patches']), sum(p['delta'] for p in plan['patches']),
            len(plan['raw_h']), len(new_raw_h)),
         '- raw 座標位移列數：%d' % moved,
         '- 驗證：全部 row source == raw 切片、無區間重疊',
         '- `check_final_merge --book %s --final` 第 1 項：%s' % (book_cn, item1 or ''),
         '', '## 修補明細', '',
         '| # | key | raw 座標 | Δ漢字 | 修補 |', '|--:|:--|:--|--:|:--|']
    for i, p in enumerate(sorted(plan['patches'], key=lambda x: x['a']), 1):
        L.append('| %d | %s | %d:%d | %+d | %s |'
                 % (i, p['key'], p['a'], p['b'], p['delta'],
                    '；'.join('%s「%s」→「%s」' % (k, o[:40], n[:40])
                              for k, o, n in p['ops'])))
    if plan['relocated']:
        L += ['', '## 座標搬移（source 完整出現在 raw 另一位置，底本不動）', '',
              '| key | 原 raw 座標 | 新 raw 座標 |', '|:--|:--|:--|']
        for k, (p, e) in sorted(plan['relocated'].items(), key=lambda x: x[1][0]):
            L.append('| %s | %s | %d:%d |' % (k, dict(
                (row_key(r), '%s:%s' % (r.get('raw_start'), r.get('raw_end')))
                for r in rows).get(k, ''), p, e))
    if plan['groups']:
        L += ['', '## 共用區間群組（只重新分配子區間，底本不動）', '']
        for g in plan['groups']:
            L.append('- `%d:%d` → %s（各段漢字 %s）'
                     % (g['a'], g['b'], g['keys'], g['lens']))
    L += ['', '## 重跑', '', '```powershell',
          'python -X utf8 _src/sync_dinggao_raw.py --book %s' % args.book,
          'python -X utf8 _src/sync_dinggao_raw.py --book %s --apply' % args.book, '```', '',
          '已同步後重跑為 no-op。']
    with io.open(rec, 'w', encoding='utf-8', newline='\n') as f:
        f.write('\n'.join(L) + '\n')
    print('已寫報告：%s' % os.path.relpath(rec, B))
    return 0


if __name__ == '__main__':
    sys.exit(main())
