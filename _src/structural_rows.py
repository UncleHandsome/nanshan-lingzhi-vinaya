# -*- coding: utf-8 -*-
"""共用「非正文結構行」索引載入器：`定稿/_結構行/<book>.json`（agent-5 sidecar）。

本模組只讀 sidecar；只有 `check_fresh()` 會再讀 `定稿/*.jsonl` 算 SHA。
**不寫任何檔案、不改定稿、不重建網站。**

資料格式（`_src/mark_structural.py` 產物）
----------------------------------------
`定稿/_結構行/<book_id>.json` 內 `rows[] = {key, seg|null, kind, evidence, note}`：
  * `seg=null`：整 row 就是結構行（卷題／篇題／目次／底本／作者／篇頭…）。
  * `seg=i`   ：該 row 的第 i 段（0 起算）是結構行，其餘段仍是正文。

「結構行」判定
--------------
  * 六類＋科文（卷題／篇題／目次／底本／作者／篇頭／科文）→ 結構行。
  * `其它`：**混行**（note 以「混行」開頭，行內夾帶結構片段、其餘仍是正文）
    → **不算**結構行（不可整行排除，否則會漏掉正文）；其餘 `其它`
    （凡例／校注／異體字表等）→ 算結構行（非正文、不譯）。
  * 沒有索引檔、索引壞掉、查不到 key → 一律回傳 False，不報錯。

API
---
    load_index(book)                -> Index（缺檔時 exists=False，不丟例外）
    is_structural(book, key, seg=None) -> bool
    structural_reason(book, key, seg=None) -> str（非結構行回空字串）
    entry(book, key, seg=None)      -> Entry | None（原始標記，含混行）
    kind(book, key, seg=None)       -> str（卷題…／其它／''）
    is_mixed(book, key, seg=None)   -> bool（其它／混行）
    stats(book)                     -> dict（每書統計）
    check_fresh(book=None)          -> list[dict]（sidecar SHA 是否等於現行定稿）

`seg=None` 只查「整列結構行」；給 `seg=i` 時先查整列、再查該段。
因此：
  * 檢查 row 級欄位（如 row.translation）請用 `is_structural(book, key)`；
  * 檢查 segments[i] 欄位請用 `is_structural(book, key, i)`。

CLI（全部只讀）
---------------
    python -X utf8 _src/structural_rows.py --stats
    python -X utf8 _src/structural_rows.py --stats --json
    python -X utf8 _src/structural_rows.py --check
    python -X utf8 _src/structural_rows.py --book 資持記 --key 6261
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import sys
from dataclasses import dataclass, field

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FINAL_DIR = os.path.join(ROOT, '定稿')
INDEX_DIR = os.path.join(FINAL_DIR, '_結構行')

BOOKS = [
    ('xingshichao', '行事鈔'),
    ('zhichi', '資持記'),
    ('yeshu', '業疏'),
    ('jieshu', '戒疏'),
    ('nicao', '尼鈔'),
    ('yichao', '義鈔'),
]
BOOK_NAME = dict(BOOKS)
BOOK_ID_BY_NAME = {name: bid for bid, name in BOOKS}

KINDS = ('卷題', '篇題', '目次', '底本', '作者', '篇頭', '科文', '其它')
PURE_KINDS = frozenset(('卷題', '篇題', '目次', '底本', '作者', '篇頭', '科文'))
MIXED_PREFIX = '混行'


# ------------------------------------------------------------------ 書名解析
def resolve_book(book):
    """書名／book_id → (book_id, 中文書名)；不認識回 (None, str(book))。"""
    if book is None:
        return None, ''
    s = str(book).strip()
    if s in BOOK_NAME:
        return s, BOOK_NAME[s]
    if s in BOOK_ID_BY_NAME:
        return BOOK_ID_BY_NAME[s], s
    return None, s


# ------------------------------------------------------------------ Entry
@dataclass(frozen=True)
class Entry:
    """sidecar 的一筆標記；`structural`／`mixed` 為本模組的語意換算。"""

    key: str
    seg: int  # 只在 seg 級標記出現；整列標記為 None
    kind: str
    evidence: str = ''
    note: str = ''

    @property
    def mixed(self):
        """其它／混行：行內夾帶結構片段，其餘仍是正文，不可整行排除。"""
        return self.kind == '其它' and (self.note or '').startswith(MIXED_PREFIX)

    @property
    def structural(self):
        """是否可視為「不要求白話、不計缺譯」的非正文結構行。"""
        if self.kind in PURE_KINDS:
            return True
        if self.kind == '其它':
            return not self.mixed
        return False

    def reason(self):
        if not self.structural:
            return ''
        note = (self.note or '').strip()
        if note:
            return '%s：%s' % (self.kind, note)
        return self.kind


def _as_seg(value):
    if value is None or value == '':
        return None
    try:
        n = int(value)
    except (TypeError, ValueError):
        return None
    return n if n >= 0 else None


# ------------------------------------------------------------------ Index
class Index:
    """單書結構行索引。缺檔／壞檔時 `exists=False`，查詢一律回 None/False。"""

    def __init__(self, book):
        self.requested = book
        self.book_id, self.book_name = resolve_book(book)
        self.path = ''
        self.exists = False
        self.error = ''
        self.entries = []
        self.whole = {}          # key -> Entry（seg=None）
        self.by_seg = {}         # (key, seg) -> Entry
        self.by_key = {}         # key -> [Entry]（整列＋各段）
        self.meta = {}
        if self.book_id is None:
            self.error = '未知書名：%r' % (book,)
            return
        self.path = os.path.join(INDEX_DIR, self.book_id + '.json')
        if not os.path.isfile(self.path):
            self.error = '缺索引：%s' % os.path.relpath(self.path, ROOT)
            return
        try:
            with io.open(self.path, encoding='utf-8') as f:
                obj = json.load(f)
        except (OSError, ValueError) as exc:
            self.error = '索引讀取失敗：%s（%s）' % (
                os.path.relpath(self.path, ROOT), exc)
            return
        if not isinstance(obj, dict):
            self.error = '索引格式不符（非 JSON object）：%s' % os.path.relpath(
                self.path, ROOT)
            return
        rows = obj.get('rows')
        if not isinstance(rows, list):
            self.error = '索引缺 rows[]：%s' % os.path.relpath(self.path, ROOT)
            return
        self.meta = dict(obj)
        for rec in rows:
            if not isinstance(rec, dict) or rec.get('key') is None:
                continue
            kind = str(rec.get('kind') or '').strip()
            if not kind:
                continue
            e = Entry(
                key=str(rec['key']),
                seg=_as_seg(rec.get('seg')),
                kind=kind,
                evidence=rec.get('evidence') or '',
                note=rec.get('note') or '',
            )
            self.entries.append(e)
            self.by_key.setdefault(e.key, []).append(e)
            if e.seg is None:
                self.whole[e.key] = e
            else:
                self.by_seg[(e.key, e.seg)] = e
        self.exists = True

    # ---- 查詢
    def lookup(self, key, seg=None):
        """整列優先；給 seg 時再查段級。查不到回 None。"""
        k = str(key)
        if seg is None:
            return self.whole.get(k)
        e = self.whole.get(k)
        if e is not None:
            return e
        n = _as_seg(seg)
        if n is None:
            return None
        return self.by_seg.get((k, n))

    def row_entries(self, key):
        return list(self.by_key.get(str(key), []))

    def is_whole(self, key):
        return str(key) in self.whole

    # ---- 統計
    def _stats(self):
        if getattr(self, '_stats_cache', None) is not None:
            return self._stats_cache
        by_kind = {k: 0 for k in KINDS}
        for e in self.entries:
            by_kind[e.kind] = by_kind.get(e.kind, 0) + 1
        struct_entries = [e for e in self.entries if e.structural]
        mixed_entries = [e for e in self.entries if e.mixed]
        struct_rows = {e.key for e in struct_entries}
        mixed_rows = {e.key for e in mixed_entries}
        st = {
            'book': self.book_name,
            'book_id': self.book_id,
            'exists': self.exists,
            'error': self.error,
            'path': (os.path.relpath(self.path, ROOT).replace(os.sep, '/')
                     if self.path else ''),
            'entries': len(self.entries),
            'whole_rows': len(self.whole),
            'seg_marks': len(self.by_seg),
            'structural_entries': len(struct_entries),
            'structural_rows': len(struct_rows),
            'whole_structural_rows': len({e.key for e in self.whole.values()
                                          if e.structural}),
            'seg_structural_marks': len({(e.key, e.seg) for e in self.by_seg.values()
                                         if e.structural}),
            'mixed_entries': len(mixed_entries),
            'mixed_rows': len(mixed_rows),
            'by_kind': by_kind,
            'source': self.meta.get('source') or '',
            'source_sha256': self.meta.get('source_sha256') or '',
            'rules_version': self.meta.get('rules_version'),
            'generated_by': self.meta.get('generated_by') or '',
        }
        self._stats_cache = st
        return st

    def stats(self):
        return dict(self._stats())

    def structural_rows(self):
        return {e.key for e in self.entries if e.structural}

    def structural_entries(self):
        return [e for e in self.entries if e.structural]

    # ---- 新鮮度（sidecar 記錄的 source SHA vs 現行定稿）
    def source_path(self):
        src = self.meta.get('source') or ''
        if not src:
            return ''
        return src if os.path.isabs(src) else os.path.join(ROOT, src)

    def source_sha256(self):
        """現行定稿 SHA256；讀不到回 None（不快取，定稿可能被其他流程改動）。"""
        p = self.source_path()
        if not p or not os.path.isfile(p):
            return None
        h = hashlib.sha256()
        try:
            with io.open(p, 'rb') as f:
                for chunk in iter(lambda: f.read(1 << 20), b''):
                    h.update(chunk)
        except OSError:
            return None
        return h.hexdigest()

    def fresh(self):
        """True／False；沒有 sidecar 或沒有 SHA 紀錄時回 None。"""
        if not self.exists:
            return None
        recorded = self.meta.get('source_sha256') or ''
        if not recorded:
            return None
        now = self.source_sha256()
        if now is None:
            return None
        return now == recorded


# ------------------------------------------------------------------ 快取與 API
_CACHE = {}


def clear_cache():
    _CACHE.clear()


def load_index(book, refresh=False):
    """載入（並快取）一本書的 sidecar。缺檔／壞檔回傳 exists=False 的 Index，不報錯。"""
    if isinstance(book, Index):
        return book
    idx = None
    if not refresh:
        try:
            idx = _CACHE.get(str(book))
        except Exception:  # pragma: no cover - 極端輸入（不可 hash）
            idx = None
    if idx is None:
        idx = Index(book)
        try:
            _CACHE[str(book)] = idx
        except Exception:  # pragma: no cover
            pass
    return idx


def entry(book, key, seg=None):
    """回傳原始標記 Entry（含混行）；查不到回 None。"""
    return load_index(book).lookup(key, seg)


def is_structural(book, key, seg=None):
    """是否為「不要求白話、不計缺譯」的結構行。

    seg=None 只認整列結構行；seg=i 時整列或該段任一標記皆算。
    缺索引／查不到 → False（不報錯）。
    """
    e = load_index(book).lookup(key, seg)
    return bool(e and e.structural)


def structural_reason(book, key, seg=None):
    """結構行理由（kind＋note）；非結構行或查不到回空字串。"""
    e = load_index(book).lookup(key, seg)
    if not e or not e.structural:
        return ''
    return e.reason()


def kind(book, key, seg=None):
    e = load_index(book).lookup(key, seg)
    return e.kind if e else ''


def is_mixed(book, key, seg=None):
    """是否為「其它／混行」（含正文，不可整行排除）。"""
    e = load_index(book).lookup(key, seg)
    return bool(e and e.mixed)


def stats(book):
    return load_index(book).stats()


def check_fresh(book=None):
    """檢查 sidecar 的 source_sha256 是否等於現行定稿（只讀）。"""
    books = [book] if book else [bid for bid, _ in BOOKS]
    out = []
    for b in books:
        idx = load_index(b)
        rec = {
            'book': idx.book_name or str(b),
            'book_id': idx.book_id or '',
            'exists': idx.exists,
            'path': idx.stats().get('path', ''),
            'recorded_sha256': idx.meta.get('source_sha256') or '',
            'fresh': idx.fresh(),
            'error': idx.error,
        }
        now = idx.source_sha256() if idx.exists else None
        rec['current_sha256'] = now or ''
        out.append(rec)
    return out


# ------------------------------------------------------------------ CLI
def _fmt_book_row(st):
    by = st['by_kind']
    return '%-10s %6d %5d %4d %5d %4d | %s | %s' % (
        st['book'] or (st['book_id'] or '?'),
        st['entries'], st['whole_rows'], st['seg_marks'],
        st['structural_rows'], st['mixed_rows'],
        ' '.join('%s %d' % (k, by.get(k, 0)) for k in KINDS),
        'OK' if st['exists'] else 'MISSING',
    )


def cmd_stats(books, as_json=False):
    out = [stats(b) for b in books]
    if as_json:
        print(json.dumps(out, ensure_ascii=False, indent=1))
        return 0
    print('書          entries 整列 段級 結構列 混行 | 卷題 篇題 目次 底本 作者 篇頭 科文 其它 | 索引')
    for st in out:
        print(_fmt_book_row(st))
    tot = {
        'entries': sum(s['entries'] for s in out),
        'structural_rows': sum(s['structural_rows'] for s in out),
        'seg_marks': sum(s['seg_marks'] for s in out),
        'mixed_rows': sum(s['mixed_rows'] for s in out),
    }
    print('合計：entries %d、結構行 %d 列、段級標記 %d、混行 %d 列'
          % (tot['entries'], tot['structural_rows'], tot['seg_marks'],
             tot['mixed_rows']))
    missing = [s['book_id'] or s['book'] for s in out if not s['exists']]
    if missing:
        print('缺索引（is_structural 一律回 False）：%s' % '、'.join(missing))
    return 0


def cmd_check(books):
    recs = check_fresh(books[0]) if len(books) == 1 else check_fresh()
    bad = 0
    for r in recs:
        if not r['exists']:
            print('[check] %-8s 缺索引（%s）' % (r['book'], r['error']))
            bad += 1
            continue
        state = {True: 'FRESH', False: 'STALE', None: 'UNKNOWN'}[r['fresh']]
        print('[check] %-8s %-7s recorded=%s current=%s  %s'
              % (r['book'], state,
                 (r['recorded_sha256'] or '-')[:16],
                 (r['current_sha256'] or '-')[:16],
                 r['path']))
        if r['fresh'] is False:
            bad += 1
    return 0 if not bad else 1


def cmd_key(book, keys):
    if not keys:
        keys = ['']
    for k in keys:
        idx = load_index(book)
        e = idx.lookup(k, None)
        if e is None:
            print('%s：不是整列結構行（或查無 key）' % k)
            for sub in idx.row_entries(k):
                print('  seg=%s kind=%s structural=%s note=%s'
                      % (sub.seg, sub.kind, sub.structural, sub.note))
            continue
        print('key=%s seg=%s kind=%s structural=%s mixed=%s'
              % (e.key, e.seg, e.kind, e.structural, e.mixed))
        print('  reason=%s' % structural_reason(book, k))
        print('  evidence=%s' % e.evidence)
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(
        description='讀 定稿/_結構行 sidecar（只讀；結構行判定共用 API）')
    ap.add_argument('--book', default='', help='書名或 book_id（預設六書）')
    ap.add_argument('--key', default='', help='查詢單一 key（可逗號分隔）')
    ap.add_argument('--stats', action='store_true', help='印六書統計（預設動作）')
    ap.add_argument('--check', action='store_true', help='檢查 sidecar 是否仍等於現行定稿 SHA')
    ap.add_argument('--json', action='store_true', help='--stats 以 JSON 輸出')
    args = ap.parse_args(argv)

    if args.book:
        bid, name = resolve_book(args.book)
        if bid is None:
            print('未知書名／book_id：%s（可用：%s）'
                  % (args.book, '、'.join('%s=%s' % (i, n) for i, n in BOOKS)))
            return 2
        books = [bid]
    else:
        books = [bid for bid, _ in BOOKS]

    if args.check:
        return cmd_check(books)
    if args.key:
        return cmd_key(books[0], [x.strip() for x in args.key.split(',') if x.strip()])
    return cmd_stats(books, as_json=args.json)


if __name__ == '__main__':
    raise SystemExit(main())
