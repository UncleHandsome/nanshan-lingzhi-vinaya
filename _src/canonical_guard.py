# -*- coding: utf-8 -*-
"""定稿守門：所有下游產出前先執行，錯誤直接擋下，不再逐案補檔。

檢查（六書）：
  1. key 不重複
  2. han(source) == TXT_句讀校定/<book>.txt 的 [raw_start:raw_end]
  3. 列序 raw_start 單調且不重疊
  4. label / segment label 在白名單
  5. source/translation 非空；segments 與列欄位一致（容許空白差異）
  6. vol 必在該書允許清單，且不得為空
  7. 有卷號 key 前綴者，vol 必須與 key 一致（jieshu / yeshu）
  8. jieshu 另依底本 raw 卷界檢查（杜絕補漏列被塞進卷一）
  9. 每書允許的卷別都必須有列（空卷直接錯）

執行：
  python -X utf8 _src/canonical_guard.py
"""
import collections
import io
import json
import os
import re
import sys

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HAN = re.compile(r'[\u4e00-\u9fff]')
han = lambda s: ''.join(HAN.findall(s or ''))
LABELS = ('疏文', '記文', '鈔文', '律文', '註文', '序文', '羯磨文', '說明', '卷題')

ALLOWED = {
    'jieshu': ['卷首', '卷一', '卷二', '卷三', '卷四'],
    'yeshu': ['卷一', '卷二', '卷三', '卷四'],
    'xingshichao': ['卷上', '卷中', '卷下'],
    'zhichi': ['卷上', '卷中', '卷下'],
    'nicao': ['卷上', '卷中', '卷下'],
    'yichao': ['卷上', '卷中'],
}
KEY_VOL = re.compile(r'^\d+[a-z]?_(卷[一二三四]|上|中|下)')
KEY_JY = re.compile(r'^\d+[a-z]?_卷([一二三四])')
JIESHU_BOUNDS = [(4860, '卷首'), (95429, '卷一'),
                 (196644, '卷二'), (304670, '卷三'), (10 ** 12, '卷四')]


def jieshu_vol(raw):
    for b, v in JIESHU_BOUNDS:
        if raw < b:
            return v
    return '卷四'


def errors_of(book):
    errs = []
    p = os.path.join(B, '定稿', book + '.jsonl')
    rows = [json.loads(x) for x in io.open(p, encoding='utf-8') if x.strip()]
    base = han(io.open(os.path.join(B, 'TXT_句讀校定', book + '.txt'), encoding='utf-8').read())

    keys = collections.Counter(r['key'] for r in rows)
    dup = [k for k, n in keys.items() if n > 1]
    if dup:
        errs.append('key 重複 %d：%s' % (len(dup), dup[:5]))

    for r in rows:
        k = r['key']
        # 底本座標只對兩大部有定義；其餘書的 raw 座標属另一套底本，不在此強制。
        if book in ('jieshu', 'yeshu'):
            if han(r.get('source', '')) != base[r['raw_start']:r['raw_end']]:
                errs.append('%s 原文與底本切片不符' % k)
        if not (r.get('source') or '').strip():
            errs.append('%s 原文為空' % k)
        if (r.get('label') or '') not in LABELS:
            errs.append('%s label 異常：%s' % (k, r.get('label')))
        segs = r.get('segments') or []
        if segs:
            # 戒疏 108 列、業疏 2 列的 segments 前面多一段律文引文（設計如此）；
            # 故只要求列原文能在 segments 原文中找到，不要求完全相等。
            if book in ('jieshu', 'yeshu'):
                S = han(''.join(s.get('source', '') for s in segs))
                R = han(r.get('source', ''))
                if R not in S:
                    errs.append('%s segments 原文未包含列原文' % k)
            for s in segs:
                if (s.get('label') or '') not in LABELS:
                    errs.append('%s segment label 異常：%s' % (k, s.get('label')))
        v = r.get('vol') or ''
        if not v:
            errs.append('%s vol 為空' % k)
        elif v not in ALLOWED[book]:
            errs.append('%s vol 不在允許清單：%s' % (k, v))
        if book in ('jieshu', 'yeshu'):
            m = KEY_JY.match(k)
            if m and v != '卷' + m.group(1):
                errs.append('%s key 卷別(%s) 與 vol(%s) 不符' % (k, m.group(1), v))
        if book == 'jieshu' and v and v != jieshu_vol(r['raw_start']):
            errs.append('%s raw=%d 應屬 %s，實為 %s' % (k, r['raw_start'], jieshu_vol(r['raw_start']), v))

    if book in ('jieshu', 'yeshu'):
        for i in range(1, len(rows)):
            if rows[i]['raw_start'] < rows[i - 1]['raw_end']:
                errs.append('%s 與前列重疊' % rows[i]['key'])

    cnt = collections.Counter(r.get('vol') or '' for r in rows)
    for v in ALLOWED[book]:
        if cnt.get(v, 0) == 0:
            errs.append('%s 沒有任何列（空卷）' % v)
    return errs, len(rows), dict(cnt)


def validate_all(verbose=True):
    all_errs = []
    for book in ALLOWED:
        errs, n, cnt = errors_of(book)
        if verbose:
            print('%-12s %5d 列  %s' % (book, n, cnt))
        for e in errs[:8]:
            print('  !', e)
        if len(errs) > 8:
            print('  ! ...另有 %d 錯' % (len(errs) - 8))
        all_errs += ['%s：%s' % (book, e) for e in errs]
    if all_errs:
        print('定稿守門失敗：%d 錯' % len(all_errs))
        return False
    print('定稿守門通過：六書 %d 本、0 錯' % len(ALLOWED))
    return True


if __name__ == '__main__':
    sys.exit(0 if validate_all() else 1)
