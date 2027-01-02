# -*- coding: utf-8 -*-
"""單一區塊抽取器：`定稿/*.jsonl` 的 row → Block 清單。

本模組只做「抽段＋清理＋結構猜測」，**不寫檔、不改資料、不重建網站**。
既有 generator（render_canonical_cb.py / render_zhichi.py / site_hebian2.py …）
仍各自實作分段邏輯；本模組先提供統一 API 與驗證，之後要接線再逐支替換。

六書對應（定稿主檔）
--------------------
xingshichao 行事鈔  定稿/xingshichao.jsonl
jieshu      戒疏    定稿/jieshu.jsonl
yeshu       業疏    定稿/yeshu.jsonl
zhichi      資持記  定稿/zhichi.jsonl      （`zhichi_cbeta.jsonl` 是 CBETA 對照檔，不是主檔）
nicao       尼鈔    定稿/nicao.jsonl
yichao      義鈔    定稿/yichao.jsonl

Block 欄位
----------
key             unit key（同一 row 的所有 block 相同）
seg             0 起算的 segments 索引；無 segments 的 row 只有 1 個 block，seg=0
label           段別；白名單：疏文／記文／鈔文／律文／註文／序文／羯磨文
source          清掉段別前綴後的原文（段級 source；無 segments 用 row.source）
display_source  網站原文句讀：有段級 display_source 且含句讀時用它，否則回退 source
translation     清掉「【疏文】」等前綴與 markdown 殘留後的白話（段級為先）
note            補註：段級 note 掛該 block，row 級 note 掛該 row 最後一個 block
structural_guess 結構猜測；'' 表示一般正文（見下方白名單）
anchor_id       穩定 HTML id：u + key 的 ASCII 化 + 段序（與 site_assets.uid 同規則）

段別規則
--------
1. 有 segments → 每段一個 block；無 segments → 整 row 一個 block。
2. label 不在白名單時：單 block 先退回 row.label（若合法），再退回該書預設
   （資持記＝記文，其餘＝疏文）；多段 row 逐段退回路線同上。
3. `【疏文】…` 等段別標記是 metadata：原文只剝字串開頭的前綴；白話則剝除
   任何位置的段別標記（資料中有 1101 處是 row 級白話串接各段時外洩的）。
4. 段級 source 不改內文；白話才清 markdown：程式圍欄、`> ` 引註標記、
   行首 `* `／`- ` 項目符號、反引號、`**` 粗體標記、3 個以上連續換行壓成 1 空行。
5. row 級 note 與段級 note 同時存在時，兩者都掛在最後一個 block（段級在前）。

結構猜測（structural_guess）
----------------------------
* 若 `定稿/_結構行/`（agent-5 的 `mark_structural.py` 產物）存在，**優先採用**：
  `<book>.json` 內 `rows[] = {key, seg|null, kind, evidence, note}`；
  kind 白名單同六類。kind 為「科文／其它」（科判行、混行）時，
  structural_guess 留空，且**不再退回**內建樣式（外部判斷優先）。
* 索引未列出的 row 才用內建簡單樣式，優先序：目次 → 篇題／篇頭 → 卷題 →
  底本 → 作者 →（戒疏）戒本八篇開篇＝篇頭。
* 卷題／篇題不要求整段都是標題；標題後仍接正文者標「篇頭」（generator 需
  自行切出標題）。同一 row 內多段時，逐 block 依其 source 判斷。
* `check_structure_index_fresh()` 可檢查索引的 source_sha256 是否仍等於現行定稿。

CLI
---
python -X utf8 _src/extract_blocks.py --book yeshu --key 21b_卷四之四_0042
python -X utf8 _src/extract_blocks.py --stats
python -X utf8 _src/extract_blocks.py --stats --book zhichi --json
"""
from __future__ import annotations

import argparse
import collections
import dataclasses
import glob
import hashlib
import io
import json
import os
import re
import sys
from dataclasses import dataclass

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FINAL_DIR = os.path.join(ROOT, '定稿')

BOOKS = collections.OrderedDict([
    ('xingshichao', '行事鈔'),
    ('jieshu', '戒疏'),
    ('yeshu', '業疏'),
    ('zhichi', '資持記'),
    ('nicao', '尼鈔'),
    ('yichao', '義鈔'),
])
BOOK_ID_BY_NAME = {v: k for k, v in BOOKS.items()}
DEFAULT_LABEL = {'zhichi': '記文'}
DEFAULT_LABEL_FALLBACK = '疏文'

LABELS = ('疏文', '記文', '鈔文', '律文', '註文', '序文', '羯磨文')
LABEL_SET = frozenset(LABELS)

STRUCTURAL_CATEGORIES = ('卷題', '篇題', '目次', '底本', '作者', '篇頭')
# agent-5 `定稿/_結構行` 另有「科文／其它」兩類（科判行、混行等），
# 不屬本模組六類；遇到時 structural_guess 留空並**不再退回內建樣式**（外部優先）。
_EXTERNAL_OTHER = '__外部非六類__'

# 漢字範圍：與 align_punct_4books.py 相同（Ext A、統一字、相容字、Ext B–H、相容補充）
HAN = re.compile(
    r'[\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff'
    r'\U00020000-\U0002a6df\U0002a700-\U0002b73f\U0002b740-\U0002b81f'
    r'\U0002b820-\U0002ceaf\U0002ceb0-\U0002ebef\U0002ebf0-\U0002ee5f'
    r'\U00030000-\U0003134f\U00031350-\U000323af\U0002f800-\U0002fa1f]'
)
PUNCT = re.compile(r'[，。；：！？、]')

# 段別前綴（只剝字串開頭，可連續）
_SEG_LABEL_PREFIX = re.compile(
    r'^(?:[ \t\u3000]*(?:【(?:疏文|記文|鈔文|律文|註文|序文|羯磨文)】)+[ \t\u3000]*)+')
# 段別標記（白話內任何位置出現都算 metadata；資料中有 1101 處是 row 級白話
# 直接串接各段時外洩進來的，不是內文，一律剝除）
_SEG_LABEL_ANY = re.compile(r'【(?:疏文|記文|鈔文|律文|註文|序文|羯磨文)】')
# 同上，但連標記後面的空白一起剝（row 級欄位串接時留下的換行）
_SEG_LABEL_LOOSE = re.compile(r'【(?:疏文|記文|鈔文|律文|註文|序文|羯磨文)】[ \t\u3000]*\n*')
# markdown 殘留（只用在白話，不動原文）
_MD_FENCE = re.compile(r'(?m)^[ \t]*```[^\n]*$')
_MD_QUOTE = re.compile(r'(?m)^[ \t]*>[ \t]?')
_MD_BULLET = re.compile(r'(?m)^[ \t]*[*+\-][ \t]+')
_MD_BOLD = re.compile(r'\*\*(.+?)\*\*', re.S)
_MANY_BLANK = re.compile(r'\n{3,}')

# row 重建（測試用）可接受的串接符號；先試完全相等，再退化比對
SOURCE_JOIN_SEPS = ('', '\n\n\n\n', '\n', '\n\n', '\n\n\n', '\u3000', '\u3000\u3000', '\r\n')
TRANS_JOIN_SEPS = ('', '\n\n', '\n', '\n\n\n', '\n\n\n\n')

# ─────────────────────────────────────────────────────────────── 結構樣式
_TITLE = r'[\u4e00-\u9fff]{2,10}'
_CN_NUM = r'[一二三四五六七八九十]+'
_TOC_HEAD = re.compile(r'^【(?:目錄|條目|凡例)】')
_TOC_WORD = re.compile(r'^(?:目錄|條目|篇目|凡例)$')
_TOC_TAIL = re.compile(r'(?:目錄|條目|篇目|凡例)$')
_TOC_MULTI = re.compile(r'篇第' + _CN_NUM)
_VOL = re.compile(
    r'^[【\[]?[ \u3000]*'
    r'(?:四分律|疏四分律)[^。\n]{0,50}?'
    r'(?:卷[上中下一二三四](?:之[上中下一二三四])?|卷第[一二三四])')
_VOL_BRACKET = re.compile(r'【四分律[^】]{0,42}卷[^】]{0,6}】')
# 書名嵌在行首附近（如 `No. 724-A 四分律比丘尼鈔卷上`、資持記 `…資持記上二6 釋…`）
_VOL_EMBED = re.compile(
    r'(?:四分律[^。\n]{0,40}卷[上中下一二三四](?:之[上中下一二三四])?)')
_ZHICHI_VOL = re.compile(r'^四分律行事鈔資持記[上中下一二三四]{1,4}')
_ZHICHI_HEAD_ANY = re.compile(r'\d{1,2}\s*釋[\u4e00-\u9fff]{1,10}篇\s*[（(]')
_DIBEN = re.compile(r'^(?:底本[:：]?|No\.\s*\d+)')
_AUTHOR_HEAD = re.compile(r'^南山(?:三大部|五大部)')
_AUTHOR_LINE = re.compile(
    r'(?:^|\n)[ \u3000]*(?:[^\n。]{0,24}?)'
    r'(?:沙門[釋]?[ \u3000]*[\u4e00-\u9fff]{1,8}[ \u3000]*'
    r'(?:撰|述|記|撰述)|沙門[^\n。]{0,12}(?:撰|述))')
_PIAN = {
    # 行事鈔：`1 標宗顯德篇(上一)`（純標題）或 `14 隨戒釋相篇(中一-三)`
    'xingshichao': re.compile(
        r'^[ \u3000]*\d{1,2}[ \u3000]+' + _TITLE + r'篇'
        r'(?:[ \u3000]*[（(][^\n）)]{1,16}[）)])?[。．]?'),
    # 業疏：`諸界結解篇第二`
    'yeshu': re.compile(
        r'^(?:【[疏記]】)?[ \u3000]*' + _TITLE + r'篇第' + _CN_NUM + r'[。．]?'),
    # 尼鈔：`○勸學篇第一`
    'nicao': re.compile(
        r'^(?:[○◎◯【]?[ \u3000]*)' + _TITLE + r'篇第' + _CN_NUM + r'[】。．]?'),
    # 資持記：`1 釋標宗篇(上一下)釋標宗篇…`（標題＋篇頭合成一段）
    'zhichi': re.compile(
        r'^[。．\s]*\d{1,2}[ \u3000]+釋[\u4e00-\u9fff]{1,10}篇'
        r'[ \u3000]*[（(][^）)]{1,16}[）)]'),
}
# 義鈔：固定十六門名（短行即門題）
_YICHAO_TITLES = (
    '毗尼大綱', '起戒差別', '十三難', '不學無知', '轉業變根', '破僧大意', '時非時',
    '四波羅夷', '十三僧殘', '二不定', '三十捨墮', '九十單提', '四提舍尼', '眾學',
    '七滅諍', '四諍',
)
_YICHAO_TITLE_SET = frozenset(_YICHAO_TITLES)
# 戒疏：戒本八篇開篇（篇頭；render_canonical_cb.py 也用它切節）
_JIELV_HEAD = re.compile(
    r'諸大德！是(?:四波羅夷法|十三僧伽婆尸沙法|二不定法|三十尼薩耆波逸提法|'
    r'九十波逸提法|四波羅提提舍尼法|眾式叉迦羅尼法|七滅諍法)')
# 行事鈔卷首的目次（30 行「…篇第N」），標題本體在別處（`1 標宗顯德篇(上一)`）
_XS_TOC_LINE = re.compile(r'^' + _TITLE + r'篇第' + _CN_NUM + r'[。．]?$')

# ─────────────────────────────────────────────────────────────── Block


@dataclass(frozen=True)
class Block:
    """單一顯示區塊（一個 pair 一份）。欄位語意見模組 docstring。"""
    key: str
    seg: int
    label: str
    source: str
    display_source: str
    translation: str
    note: str
    structural_guess: str
    anchor_id: str

    def as_dict(self):
        return dataclasses.asdict(self)


# ─────────────────────────────────────────────────────────────── 基本工具


def resolve_book(book):
    """接受 book_id（yeshu）或中文書名（業疏），回傳 book_id。"""
    b = str(book or '').strip()
    if b in BOOKS:
        return b
    if b in BOOK_ID_BY_NAME:
        return BOOK_ID_BY_NAME[b]
    raise KeyError('未知書目 %r（可用：%s）' % (book, '、'.join(BOOKS)))


def book_name(book):
    return BOOKS[resolve_book(book)]


def book_path(book):
    return os.path.join(FINAL_DIR, resolve_book(book) + '.jsonl')


def han_len(text):
    return len(HAN.findall(text or ''))


def han_key(text):
    """只留漢字，用來比對原文是否同一段（忽略標點／空白／異體格式）。"""
    return ''.join(HAN.findall(text or ''))


def _norm_newlines(text):
    return (text or '').replace('\r\n', '\n').replace('\r', '\n')


def strip_seg_labels(text):
    """剝掉字串開頭連續的 `【疏文】`／`【鈔文】` 等段別前綴。"""
    s = _norm_newlines(text)
    while True:
        new = _SEG_LABEL_PREFIX.sub('', s)
        if new == s:
            return s
        s = new


def clean_source(text):
    """原文清理：只剝段別前綴與外圍空白，不改內文。"""
    return strip_seg_labels(text).strip()


def clean_display(text):
    return clean_source(text)


def clean_translation(text):
    """白話清理：段別標記（開頭與內文殘留）＋markdown 殘留。

    * 段別標記 `【疏文】` 等：資料中有 1101 處不是出現在段首，而是 row 級
      白話直接串接各段時留下來的 metadata → 全部剝除。
    * markdown：程式圍欄、`> ` 引註標記、行首 `* `／`- ` 項目符號、反引號、
      `**` 粗體標記；3 個以上連續換行壓成 1 個空行。
    """
    s = strip_seg_labels(text)
    s = _SEG_LABEL_ANY.sub('', s)
    s = _MD_FENCE.sub('', s)
    s = _MD_QUOTE.sub('', s)
    s = _MD_BULLET.sub('', s)
    s = _MD_BOLD.sub(r'\1', s)
    s = s.replace('`', '')
    s = _MANY_BLANK.sub('\n\n', s)
    return s.strip()


def clean_note(text):
    """補註：只正規化換行與外圍空白（補註有自己的「1. 」編號，不當 markdown 清）。"""
    return _norm_newlines(text).strip()


def make_anchor_id(key, seg):
    """與 site_assets.uid('u', key, seg+1 if seg else '') 相同的穩定 id。"""
    s = re.sub(r'[^0-9A-Za-z]+', '-', str(key or '')).strip('-')
    if not s:
        return ''
    return 'u' + s + (('-' + str(seg + 1)) if seg else '')


# ─────────────────────────────────────────────────────────────── 定稿讀取
_BOOK_CACHE = {}


def load_book(book):
    """讀入一本書的全部 row（回傳 list；請勿修改快取內容）。"""
    bid = resolve_book(book)
    if bid not in _BOOK_CACHE:
        path = book_path(bid)
        if not os.path.isfile(path):
            raise FileNotFoundError('找不到定稿：%s' % path)
        rows = [json.loads(x) for x in io.open(path, encoding='utf-8') if x.strip()]
        _BOOK_CACHE[bid] = (rows, {str(r.get('key')): r for r in rows})
    return _BOOK_CACHE[bid][0]


def get_row(book, row_or_key):
    """取得 row：可傳 row dict、key 字串或 key 整數。"""
    bid = resolve_book(book)
    if isinstance(row_or_key, dict):
        rid = row_or_key.get('book_id')
        if rid and str(rid) != bid:
            raise KeyError('row.book_id=%r 與書目 %r 不符' % (rid, bid))
        return row_or_key
    load_book(bid)
    key = str(row_or_key)
    row = _BOOK_CACHE[bid][1].get(key)
    if row is None:
        raise KeyError('%s 找不到 key %r' % (bid, key))
    return row


def iter_rows(book):
    """依定稿檔順序（＝ raw 順序）逐 row 产出。"""
    return iter(load_book(resolve_book(book)))


# ─────────────────────────────────────────────────────────────── 結構索引（agent-5）


def _as_structural(value):
    v = (value or '').strip()
    if not v:
        return ''
    if v in STRUCTURAL_CATEGORIES:
        return v
    if v in ('其它', '其他', '科文', 'mixed', 'other'):
        return _EXTERNAL_OTHER
    alias = {
        'volume': '卷題', 'volume_title': '卷題', '卷题': '卷題',
        'chapter': '篇題', 'chapter_title': '篇題', '篇题': '篇題',
        'toc': '目次', 'catalog': '目次',
        'source_note': '底本', 'edition': '底本', 'basis': '底本',
        'author': '作者', 'attribution': '作者',
        'chapter_head': '篇頭', 'head': '篇頭', '篇头': '篇頭',
    }
    return alias.get(v, '')


def _structure_candidates():
    return [
        os.path.join(FINAL_DIR, '_結構行.jsonl'),
        os.path.join(FINAL_DIR, '_結構行.json'),
        os.path.join(FINAL_DIR, '_結構行'),
    ]


def _flatten_structure_records(obj):
    """把 agent-5 的資料檔攤平成 (record_dict) 清單；容忍 list／dict／jsonl。"""
    if isinstance(obj, list):
        return [x for x in obj if isinstance(x, dict)]
    if isinstance(obj, dict):
        # 形式 A：{"rows": [...]}
        for key in ('rows', 'items', 'data', 'records', 'lines'):
            if isinstance(obj.get(key), list):
                return [x for x in obj[key] if isinstance(x, dict)]
        # 形式 B：整份是 mapping（key → 標籤）
        out = []
        for k, v in obj.items():
            if isinstance(v, dict):
                d = dict(v)
                d.setdefault('_map_key', k)
                out.append(d)
            else:
                out.append({'_map_key': k, '_map_value': v})
        return out
    return []


def _build_index(records):
    """record dict 清單 → lookup dict（外部索引）."""
    index = {}
    for rec in records:
        value = ''
        for f in ('structural_guess', 'structural', 'type', 'kind', 'category',
                  'line_type'):
            if rec.get(f):
                value = _as_structural(rec.get(f))
                break
        if not value:
            value = _as_structural(rec.get('_map_value'))
        if not value:
            continue
        book = rec.get('book') or rec.get('book_id') or rec.get('_book')
        key = rec.get('key')
        seg = _as_seg(rec.get('seg', rec.get('segment', rec.get('idx'))))
        if key is None and rec.get('_map_key') is not None:
            book, key, seg = _parse_map_key(rec.get('_map_key'), book)
        if key is None:
            continue
        bid = _try_resolve(book) if book else None
        entries = []
        if bid:
            # 有書目就只放帶書目的 key，避免不同書的數字 key 互相污染
            if seg is not None:
                entries.append((bid, str(key), seg))
            entries.append((bid, str(key), None))
        else:
            if seg is not None:
                entries.append((str(key), seg))
            entries.append((str(key), None))
        for k in entries:
            index.setdefault(k, value)
    return index


def load_structure_index(path=None):
    """載入 agent-5 的 `定稿/_結構行` 索引。

    支援：
      * `定稿/_結構行.jsonl`（一行一筆 JSON）
      * `定稿/_結構行.json`（list 或 mapping）
      * `定稿/_結構行/` 目錄下的 `*.jsonl` / `*.json`
        （目前 agent-5 產物：`定稿/_結構行/<book>.json`，格式
          `{"book_id": "...", "rows": [{"key", "seg", "kind", "evidence", "note"}]}`；
          seg=null 表示整 row）

    接受的標籤：卷題／篇題／目次／底本／作者／篇頭；另有「科文／其它」
    → 視為「非六類」，structural_guess 留空且不再退回內建樣式。

    回傳 lookup dict；讀不到任何檔案時回傳 {}（不報錯）。
    """
    records = []
    paths = [path] if path else _structure_candidates()
    for p in paths:
        if not p or not os.path.exists(p):
            continue
        if os.path.isdir(p):
            for f in sorted(glob.glob(os.path.join(p, '*.jsonl')) +
                            glob.glob(os.path.join(p, '*.json'))):
                records.extend(_read_structure_file(f))
        else:
            records.extend(_read_structure_file(p))
    return _build_index(records)


def structure_index_meta(path=None):
    """回傳外部結構索引檔的 metadata（供統計／報告確認是否最新）。"""
    paths = [path] if path else _structure_candidates()
    files = []
    for p in paths:
        if not p or not os.path.exists(p):
            continue
        if os.path.isdir(p):
            files.extend(sorted(glob.glob(os.path.join(p, '*.json')) +
                                glob.glob(os.path.join(p, '*.jsonl'))))
        else:
            files.append(p)
    out = []
    for f in files:
        try:
            obj = json.load(io.open(f, encoding='utf-8'))
        except (OSError, ValueError):
            continue
        if not isinstance(obj, dict):
            continue
        out.append({
            'file': os.path.relpath(f, ROOT),
            'book': obj.get('book') or obj.get('book_id'),
            'source': obj.get('source'),
            'source_sha256': obj.get('source_sha256'),
            'generated_by': obj.get('generated_by'),
            'rules_version': obj.get('rules_version'),
            'rows': len(obj.get('rows') or []),
            'stats': obj.get('stats'),
        })
    return out


def _sha256_file(path):
    h = hashlib.sha256()
    with io.open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def check_structure_index_fresh():
    """檢查 `定稿/_結構行` 的 source_sha256 是否仍等於現行定稿（只讀）。"""
    out = []
    for meta in structure_index_meta():
        src = meta.get('source') or ''
        path = src if os.path.isabs(src) else os.path.join(ROOT, src)
        rec = dict(meta)
        if not os.path.isfile(path):
            rec['fresh'] = False
            rec['reason'] = '找不到 source 檔：%s' % (src or '（未記錄）')
        elif not meta.get('source_sha256'):
            rec['fresh'] = False
            rec['reason'] = '索引未記錄 source_sha256'
        else:
            rec['fresh'] = _sha256_file(path) == meta['source_sha256']
            rec['reason'] = '' if rec['fresh'] else '定稿已變動，索引可能過期'
        out.append(rec)
    return out


def _read_structure_file(path):
    """讀一個結構索引檔；回傳 record dict 清單（已補上檔案層級的 book）。"""
    try:
        if path.endswith('.jsonl') or path.endswith('.ndjson'):
            records = []
            for line in io.open(path, encoding='utf-8'):
                line = line.strip()
                if line:
                    records.extend(_flatten_structure_records(json.loads(line)))
            return _attach_file_book(records, None, path)
        obj = json.load(io.open(path, encoding='utf-8'))
        return _attach_file_book(_flatten_structure_records(obj), obj, path)
    except (OSError, ValueError):
        return []


def _attach_file_book(records, obj, path):
    """把檔案層級的 book／book_id（或檔名）補進每一筆 row。"""
    book = None
    if isinstance(obj, dict):
        book = obj.get('book_id') or obj.get('book')
    if not book:
        stem = os.path.splitext(os.path.basename(path))[0]
        book = stem if stem in BOOKS or stem in BOOK_ID_BY_NAME else None
    if not book:
        return records
    out = []
    for rec in records:
        if not (rec.get('book') or rec.get('book_id')):
            rec = dict(rec)
            rec['book'] = book
        out.append(rec)
    return out


def _parse_map_key(map_key, book=None):
    s = str(map_key or '').strip()
    for sep in ('||', '|', '/', '::', '#'):
        if sep in s:
            parts = [x.strip() for x in s.split(sep)]
            if len(parts) >= 3 and parts[-1].isdigit():
                return (book or parts[0]), parts[1], int(parts[-1])
            if len(parts) == 2:
                if parts[-1].isdigit():
                    return (book or parts[0]), parts[1], int(parts[-1])
                return (book or parts[0]), parts[1], None
    return book, s, None


def _as_seg(seg):
    if seg is None or seg == '':
        return None
    try:
        return int(seg)
    except (TypeError, ValueError):
        return None


def _try_resolve(book):
    try:
        return resolve_book(book)
    except KeyError:
        return None


_STRUCT_INDEX = None
_STRUCT_AUTOLOADED = False


def set_structure_index(index, autoload=True):
    """注入外部結構索引（測試或 generator 用）；傳 None 可重置回「自動讀檔」。

    index 可以是 load_structure_index() 的 dict（key 為 tuple），也可以直接傳
    agent-5 格式的 record list／dict，會走同一套攤平與白名單邏輯。
    """
    global _STRUCT_INDEX, _STRUCT_AUTOLOADED
    if index is None:
        _STRUCT_INDEX = None
        _STRUCT_AUTOLOADED = False
        return {}
    if isinstance(index, dict) and all(isinstance(k, tuple) for k in index):
        _STRUCT_INDEX = dict(index)
    else:
        _STRUCT_INDEX = _build_index(_flatten_structure_records(index))
    _STRUCT_AUTOLOADED = True
    return _STRUCT_INDEX


def _structure_lookup(book, key, seg):
    global _STRUCT_INDEX, _STRUCT_AUTOLOADED
    if _STRUCT_INDEX is None or not _STRUCT_AUTOLOADED:
        _STRUCT_INDEX = load_structure_index()
        _STRUCT_AUTOLOADED = True
    if not _STRUCT_INDEX:
        return ''
    k = str(key)
    for cand in ((book, k, seg), (book, k, None), (k, seg), (k, None)):
        if cand in _STRUCT_INDEX:
            return _STRUCT_INDEX[cand]
    return ''


# ─────────────────────────────────────────────────────────────── 結構猜測


def _is_toc(book, text, row):
    t = text.strip()
    if not t:
        return False
    if _TOC_HEAD.match(t):
        return True
    if _TOC_WORD.match(t):
        return True
    if han_len(t) <= 18 and _TOC_TAIL.search(t):
        return True
    if len(_TOC_MULTI.findall(t)) >= 2:
        return True
    # 行事鈔卷首：「標宗顯德篇第一」等 30 行單篇目次（真正篇題是 `1 標宗顯德篇(上一)`）
    if (book == 'xingshichao' and str(row.get('chunk') or '').startswith('卷首')
            and han_len(t) <= 12 and _XS_TOC_LINE.match(t)):
        return True
    return False


def _is_vol(text):
    t = text.strip()
    if not t:
        return False
    if _VOL.match(t) or _VOL_BRACKET.search(t):
        return True
    if _ZHICHI_VOL.match(t):
        return True
    # 書名嵌在行首 20 字內（`No. 724-A 四分律比丘尼鈔卷上`）
    m = _VOL_EMBED.search(t[:20])
    if m:
        return True
    return False


def _is_diben(text):
    return bool(_DIBEN.match(text.strip()))


def _is_author(text):
    t = text.strip()
    if not t:
        return False
    h = han_len(t)
    if _AUTHOR_HEAD.match(t):
        return True
    m = _AUTHOR_LINE.search(t)
    if not m:
        return False
    if h <= 40:
        return True
    # 作者行在開頭、後面再接正文的混合段（`大唐沙門釋道宣…撰\n撰號中…`）
    return m.start() <= 2


def _pian_prefix_match(book, text):
    """回傳篇題 pattern 的 match（只認前綴或行首附近），沒有回 None。"""
    t = text.lstrip('\n')
    if book == 'zhichi':
        # 資持記的篇頭常與上一段尾巴黏在同一 row：`…故引相並。答文，易解。5 釋羯磨篇(上一下)…`
        m = _ZHICHI_HEAD_ANY.search(t[:120])
        return m
    pat = _PIAN.get(book)
    if pat is not None:
        m = pat.match(t)
        if m:
            return m
    if book == 'yeshu':
        m = re.match(r'^釋[\u4e00-\u9fff]{1,8}篇(?=[，。．、\n\u3000：；]|$)', t)
        if m:
            return m
    if book == 'yichao':
        first = t.split('\n', 1)[0].strip()
        if first in _YICHAO_TITLE_SET:
            return re.match(r'^' + re.escape(first), t)
    return None


def guess_structure(book, row, seg, text, display=''):
    """結構猜測（六類之一或 ''）。外部索引優先，其次內建樣式。

    優先序：目次 → 篇題／篇頭 → 卷題 → 底本 → 作者 →（戒疏）律文開篇。
    篇題／篇頭只認標題在段首或前 120 字內；長段含標題者標「篇頭」（generator
    需自行切出標題），短的純標題行標「篇題」。
    """
    bid = resolve_book(book)
    ext = _structure_lookup(bid, row.get('key'), seg)
    if ext == _EXTERNAL_OTHER:
        return ''          # agent-5 判為科文／其它：非六類，不再退回內建樣式
    if ext:
        return ext
    t = (text or '').strip()
    if not t:
        return ''
    h = han_len(t)
    if _is_toc(bid, t, row):
        return '目次'
    m = _pian_prefix_match(bid, t)
    if m:
        before = han_len(t[:m.start()]) if m.start() > 0 else 0
        after = han_len(t[m.end():])
        return '篇頭' if (before + after) >= 4 else '篇題'
    if _is_vol(t) or (display and _is_vol(display)):
        return '卷題'
    if _is_diben(t):
        return '底本'
    if _is_author(t):
        return '作者'
    if bid == 'jieshu' and h <= 60 and _JIELV_HEAD.search(t[:80]):
        return '篇頭'
    return ''


# ─────────────────────────────────────────────────────────────── 抽段


def _pick_label(book, seg, row):
    """段別白名單；不合法時退回 row.label／該書預設，並回報 label 來源。"""
    raw = (seg.get('label') or '').strip()
    if raw in LABEL_SET:
        return raw, 'segment'
    row_label = (row.get('label') or '').strip()
    if row_label in LABEL_SET:
        return row_label, 'row'
    return DEFAULT_LABEL.get(resolve_book(book), DEFAULT_LABEL_FALLBACK), 'default'


def _row_level_display(row):
    return clean_display(row.get('display_source') or '')


def extract_blocks(book, row_or_key):
    """單一入口：定稿 row（或 key）→ list[Block]。"""
    bid = resolve_book(book)
    row = get_row(bid, row_or_key)
    key = str(row.get('key'))
    segs = row.get('segments') or []
    single_row_fallback = not segs
    if single_row_fallback:
        segs = [{
            'label': row.get('label'),
            'source': row.get('source'),
            'translation': row.get('translation'),
            'display_source': row.get('display_source'),
        }]
    row_note = clean_note(row.get('note'))
    blocks = []
    n = len(segs)
    for i, seg in enumerate(segs):
        label, _label_src = _pick_label(bid, seg, row)
        src = clean_source(seg.get('source') or '')
        if not src and single_row_fallback:
            src = clean_source(row.get('source') or '')
        disp = clean_display(seg.get('display_source') or '')
        if not disp and n == 1:
            # 單段 row：段級沒存 display 時，row.display_source 就是這一段的句讀版
            disp = _row_level_display(row)
        # 乾淨的 display_source 即使沒有句讀（如卷題「…卷二下之二」）也不得被
        # 含殘破括號（「】…【疏」）的 source 蓋回；後者只會把轉檔殘跡印上網頁。
        # 另：人工校訂後的 display_source 若與無標點 source 不同（如補卷次「〔中〕」、
        # 拆出卷上尾題），或新增段沒有 source，必須優先採用，否則校訂會被原文蓋掉。
        clean_disp = disp and not ('【' in disp or '】' in disp)
        broken_src = ('【' in src or '】' in src)
        use_disp = bool(disp) and (
            not src or bool(PUNCT.search(disp) or (clean_disp and broken_src))
            or (not PUNCT.search(src) and disp != src))
        display = disp if use_disp else src
        tr = clean_translation(seg.get('translation') or '')
        if not tr and single_row_fallback:
            tr = clean_translation(row.get('translation') or '')
        note_parts = []
        seg_note = clean_note(seg.get('note'))
        if seg_note:
            note_parts.append(seg_note)
        if i == n - 1 and row_note:
            note_parts.append(row_note)
        note = '\n'.join(note_parts)
        blocks.append(Block(
            key=key,
            seg=i,
            label=label,
            source=src,
            display_source=display,
            translation=tr,
            note=note,
            structural_guess=guess_structure(bid, row, i, src, display),
            anchor_id=make_anchor_id(key, i),
        ))
    return blocks


def blocks_json(book, row_or_key):
    return [b.as_dict() for b in extract_blocks(book, row_or_key)]


# ─────────────────────────────────────────────────────────────── row 重建（驗證用）


def _ws_norm(text):
    return re.sub(r'[\s\u3000]+', '', text or '')


def _strip_markdown_chars(text):
    """去掉純 markdown 標記字元；用來判定「差異只在段界 markdown 殘留」。"""
    return re.sub(r'[*+`>`]+', '', text or '')


def _first_diff(a, b, width=18):
    for i, (x, y) in enumerate(zip(a, b)):
        if x != y:
            return '位置 %d：%r ≠ %r' % (
                i, a[max(0, i - width):i + width], b[max(0, i - width):i + width])
    if len(a) != len(b):
        longer, name = (a, '串接') if len(a) > len(b) else (b, 'row')
        return '長度不同（%d vs %d），%s 多出 %r' % (
            len(a), len(b), name, longer[min(len(a), len(b)):][:40])
    return ''


def _join_and_compare(parts, target, seps, allow_boundary=False):
    """回傳 (joined, sep, status, diff)。

    status：exact（用 sep 串接完全相等）／normalized_ws（只差空白換行）／
            boundary_md（只差段界 markdown 標記字元）／han_only（只差標點格式）／
            prefix（一方是另一方前綴）／mismatch。
    """
    for sep in seps:
        cand = sep.join(parts)
        if cand == target:
            return cand, sep, 'exact', ''
    joined = ''.join(parts)
    if _ws_norm(joined) == _ws_norm(target):
        return joined, None, 'normalized_ws', '差異只在空白／換行'
    if allow_boundary and (_ws_norm(_strip_markdown_chars(joined))
                           == _ws_norm(_strip_markdown_chars(target))):
        return joined, None, 'boundary_md', '差異只在段界 markdown 標記'
    if han_key(joined) == han_key(target):
        return joined, None, 'han_only', '標點／格式不同'
    if joined.startswith(target):
        return joined, None, 'prefix', '串接結果比 row 多（row 較短）'
    if target.startswith(joined):
        return joined, None, 'prefix', 'row 比串接結果多（段級缺字／段範圍不足）'
    return joined, None, 'mismatch', _first_diff(joined, target)


def _raw_parts(row):
    """row 的原始分段（未做內容清理，只剝段別標記 metadata）。

    用於驗證抽取器沒有漏段／重複段；段別標記不是內文，所以連 row 級欄位也剝。
    """
    segs = row.get('segments') or []
    if segs:
        src = [s.get('source') or '' for s in segs]
        tr = [s.get('translation') or '' for s in segs]
        disp = [s.get('display_source') or '' for s in segs]
        disp = [d if d else src[i] for i, d in enumerate(disp)]
    else:
        src = [row.get('source') or '']
        tr = [row.get('translation') or '']
        disp = [row.get('display_source') or row.get('source') or '']
    strip = lambda xs: [_SEG_LABEL_LOOSE.sub('', _norm_newlines(x)) for x in xs]
    return strip(src), strip(tr), strip(disp)


def reconstruct_row(book, row_or_key):
    """由 blocks 反推 row 的 source／translation／display_source，並回報比對結果。

    回傳 dict：
      key / blocks
      raw   ：用「未清理的段級資料」串接，對比 row 原始欄位（嚴格，應 100% 吻合；
              例外＝資料本身段級與 row 級內容不一致）
      clean ：用 Block（已清理）串接，對比清理後的 row 欄位（容許段界 markdown／
              空白換行差異，這兩類視為格式差異）
      cleaned：三個欄位清理前後是否不同
    """
    bid = resolve_book(book)
    row = get_row(bid, row_or_key)
    blocks = extract_blocks(bid, row)

    raw_src_parts, raw_tr_parts, raw_disp_parts = _raw_parts(row)
    raw_src_target = _SEG_LABEL_LOOSE.sub('', _norm_newlines(row.get('source') or ''))
    raw_tr_target = _SEG_LABEL_LOOSE.sub(
        '', _norm_newlines(row.get('translation') or ''))
    raw_disp_target = _SEG_LABEL_LOOSE.sub(
        '', _norm_newlines(row.get('display_source') or row.get('source') or ''))
    raw_src, raw_src_sep, raw_src_st, raw_src_diff = _join_and_compare(
        raw_src_parts, raw_src_target, SOURCE_JOIN_SEPS)
    raw_tr, raw_tr_sep, raw_tr_st, raw_tr_diff = _join_and_compare(
        raw_tr_parts, raw_tr_target, TRANS_JOIN_SEPS)
    raw_disp, raw_disp_sep, raw_disp_st, raw_disp_diff = _join_and_compare(
        raw_disp_parts, raw_disp_target, SOURCE_JOIN_SEPS)

    src_clean = clean_source(row.get('source') or '')
    tr_clean = clean_translation(row.get('translation') or '')
    disp_raw = row.get('display_source') or ''
    disp_clean = clean_display(disp_raw) if disp_raw else src_clean

    cl_src, cl_src_sep, cl_src_st, cl_src_diff = _join_and_compare(
        [b.source for b in blocks], src_clean, SOURCE_JOIN_SEPS)
    cl_tr, cl_tr_sep, cl_tr_st, cl_tr_diff = _join_and_compare(
        [b.translation for b in blocks], tr_clean, TRANS_JOIN_SEPS,
        allow_boundary=True)
    cl_disp, cl_disp_sep, cl_disp_st, cl_disp_diff = _join_and_compare(
        [b.display_source for b in blocks], disp_clean, SOURCE_JOIN_SEPS,
        allow_boundary=True)

    src_changed = (row.get('source') or '') != src_clean
    tr_changed = (row.get('translation') or '') != tr_clean
    disp_changed = (disp_raw or '') != disp_clean
    return {
        'key': str(row.get('key')),
        'blocks': len(blocks),
        'raw': {
            'source': {'text': raw_src, 'sep': raw_src_sep, 'status': raw_src_st,
                       'diff': raw_src_diff},
            'translation': {'text': raw_tr, 'sep': raw_tr_sep, 'status': raw_tr_st,
                            'diff': raw_tr_diff},
            'display_source': {'text': raw_disp, 'sep': raw_disp_sep,
                               'status': raw_disp_st, 'diff': raw_disp_diff},
        },
        'clean': {
            'source': {'text': cl_src, 'sep': cl_src_sep, 'status': cl_src_st,
                       'diff': cl_src_diff, 'target_len': len(src_clean)},
            'translation': {'text': cl_tr, 'sep': cl_tr_sep, 'status': cl_tr_st,
                            'diff': cl_tr_diff, 'target_len': len(tr_clean)},
            'display_source': {'text': cl_disp, 'sep': cl_disp_sep,
                               'status': cl_disp_st, 'diff': cl_disp_diff,
                               'target_len': len(disp_clean)},
        },
        'cleaned': {'source': src_changed, 'translation': tr_changed,
                    'display_source': disp_changed},
    }


# ─────────────────────────────────────────────────────────────── 統計


def book_stats(book, with_join=True):
    """單書統計：block 數、段別、結構、註、清理、row 重建吻合率。"""
    bid = resolve_book(book)
    rows = load_book(bid)
    st = {
        'book': bid,
        'name': BOOKS[bid],
        'rows': len(rows),
        'units_with_segments': 0,
        'units_without_segments': 0,
        'blocks': 0,
        'labels': collections.Counter(),
        'label_fallback': 0,
        'structural': collections.Counter(),
        'blocks_with_note': 0,
        'blocks_with_seg_note': 0,
        'blocks_empty_source': 0,
        'blocks_empty_translation': 0,
        'empty_translation_keys': [],
        'display_without_punct': 0,
        'clean_changed': collections.Counter(),
        'join': {
            'raw_source': collections.Counter(),
            'raw_translation': collections.Counter(),
            'raw_display_source': collections.Counter(),
            'source': collections.Counter(),
            'translation': collections.Counter(),
            'display_source': collections.Counter(),
        },
        'join_seps': {'raw_source': collections.Counter(),
                      'raw_translation': collections.Counter(),
                      'source': collections.Counter(),
                      'translation': collections.Counter()},
        'join_mismatch': {'source': [], 'translation': [],
                          'display_source': []},
    }
    for row in rows:
        segs = row.get('segments') or []
        if segs:
            st['units_with_segments'] += 1
        else:
            st['units_without_segments'] += 1
        blocks = extract_blocks(bid, row)
        st['blocks'] += len(blocks)
        for b in blocks:
            st['labels'][b.label] += 1
            if b.structural_guess:
                st['structural'][b.structural_guess] += 1
            if b.note:
                st['blocks_with_note'] += 1
            if not b.source.strip():
                st['blocks_empty_source'] += 1
            if not b.translation.strip():
                st['blocks_empty_translation'] += 1
                if len(st['empty_translation_keys']) < 40:
                    st['empty_translation_keys'].append('%s#%d' % (b.key, b.seg))
            if PUNCT.search(b.source) and not PUNCT.search(b.display_source):
                st['display_without_punct'] += 1
        for s in segs:
            if clean_note(s.get('note')):
                st['blocks_with_seg_note'] += 1
        label_src = _pick_label(bid, segs[0] if segs else row, row)[1]
        if label_src != 'segment':
            st['label_fallback'] += 1
        if with_join:
            rec = reconstruct_row(bid, row)
            for layer, tag in (('raw', 'raw_'), ('clean', '')):
                for field in ('source', 'translation', 'display_source'):
                    status = rec[layer][field]['status']
                    st['join'][tag + field][status] += 1
                    if layer == 'clean' and status not in (
                            'exact', 'normalized_ws', 'boundary_md', 'han_only'):
                        st['join_mismatch'][field].append(
                            (rec['key'], status, rec[layer][field]['diff']))
            st['join_seps']['raw_source'][rec['raw']['source']['sep']] += 1
            st['join_seps']['raw_translation'][rec['raw']['translation']['sep']] += 1
            st['join_seps']['source'][rec['clean']['source']['sep']] += 1
            st['join_seps']['translation'][rec['clean']['translation']['sep']] += 1
            for field, changed in rec['cleaned'].items():
                if changed:
                    st['clean_changed'][field] += 1
    return st


def all_stats(books=None, with_join=True):
    return collections.OrderedDict(
        (bid, book_stats(bid, with_join=with_join))
        for bid in (books or BOOKS))


def _stats_to_json(stats):
    def plain(obj):
        if isinstance(obj, collections.Counter):
            return {('' if k is None else str(k)): v for k, v in obj.items()}
        if isinstance(obj, dict):
            return {str(k): plain(v) for k, v in obj.items()}
        if isinstance(obj, (list, tuple)):
            return [plain(x) for x in obj]
        return obj
    return plain(stats)


def _print_stats(stats):
    print('定稿區塊統計（Block 抽取器）')
    fresh = check_structure_index_fresh()
    if fresh:
        ok = sum(1 for m in fresh if m['fresh'])
        print('結構索引：定稿/_結構行（%s，%d 檔；SHA 相符 %d／%d）'
              % (fresh[0].get('generated_by') or '外部', len(fresh), ok, len(fresh)))
        for m in fresh:
            if not m['fresh']:
                print('  ! %s：%s' % (m['book'], m['reason']))
    else:
        print('結構索引：未找到 定稿/_結構行（僅用內建樣式）')
    print('%s' % ('=' * 96))
    print('%-12s %-6s %7s %7s %7s %8s %8s' % (
        'book', 'name', 'rows', 'seg單', '無seg', 'blocks', '清改白話'))
    for bid, st in stats.items():
        print('%-12s %-6s %7d %7d %7d %8d %8d' % (
            bid, st['name'], st['rows'], st['units_with_segments'],
            st['units_without_segments'], st['blocks'],
            st['clean_changed'].get('translation', 0)))
    print()
    print('段別分布：')
    for bid, st in stats.items():
        print('  %-12s %s' % (bid, '，'.join(
            '%s %d' % (k, v) for k, v in sorted(st['labels'].items()))))
    print()
    print('結構猜測（非空白）：')
    for bid, st in stats.items():
        print('  %-12s %s' % (bid, '，'.join(
            '%s %d' % (k, v) for k, v in st['structural'].items()) or '（0）'))
    print()
    print('row 重建吻合（blocks 串接 → row 欄位）：')
    for bid, st in stats.items():
        n = st['rows']
        rs = st['join']['raw_source']
        rt = st['join']['raw_translation']
        cs = st['join']['source']
        ct = st['join']['translation']
        cd = st['join']['display_source']
        print('  %-12s 原文(raw) 完全吻合 %d／%d（非 exact %d）'
              % (bid, rs.get('exact', 0), n, n - rs.get('exact', 0)))
        print('  %-12s 白話(raw) 完全吻合 %d／%d（非 exact %d）'
              % ('', rt.get('exact', 0), n, n - rt.get('exact', 0)))
        print('  %-12s 清理後 source exact %d、translation exact %d（boundary_md %d）、'
              'display exact %d'
              % ('', cs.get('exact', 0), ct.get('exact', 0),
                 ct.get('boundary_md', 0), cd.get('exact', 0)))
    print()
    tot_blocks = sum(st['blocks'] for st in stats.values())
    tot_rows = sum(st['rows'] for st in stats.values())
    empty_tr = sum(st['blocks_empty_translation'] for st in stats.values())
    with_note = sum(st['blocks_with_note'] for st in stats.values())
    empty_src = sum(st['blocks_empty_source'] for st in stats.values())
    fallback = sum(st['label_fallback'] for st in stats.values())
    print('合計 rows %d，blocks %d；空原文 %d，空白話 %d，有補註 %d，label 回退 %d'
          % (tot_rows, tot_blocks, empty_src, empty_tr, with_note, fallback))


# ─────────────────────────────────────────────────────────────── CLI


def _pick_book(args):
    if not args.book:
        return None
    try:
        return resolve_book(args.book)
    except KeyError as exc:
        raise SystemExit(str(exc))


def main(argv=None):
    ap = argparse.ArgumentParser(
        description='定稿 row → Block 抽取器（只讀，不寫檔）')
    ap.add_argument('--book', help='書目：xingshichao／jieshu／yeshu／zhichi／nicao／yichao'
                                   '（或中文：行事鈔／戒疏／業疏／資持記／尼鈔／義鈔）')
    ap.add_argument('--key', help='unit key（例：21b_卷四之四_0042）')
    ap.add_argument('--stats', action='store_true', help='印六書統計')
    ap.add_argument('--json', action='store_true', help='統計以 JSON 輸出（配合 --stats）')
    args = ap.parse_args(argv)

    if args.stats:
        books = None
        if args.book:
            books = [_pick_book(args)]
        stats = all_stats(books)
        if args.json:
            print(json.dumps(_stats_to_json(stats), ensure_ascii=False, indent=1))
        else:
            _print_stats(stats)
        return 0

    if not args.book or not args.key:
        ap.error('需要 --book 與 --key，或單獨使用 --stats')
    bid = _pick_book(args)
    try:
        blocks = extract_blocks(bid, args.key)
    except KeyError as exc:
        raise SystemExit(str(exc))
    print(json.dumps([b.as_dict() for b in blocks], ensure_ascii=False, indent=1))
    return 0


if __name__ == '__main__':
    sys.exit(main())
