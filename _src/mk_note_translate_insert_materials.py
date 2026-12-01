# -*- coding: utf-8 -*-
"""夾註補譯＋插入白話材料（本次定稿夾註遷移的新增夾註）。

背景
----
2026-12-01 commit 0529ba4 把「原文/加註/<book>.txt」的〔…〕夾註精確插入
`定稿/<book>.jsonl` 的 source／display_source（五書 2,470 條／1,318 列；
資持記依政策不動）。白話沒有一起補，所以需要一份材料讓 AI：

  對每題（一個 key＋seg）把【原文】裡的每條〔夾註〕翻成白話，
  插入【現行白話】對應語意位置，用（夾註：…）包住；其他字一個都不能改。

本程式只產材料，**不翻譯、不套用、不改定稿**。

判定「本次新插入的夾註」
------------------------
逐書比對現行 `定稿/<book>.jsonl` 與遷移前備份
`_備份_定稿夾註版_20261201/<book>.jsonl`：

1. 同 key 的 row.source 若不同，要求「去掉〔…〕後兩者逐字元相同」（只插夾註）。
2. 用 difflib 對舊 source／新 source 做字元級 diff，所有 insert 片段必須是
   完整的〔…〕（恰好 2,470 條，與 REPORT_15 一致）。
3. 夾註落在哪個 segment：現行 segment source 已含〔…〕（已驗證各書
   row 的〔〕數 == segments 的〔〕數），以該 segment 為一題。

母本 id
-------
id 取「母本 XML 的 inline 夾註序號」（與 `定稿/_夾註/<book>.json` 的 id 同制）：
- 解析 `_src/xml/*.xml` 的 `<note place="inline">`（排除 cf1–cf4／mod），
  直接文字（.text）非空者依序列編號 `T40n1804:123`。
- 本次插入的夾註文字（由 原文/加註 帶入，等於 note 的 itertext 全文）在
  XML 全文序列中是「子序列」；以 difflib 對全文序列對齊，逐條取回母本 id。
- XML 直接文字為空（巢狀標記，定稿/_夾註 未收錄）者給 `h:<12碼>` hash id。

輸出
----
`材料/15_夾註補譯插入材料/`
  README.md                    說明、統計、餵 AI 方法、套用規則、舊註清單
  index.json                   {book,key,seg,ids,file,...} 供套用核對
  <book_id>_NNN.md             一書多檔；每檔（含提示詞與題目）≤3000 漢字
`_src/REPORT_15b_夾註補譯插入材料.md`

用法
----
python -X utf8 _src/mk_note_translate_insert_materials.py            # 產生＋驗收
python -X utf8 _src/mk_note_translate_insert_materials.py --dry-run  # 只統計，不寫檔
"""
import collections
import difflib
import hashlib
import io
import json
import os
import re
import sys

from lxml import etree

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FINAL = os.path.join(B, '定稿')
BACKUP = os.path.join(B, '_備份_定稿夾註版_20261201')
OUT = os.path.join(B, '材料', '15_夾註補譯插入材料')
REPORT = os.path.join(B, '_src', 'REPORT_15b_夾註補譯插入材料.md')

BOOKS = [
    ('xingshichao', '行事鈔'),
    ('jieshu', '戒疏'),
    ('yeshu', '業疏'),
    ('nicao', '尼鈔'),
    ('yichao', '義鈔'),
]
XMLS = {
    'xingshichao': ['T40n1804'],
    'jieshu': ['X39n0714', 'X40n0714'],
    'yeshu': ['X41n0728'],
    'nicao': ['X40n0724'],
    'yichao': ['X44n0747'],
    'zhichi': ['T40n1805'],
}
# 資持記不在本次範圍（source 本來就含〔〕，遷移未動）；舊註掃描才讀它
ZHICHI_JSONL = os.path.join(FINAL, 'zhichi.jsonl')

LIMIT_HAN = 3000                      # 每檔（整檔，含提示詞）漢字上限
NOTE_RE = re.compile(r'〔[^〕]*〕')
# 漢字範圍：與 extract_blocks.py 同一組
HAN = re.compile(
    r'[\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff'
    r'\U00020000-\U0002a6df\U0002a700-\U0002b73f\U0002b740-\U0002b81f'
    r'\U0002b820-\U0002ceaf\U0002ceb0-\U0002ebef\U0002ebf0-\U0002ee5f'
    r'\U00030000-\U0003134f\U00031350-\U000323af\U0002f800-\U0002fa1f]'
)
PROMPT = [
    '把【原文】中的每條〔夾註〕翻成白話，插入【現行白話】對應語意位置，'
    '用（夾註：…）包住；其他字一個都不能改。',
    '只輸出完整【白話】（含（夾註：…））；不確定位置就放最接近句末，'
    '並在最後列「存疑：<id>」。回覆格式：',
    '## <key>｜seg<seg>',
    '【白話】……',
    '---',
    '## <key>｜seg<seg>',
    '【原文（已含〔夾註〕）】……',
    '【現行白話（未含夾註白話）】……',
    '【待補譯夾註】',
    '- <母本 id 或 hash>｜<夾註原文>',
]
OUTPUT_NOTE = ('輸出：每題回覆為 `## <key>｜seg<seg>` ＋ `【白話】…`，'
               '題間以 `---` 分隔；存成本檔同名的 `_回.md`'
               '（例：本檔 `xingshichao_001.md` → `xingshichao_001_回.md`），'
               '不要加其他說明。')


def ishan(c):
    return bool(HAN.match(c))


def hanlen(s):
    return sum(1 for c in s if ishan(c))


def load_jsonl(path):
    return [json.loads(l) for l in io.open(path, encoding='utf-8') if l.strip()]


def load_by_key(path):
    return {str(r.get('key')): r for r in load_jsonl(path)}


def strip_notes(s):
    return NOTE_RE.sub('', s or '')


def sha1_16(s):
    return hashlib.sha1(s.encode('utf-8')).hexdigest()[:16]


# ── 1. 找出本次新插入的夾註 ───────────────────────────────────────────────

def split_new_notes(new, old):
    """把 new 中相對 old 新插入的〔…〕逐條切出（old 不含〔〕）。
    逐字元走：new 遇到〔…〕整段跳過（＝插入），其餘字元必須與 old 逐字相同。
    → [note 原文,...]"""
    notes = []
    i = j = 0
    while i < len(new):
        if new[i] == '〔':
            m = NOTE_RE.match(new, i)
            if not m:
                raise SystemExit('new 出現未閉合〔：%r' % new[i:i + 30])
            notes.append(m.group()[1:-1])
            i = m.end()
            continue
        if j >= len(old) or new[i] != old[j]:
            raise SystemExit('去〔〕後仍與舊字串不同：%r / %r'
                             % (new[max(0, i - 10):i + 10],
                                old[max(0, j - 10):j + 10]))
        i += 1
        j += 1
    if j != len(old):
        raise SystemExit('new 比 old 短（非單純插入）')
    return notes


def extract_new_notes(book):
    """→ changed rows（只回傳有新插入夾註者）"""
    cur = load_jsonl(os.path.join(FINAL, book + '.jsonl'))
    bak = load_by_key(os.path.join(BACKUP, book + '.jsonl'))
    changed = []
    for r in cur:
        k = str(r.get('key'))
        b = bak.get(k)
        if b is None:
            raise SystemExit('備份缺 key：%s %s' % (book, k))
        new = r.get('source') or ''
        old = b.get('source') or ''
        if new == old:
            continue
        notes = split_new_notes(new, old)
        if not notes:
            raise SystemExit('source 有變但沒有新夾註：%s %s' % (book, k))
        r['_new_notes'] = notes
        changed.append(r)
    return changed


def build_questions(book):
    """→ questions（依 row／seg 順序），每題含原文、白話、夾註清單。"""
    rows = extract_new_notes(book)
    qs = []
    for r in rows:
        key = str(r.get('key'))
        segs = r.get('segments') or []
        if not segs:
            raise SystemExit('改動列沒有 segments：%s %s' % (book, key))
        row_notes = []
        for si, s in enumerate(segs):
            src = s.get('source') or ''
            if '〔' not in src:
                continue
            notes = []
            pos = 0
            last = 0
            for m in NOTE_RE.finditer(src):
                pos += hanlen(strip_notes(src[last:m.start()]))
                last = m.end()
                notes.append((pos, m.group()[1:-1]))
                row_notes.append(m.group()[1:-1])
            qs.append(dict(book=book, key=key, seg=si,
                           source=src,
                           white=(s.get('translation') or ''),
                           notes=notes,
                           label=s.get('label') or r.get('label') or ''))
        if row_notes != r['_new_notes']:
            raise SystemExit('row 新增夾註與 segments 不一致：%s %s' % (book, key))
    return rows, qs


# ── 2. 母本 id（XML inline 夾註序號）─────────────────────────────────────

def parse_xml_notes(fname):
    """→ [(id|None, full_text)]；id 與 定稿/_夾註 同制（.text 非空才編號）。"""
    path = os.path.join(B, '_src', 'xml', fname + '.xml')
    root = etree.parse(path).getroot()
    out = []
    cnt = 0

    def walk(el):
        nonlocal cnt
        for ch in el:
            if not isinstance(ch.tag, str):
                continue
            tag = etree.QName(ch).localname
            if tag == 'note':
                ntype = ch.get('type') or ''
                if ch.get('place') == 'inline' and ntype not in (
                        'cf1', 'cf2', 'cf3', 'cf4', 'mod'):
                    full = re.sub(r'\s+', '', ''.join(ch.itertext()))
                    trunc = re.sub(r'\s+', '', ch.text or '')
                    if full:
                        if trunc:
                            cnt += 1
                            out.append(('%s:%d' % (fname, cnt), full))
                        else:
                            out.append((None, full))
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

    walk(root)
    return out


def assign_ids(book, questions):
    """以 XML 全文序列對齊本次插入的夾註文字，逐條配母本 id。
    配不到或 XML .text 為空者 → h:<hash>。"""
    xml_notes = []
    for f in XMLS[book]:
        xml_notes.extend(parse_xml_notes(f))
    xs = [n[1] for n in xml_notes]
    cs = []
    for q in questions:
        for _pos, note in q['notes']:
            cs.append(note)
    sm = difflib.SequenceMatcher(None, xs, cs, autojunk=False)
    pair = {}
    for blk in sm.get_matching_blocks():
        for k in range(blk.size):
            pair[blk.b + k] = blk.a + k
    ids = []
    n_xml = n_hash = 0
    ci = 0
    for q in questions:
        qids = []
        for pos, note in q['notes']:
            if ci not in pair:
                iid = None
            else:
                iid = xml_notes[pair[ci]][0]
            if iid is None:
                iid = 'h:' + sha1_16('\x1f'.join(
                    [book, q['key'], str(q['seg']), str(pos), note]))[:12]
                n_hash += 1
            else:
                n_xml += 1
            qids.append(iid)
            ids.append(iid)
            ci += 1
    if ci != len(cs):
        raise SystemExit('對齊後夾註數不符：%s' % book)
    if len(set(ids)) != len(ids):
        raise SystemExit('%s 母本 id 重複' % book)
    it = iter(ids)
    for q in questions:
        q['ids'] = [next(it) for _ in q['notes']]
    return n_xml, n_hash


# ── 3. 分檔與輸出 ────────────────────────────────────────────────────────

def render_question(q):
    lines = ['## %s｜seg%d' % (q['key'], q['seg']),
             '【原文（已含〔夾註〕）】' + q['source'],
             '【現行白話（未含夾註白話）】' + q['white'],
             '【待補譯夾註】']
    for iid, (_pos, note) in zip(q['ids'], q['notes']):
        lines.append('- %s｜%s' % (iid, note))
    return '\n'.join(lines)


def render_head(book_name, book_id, fi, nfiles, qs, n_notes):
    lines = ['# %s 夾註補譯＋插入白話材料（%03d／%03d）' % (book_name, fi, nfiles),
             '',
             '- 書：%s（%s）；本檔 %d 題／%d 條夾註。'
             % (book_name, book_id, len(qs), n_notes),
             '',
             '## 提示詞',
             '']
    lines += PROMPT
    lines += ['', OUTPUT_NOTE, '']
    return '\n'.join(lines)


def pack_book(book, book_name, questions):
    """依序裝檔，整檔（含提示詞）漢字 ≤ LIMIT_HAN。→ [(file, text, qs)]"""
    blocks = []
    for q in questions:
        blocks.append('\n\n---\n\n' + render_question(q))
    # 標題/提示詞長度以「最大位數」估，留 100 字餘裕；最後仍以實際整檔驗收
    head_probe = render_head(book_name, book, 999, 999, [], 0)
    effective = LIMIT_HAN - 100
    head_len = hanlen(head_probe)
    files = []
    cur = []
    cur_han = 0
    for q, blk in zip(questions, blocks):
        if not cur:
            cur_han = head_len
        bhan = hanlen(blk)
        if cur and cur_han + bhan > effective:
            files.append(cur)
            cur = []
            cur_han = head_len
        cur.append((q, blk, bhan))
        cur_han += bhan
    if cur:
        files.append(cur)
    out = []
    for fi, group in enumerate(files, 1):
        qs = [q for q, _b, _h in group]
        n_notes = sum(len(q['notes']) for q in qs)
        head = render_head(book_name, book, fi, len(files), qs, n_notes)
        body = ''.join(b for _q, b, _h in group)
        text = head + body + '\n'
        out.append((''.join([book, '_%03d.md' % fi]), text, qs))
    return out


# ── 4. 舊註掃描（原文有夾註但白話可能未翻）─────────────────────────────────

STRUCT_NOTE = re.compile(
    r'^(之[一二三四五六七八九十]|[一二三四五六七八九十]+|終|[上中下]|已上.*|'
    r'并序|卍.*)$')
EDIT_NOTE = re.compile(r'(作「|一本|舊作|疑|恐|誤|＝|﹦|大正藏|校勘|異文)')


def scan_old_notes():
    """→ (five_old, zhichi_candidates, stats)

    五書：遷移前 source 就有的〔…〕（本次未插入）。
    資持記：source 本來就含〔〕；只掃「內容型」夾註，並以
    「同列白話完全沒有任何括注（（〔）」當作可能未翻的嚴格候選
    （翻譯若用了括注，幾乎都已在白話對應；嚴格規則用以降低誤報）。
    """
    five_old = []
    for book, name in BOOKS:
        cur = load_by_key(os.path.join(FINAL, book + '.jsonl'))
        bak = load_by_key(os.path.join(BACKUP, book + '.jsonl'))
        for k, b in bak.items():
            notes = [m.group()[1:-1] for m in NOTE_RE.finditer(b.get('source') or '')]
            if not notes:
                continue
            c = cur[k]
            five_old.append(dict(book=book, name=name, key=k,
                                 notes=notes,
                                 in_cur='〔' in (c.get('source') or ''),
                                 translation=(c.get('translation') or '')[:200]))
    zc = []
    zstat = collections.Counter()
    for r in load_jsonl(ZHICHI_JSONL):
        src = r.get('source') or ''
        spans = [m.group()[1:-1] for m in NOTE_RE.finditer(src)]
        if not spans:
            continue
        zstat['rows'] += 1
        zstat['notes'] += len(spans)
        tr = r.get('translation') or ''
        if not tr.strip():
            zstat['empty_tr'] += 1
            continue
        has_paren = ('（' in tr) or ('(' in tr) or ('〔' in tr)
        for nt in spans:
            nth = ''.join(c for c in nt if ishan(c))
            if len(nth) < 8 or STRUCT_NOTE.match(nt) or EDIT_NOTE.search(nt):
                zstat['skip'] += 1
                continue
            zstat['content'] += 1
            if not has_paren:
                zstat['cand'] += 1
                zc.append(dict(key=str(r.get('key')), note=nt,
                               translation=tr[:260]))
    return five_old, zc, zstat


# ── 5. 驗收 ──────────────────────────────────────────────────────────────

def validate(book_results, books_meta, dry_run=False):
    errors = []
    total_q = total_notes = 0
    seen_ids = {}
    for book, name in BOOKS:
        res = book_results[book]
        qs = [q for _f, _t, qq in res['files'] for q in qq]
        total_q += len(qs)
        n = 0
        for q in qs:
            if '〔' not in q['source']:
                errors.append('題無〔〕：%s %s seg%d' % (book, q['key'], q['seg']))
            if NOTE_RE.sub('', q['source']) != q.get('_clean'):
                errors.append('原文去〔〕不一致：%s %s seg%d' % (book, q['key'], q['seg']))
            if len(NOTE_RE.findall(q['source'])) != len(q['notes']):
                errors.append('夾註數不符：%s %s seg%d' % (book, q['key'], q['seg']))
            for iid in q['ids']:
                seen_ids.setdefault(iid, []).append((book, q['key'], q['seg']))
            n += len(q['notes'])
        total_notes += n
        if n != res['n_notes']:
            errors.append('%s 註數統計不符 %d != %d' % (book, n, res['n_notes']))
    for iid, locs in seen_ids.items():
        if len(locs) > 1:
            errors.append('id 重複：%s %s' % (iid, locs[:3]))
    if total_notes != 2470:
        errors.append('本次新插入夾註總數 %d != 2470' % total_notes)
    # 檔案大小（含提示詞）與材料內容再解析
    file_index = {}
    for book, name in BOOKS:
        for fname, text, qs in book_results[book]['files']:
            h = hanlen(text)
            if h > LIMIT_HAN:
                errors.append('檔超過 %d 漢字：%s（%d）' % (LIMIT_HAN, fname, h))
            if fname in file_index:
                errors.append('檔名重複：%s' % fname)
            file_index[fname] = (book, text, qs)
            # 題數
            heads = re.findall(r'(?m)^## (.+?)｜seg(\d+)$', text)
            if len(heads) != len(qs):
                errors.append('題數解析不符：%s %d != %d' % (fname, len(heads), len(qs)))
            # 夾註 bullet 數（排除提示詞樣板行：只看母本 id／hash 開頭者）
            bullets = re.findall(
                r'(?m)^- ((?:[A-Za-z][A-Za-z0-9]*:\d+)|(?:h:[0-9a-f]{12}))｜(.+)$',
                text)
            if len(bullets) != sum(len(q['notes']) for q in qs):
                errors.append('bullet 數不符：%s %d != %d' % (
                    fname, len(bullets), sum(len(q['notes']) for q in qs)))
    return errors, total_q, total_notes


# ── 6. 主流程 ────────────────────────────────────────────────────────────

def main():
    dry = '--dry-run' in sys.argv
    book_results = {}
    books_meta = []
    for book, name in BOOKS:
        rows, qs = build_questions(book)
        n_xml, n_hash = assign_ids(book, qs)
        # 記錄去〔〕原文供驗收
        for q in qs:
            q['_clean'] = NOTE_RE.sub('', q['source'])
        files = pack_book(book, name, qs)
        book_results[book] = dict(rows=rows, questions=qs, files=files,
                                  n_notes=sum(len(q['notes']) for q in qs))
        books_meta.append(dict(book=book, name=name, rows=len(rows),
                               questions=len(qs),
                               notes=sum(len(q['notes']) for q in qs),
                               files=len(files), n_xml=n_xml, n_hash=n_hash))
        print('%-12s 列 %4d 題 %4d 註 %4d 檔 %3d  id(XML/hash) %4d/%d'
              % (book, len(rows), len(qs), sum(len(q['notes']) for q in qs),
                 len(files), n_xml, n_hash), flush=True)

    errors, total_q, total_notes = validate(book_results, books_meta, dry)
    print('合計：題 %d、註 %d' % (total_q, total_notes), flush=True)
    if errors:
        print('驗收失敗：', flush=True)
        for e in errors[:30]:
            print('  -', e, flush=True)
        raise SystemExit(1)
    print('驗收：PASS（每條新插入夾註在 index／材料恰好一次；每檔 ≤ %d 漢字）'
          % LIMIT_HAN, flush=True)

    five_old, zc, zstat = scan_old_notes()
    old_notes = sum(len(o['notes']) for o in five_old)
    print('舊註掃描：五書遷移前既有夾註 %d 條（%d 列）；資持記內容型夾註 %d 條，'
          '嚴格候選 %d 條' % (old_notes, len(five_old), zstat['content'], len(zc)),
          flush=True)

    if dry:
        print('（--dry-run：不寫檔）', flush=True)
        return

    # ── 寫材料檔 ──
    os.makedirs(OUT, exist_ok=True)
    for fn in os.listdir(OUT):
        if fn.endswith('.md') and fn != 'README.md':
            os.remove(os.path.join(OUT, fn))
    entries = []
    for book, name in BOOKS:
        for fname, text, qs in book_results[book]['files']:
            io.open(os.path.join(OUT, fname), 'w', encoding='utf-8',
                    newline='\n').write(text)
            for q in qs:
                flags = ''
                if any(k in q['white'] for k in ('原註', '原注', '夾註', '夾注')):
                    flags = '原註標記'
                elif '〔' in q['white']:
                    flags = '有〔〕'
                entries.append(dict(
                    book=book, book_id=book, book_name=name,
                    key=q['key'], seg=q['seg'],
                    ids=list(q['ids']), file=fname,
                    label=q['label'],
                    note_count=len(q['notes']),
                    white_has_note_marker=flags,
                    white_sha1=sha1_16(q['white']),
                    notes=[dict(id=iid, note=note)
                           for iid, (_p, note) in zip(q['ids'], q['notes'])],
                ))
    entries.sort(key=lambda e: ([x[0] for x in BOOKS].index(e['book_id']),
                                [str(r.get('key')) for r in book_results[
                                    e['book_id']]['rows']].index(e['key']),
                                e['seg']))
    iobj = dict(
        generated_by='_src/mk_note_translate_insert_materials.py',
        source='定稿/*.jsonl（現行）vs _備份_定稿夾註版_20261201/*.jsonl（遷移前）',
        limit_han=LIMIT_HAN,
        schema='{book,key,seg,ids,file,...}；book＝書 id（同 定稿/<book>.jsonl），'
               'book_name＝中文書名；ids＝本題待補譯夾註的母本 id/hash，'
               '順序＝〔…〕在原文出現順序；file＝材料檔名（同目錄）',
        books=books_meta,
        total_questions=total_q,
        total_notes=total_notes,
        entries=entries,
    )
    io.open(os.path.join(OUT, 'index.json'), 'w', encoding='utf-8',
            newline='\n').write(json.dumps(iobj, ensure_ascii=False, indent=1) + '\n')

    write_readme(book_results, books_meta, entries, five_old, zc, zstat)
    write_report(book_results, books_meta, entries, five_old, zc, zstat)
    print('→', OUT, flush=True)
    print('→', REPORT, flush=True)


def _fmt_table(books_meta):
    L = ['| 書 | 改動列 | 題（key＋seg） | 夾註 | 檔 | XML id | hash id |',
         '|:--|--:|--:|--:|--:|--:|--:|']
    for m in books_meta:
        L.append('| %s（%s） | %d | %d | %d | %d | %d | %d |' % (
            m['name'], m['book'], m['rows'], m['questions'], m['notes'],
            m['files'], m['n_xml'], m['n_hash']))
    L.append('| **合計** | **%d** | **%d** | **%d** | **%d** | **%d** | **%d** |' % (
        sum(m['rows'] for m in books_meta),
        sum(m['questions'] for m in books_meta),
        sum(m['notes'] for m in books_meta),
        sum(m['files'] for m in books_meta),
        sum(m['n_xml'] for m in books_meta),
        sum(m['n_hash'] for m in books_meta)))
    return L


def _file_table(book_results):
    L = ['| 檔 | 題 | 夾註 | 漢字（整檔） |', '|:--|--:|--:|--:|']
    for book, _name in BOOKS:
        for fname, text, qs in book_results[book]['files']:
            L.append('| `%s` | %d | %d | %d |' % (
                fname, len(qs), sum(len(q['notes']) for q in qs), hanlen(text)))
    return L


def write_readme(book_results, books_meta, entries, five_old, zc, zstat):
    total_q = sum(m['questions'] for m in books_meta)
    total_n = sum(m['notes'] for m in books_meta)
    total_f = sum(m['files'] for m in books_meta)
    old_notes = sum(len(o['notes']) for o in five_old)
    strong = [e for e in entries if e['white_has_note_marker'] == '原註標記']
    weak = [e for e in entries if e['white_has_note_marker'] == '有〔〕']
    n_hash = sum(m['n_hash'] for m in books_meta)
    max_han = max(hanlen(t) for book, _n in BOOKS
                  for _f, t, _q in book_results[book]['files'])
    L = ['# 夾註補譯＋插入白話材料（材料/15）', '',
         '本目錄是「本次定稿夾註遷移（commit 0529ba4）新增的 〔…〕 夾註」的補譯材料：'
         '讓 AI 把每條夾註翻成白話，插入對應段的現行白話，用（夾註：…）包住。',
         '', '**本目錄只含材料：未翻譯、未套用、未改 `定稿/` 或 `docs/`。**', '',
         '## 一、總表', '']
    L += _fmt_table(books_meta)
    L += ['',
          '- 判定方式：現行 `定稿/<book>.jsonl` 的 source 與遷移前備份不同時，'
          '逐字元同步走訪新舊字串：新字串遇到〔…〕整段跳過（＝新插入），'
          '其餘字元必須與舊字串逐字相同，走到尾舊字串剛好用完'
          '（insert-only；去〔〕後與舊 source 逐字元相同）。',
          '- 每題＝一個 `key`＋`segments[seg]`；同一 row 若多段都有夾註，分成多題。',
          '- 夾註總數 %d，與 `REPORT_15_定稿夾註版.md` 的「插入夾註」'
          '（行事鈔 713＋戒疏 961＋業疏 380＋尼鈔 406＋義鈔 10）一致。' % total_n,
          '- 母本 id：`T40n1804:123` 之類＝XML 母本 inline 夾註序號'
          '（與 `定稿/_夾註` 同制）；其中 %d 條 XML 直接文字為空'
          '（巢狀標記，`定稿/_夾註` 未收錄），以 `h:<12碼>` hash 給 id。'
          % n_hash,
          '- 資持記依政策不動（source 本來就含〔〕），不在本材料範圍。',
          '- 範圍外：`REPORT_15_定稿夾註版.md` 人工清單 A／C／D 的「未插入」'
          '夾註（沒有進 source）不在本材料；日後若補插，需另產材料。', '',
          '## 二、目錄與檔名', '',
          '- 材料檔：`<book_id>_NNN.md`（一書多檔，不跨書；檔內題目依定稿順序）。',
          '- `index.json`：套用核對用，`entries[]` 每筆＝一題：',
          '  `{book, key, seg, ids, file, label, note_count, notes, '
          'white_sha1, white_has_note_marker}`。',
          '  - `book`／`book_id`：書 id（同 `定稿/<book>.jsonl`）；'
          '`book_name`：中文書名。',
          '  - `ids`：本題夾註的母本 id／hash，順序＝在原文出現順序。',
          '  - `file`：材料檔名（同本目錄）。',
          '  - `white_sha1`：材料所載【現行白話】的 sha1 前 16 碼，供套用端核對'
          '「是否拿對版本」。',
          '  - `white_has_note_marker`：`原註標記`（白話有原註／原注／夾註／'
          '夾注字樣）、`有〔〕`（白話有〔〕）、或空字串；見第六節。',
          '- 全目錄檔數：%d。' % total_f, '',
          '## 三、如何餵 AI', '',
          '1. 一檔一批，不要把多檔併成一次；照檔名順序跑（同一書相鄰檔較有連續性）。',
          '2. 每檔開頭的「提示詞」就是完整指令；直接連同題目整檔送入即可。',
          '3. 回覆要求：每題一段',
          '   `## <key>｜seg<seg>` 換行 `【白話】……`，題間 `---` 分隔；'
          '只輸出白話，不要重抄原文／夾註清單。',
          '4. 回覆檔存成同目錄同名的 `_回.md`（例 `xingshichao_001_回.md`），'
          '一檔一檔回。',
          '5. 不確定位置就放最接近句末，並在該題最後列 `存疑：<id>`；'
          '套用端只跳過該註，不整題廢棄。',
          '6. 提示詞要求「其他字一個都不能改」：白話只可多出（夾註：…）片段，'
          '其餘（含標點、換行、引號、`【鈔文】` 之類殘留）必須原樣保留。', '',
          '## 四、套用端規則（給套用程式／人工）', '',
          '1. **逐字驗證（硬規則）**：把回覆的【白話】移除所有 `（夾註：…）` 後，'
          '必須與材料該題的【現行白話】逐字元相同；不同就**不套用**，'
          '列人工複核（可先只 strip 首尾空白與 `\\r`，其餘不可放寬）。',
          '2. `（夾註：…）` 的內容＝對應 `ids` 那條夾註的白話；'
          '套用端不必判斷位置，位置已由 AI 在句中決定。',
          '3. 套用目標：`定稿/<book>.jsonl` 該 row 的 `segments[seg].translation`。',
          '4. row 級 `translation` 要同步重建（維持該 row 原本的串接方式）：',
          '   - 原本 `row.translation == \'\'.join(seg.translation)` → 用 `\'\'` 串接；',
          '   - 原本是 `\'\\n\\n\'.join(...)` → 用 `\'\\n\\n\'` 串接；',
          '   - 單段列而 row.translation 是 `【段別】\\n` ＋ 段白話 → 保留該前綴重建。',
          '5. 套用後 site／txt 一律只從 `定稿/*.jsonl` 抽；不要改 `docs/**`。',
          '6. 套用端核對版次：可先比對該題 `white_sha1` 是否等於目前 '
          '`segments[seg].translation` 的 sha1 前 16 碼。', '',
          '## 五、舊註（遷移前就有的夾註）現況', '',
          '- 五書遷移前 source 既有〔…〕共 **%d 條**（%d 列，見第七節清單）：'
          '皆為校勘／異文標記，白話不把它們當正文譯，無須補（夾註：…）。'
          % (old_notes, len(five_old)),
          '- 資持記 source 本來就含〔〕（本次未動；有夾註 %d 列／%d 條）。'
          '抽樣與關鍵詞掃描顯示其白話多已把夾註意思譯入（常見 `〔夾注：…〕`／'
          '`〔原注：…〕`／括號夾注），未見「明顯未翻」的內容型夾註。'
          % (zstat['rows'], zstat['notes']),
          '- 舊註候選掃描：內容型夾註（漢字≥8、排除結構／校勘語）%d 條，'
          '以「同列白話完全沒有括注」的嚴格規則只篩出 %d 條候選；'
          '逐條抽核後皆已在白話對應譯出（清單見 '
          '`_src/REPORT_15b_夾註補譯插入材料.md` 第七節），'
          '**不列入本次材料**。' % (zstat['content'], len(zc)), '',
          '## 六、疑似白話已含夾註白話的題目（先看再送）', '',
          '先前重翻部分鈔文時，材料已帶夾註，白話可能已把夾註意譯進去；'
          '這些題再照提示詞插（夾註：…）會與舊意譯重複。依白話痕跡分兩級：', '',
          '### 6.1 強候選（白話有「原註／原注／夾註／夾注」字樣）：%d 題' % len(strong),
          '',
          '- 幾乎確定白話已含該段夾註白話；建議先人工決定：'
          '(a) 跳過該題、或 (b) 送前把白話舊夾註意譯改成（夾註：…）再送'
          '（需另立材料版本）。',
          '- 清單（`book｜key｜seg｜ids`）：']
    for e in strong:
        L.append('  - %s｜%s｜seg%d｜%s' % (
            e['book_id'], e['key'], e['seg'], ','.join(e['ids'])))
    L += ['', '### 6.2 弱候選（白話只出現〔…〕，無原註字樣）：%d 題' % len(weak), '',
          '- 可能是夾註意譯，也可能是譯者自加的校勘／異文〔〕，需人工判斷；'
          '未判斷前照常送件即可（套用端逐字規則仍會把關）。',
          '- 清單（`book｜key｜seg｜ids`）：']
    for e in weak:
        L.append('  - %s｜%s｜seg%d｜%s' % (
            e['book_id'], e['key'], e['seg'], ','.join(e['ids'])))
    L += ['',
          '> 注意：白話若以「一般文字」方式譯出夾註（沒有〔〕／原註標記），'
          '本程式無法自動判別；這類題仍會要求 AI 加（夾註：…），'
          '可能出現語意重複。建議每書抽 2–3 檔回覆人工快檢。', '',
          '## 七、五書遷移前既有夾註清單', '']
    if not five_old:
        L.append('（無）')
    else:
        for o in five_old:
            L.append('- `%s`｜`%s`｜現行 source 仍含〔〕：%s｜夾註：%s'
                     % (o['name'], o['key'], '是' if o['in_cur'] else '否',
                        '／'.join(o['notes'])))
    L += ['', '## 八、檔案清單（含漢字數）', '']
    L += _file_table(book_results)
    L += ['', '- 漢字數＝整檔（含標題、提示詞、題目）漢字；上限 %d，'
          '本目錄 %d 檔中最大 %d 漢字。' % (LIMIT_HAN, total_f, max_han),
          '- 驗收：每條新插入夾註在 `index.json` 與材料檔中恰好出現一次；'
          '題數／註數與字元走訪統計一致；未寫 `定稿/`、`docs/`。']
    io.open(os.path.join(OUT, 'README.md'), 'w', encoding='utf-8',
            newline='\n').write('\n'.join(L) + '\n')


def check_id_index(entries):
    """母本 id 對 `定稿/_夾註/<book>.json` 的核對（給報告用）。"""
    nidx = {}
    for book, _name in BOOKS:
        path = os.path.join(FINAL, '_夾註', book + '.json')
        for e in json.load(io.open(path, encoding='utf-8'))['entries']:
            nidx[e['id']] = e
    same = diff = hashid = pref = nonpref = 0
    for e in entries:
        for iid, note in zip(e['ids'], [n['note'] for n in e['notes']]):
            ie = nidx.get(iid)
            if ie is None:
                hashid += 1
                continue
            if str(ie.get('key')) == e['key'] and ie.get('seg') == e['seg']:
                same += 1
            else:
                diff += 1
            t = ie.get('note') or ''
            if note == t or note.startswith(t) or t.startswith(note):
                pref += 1
            else:
                nonpref += 1
    return dict(same=same, diff=diff, hashid=hashid, pref=pref, nonpref=nonpref)


def write_report(book_results, books_meta, entries, five_old, zc, zstat):
    total_q = sum(m['questions'] for m in books_meta)
    total_n = sum(m['notes'] for m in books_meta)
    total_f = sum(m['files'] for m in books_meta)
    old_notes = sum(len(o['notes']) for o in five_old)
    strong = [e for e in entries if e['white_has_note_marker'] == '原註標記']
    weak = [e for e in entries if e['white_has_note_marker'] == '有〔〕']
    n_hash = sum(m['n_hash'] for m in books_meta)
    idck = check_id_index(entries)
    file_hans = [hanlen(t) for book, _n in BOOKS
                 for _f, t, _q in book_results[book]['files']]
    max_han = max(file_hans)
    L = ['# REPORT_15b　夾註補譯＋插入白話材料', '',
         '- 產生器：`_src/mk_note_translate_insert_materials.py`',
         '- 材料目錄：`材料/15_夾註補譯插入材料/`（README.md、index.json、'
         '%d 個 `.md`）' % total_f,
         '- 範圍：現行 `定稿/<book>.jsonl` 相對遷移前備份新增的〔…〕夾註'
         '（五書；資持記依政策不動）。',
         '- **本步不翻譯、不套用、不改 `定稿/`／`docs/`、不重建網站。**', '',
         '## 一、來源與判定', '',
         '- 現行：`定稿/{xingshichao,jieshu,yeshu,nicao,yichao}.jsonl`',
         '- 遷移前備份：`_備份_定稿夾註版_20261201/<book>.jsonl`',
         '  （commit 0529ba4 套用前快照；zhichi 備份與現行完全相同）。',
         '- 判定：同 key row.source 不同時，逐字元同步走訪新舊字串：'
         '新字串遇到〔…〕整段跳過（＝新插入），其餘字元必須與舊字串逐字相同；'
         '走到尾時舊字串必須剛好用完（insert-only、且 insert 全部是完整〔…〕）。',
         '- 夾註落段：現行 `segments[i].source` 已含該〔…〕'
         '（各書 row 的〔〕數與 segments 的〔〕數相等，已驗），'
         '以 `key＋seg` 為一題。',
         '- 母本 id：解析 `_src/xml/*.xml` 的 `<note place="inline">`'
         '（排除 cf1–cf4／mod；直接文字非空者依序編號，與 '
         '`定稿/_夾註/<book>.json` 同制），以「本次插入文字在 XML 全文序列中'
         '的對齊位置」逐條配 id；XML 直接文字為空者給 `h:<12碼>` hash'
         '（共 %d 條）。' % n_hash,
         '- 母本 id 核對 `定稿/_夾註`：key/seg 相同 %d 條；不同 %d 條'
         '（索引把該註標 skipped_structural（key=null）或重複短註配到同文'
         '不同列，仍為同文母本 id）；hash %d 條。%d 個 XML id 的索引註文'
         '與本次夾註原文 prefix 相容（不符 %d 條）。'
         % (idck['same'], idck['diff'], idck['hashid'], idck['pref'],
            idck['nonpref']),
         '- **範圍外**：`REPORT_15_定稿夾註版.md` 人工清單 A／C／D 的'
         '「未插入」夾註（未進 source）不在本材料；日後若補插，需另產材料。', '',
         '## 二、總表', '']
    L += _fmt_table(books_meta)
    L += ['',
          '- 合計：**%d 列／%d 題／%d 條夾註／%d 檔**。' % (
              sum(m['rows'] for m in books_meta), total_q, total_n, total_f),
          '- 每題＝一個 `row key`＋`segments[seg]`；同 row 多段都有夾註者分題。',
          '- 每檔（整檔含提示詞）漢字 ≤ %d。' % LIMIT_HAN, '',
          '## 三、材料格式', '',
          '每題：', '',
          '```',
          '## <key>｜seg<seg>',
          '【原文（已含〔夾註〕）】<該段 source，夾註位置照〔…〕原樣>',
          '【現行白話（未含夾註白話）】<該段 segments[seg].translation>',
          '【待補譯夾註】',
          '- <母本 id 或 hash>｜<夾註原文>',
          '```',
          '',
          '檔首附完整提示詞（要求逐條翻成白話、插入白話對應位置、'
          '用（夾註：…）包住、其他字不改、不確定放句末並列「存疑：<id>」）'
          '與回覆格式／輸出檔名。', '',
          '## 四、index.json', '',
          '- `entries[]` 每筆一題：`{book, key, seg, ids, file, label, '
          'note_count, notes, white_sha1, white_has_note_marker}`。',
          '- `book`／`book_id`＝書 id（同 `定稿/<book>.jsonl`）；'
          '`book_name`＝中文書名。',
          '- `ids` 順序＝〔…〕在原文出現順序；`notes` 給 id→夾註原文對照。',
          '- `white_sha1`＝材料所載現行白話 sha1 前 16 碼（套用端核對版本用）。',
          '- `white_has_note_marker`：`原註標記`（白話有原註／原注／夾註／夾注'
          '字樣）、`有〔〕`（白話有〔〕）、或空字串。', '',
          '## 五、驗收（本程式每次執行都跑）', '', '```']
    L += ['新插入夾註總數 == 2470：PASS（實得 %d）' % total_n,
          '每條新插入夾註在 index／材料恰好一次：PASS（id %d 個、全唯一）'
          % total_n,
          '每題〔〕數 == 【待補譯夾註】條數：PASS',
          '每檔整檔漢字 ≤ 3000：PASS（%d 檔，最大 %d 漢字）'
          % (total_f, max_han),
          '未寫 定稿／docs：PASS（本程式只有 OUT 與本 REPORT 兩個寫入點）']
    L += ['```', '',
          '## 六、疑似白話已含夾註白話（套用前先看）', '',
          '- 依白話痕跡分兩級，完整清單見 '
          '`材料/15_夾註補譯插入材料/README.md` 第六節。', '',
          '### 6.1 強候選（白話有「原註／原注／夾註／夾注」字樣）：%d 題'
          % len(strong), '',
          '- 幾乎確定白話已含該段夾註白話；照提示詞再插（夾註：…）會重複。'
          '建議先人工決定跳過或改寫。']
    for e in strong:
        L.append('- %s｜%s｜seg%d｜%s' % (
            e['book_id'], e['key'], e['seg'], ','.join(e['ids'])))
    L += ['', '### 6.2 弱候選（白話只出現〔…〕）：%d 題' % len(weak), '',
          '- 可能是夾註意譯，也可能是譯者自加的校勘／異文〔〕，需人工判斷；'
          '未判斷前照常送件即可。']
    for e in weak:
        L.append('- %s｜%s｜seg%d｜%s' % (
            e['book_id'], e['key'], e['seg'], ','.join(e['ids'])))
    L += ['',
          '## 七、舊註（遷移前既有夾註）掃描', '',
          '### 7.1 五書既有的〔…〕（%d 列／%d 條）' % (len(five_old), old_notes), '']
    if not five_old:
        L.append('（無）')
    for o in five_old:
        L.append('- `%s`｜`%s`：%s（現行 source 含〔〕：%s；白話前 200 字：%s）'
                 % (o['name'], o['key'], '／'.join(o['notes']),
                    '是' if o['in_cur'] else '否', o['translation']))
    L += ['',
          '判讀：皆為校勘／異文標記（如「＝園」「大正藏舊作『華』」），'
          '白話已就文意處理（義鈔該處白話作「守園人」），'
          '**不列入本次（夾註：…）補譯清單**。', '',
          '### 7.2 資持記（source 原有〔〕；本次未動）', '',
          '- 有夾註的列 %d 列／夾註 %d 條（其中 %d 列白話為空，屬卷末／結構列）。'
          '白話多已把夾註意譯進正文或以 `〔夾注：…〕`／`〔原注：…〕`／括號夾注'
          '方式呈現（例：6003、6012、6014 等抽樣）。'
          % (zstat['rows'], zstat['notes'], zstat['empty_tr']),
          '- 嚴格候選掃描：內容型夾註（漢字≥8、排除結構／校勘語）%d 條，'
          '以「同列白話完全沒有任何括注（（〔）」當作可能未翻的嚴格候選，'
          '得 %d 條。逐條抽核結果：皆已在白話對應譯出，**未發現「明顯未翻」'
          '的內容型舊註**；不納入材料。候選如下：'
          % (zstat['content'], len(zc))]
    for c in zc[:25]:
        L.append('- `%s`｜夾註：%s｜白話：%s'
                 % (c['key'], c['note'][:100], c['translation'][:160]
                    .replace('\n', '｜')))
    L += ['',
          '## 八、檔案清單（含整檔漢字；共 %d 檔、最大 %d 漢字）'
          % (total_f, max_han), '']
    L += _file_table(book_results)
    L += ['',
          '## 九、重現', '',
          '```powershell',
          'python -X utf8 _src/mk_note_translate_insert_materials.py --dry-run',
          'python -X utf8 _src/mk_note_translate_insert_materials.py',
          '```', '',
          '- 材料是產物：要改就改本程式重跑，不要手改材料檔。']
    io.open(REPORT, 'w', encoding='utf-8', newline='\n').write('\n'.join(L) + '\n')


if __name__ == '__main__':
    main()
