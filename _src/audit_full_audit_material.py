# -*- coding: utf-8 -*-
"""材料獨立稽核：逐行比對材料 txt 與定稿／HTML，任一不符即 FAIL。"""
import io
import json
import os
import re
import sys

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(B, '_src'))
import site_assets as SA
import mk_full_audit_material as M

P = os.path.join(B, '_人工判斷材料_三份稽核_20270102', '需人工判斷_全部案件.txt')


def main():
    txt = io.open(P, encoding='utf-8').read()
    rows = [x for x in txt.split('\n')]
    errs = []
    cases = [x for x in rows if x.startswith('#### ')]
    pairs = [x for x in rows if x.startswith('  ── ')]

    # 1. 案數／pair 數與產生器一致
    expect_pids = [pid for _, _, pids, _, _ in M.CASES for pid in pids]
    got_pids = [re.match(r'^  ── ([^｜]+)｜', x).group(1) for x in pairs]
    if len(cases) != len(M.CASES):
        errs.append('案數不符：材料 %d ≠ 定義 %d' % (len(cases), len(M.CASES)))
    if got_pids != expect_pids:
        errs.append('pair 序列／順序不符：材料 %d ≠ 定義 %d' % (len(got_pids), len(expect_pids)))
    if len(set(got_pids)) != len(got_pids):
        errs.append('pair id 重複')

    books = {b: M.load(b) for b in ('jieshu', 'yeshu')}
    html = {}
    for i in range(1, 13):
        for b in ('jieshu', 'yeshu'):
            html[(b, 'p%03d' % i)] = io.open(
                os.path.join(B, 'docs', b, 'p%03d.html' % i), encoding='utf-8').read()

    # 2. 逐 pair 逐行逐字比對；L#/T# 連號且還原等於定稿
    cur = None
    got_l, got_t = [], []
    checked_pairs = 0
    checked_lines = 0

    def flush():
        nonlocal checked_pairs, checked_lines
        if cur is None:
            return
        pid, key, si, nl, nt, s = cur
        r, _ = books['jieshu'][pid]
        s = r['segments'][si]
        src_l = M.lines(s.get('display_source') or s.get('source') or '')
        tr_t = M.lines(s.get('translation') or '')
        if got_l != src_l:
            errs.append('%s：L# 逐行還原與定稿不符（%d vs %d 行）' % (pid, len(got_l), len(src_l)))
        if got_t != tr_t:
            errs.append('%s：T# 逐段還原與定稿不符（%d vs %d 段）' % (pid, len(got_t), len(tr_t)))
        if len(got_l) != nl or len(got_t) != nt:
            errs.append('%s：標示行數／段數不符' % pid)
        # 網頁存在性（限定所屬書，兩書卷代號可能同名）
        hit = [st for (b, st), t in html.items() if b == 'jieshu'
               and re.search(r'<div class="pair[^"]*" id="%s"' % re.escape(pid), t)]
        if len(hit) != 1:
            errs.append('%s：jieshu HTML 中命中 %d 頁（應為 1）' % (pid, len(hit)))
        checked_pairs += 1
        checked_lines += len(got_l) + len(got_t)

    for line in rows:
        m = re.match(r'^  ── (\S+)｜(\S+)｜seg(\d+)｜(\S+)｜原文(\d+)行／白話(\d+)段$', line)
        if m:
            flush()
            pid, key, si, _lab, nl, nt = m.group(1), m.group(2), int(m.group(3)), m.group(4), int(m.group(5)), int(m.group(6))
            if pid not in books['jieshu']:
                errs.append('%s：不在定稿' % pid)
                cur = None
            else:
                r, sidx = books['jieshu'][pid]
                if (r['key'], sidx) != (key, si):
                    errs.append('%s：key/seg 不符（材料 %s/%d，定稿 %s/%d）' % (pid, key, si, r['key'], sidx))
                cur = (pid, key, si, nl, nt, None)
            got_l, got_t = [], []
            continue
        m = re.match(r'^    L(\d+)：(.*)$', line)
        if m and cur:
            n = int(m.group(1))
            if n != len(got_l) + 1:
                errs.append('%s：L# 不連號（期望 L%d，得 L%d）' % (cur[0], len(got_l) + 1, n))
            got_l.append(m.group(2))
            continue
        m = re.match(r'^    T(\d+)：(.*)$', line)
        if m and cur:
            n = int(m.group(1))
            if n != len(got_t) + 1:
                errs.append('%s：T# 不連號（期望 T%d，得 T%d）' % (cur[0], len(got_t) + 1, n))
            got_t.append(m.group(2))
            continue
        if line.startswith('#### ') or line.startswith('回覆提示：'):
            flush()
            cur = None
    flush()

    print('稽核：%d 案、%d pair、%d 行原文／白話逐字比對；錯誤 %d' %
          (len(cases), checked_pairs, checked_lines, len(errs)))
    for e in errs[:20]:
        print('  ERR', e)
    if errs:
        raise SystemExit('材料稽核未通過')
    print('材料稽核通過：ID 唯一、定稿逐字還原、HTML 單頁命中、行號連號、無節錄')


if __name__ == '__main__':
    main()
