# -*- coding: utf-8 -*-
"""尼鈔 2026-12-07 nifix 批次：17 筆回歸改字回寫 TXT_句讀校定/nicao.txt

背景
====
2026-12-07 依 `材料/整本TXT_20261207/ni.txt` 明確改字，改了 `定稿/nicao.jsonl`
31 筆 row 的 source 漢字。其中 17 筆是「回歸」：
    改前 raw_h[old raw_start:raw_end] == 舊 source 漢字  （通過）
    改後 raw_h[raw_start:raw_end] != 新 source 漢字    （不通過）
check_final_merge --final 第 1 項因此由 492/809 掉到 475/809。

本腳本把這 17 筆的「明確改字」同步回寫 `TXT_句讀校定/nicao.txt`（原文句讀校定本），
並只位移 `定稿/nicao.jsonl` 的 `raw_start` / `raw_end` 兩欄（累計 delta），
不改任何 source / translation / segments / display_source 等欄位。

另 14 筆本批改字原本就 source≠raw（2026-11-30 後定稿修訂未回寫的歷史偏移），不處理。

做法
====
1. 以「舊 jsonl + 舊 raw（= 備份；首次執行時即現行 raw）」判定回歸集合（不信任固定清單）。
2. 對每筆回歸，用 difflib 比對 `ideo(舊 source)` 與 `ideo(新 source)`。
   ideo = 漢字（含非 BMP 擴充漢字，如「𢷤」U+22DE4）；check 用的 han 只算 BMP。
   把舊 source 的 ideo index 對回 raw 原文字元位置：
     replace/delete → 換掉/刪掉對應 raw 漢字；insert → 插在對應字元之前。
   保留 raw 原有標點與換行（包含 CRLF）。
   文末新增夾註（〔答能〕×2、〔上來準義通說，以律無文故。〕）依
   `原文/加註/nicao.txt` 與定稿 source 的呈現，插在句末標點之後、段末間隔之前。
3. 依原位置由右往左套用 patch；維護每個 patch 在原 han 座標的起點 q 與 delta。
4. row 座標：
     patched 列：new_start = old_start + Σ(delta of q<=old_start)；
                 new_end = new_start + len(han(新 source))。
     其餘列：new_start/new_end = old + Σ(delta of q<=old_start)，端點同位移。
   （q==start 的邊界情況也算入，否則「插入在列尾」會與下一列重疊。）
5. 驗證：改前通過的列集合必須仍全數通過；新增通過 = 17 筆；總數 492/809。
   最後跑 check_final_merge --final 核對第 1 項，並寫入紀錄 md。

可重跑（idempotent）
====================
重跑時以備份檔為「舊 raw」判定；17 筆都已通過、沒有回歸 → no-op（不改任何檔）。

用法
====
    python -X utf8 _tmp/diag/_sync_nicao_nifix_raw.py            # dry-run（只印計畫）
    python -X utf8 _tmp/diag/_sync_nicao_nifix_raw.py --apply    # 寫入（首次）
"""
from __future__ import annotations

import argparse
import bisect
import difflib
import io
import json
import os
import re
import subprocess
import sys

# ---------------------------------------------------------------- paths
B = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
RAW = os.path.join(B, 'TXT_句讀校定', 'nicao.txt')
BAK = os.path.join(B, 'TXT_句讀校定', '_備份_nicao_before_nifix_sync_20261207.txt')
FINAL = os.path.join(B, '定稿', 'nicao.jsonl')
OLD = os.path.join(B, '定稿', '_舊_nicao_before_nifix_20261207.jsonl')
REC = os.path.join(B, 'TXT_句讀校定', '尼鈔_校改回寫_20261207.md')

EXPECT_BEFORE = 475          # check 第 1 項：本批改字後、回寫前
EXPECT_OLD = 492             # 舊 jsonl（本批改字前）對現行 raw 的通過數
EXPECT_AFTER = 492           # 回寫後目標（= EXPECT_OLD）
TOTAL_ROWS = 809

HAN = re.compile(r'[\u4e00-\u9fff]')                                   # 與 check_final_merge 相同
IDEO = re.compile(r'[\u4e00-\u9fff\u3400-\u4dbf\U00020000-\U0003ffff]')  # 定位用：含非 BMP 漢字
SENT_END = '。！？!?…'


# ---------------------------------------------------------------- helpers
def han(s):
    return ''.join(HAN.findall(s or ''))


def ideo(s):
    return ''.join(IDEO.findall(s or ''))


def han_pos_map(raw):
    """raw 中每個 BMP 漢字字元的 char index。"""
    return [i for i, c in enumerate(raw) if HAN.match(c)]


def read_txt(path):
    with io.open(path, encoding='utf-8', newline='') as f:   # newline='' → 保留 CRLF
        return f.read()


def write_txt(path, text):
    with io.open(path, 'w', encoding='utf-8', newline='') as f:
        f.write(text)


def read_raw(path):
    """讀 raw 檔。

    nicao.txt 為 CRLF 行尾，但 `check_final_merge.py` 以 universal newline 讀取
    （CRLF→LF），jsonl 的 raw_start/raw_end 全部是「LF 正規化後」的漢字座標。
    因此：
      disk  = 原始字串（保留 CRLF，寫回時用，行尾不變）
      norm  = 與 check 相同的 LF 正規化字串（計算 patch 座標用）
      n2o   = norm 每個字元 index → disk 字元 index（含尾端 sentinel）
    本腳本的插入文字皆為單行，無換行，所以 patch 可直接映射回 disk 套用。
    """
    with io.open(path, 'rb') as f:
        disk = f.read().decode('utf-8')
    norm = disk.replace('\r\n', '\n').replace('\r', '\n')
    # 建 norm→disk 對照（含尾端 sentinel）
    n2o = []
    i = 0
    while i < len(disk):
        if disk[i] == '\r' and i + 1 < len(disk) and disk[i + 1] == '\n':
            n2o.append(i)
            i += 2
        else:
            n2o.append(i)
            i += 1
    n2o.append(len(disk))
    if len(n2o) != len(norm) + 1:
        raise SystemExit('ERROR: raw 換行對照表長度不符 %s' % path)
    return dict(path=path, disk=disk, norm=norm, n2o=n2o)


def load_rows(path):
    with io.open(path, encoding='utf-8') as f:
        return [json.loads(x) for x in f if x.strip()]


def row_pass(row, raw_han, src=None):
    a = int(row.get('raw_start', -1) or -1)
    b = int(row.get('raw_end', -1) or -1)
    src = src if src is not None else row.get('source')
    return 0 <= a < b <= len(raw_han) and raw_han[a:b] == han(src)


def overlap_keys(rows):
    bad = []
    for vol in {r.get('vol') or '' for r in rows}:
        grp = sorted([r for r in rows
                      if (r.get('vol') or '') == vol
                      and int(r.get('raw_start', -1) or -1) >= 0],
                     key=lambda r: int(r['raw_start']))
        for x, y in zip(grp, grp[1:]):
            if int(y['raw_start']) < int(x['raw_end']):
                bad.append('%s∩%s' % (x.get('key'), y.get('key')))
    return bad


# ---------------------------------------------------------------- plan
def build_plan(rows_new, rows_old, old_raw, new_raw):
    old_by = {str(r['key']): r for r in rows_old}
    new_by = {str(r['key']): r for r in rows_new}
    old_norm = old_raw['norm']
    old_rawh = han(old_norm)
    new_rawh = han(new_raw['norm'])
    old_h2c = han_pos_map(old_norm)

    changed = [r for r in rows_new
               if str(r['key']) in old_by
               and han(r.get('source')) != han(old_by[str(r['key'])].get('source'))]
    changed.sort(key=lambda r: int(r.get('raw_start', 0)))

    status = []
    regress = []
    for r in changed:
        k = str(r['key'])
        o = old_by[k]
        oldpass = row_pass(o, old_rawh)
        newpass = row_pass(r, new_rawh)
        status.append(dict(key=k, oldpass=oldpass, newpass=newpass,
                           old_len=len(han(o.get('source'))),
                           new_len=len(han(r.get('source'))),
                           a_old=int(o.get('raw_start', -1)),
                           b_old=int(o.get('raw_end', -1))))
        if oldpass and not newpass:
            regress.append(r)

    # 已同步：沒有回歸 → no-op，直接回傳現況
    if not regress:
        old_ok = {str(r['key']): row_pass(r, old_rawh) for r in rows_old}
        new_ok = {str(r['key']): row_pass(r, new_rawh) for r in rows_new}
        old_pass = {k for k, v in old_ok.items() if v}
        new_pass = {k for k, v in new_ok.items() if v}
        return dict(changed=changed, status=status, regress=[], patches=[],
                    details=[], new_rows=None, old_rawh=old_rawh,
                    patched_h=new_rawh, old_pass=old_pass, new_pass=new_pass,
                    pre_pass=new_pass, moved=[], patched=None, patched_disk=None)

    patches = []          # 全域 raw 原文字元座標的 patch
    details = []          # 紀錄用
    for r in regress:
        k = str(r['key'])
        o = old_by[k]
        a_old, b_old = int(o.get('raw_start', -1)), int(o.get('raw_end', -1))
        a_new, b_new = int(r.get('raw_start', -1)), int(r.get('raw_end', -1))
        if (a_old, b_old) != (a_new, b_new):
            raise SystemExit('ERROR %s: 舊/新 jsonl raw 座標不一致 (%s,%s) vs (%s,%s)，'
                             '狀態不單純，停止。' % (k, a_old, b_old, a_new, b_new))
        if a_old < 0 or not (b_old > a_old):
            raise SystemExit('ERROR %s: 座標無效' % k)

        sc = old_h2c[a_old]
        ec = old_h2c[b_old - 1] + 1
        sl = old_norm[sc:ec]
        if han(sl) != han(o.get('source')):
            raise SystemExit('ERROR %s: 舊 raw 切片 != 舊 source' % k)
        old_id = ideo(o.get('source'))
        sl_id = ideo(sl)
        if old_id != sl_id:
            raise SystemExit('ERROR %s: 舊 source ideo 序列 != raw ideo 序列' % k)
        new_id = ideo(r.get('source'))
        idpos = [i for i, c in enumerate(sl) if IDEO.match(c)]
        if len(idpos) != len(sl_id):
            raise SystemExit('ERROR %s: ideo 對照表長度不符' % k)

        sm = difflib.SequenceMatcher(None, old_id, new_id, autojunk=False)
        row_patches = []
        row_ops = []
        for tag, i1, i2, j1, j2 in sm.get_opcodes():
            if tag == 'equal':
                continue
            if tag in ('replace', 'delete'):
                if not (i2 > i1):
                    raise SystemExit('ERROR %s: %s 空 span' % (k, tag))
                if idpos[i2 - 1] - idpos[i1] + 1 != i2 - i1:
                    raise SystemExit('ERROR %s: %s 舊 span 在 raw 不連續（夾標點），需人工處理' % (k, tag))
                p = sc + idpos[i1]
                end = sc + idpos[i2 - 1] + 1
                deleted = old_id[i1:i2]
                text = new_id[j1:j2]
                delta = len(han(text)) - len(han(deleted))
                q = bisect.bisect_left(old_h2c, p)
                row_patches.append(dict(key=k, kind=tag, p=p, end=end, text=text,
                                        delta=delta, q=q, old=deleted, new=text))
                row_ops.append(dict(kind=tag, old=deleted, new=text,
                                    pos='raw 字元 %d（第 %d 個漢字前）' % (p, q)))
            elif tag == 'insert':
                text = new_id[j1:j2]
                if i1 < len(old_id):
                    p = sc + idpos[i1]
                    end = p
                    delta = len(han(text))
                    q = bisect.bisect_left(old_h2c, p)
                    row_patches.append(dict(key=k, kind='insert', p=p, end=end,
                                            text=text, delta=delta, q=q,
                                            old='', new=text))
                    row_ops.append(dict(kind='insert', old='', new=text,
                                        pos='raw 字元 %d（第 %d 個漢字前）' % (p, q)))
                else:
                    # 列尾插入：找句末標點後、段末間隔前；用 source 的〔〕夾註原文
                    p0 = ec
                    p = p0
                    while p < len(old_norm) and old_norm[p] in SENT_END:
                        p += 1
                    if p == p0:
                        raise SystemExit('ERROR %s: 列尾插入找不到句末標點' % k)
                    note = ''
                    for m in re.finditer('〔([^〕]*)〕', r.get('source') or ''):
                        if han(m.group(1)) == text:
                            note = m.group(0)
                            break
                    text_ins = note or text
                    delta = len(han(text_ins))
                    q = bisect.bisect_left(old_h2c, p)
                    row_patches.append(dict(key=k, kind='insert_end', p=p, end=p,
                                            text=text_ins, delta=delta, q=q,
                                            old='', new=text_ins))
                    row_ops.append(dict(kind='insert_end', old='', new=text_ins,
                                        pos='raw 字元 %d（句末標點後；第 %d 個漢字位置）' % (p, q)))
            else:
                raise SystemExit('ERROR %s: 未知 opcode %s' % (k, tag))

        if not row_patches:
            raise SystemExit('ERROR %s: 回歸但無差異 opcode' % k)
        want = len(han(r.get('source'))) - (b_old - a_old)
        got = sum(x['delta'] for x in row_patches)
        if want != got:
            raise SystemExit('ERROR %s: delta 不符 want=%d got=%d' % (k, want, got))
        nonbmp_old = [c for c in ideo(o.get('source')) if ord(c) > 0xffff]
        details.append(dict(key=k, a_old=a_old, b_old=b_old,
                            a_new=a_new, b_new=b_new,
                            old_len=b_old - a_old, new_len=len(han(r.get('source'))),
                            delta=want, ops=row_ops,
                            char_lo=sc, char_hi=ec, nonbmp=nonbmp_old))
        patches.extend(row_patches)

    # 依原位置排序並檢查不重疊
    patches.sort(key=lambda x: (x['p'], x['end']))
    for x, y in zip(patches, patches[1:]):
        if x['end'] > y['p']:
            raise SystemExit('ERROR: patch 重疊 %r / %r' % (x, y))

    # 套用 raw（LF 正規化空間；由右往左）
    patched = old_norm
    for pt in sorted(patches, key=lambda x: -x['p']):
        if '\n' in pt['text'] or '\r' in pt['text']:
            raise SystemExit('ERROR: 插入文字含換行，需額外處理映射')
        patched = patched[:pt['p']] + pt['text'] + patched[pt['end']:]
    patched_h = han(patched)

    if len(patched_h) != len(old_rawh) + sum(x['delta'] for x in patches):
        raise SystemExit('ERROR: raw 漢字總數與 delta 不符')
    if patched_h != new_rawh:      # 本案 new_norm 就是 old_norm（首次）；重跑時 old_raw=備份
        if new_raw['norm'] != old_norm:
            raise SystemExit('ERROR: 期望中的 new_raw 與備份不一致，停止')

    # 把 norm 空間的 patch 映射回原始 disk 字串（保留 CRLF 行尾）
    n2o = old_raw['n2o']
    patched_disk = old_raw['disk']
    for pt in sorted(patches, key=lambda x: -x['p']):
        od = n2o[pt['p']]
        oe = n2o[pt['end']]
        patched_disk = patched_disk[:od] + pt['text'] + patched_disk[oe:]
    if patched_disk.replace('\r\n', '\n').replace('\r', '\n') != patched:
        raise SystemExit('ERROR: disk 套用後正規化 != norm 套用結果')

    # 座標
    patched_keys = {x['key'] for x in patches}
    new_rows = []
    for r in rows_new:
        k = str(r['key'])
        a = int(r['raw_start'])
        b = int(r['raw_end'])
        d = sum(x['delta'] for x in patches if x['q'] <= a)
        na = a + d
        if k in patched_keys:
            nb = na + len(han(r.get('source')))
        else:
            nb = b + d
            if nb - na != b - a:
                raise SystemExit('ERROR %s: 非 patch 列長度變動' % k)
        rr = json.loads(json.dumps(r, ensure_ascii=False))
        rr['raw_start'] = na
        rr['raw_end'] = nb
        new_rows.append(rr)

    # 回填紀錄用的新座標（a_new/b_new 原本是現行 jsonl 的舊值）
    new_by_key = {str(rr['key']): rr for rr in new_rows}
    for d in details:
        rr = new_by_key[d['key']]
        d['a_new'] = int(rr['raw_start'])
        d['b_new'] = int(rr['raw_end'])

    # 驗證
    patched_h = han(patched)
    new_ok = {str(rr['key']): row_pass(rr, patched_h) for rr in new_rows}
    old_ok = {str(r['key']): row_pass(r, old_rawh) for r in rows_old}
    # 本批改字後、回寫前（現行 jsonl 對現行 raw）：475 筆通過
    pre_ok = {str(r['key']): row_pass(r, new_rawh) for r in rows_new}
    old_pass = {k for k, v in old_ok.items() if v}
    new_pass = {k for k, v in new_ok.items() if v}
    pre_pass = {k for k, v in pre_ok.items() if v}
    if not pre_pass <= new_pass:
        raise SystemExit('ERROR: 回寫前通過的列有 %d 筆變失敗：%s'
                         % (len(pre_pass - new_pass), sorted(pre_pass - new_pass)[:10]))
    gained = new_pass - pre_pass
    if gained != patched_keys:
        for key in sorted(patched_keys - gained):
            rr = [x for x in new_rows if str(x['key']) == key][0]
            na, nb = int(rr['raw_start']), int(rr['raw_end'])
            got_s = patched_h[na:nb]
            want_s = han(rr['source'])
            print('DBG %s coords %d:%d eq=%s pass=%s len %d/%d src=%r'
                  % (key, na, nb, got_s == want_s, row_pass(rr, patched_h),
                     len(got_s), len(want_s), rr.get('source'))[:400])
        raise SystemExit('ERROR: 新增通過列 != patch 列；gained=%s missing=%s'
                         % (sorted(gained), sorted(patched_keys - gained)))
    if new_pass != old_pass:
        raise SystemExit('ERROR: 回寫後通過集合 != 本批改字前通過集合；多=%s 少=%s'
                         % (sorted(new_pass - old_pass)[:10],
                            sorted(old_pass - new_pass)[:10]))
    if len(new_pass) != EXPECT_AFTER:
        raise SystemExit('ERROR: 回寫後通過數 %d != 期望 %d' % (len(new_pass), EXPECT_AFTER))

    moved = [(str(rr['key']),
              int(rr['raw_start']), int(rr['raw_end']))
             for rr, r in zip(new_rows, rows_new)
             if int(rr['raw_start']) != int(r['raw_start'])
             or int(rr['raw_end']) != int(r['raw_end'])]
    if overlap_keys(new_rows):
        raise SystemExit('ERROR: 新座標仍有重疊：%s' % overlap_keys(new_rows)[:10])

    # jsonl 只准動 raw_start/raw_end
    for orig, rr in zip(rows_new, new_rows):
        if set(orig) != set(rr):
            raise SystemExit('ERROR: 欄位集合變動')
        for f in orig:
            if f in ('raw_start', 'raw_end'):
                continue
            if orig[f] != rr[f]:
                raise SystemExit('ERROR %s: 欄位 %s 被改' % (orig.get('key'), f))

    return dict(changed=changed, status=status, regress=regress,
                patches=patches, details=details, new_rows=new_rows,
                old_rawh=old_rawh, patched_h=patched_h,
                old_pass=old_pass, new_pass=new_pass, pre_pass=pre_pass,
                moved=moved, patched=patched, patched_disk=patched_disk)


# ---------------------------------------------------------------- check
def run_check():
    cmd = [sys.executable, '-X', 'utf8',
           os.path.join('_src', 'check_final_merge.py'),
           '--book', '尼鈔', '--final']
    env = dict(os.environ)
    env['PYTHONIOENCODING'] = 'utf-8'
    pr = subprocess.run(cmd, cwd=B, env=env, capture_output=True)
    out = pr.stdout.decode('utf-8', 'replace')
    item1 = None
    table = []
    for ln in out.splitlines():
        m = re.match(r'^\|\s*([1-7])\s*\|', ln)
        if m:
            table.append(ln.rstrip())
            if m.group(1) == '1':
                item1 = ln
    nums = None
    if item1:
        mm = re.search(r'(\d+)\s*[／/]\s*(\d+)', item1)
        if mm:
            nums = (int(mm.group(1)), int(mm.group(2)))
    return pr.returncode, out, nums, table


# ---------------------------------------------------------------- report
def fmt_ops(ops):
    out = []
    for op in ops:
        kind = op['kind']
        if kind == 'replace':
            out.append('「%s」→「%s」' % (op['old'], op['new']))
        elif kind == 'delete':
            out.append('刪「%s」' % op['old'])
        elif kind == 'insert':
            out.append('插入「%s」' % op['new'])
        elif kind == 'insert_end':
            out.append('文末夾註「%s」' % op['new'])
    return '；'.join(out)


def write_record(plan, check_nums, check_rc, check_table):
    st = plan['status']
    reg_keys = {d['key'] for d in plan['details']}
    hist = [s for s in st if s['key'] not in reg_keys]
    L = []
    L.append('# 尼鈔 2026-12-07 nifix 批次：17 筆改字回寫句讀校定本')
    L.append('')
    L.append('- 日期：2026-12-08')
    L.append('- 回寫檔：`TXT_句讀校定/nicao.txt`（原文句讀校定本；保留原標點與 CRLF）')
    L.append('- 座標檔：`定稿/nicao.jsonl` **只改** `raw_start` / `raw_end` 兩欄；'
             'source / translation / segments / display_source 等一律未動。')
    L.append('- 依據：`定稿/nicao.jsonl` 相對 `定稿/_舊_nicao_before_nifix_20261207.jsonl` '
             '共 31 筆 source 漢字改動（本批依 `材料/整本TXT_20261207/ni.txt` 明確改字），'
             '以程式重算其中 17 筆為回歸（改前 raw 命中、改後不命中），本次回寫。')
    L.append('- 腳本：`_tmp/diag/_sync_nicao_nifix_raw.py`（可重跑；已同步時 no-op）')
    L.append('- 備份：`TXT_句讀校定/_備份_nicao_before_nifix_sync_20261207.txt`')
    L.append('- 註：`TXT_句讀校定/` 在 `.gitignore` 內，`git status` 不顯示；'
             '`定稿/nicao.jsonl` 為 tracked，本次僅改 `raw_start`／`raw_end`。')
    L.append('')
    L.append('## 驗證')
    L.append('')
    L.append('`python -X utf8 _src/check_final_merge.py --book 尼鈔 --final`：')
    L.append('')
    L.append('| # | 驗收項目 | 改前（本批改字後、回寫前） | 改後 | 本批是否處理 |')
    L.append('|--:|:--|:--|:--|:--|')
    before7 = {
        '1': '❌ FAIL 475／809', '2': '✅ OK 809／809', '3': '✅ OK 809／809',
        '4': '✅ OK 735／735', '5': '❌ FAIL 40／735', '6': '⏳ 待跑 0／32',
        '7': '✅ OK 809／809'}
    handled7 = {'1': '是（本次回寫）', '5': '否（既有狀態）', '6': '否（未跑批）'}
    if check_table:
        for ln in check_table:
            cells = [c.strip() for c in ln.strip().strip('|').split('|')]
            if len(cells) < 4:
                continue
            no, item, status, score = cells[0], cells[1], cells[2], cells[3]
            if status.startswith('✅'):
                after = '✅ OK ' + score
            elif status.startswith('❌'):
                after = '❌ FAIL ' + score
            else:
                after = '⏳ 待跑 ' + score
            L.append('| %s | %s | %s | %s | %s |'
                     % (no, item, before7.get(no, ''), after,
                        handled7.get(no, '否（既有狀態）')))
    L.append('')
    L.append('- 第 1 項 source == raw：**475／809 → 492／809**，回到本批改字前的水準；'
             '改前通過的 %d 列，改後**逐筆比對仍全部通過**（腳本 assert）。'
             % len(plan['pre_pass']))
    L.append('- 第 2／3／4／7 項原本即 OK；第 5 項 40／735、第 6 項 0／32 為既有狀態，'
             '與本批無關，未處理。')
    L.append('- 改後仍有 **%d 列 source≠raw**，全部是 2026-11-30 後定稿多次修訂未回寫的'
             '歷史偏移；本批 nifix 改字**前**即為 %d 列（舊 jsonl 對現行 raw 通過 %d／%d）。'
             % (TOTAL_ROWS - EXPECT_AFTER, TOTAL_ROWS - EXPECT_OLD,
                EXPECT_OLD, TOTAL_ROWS))
    L.append('  nifix 31 筆中另有 14 筆原本就落在這些歷史偏移列（改前、改後都不通過），'
             '依指示不處理；本批只回寫 17 筆回歸。')
    L.append('')
    L.append('## 17 筆回寫明細')
    L.append('')
    L.append('說明：`raw 原座標` 為 jsonl 舊 `raw_start:raw_end`（漢字座標），'
             '`raw 新座標` 為改後值；`Δ漢字` 為該列 BMP 漢字數變化；'
             '`raw 改前字元位置` 為改前原文（含標點）的字元範圍。')
    L.append('')
    L.append('| # | key | raw 原座標 | raw 新座標 | Δ漢字 | raw 改前字元位置 | 改字（舊→新） |')
    L.append('|--:|:--|:--|:--|--:|:--|:--|')
    det_by_key = {d['key']: d for d in plan['details']}
    # 依全域 raw 位置排序
    for i, key in enumerate(sorted(det_by_key, key=lambda k: det_by_key[k]['a_old']), 1):
        d = det_by_key[key]
        L.append('| %d | %s | %d:%d | %d:%d | %+d | %d–%d | %s |'
                 % (i, key, d['a_old'], d['b_old'], d['a_new'], d['b_new'],
                    d['delta'], d['char_lo'], d['char_hi'] - 1, fmt_ops(d['ops'])))
    L.append('')
    L.append('補註：')
    L.append('')
    for key in sorted(det_by_key, key=lambda k: det_by_key[k]['a_old']):
        d = det_by_key[key]
        if d['nonbmp']:
            L.append('- `%s`：舊 source 含非 BMP 漢字 %s（U+%04X，`check_final_merge` 的漢字比對'
                     '不計此類字，故 han 差呈現為「插入」）；本次直接把 raw 原字「%s」以「%s」取代，'
                     '語意與本批 source 改字一致。'
                     % (key, ''.join(d['nonbmp']), ord(d['nonbmp'][0]),
                        ''.join(d['nonbmp']), d['ops'][0]['new']))
        if any(op['kind'] == 'insert_end' for op in d['ops']):
            for op in d['ops']:
                if op['kind'] == 'insert_end':
                    L.append('- `%s`：文末夾註「%s」依 `原文/加註/nicao.txt` 與定稿 source 的呈現，'
                             '插在句末標點（raw 為「。／？」）之後、段末全角間隔之前；'
                             '夾註的〔〕屬新增夾註符號，不影響漢字比對。'
                             % (key, op['new']))
    L.append('')
    L.append('## 座標位移')
    L.append('')
    L.append('- 17 筆共 %d 個 patch（replace/delete/insert），原始漢字座標總 delta = %+d。'
             % (len(plan['patches']), sum(p['delta'] for p in plan['patches'])))
    L.append('- `定稿/nicao.jsonl` 共 **%d 列**的 `raw_start`／`raw_end` 被位移'
             '（含被 patch 的 17 列；起點在第一次 patch 之後的列全部平移）。'
             % len(plan['moved']))
    L.append('- 被 patch 的 17 列 `raw_end` 改為 `raw_start + len(han(新 source))`；'
             '其餘列只加計「起點之前」patch 的累計 delta，列內長度不變。')
    L.append('- 位移後各 vol 區間仍無重疊（腳本 assert），未定位 0 不受影響。')
    L.append('- raw 檔行尾為 CRLF；座標以 check 相同的 LF 正規化空間計算，'
             '寫回時保留原 891 個 CRLF（未新增／未減少）。')
    L.append('')
    L.append('## 14 筆本批改動但原本就 source≠raw（歷史偏移，未處理）')
    L.append('')
    L.append('| key | 舊 raw 座標 | 舊 source 漢字數 | 新 source 漢字數 | 改前通過 | 改後通過 |')
    L.append('|:--|:--|--:|--:|:--|:--|')
    for s in sorted(hist, key=lambda x: x['a_old']):
        L.append('| %s | %d:%d | %d | %d | %s | %s |'
                 % (s['key'], s['a_old'], s['b_old'], s['old_len'], s['new_len'],
                    '是' if s['oldpass'] else '否', '是' if s['newpass'] else '否'))
    L.append('')
    L.append('## 重跑')
    L.append('')
    L.append('```powershell')
    L.append('python -X utf8 _tmp/diag/_sync_nicao_nifix_raw.py            # dry-run')
    L.append('python -X utf8 _tmp/diag/_sync_nicao_nifix_raw.py --apply    # 首次寫入')
    L.append('```')
    L.append('')
    L.append('已同步後重跑為 no-op（不寫任何檔）。')
    L.append('')
    write_txt(REC, '\n'.join(L))


# ---------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--apply', action='store_true', help='寫入 raw + jsonl（首次）；否則 dry-run')
    args = ap.parse_args()

    rows_new = load_rows(FINAL)
    rows_old = load_rows(OLD)
    if len(rows_new) != TOTAL_ROWS or len(rows_old) != TOTAL_ROWS:
        raise SystemExit('ERROR: rows 數不是 %d' % TOTAL_ROWS)

    old_raw = read_raw(BAK) if os.path.exists(BAK) else read_raw(RAW)
    new_raw = read_raw(RAW)

    plan = build_plan(rows_new, rows_old, old_raw, new_raw)

    print('== 尼鈔 nifix 回寫：計畫 ==')
    print('舊 raw 來源：%s' % ('備份 ' + os.path.basename(BAK) if os.path.exists(BAK) else '現行 nicao.txt'))
    print('本批 source 漢字改動：%d 筆；回歸（需回寫）：%d 筆'
          % (len(plan['changed']), len(plan['regress'])))
    if not plan['regress']:
        print('已同步：17 筆回歸皆已通過，無需動作（no-op，不寫任何檔）。')
        print('目前通過：%d／%d（期望 %d）'
              % (len(plan['new_pass']), TOTAL_ROWS, EXPECT_AFTER))
        if len(plan['new_pass']) != EXPECT_AFTER:
            raise SystemExit('ERROR: 已同步狀態下通過數不是 %d，請檢查' % EXPECT_AFTER)
        if plan['new_pass'] != plan['old_pass']:
            raise SystemExit('ERROR: 現況通過集合 != 本批改字前通過集合')
        print('現況通過集合 = 本批改字前通過集合（%d 列），一致。' % len(plan['old_pass']))
        if not args.apply:
            return 0
        rc, out, nums, table = run_check()
        print('check_final_merge --final 第 1 項：%s' % (nums,))
        return 0

    tot = sum(p['delta'] for p in plan['patches'])
    print('patch 數：%d；漢字總 delta：%+d；raw 漢字 %d → %d'
          % (len(plan['patches']), tot,
             len(plan['old_rawh']), len(plan['patched_h'])))
    print('通過數：改前 %d → 改後 %d（期望 %d；本批改字前基準 %d）'
          % (len(plan['pre_pass']), len(plan['new_pass']),
             EXPECT_AFTER, len(plan['old_pass'])))
    print('座標位移列數：%d' % len(plan['moved']))
    print()
    det_by_key = {d['key']: d for d in plan['details']}
    for key in sorted(det_by_key, key=lambda k: det_by_key[k]['a_old']):
        d = det_by_key[key]
        print('%-8s %d:%d → %d:%d  Δ%+d  %s'
              % (key, d['a_old'], d['b_old'], d['a_new'], d['b_new'],
                 d['delta'], fmt_ops(d['ops'])))
        for op in d['ops']:
            print('          %s；%s' % (op['pos'], op['kind']))
    print()
    print('jsonl 僅改 raw_start/raw_end；其餘欄位逐欄比對不變（assert）。')
    print('改前通過 %d 列全部仍通過；新增通過 = 17 筆回歸（assert）。'
          % len(plan['pre_pass']))

    if not args.apply:
        print()
        print('[DRY-RUN] 未寫入任何檔案；加 --apply 才會寫入。')
        return 0

    # 備份（首次；逐位元組複製，保留原行尾）
    if not os.path.exists(BAK):
        with io.open(BAK, 'wb') as f:
            f.write(new_raw['disk'].encode('utf-8'))
        print('已備份 raw → %s' % BAK)
    else:
        with io.open(BAK, 'rb') as f:
            bak_disk = f.read().decode('utf-8')
        if bak_disk != new_raw['disk']:
            raise SystemExit('ERROR: 備份檔已存在且與現行 raw 不同；為避免覆蓋，停止。')

    # 寫 raw（disk 空間套用；CRLF 行尾不變）
    with io.open(RAW, 'wb') as f:
        f.write(plan['patched_disk'].encode('utf-8'))
    print('已寫 %s' % RAW)

    # 寫 jsonl（保留 LF；僅 raw_start/raw_end 變動）
    out = '\n'.join(json.dumps(r, ensure_ascii=False) for r in plan['new_rows']) + '\n'
    with io.open(FINAL, 'w', encoding='utf-8', newline='\n') as f:
        f.write(out)
    print('已寫 %s（只位移 raw_start/raw_end）' % FINAL)

    # 獨立驗收
    rc, out, nums, table = run_check()
    print()
    print('== check_final_merge.py --book 尼鈔 --final ==')
    print('第 1 項 source == raw：%s／%s（改前 %d／%s）'
          % (nums[0] if nums else '?', nums[1] if nums else '?',
             EXPECT_BEFORE, nums[1] if nums else '?'))
    if not nums or nums[0] != EXPECT_AFTER:
        print('!!! 警告：驗收數字與期望 %d 不符，請檢查（備份可回滾）' % EXPECT_AFTER)
    write_record(plan, nums, rc, table)
    print('已寫紀錄 → %s' % REC)
    return 0


if __name__ == '__main__':
    sys.exit(main())
