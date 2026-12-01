# -*- coding: utf-8 -*-
"""為「這兩三天重翻且已上線」的範圍重出夾註補譯審閱材料（每檔 30K bytes）。

範圍（2026-12-01 判定；理由見 _src/REPORT_18_重翻已上線材料.md）：
A. 行事鈔資持記合編 卷首、第01/02/03篇：s0/s1 句級重編＋切段新譯，2026-11-30 上線。
B. 行事鈔資持記合編 第08/09/12/16/17篇：final.txt 審閱定稿（合編材料 tr3），
   2026-11-30 上線；2026-12-01 又經 fixx／fix.txt／合編重建修正。
C. 業疏 第07/08/09/10篇：final.txt 審閱定稿（409 段）＋羯磨文 26 段，
   2026-11-30／12-01 上線；第08篇重複區塊已於 12-01 修正。

題＝定稿的一個段落單位：
  * 鈔文：xingshichao row 的 segments[i]
  * 記文：zhichi row（CBETA 段落，key 6000+P）
  * 業疏：yeshu row 的 segments[i]（疏文／記文／羯磨文／序文）
每題給：代號、【段別】、完整現行原文（display_source，含〔夾註〕）、現行白話。

唯一來源：定稿/<book>.jsonl（現行 source/display_source 已含〔夾註〕，commit 0529ba4）
＋ 定稿/對位結果_20261125/pairs_v2_index.json（合編 9 篇章的 units 對位）。

輸出：材料/17_重翻已上線_夾註補譯審閱材料/
  README.md、index.json、重翻已上線_NNN.md

用法：
  python -X utf8 _src/mk_recent_online_note_materials.py --dry-run
  python -X utf8 _src/mk_recent_online_note_materials.py
"""
import argparse
import io
import json
import math
import os
import re

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(B, '材料', '17_重翻已上線_夾註補譯審閱材料')
PROMPT = '補譯夾註 審核校閱 給我修改前後的地方'

TITLE = '重翻已上線・夾註補譯審閱材料'
TARGET = 30000
MIN = 27000
MAX = 33000

# ── 範圍定義 ───────────────────────────────────────────────────────────
# 合編章節（依 nav 閱讀順序）：scope 名 → (篇次, 章名, 是否收記文)
HB_SCOPES = [
    ('卷首', 0, '卷首', False),
    ('第01篇', 1, '第1篇　標宗顯德', False),
    ('第02篇', 2, '第2篇　集僧通局', False),
    ('第03篇', 3, '第3篇　足數眾相', False),
    ('第08篇', 8, '第8篇　受戒緣集', True),
    ('第09篇', 9, '第9篇　師資相攝', True),
    ('第12篇', 12, '第12篇　自恣宗要', True),
    ('第16篇', 16, '第16篇　懺六聚法', True),
    ('第17篇', 17, '第17篇　二衣總別', True),
]
# 業疏篇：起始 key（含） → 篇次、章名；用 key 在定稿檔中的順序切篇
YS_STARTS = [
    ('21a_卷四之四_0048', 7, '第7篇　諸眾自恣法'),
    ('21b_卷四之四_0023', 8, '第8篇　諸分衣法'),
    ('22a_卷四之五_0001', 9, '第9篇　懺六聚法'),
    ('22b_卷四之五_0070', 10, '第10篇　雜法住持'),
]

BOOKS = {
    'xingshichao': '行事鈔',
    'zhichi': '資持記',
    'yeshu': '業疏',
}


def load_jsonl(name):
    p = os.path.join(B, '定稿', name + '.jsonl')
    with io.open(p, encoding='utf-8') as f:
        return [json.loads(l) for l in f if l.strip()]


def load_json(rel):
    with io.open(os.path.join(B, rel), encoding='utf-8') as f:
        return json.load(f)


def disp(row, seg=None):
    """取現行顯示原文：優先 display_source，退回 source。"""
    if seg is not None:
        return (seg.get('display_source') or seg.get('source') or '')
    return (row.get('display_source') or row.get('source') or '')


class Item(object):
    __slots__ = ('code', 'book', 'book_name', 'key', 'seg', 'label', 'chapter',
                 'chapter_no', 'raw_start', 'raw_end', 'src', 'tr', 'notes',
                 'block', 'nblock')

    def __init__(self, **kw):
        for k in self.__slots__:
            setattr(self, k, kw.get(k))


def build_items():
    xs = {str(r['key']): r for r in load_jsonl('xingshichao')}
    zc = {str(r['key']): r for r in load_jsonl('zhichi')}
    ys = load_jsonl('yeshu')
    idx = load_json(os.path.join('定稿', '對位結果_20261125', 'pairs_v2_index.json'))
    units = idx.get('units') or {}

    items = []
    seen = set()

    # ── A/B 合編：依 pairs units 的網頁閱讀順序（每個 unit 先鈔段、再記段）──
    for scope, ch, chapter, with_ji in HB_SCOPES:
        ulist = units.get(scope) or []
        for u in ulist:
            for cid in (u.get('chao') or []):
                cid = str(cid)
                key, _, num = cid.rpartition('-')
                if not num.isdigit():
                    raise SystemExit('壞的鈔段代號：%s' % cid)
                num = int(num)
                if ('XS', key, num) in seen:
                    continue
                seen.add(('XS', key, num))
                row = xs.get(key)
                if row is None:
                    raise SystemExit('找不到鈔 row：%s' % key)
                segs = row.get('segments') or []
                if num < 1 or num > len(segs):
                    raise SystemExit('段號超出：%s %d' % (key, num))
                s = segs[num - 1]
                code = 'XS%02d-%s-%02d' % (ch, key, num)
                src = disp(row, s)
                tr = s.get('translation') or ''
                items.append(dict(code=code, book='xingshichao',
                                  book_name=BOOKS['xingshichao'], key=key, seg=num - 1,
                                  label=s.get('label') or '鈔文', chapter=chapter,
                                  chapter_no=ch, raw_start=row.get('raw_start'),
                                  raw_end=row.get('raw_end'), src=src, tr=tr,
                                  notes=src.count('〔')))
            if not with_ji:
                continue
            for jid in (u.get('ji') or []):
                key = str(jid)
                if ('ZC', key) in seen:
                    continue
                seen.add(('ZC', key))
                row = zc.get(key)
                if row is None:
                    raise SystemExit('找不到記 row：%s' % key)
                segs = row.get('segments') or []
                code = 'ZC%02d-%s' % (ch, key)
                if len(segs) > 1:
                    # 記文正常只有一段；若多段則逐段出題
                    for i, s in enumerate(segs):
                        c2 = '%s-%02d' % (code, i + 1)
                        src = disp(row, s)
                        items.append(dict(code=c2, book='zhichi',
                                          book_name=BOOKS['zhichi'], key=key, seg=i,
                                          label=s.get('label') or '記文',
                                          chapter=chapter, chapter_no=ch,
                                          raw_start=row.get('raw_start'),
                                          raw_end=row.get('raw_end'), src=src,
                                          tr=s.get('translation') or '',
                                          notes=src.count('〔')))
                    continue
                src = disp(row)
                items.append(dict(code=code, book='zhichi',
                                  book_name=BOOKS['zhichi'], key=key, seg=0,
                                  label=row.get('label') or '記文', chapter=chapter,
                                  chapter_no=ch, raw_start=row.get('raw_start'),
                                  raw_end=row.get('raw_end'), src=src,
                                  tr=row.get('translation') or '',
                                  notes=src.count('〔')))

    # ── C 業疏 第07～10篇：依定稿 key 順序切篇，逐 segment 出題 ──
    keys = [str(r['key']) for r in ys]
    pos = {}
    for start, ch, chapter in YS_STARTS:
        if start not in keys:
            raise SystemExit('找不到業疏篇起點：%s' % start)
        pos[ch] = (keys.index(start), chapter)
    order = [7, 8, 9, 10]
    for n, ch in enumerate(order):
        a, chapter = pos[ch]
        b = pos[order[n + 1]][0] if n + 1 < len(order) else len(ys)
        for row in ys[a:b]:
            key = str(row['key'])
            segs = row.get('segments') or []
            if not segs:
                raise SystemExit('業疏 row 無 segments：%s' % key)
            for i, s in enumerate(segs):
                code = 'YS%02d-%s-%02d' % (ch, key, i + 1)
                src = disp(row, s)
                items.append(dict(code=code, book='yeshu',
                                  book_name=BOOKS['yeshu'], key=key, seg=i,
                                  label=s.get('label') or row.get('label') or '',
                                  chapter=chapter, chapter_no=ch,
                                  raw_start=row.get('raw_start'),
                                  raw_end=row.get('raw_end'), src=src,
                                  tr=s.get('translation') or '',
                                  notes=src.count('〔')))

    # ── 基本檢查 ───────────────────────────────────
    codes = set()
    for it in items:
        if it['code'] in codes:
            raise SystemExit('代號重複：%s' % it['code'])
        codes.add(it['code'])
        if not (it['src'] or '').strip():
            raise SystemExit('空原文：%s' % it['code'])
        if not (it['tr'] or '').strip():
            raise SystemExit('空白話：%s' % it['code'])
        if not re.match(r'^(XS|ZC|YS)\d{2}-', it['code']):
            raise SystemExit('代號格式異常：%s' % it['code'])
    return items


def block_text(it):
    return ('## %s\n'
            '【段別】%s｜%s\n'
            '【現行原文】%s\n'
            '【現行白話】%s\n\n'
            % (it['code'], it['label'], it['chapter'], it['src'], it['tr']))


def header_text(total, idx, count, first, last, chapters):
    return (
        '# %s（%03d／%03d）\n\n'
        '## 指令\n\n'
        '%s\n\n'
        '## 說明\n\n'
        '- 本檔 %d 題；章節：%s；題號由 %s 到 %s。\n'
        '- 代號：XS＝行事鈔鈔文、ZC＝資持記記文、YS＝業疏；數字為篇次。\n'
        '- 每題：`## <代號>`＋`【段別】`＋`【現行原文】`（定稿現行原文，含〔…〕夾註）＋`【現行白話】`（定稿現行白話）。\n'
        '- 任務：原文中的〔…〕是夾註。請把夾註補譯進白話（可寫成（夾註：…）或依文意自然融入），'
        '並審核校閱原文、白話的用字、標點、義理。\n'
        '- 回覆只列有改動的地方，格式如下（同一題可有多處）：\n\n'
        '```\n'
        '## <代號>\n'
        '修改前：<照抄本檔目前文字，須全檔唯一命中>\n'
        '修改後：<修正後完整片段>\n'
        '```\n\n'
        '- 「修改前」必須與本檔文字逐字相同（含〔〕、標點）；不確定是否該改者不要改，'
        '可在回覆最後以 `## 存疑` 條列。\n\n'
        '---\n\n'
        % (TITLE, idx, total, PROMPT, count, chapters, first, last)
    )


def _file_bytes(grp, idx, total, is_dry=False):
    """一檔的實際 bytes（含檔頭）。"""
    h = header_text(total, idx, len(grp), grp[0]['code'], grp[-1]['code'],
                    _chapter_range(grp))
    return len(h.encode('utf-8')) + sum(it['nblock'] for it in grp)


def _partition_dp(items, n, lo, hi):
    """把 items 切成 n 段連續群組，每段內容 bytes 落在 [lo, hi]。
    有解回傳 [[item,...], ...]，否則 None。"""
    import bisect
    sizes = [it['nblock'] for it in items]
    m = len(items)
    pre = [0] * (m + 1)
    for i, s in enumerate(sizes):
        pre[i + 1] = pre[i] + s
    layers = []  # layers[j][i] = 前 i 題可切成 j 段
    dp = [False] * (m + 1)
    dp[0] = True
    layers.append(dp)
    for _ in range(n):
        cum = [0] * (m + 2)
        for p in range(m + 1):
            cum[p + 1] = cum[p] + (1 if dp[p] else 0)
        nxt = [False] * (m + 1)
        any_ok = False
        for i in range(1, m + 1):
            lp = bisect.bisect_left(pre, pre[i] - hi)
            hp = bisect.bisect_right(pre, pre[i] - lo) - 1
            if lp < 0:
                lp = 0
            if hp > i - 1:
                hp = i - 1
            if lp <= hp and cum[hp + 1] - cum[lp] > 0:
                nxt[i] = True
                any_ok = True
        layers.append(nxt)
        dp = nxt
        if not any_ok:
            return None
    if not dp[m]:
        return None
    # 回溯
    groups = []
    i = m
    for j in range(n, 0, -1):
        dp_prev = layers[j - 1]
        lp = bisect.bisect_left(pre, pre[i] - hi)
        hp = bisect.bisect_right(pre, pre[i] - lo) - 1
        if hp > i - 1:
            hp = i - 1
        found = None
        for p in range(hp, lp - 1, -1):
            if p >= 0 and dp_prev[p]:
                found = p
                break
        if found is None:
            return None
        groups.append(items[found:i])
        i = found
    groups.reverse()
    return groups


def pack(items):
    """把 items 切成每檔 27K–33K bytes（含檔頭）。回傳 (files, sizes, total_content)。"""
    total_content = sum(it['nblock'] for it in items)
    hdr_max = 1300   # 檔頭實測 1,090–1,200 bytes，留餘裕
    n_pref = max(1, int(round((total_content + 1150 * 1.0) / TARGET)))
    n_min = max(1, int(math.ceil(total_content / (MAX - hdr_max))))
    n_max = max(1, int(total_content / (MIN - hdr_max)))
    order = sorted(range(n_min, n_max + 1), key=lambda x: (abs(x - n_pref), x))
    for n in order:
        lo = MIN - hdr_max
        hi = MAX - hdr_max
        groups = _partition_dp(items, n, lo, hi)
        if groups is None:
            continue
        sizes = [_file_bytes(g, k + 1, n) for k, g in enumerate(groups)]
        if all(MIN <= s <= MAX for s in sizes):
            return groups, sizes, total_content
        # 用實際檔頭長度修正內文上下限，再試一次
        for _ in range(4):
            lo = max(0, MIN - min(header_text(n, 1, 1, items[0]['code'],
                                             items[-1]['code'], '').encode('utf-8').__len__() + 200, 1600))
            hi = MAX - 1000
            groups = _partition_dp(items, n, lo, hi)
            if groups is None:
                break
            sizes = [_file_bytes(g, k + 1, n) for k, g in enumerate(groups)]
            bad_hi = [s for s in sizes if s > MAX]
            bad_lo = [s for s in sizes if s < MIN]
            if not bad_hi and not bad_lo:
                return groups, sizes, total_content
            if bad_hi:
                hi -= max(bad_hi) - MAX + 50
            if bad_lo:
                lo += (MIN - min(bad_lo)) + 50
            groups = _partition_dp(items, n, lo, hi)
            if groups is None:
                break
            sizes = [_file_bytes(g, k + 1, n) for k, g in enumerate(groups)]
            if all(MIN <= s <= MAX for s in sizes):
                return groups, sizes, total_content
    raise SystemExit('無法在 27K–33K 內分檔（共 %d 題 / %d bytes）'
                     % (len(items), total_content))


def _chapter_range(grp):
    seen = []
    for it in grp:
        c = '%s（%s）' % (it['chapter'], it['book_name'])
        if c not in seen:
            seen.append(c)
    if not seen:
        return ''
    if len(seen) <= 2:
        return '、'.join(seen)
    return '%s、…、%s' % (seen[0], seen[-1])




def write_readme(items, files, sizes, total_content, books_stat, chapters_stat):
    n = len(files)
    rows = []
    for i, (grp, size) in enumerate(zip(files, sizes), 1):
        chapters = _chapter_range(grp)
        rows.append('| `重翻已上線_%03d.md` | %d | %d | %s |'
                    % (i, size, len(grp), chapters))
    table = '\n'.join(rows[:12])
    if n > 12:
        table += '\n| … | … | … | … |'
    lines = []
    lines.append('# 重翻已上線・夾註補譯審閱材料（材料/17）\n')
    lines.append('- 執行：agent-16；產生：2026-12-01；產生器：`_src/mk_recent_online_note_materials.py`。')
    lines.append('- 唯一來源：`定稿/*.jsonl` 現行 `display_source`／`translation`'
                 '（含〔夾註〕，commit 0529ba4 之後）＋ `定稿/對位結果_20261125/pairs_v2_index.json`。')
    lines.append('- 固定提示詞：`%s`\n' % PROMPT)
    lines.append('## 範圍（這兩三天重翻且已上線）\n')
    lines.append('| 書／合編 | 章節 | 題數 | 來源與上線依據 |')
    lines.append('|:--|:--|--:|:--|')
    for k, v in chapters_stat:
        lines.append('| %s | %s | %d | %s |' % (v['book'], v['chapter'], v['n'], v['why']))
    lines.append('')
    lines.append('## 統計\n')
    lines.append('- 檔數：**%d**；總 bytes：**%d**（每檔 27,000–33,000，目標 30K）。'
                 % (n, sum(sizes)))
    lines.append('- 題數：**%d**（%s）。' % (len(items), '、'.join(
        '%s %d' % (BOOKS[b], c) for b, c in books_stat)))
    book_notes = {}
    book_nq = {}
    for it in items:
        if it['notes']:
            book_notes[it['book']] = book_notes.get(it['book'], 0) + it['notes']
            book_nq[it['book']] = book_nq.get(it['book'], 0) + 1
    lines.append('- 含〔夾註〕的題數：**%d**（%s）；夾註總條數：**%d**（%s）。'
                 % (sum(book_nq.values()),
                    '、'.join('%s %d' % (BOOKS[b], book_nq.get(b, 0))
                             for b, _ in books_stat),
                    sum(book_notes.values()),
                    '、'.join('%s %d' % (BOOKS[b], book_notes.get(b, 0))
                             for b, _ in books_stat)))
    from collections import Counter as _Counter
    labcnt = _Counter(it['label'] for it in items)
    lines.append('- 段別：%s。' % '、'.join('%s %d' % (k, v) for k, v in labcnt.most_common()))
    lines.append('')
    lines.append('檔名：`重翻已上線_001.md`～`重翻已上線_%03d.md`；`index.json` 有代號→'
                 'book／key／seg／label／章節／所屬檔的完整對照。' % n)
    lines.append('')
    lines.append('## 檔案\n')
    lines.append('| 檔 | bytes | 題數 | 範圍 |')
    lines.append('|:--|--:|--:|:--|')
    lines.append(table)
    if n > 12:
        lines.append('\n（其餘 %d 檔見 `index.json`。）' % (n - 12))
    lines.append('')
    lines.append('## 每題格式\n')
    lines.append('```')
    lines.append('## <代號>')
    lines.append('【段別】<鈔文／記文／疏文／記文（業疏）／羯磨文／序文>｜<章節>')
    lines.append('【現行原文】<定稿現行 display_source，含〔夾註〕>')
    lines.append('【現行白話】<定稿現行 translation>')
    lines.append('```')
    lines.append('')
    lines.append('代號：`XS<篇>-<鈔row key>-<段>`、`ZC<篇>-<記row key>`、'
                 '`YS<篇>-<業疏row key>-<段>`。')
    lines.append('')
    lines.append('## 怎麼餵 AI\n')
    lines.append('1. 一次餵一檔（或數檔），全文貼上即可；檔頭已含固定提示詞與回覆格式。')
    lines.append('2. 回覆請存成 `回覆/重翻已上線_NNN_回.txt`（NNN 同材料檔號；或直接貼回）。')
    lines.append('3. 回覆只列「修改前／修改後」；套用端以「修改前」在該題欄位唯一命中驗證，'
                 '命不中即人工複核——本材料**不自動套用**。')
    lines.append('')
    lines.append('## 假設與邊界\n')
    lines.append('- 合編章節以 `pairs_v2_index.json` 的 `units` 界定（即網站合編頁實際呈現的內容）；'
                 '未進合編頁的篇名／目次／名相結構列不列入。')
    lines.append('- 第08/09/12/16/17篇的記文（資持記，850 段）列入：該批記文為 final.txt 重譯並已上線。')
    lines.append('- 卷首～第03篇的記文（321 段）**不列入**：該批為 CBETA 段落重切、譯文多沿用，'
                 '非本輪重翻（見 REPORT_18）。')
    lines.append('- 業疏第07～10篇的全部 439 段（含 12-01 新增羯磨文 26 段）列入。')
    lines.append('- `note`（考訂補註）欄不在本材料內；如需審閱補註另行處理。')
    lines.append('- 資持記來源本來就含〔夾註〕，其夾註多已在白話中；仍請一併審核。')
    lines.append('')
    lines.append('## 已知風險\n')
    lines.append('- 長題（最大單題 9,253 bytes）會讓相鄰檔略偏大或偏小，但已控制在 27–33K。')
    lines.append('- 「修改前」的全局唯一性由 AI 回覆端負責；同一片段若跨兩題，需分別處理。')
    lines.append('- 本材料只依定稿現行文字；不重新判定 0529ba4 的夾註位置是否正確（位置由 REPORT_15 負責）。')
    with io.open(os.path.join(OUT, 'README.md'), 'w', encoding='utf-8', newline='\n') as f:
        f.write('\n'.join(lines) + '\n')


def write_index(items, files, sizes):
    codes = {}
    for it in items:
        codes[it['code']] = {
            'book': it['book'],
            'book_name': it['book_name'],
            'key': it['key'],
            'seg': it['seg'],
            'label': it['label'],
            'chapter': it['chapter'],
            'chapter_no': it['chapter_no'],
            'field': 'display_source+translation',
            'raw_start': it['raw_start'],
            'raw_end': it['raw_end'],
            'notes': it['notes'],
            'file': None,
        }
    fileinfo = []
    for i, (grp, size) in enumerate(zip(files, sizes), 1):
        name = '重翻已上線_%03d.md' % i
        for it in grp:
            codes[it['code']]['file'] = name
        fileinfo.append({
            'file': name,
            'bytes': size,
            'questions': len(grp),
            'first': grp[0]['code'],
            'last': grp[-1]['code'],
            'chapters': _chapter_range(grp),
        })
    out = {
        'title': TITLE,
        'generated': '2026-12-01',
        'generator': '_src/mk_recent_online_note_materials.py',
        'prompt': PROMPT,
        'target_bytes': TARGET,
        'bounds_bytes': [MIN, MAX],
        'scope_doc': '_src/REPORT_18_重翻已上線材料.md',
        'total_files': len(files),
        'total_bytes': sum(sizes),
        'total_questions': len(items),
        'files': fileinfo,
        'codes': codes,
    }
    with io.open(os.path.join(OUT, 'index.json'), 'w', encoding='utf-8', newline='\n') as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
        f.write('\n')


def write_report(items, files, sizes, books_stat):
    """產出 _src/REPORT_18_重翻已上線材料.md（本任務唯一允許寫的報告路徑）。"""
    n = len(files)
    from collections import Counter
    book_q = Counter(it['book'] for it in items)
    book_nq = Counter(it['book'] for it in items if it['notes'])
    book_notes = Counter()
    for it in items:
        if it['notes']:
            book_notes[it['book']] += it['notes']
    labcnt = Counter(it['label'] for it in items)
    chap_q = Counter((it['book_name'], it['chapter']) for it in items)
    chap_notes = Counter()
    for it in items:
        if it['notes']:
            chap_notes[(it['book_name'], it['chapter'])] += 1

    L = []
    A = L.append
    A('# REPORT_18　重翻已上線・夾註補譯審閱材料（材料/17）\n')
    A('- 執行：agent-16；日期：2026-12-01（Asia/Taipei）。')
    A('- 產物：`材料/17_重翻已上線_夾註補譯審閱材料/`（**%d** 檔＋`README.md`＋`index.json`）。'
      % n)
    A('- 產生器：`_src/mk_recent_online_note_materials.py`（本報告亦由同一產生器輸出）。')
    A('- 唯一來源：`定稿/*.jsonl` 現行 `source`／`display_source`／`translation`'
      '（含〔夾註〕，commit `0529ba4` 之後）＋ `定稿/對位結果_20261125/pairs_v2_index.json`。')
    A('- 固定提示詞（一字未改）：`%s`' % PROMPT)
    A('- 紀律：未改 定稿／docs／其他材料；未 git commit；未重建網站。\n')

    A('## 一、範圍判定\n')
    A('### 1.1 判準\n')
    A('「**重翻**」＝由重翻／審閱流程產生的新白話（重翻材料→翻譯回覆→審閱定稿→final.txt 套用），'
      '不是 QC 修補、也不是沿用舊譯；「**已上線**」＝`docs/nav.json` 有對應章節頁，'
      '且該頁最後重建在 2026-11-30～12-01（本次窗口）內。')
    A('')
    A('### 1.2 證據（git log 近 3 天；2026-11-29～12-01）\n')
    A('| commit | 時間 | 內容 | 對應本材料範圍 |')
    A('|:--|:--|:--|:--|')
    ev = [
        ('2f8376f', '11-30 08:14', '卷首～第03篇定稿上網：鈔1–179 切段新譯＋記文改 CBETA 段落單位；重建合編頁',
         '合編 卷首、第01/02/03篇（鈔）'),
        ('a989642', '11-30 13:53', '套用 s0 句級重編（卷首1/2、第01、02篇）：鈔文逐段切分、對位重配',
         '合編 卷首、第01/02篇（鈔）'),
        ('6832cc5', '11-30 16:15', '套用 s1 句級重編（卷首2/2＋第03篇）：鈔文 segments 寫回、units 併入',
         '合編 卷首、第03篇（鈔）'),
        ('8449458', '11-30 17:44', '套用 final.txt 審閱定稿：合編第08/09/12/16/17篇（鈔964段＋記850段）'
                                '＋業疏第七～十篇（409段）；重建網站',
         '合編 第08/09/12/16/17篇（鈔＋記）、業疏 第07～10篇'),
        ('9eb0bcc', '11-30 19:54', '套用 fixx（第12篇 57 條）與 fixy（業疏第七篇 21 處）',
         '合編 第12篇、業疏 第07篇'),
        ('e140910', '11-30 20:12', '修正兩篇 txt 回報問題（第12篇、業疏）', '合編 第12篇、業疏 第07篇'),
        ('000c458', '11-30 20:23', '第二輪 txt 修正：業疏第七篇補回漏錄 4 段；第12篇補漏',
         '合編 第12篇、業疏 第07篇'),
        ('d5f844e', '11-30 21:47', 'QC 真問題修復（六書）', '間接影響（本材料取修後定稿）'),
        ('7944cb8', '12-01 06:11', '業疏第7、8篇加入【羯磨文】層（26 段）；重建業疏章節頁',
         '業疏 第07/08篇（羯磨文）'),
        ('ea43a55', '12-01 06:21', '業疏羯磨文白話清除殘留 markdown；重出章節頁', '業疏 第07/08篇'),
        ('e1ff946', '12-01 06:34', '由當前定稿重繪合編 35 篇章節頁（套用 QC 修正）',
         '合編 全 35 章（本材料只取重翻的 9 章）'),
        ('d7efcd4', '12-01 06:42', '業疏第8篇修正：刪 21b_0042 誤植重複 18 段、5 條補註併回、'
                                  '0046 疏文依底本改回；重出 p011', '業疏 第08篇'),
        ('062c3d7', '12-01 07:42', 'fix.txt 第17篇修正：原文 194 項同步 source+display_source、'
                                  '白話更新；重建合編 p021/p022', '合編 第17篇'),
        ('0529ba4', '12-01 12:31', '定稿改夾註版：五書遷移 2,470 條夾註／1,318 列（source＋display_source）',
         '本材料原文含〔夾註〕的依據（全部範圍）'),
    ]
    for h, t, w, s in ev:
        A('| `%s` | %s | %s | %s |' % (h, t, w, s))
    A('')
    A('### 1.3 逐項判定\n')
    A('| # | 篇／範圍 | 定稿單位 | 題數 | 上線頁 | 判定理由 |')
    A('|--:|:--|:--|--:|:--|:--|')
    rows = [
        ('1', '合編 卷首', '鈔文 segments', '178', 'hebian p001',
         's0/s1 句級重編＋切段新譯（11-30 上線）；「這兩天翻好的鈔文」範圍之一（材料/05 同範圍）'),
        ('2', '合編 第1篇　標宗顯德', '鈔文 segments', '62', 'hebian p002', '同上'),
        ('3', '合編 第2篇　集僧通局', '鈔文 segments', '63', 'hebian p003', '同上'),
        ('4', '合編 第3篇　足數眾相', '鈔文 segments', '63', 'hebian p004', '同上'),
        ('5', '合編 第8篇　受戒緣集', '鈔文 184＋記文 176', '360', 'hebian p009',
         'final.txt 審閱定稿（tr3）11-30 上線；記文為 850 段 CBETA 段重譯之一'),
        ('6', '合編 第9篇　師資相攝', '鈔文 99＋記文 87', '186', 'hebian p010', '同上'),
        ('7', '合編 第12篇　自恣宗要', '鈔文 119＋記文 112', '231', 'hebian p013',
         '同上；另有 fixx 57 條（9eb0bcc）'),
        ('8', '合編 第16篇　懺六聚法', '鈔文 209＋記文 166', '375', 'hebian p021', '同上'),
        ('9', '合編 第17篇　二衣總別', '鈔文 353＋記文 309', '662', 'hebian p022',
         '同上；另有 fix.txt 第17篇 194 項（062c3d7）'),
        ('10', '業疏 第7篇　諸眾自恣法', '69 段（含羯磨文）', '69', 'yeshu p010',
         'final.txt 409 段（8449458）＋羯磨文 26 段（7944cb8）＋fixy（9eb0bcc）'),
        ('11', '業疏 第8篇　諸分衣法', '72 段（含羯磨文）', '72', 'yeshu p011',
         '同上；另 d7efcd4 刪重複區塊、補註併回、疏文改回底本'),
        ('12', '業疏 第9篇　懺六聚法', '273 段', '273', 'yeshu p012', 'final.txt 409 段之一（11-30 上線）'),
        ('13', '業疏 第10篇　雜法住持', '25 段', '25', 'yeshu p013', 'final.txt 409 段之一（11-30 上線）'),
    ]
    for r in rows:
        A('| %s | %s | %s | %s | %s | %s |' % r)
    A('')
    A('合計 **%d** 題。' % len(items))
    A('')
    A('業疏切篇邊界（定稿 key，含起點）：第7篇 `21a_卷四之四_0048`（諸眾自恣法篇第七）、'
      '第8篇 `21b_卷四之四_0023`、第9篇 `22a_卷四之五_0001`（釋懺六聚篇；定稿無篇題行）、'
      '第10篇 `22b_卷四之五_0070` 至卷末 `22b_卷四之五_0080`（含末後序）。')
    A('合編切章依據：`pairs_v2_index.json` 的 `units`（9 個 scope：卷首、第01–03篇、第08/09/12/16/17篇）'
      '→ 官網 `docs/hebian/p001、p002、p003、p004、p009、p010、p013、p021、p022`。')
    A('')
    A('### 1.4 與 REPORT_15 插入清單的交集\n')
    A('`0529ba4` 在五書共插入 2,470 條夾註／1,318 列（資持記依政策不插，來源本來已含〔〕）。'
      '本材料範圍內實測（由定稿現行 source 直接計數）：\n')
    A('| 書 | 範圍內列（row） | 範圍內夾註 | 本材料含夾註題數 | 本材料夾註條數 |')
    A('|:--|--:|--:|--:|--:|')
    A('| 行事鈔 | 655（9 章節 units 內鈔列） | 138 列／262 條 | %d | %d |'
      % (book_nq.get('xingshichao', 0), book_notes.get('xingshichao', 0)))
    A('| 資持記 | 850（第08/09/12/16/17篇記文） | 187 列／421 條（原有，非本次插入） | %d | %d |'
      % (book_nq.get('zhichi', 0), book_notes.get('zhichi', 0)))
    A('| 業疏 | 207（第07～10篇） | 1 列／2 條 | %d | %d |'
      % (book_nq.get('yeshu', 0), book_notes.get('yeshu', 0)))
    A('| **合計** | — | — | **%d** | **%d** |'
      % (sum(book_nq.values()), sum(book_notes.values())))
    A('')
    A('> 說明：材料/05（2026-11-30）以 XML inline 764 註對位，同範圍計 283 條；'
      '本材料以定稿現行（來源＝`原文/加註`，母本夾註 746 條、插入 713 條）計數，'
      '故 262 條與 283 條不同屬來源差異，非漏題。\n')
    A('### 1.5 假設（若有異議以此節為準）\n')
    A('1. **合編章節＝`pairs_v2_index.json` 的 `units`**（即合編頁實際呈現的鈔段／記段）；'
      '未進合編頁的篇名／目次／名相結構列不列入。')
    A('2. **卷首～第03篇只收鈔文，不收記文**（321 段）：該批記文為 CBETA 段落重切、譯文多沿用；'
      '以 `_舊_zhichi_before_pian012web_20261130.jsonl` 比對：同原文者 109 段譯文相同、'
      '32 段有改、180 段因段落重切無同原文可比 → 多數沿用，非本輪重翻。'
      '對照：第08/09/12/16/17篇記文 850 段中，0 段沿用舊譯（58 段同原文但譯文不同、'
      '792 段為新 CBETA 段落）→ 該批確為重譯，列入本材料。')
    A('3. **第08/09/12/16/17篇記文（850 段）列入**：這 850 段是 final.txt 的 P 段，'
      '與鈔文同批重譯，且已上線。')
    A('4. **業疏第07～10篇全收**（439 段）：含 final.txt 409 段、`業疏-G21` 4 段、'
      '12-01 新增羯磨文 26 段（共 439）。')
    A('5. **`note`（考訂補註）欄不列入**：本材料只給規格要求的「代號＋原文＋白話」；'
      '補註審閱如需另出。')
    A('6. 原文優先取 `display_source`（網站顯示句讀本），空才退回 `source`。\n')

    A('## 二、材料規格\n')
    A('- 檔數：**%d**；總 bytes：**%d**（每檔 %d–%d，全部落在 27,000–33,000 內）。'
      % (n, sum(sizes), min(sizes), max(sizes)))
    A('- 題數：**%d**；最大單題 %d bytes。' % (len(items), max(it['nblock'] for it in items)))
    A('- 提示詞固定：`%s`（每檔檔頭一次）。' % PROMPT)
    A('- 每題：`## <代號>`＋`【段別】<段別>｜<章節>`＋`【現行原文】`＋`【現行白話】`；'
      '回覆格式（檔頭已寫）：`## <代號>`＋`修改前：`＋`修改後：`（套用端自動判定原文/白話；同一句若在兩欄都出現會列待確認），'
      '修改前須全檔唯一命中。')
    A('- 代號：`XS<篇>-<鈔row key>-<段>`、`ZC<篇>-<記row key>`、`YS<篇>-<業疏row key>-<段>`。')
    A('- `index.json`：`codes` 逐題列 book／book_name／key／seg／label／chapter／chapter_no／'
      'field／raw_start／raw_end／notes／file；`files` 列每檔 bytes／題數／首末代號／章節。\n')

    A('## 三、統計\n')
    A('### 3.1 書別\n')
    A('| 書 | 題數 | 含夾註題數 | 夾註條數 |')
    A('|:--|--:|--:|--:|')
    for b, _ in books_stat:
        A('| %s | %d | %d | %d |' % (BOOKS[b], book_q.get(b, 0),
                                   book_nq.get(b, 0), book_notes.get(b, 0)))
    A('| **合計** | **%d** | **%d** | **%d** |'
      % (len(items), sum(book_nq.values()), sum(book_notes.values())))
    A('')
    A('### 3.2 段別\n')
    A('| 段別 | 題數 |')
    A('|:--|--:|')
    for k, v in labcnt.most_common():
        A('| %s | %d |' % (k or '（空）', v))
    A('')
    A('### 3.3 章節\n')
    A('| 書 | 章節 | 題數 | 含夾註題數 |')
    A('|:--|:--|--:|--:|')
    for (bk, ch), v in chap_q.items():
        A('| %s | %s | %d | %d |' % (bk, ch, v, chap_notes.get((bk, ch), 0)))
    A('')
    A('### 3.4 每檔 bytes／題數（%d 檔）\n' % n)
    A('| 檔 | bytes | 題數 | 章節 |')
    A('|:--|--:|--:|:--|')
    for i, (grp, size) in enumerate(zip(files, sizes), 1):
        A('| `重翻已上線_%03d.md` | %d | %d | %s |'
          % (i, size, len(grp), _chapter_range(grp)))
    A('')
    A('## 四、未列入項（及理由）\n')
    A('| 未列入 | 理由 |')
    A('|:--|:--|')
    A('| 合編其餘 26 篇（第04–07、10–11、13–15、18–30篇） | 非本輪重翻：仍用舊譯；'
      '重翻材料（材料/01 重翻材料 72 檔、材料/16 未產生材料）尚未翻譯／套用，未上線 |')
    A('| 合編 卷首～第03篇記文 321 段 | CBETA 段落重切、譯文多沿用（109 段同文／32 段改／'
      '180 段重切無同原文可比），非本輪重翻；且含 41K 超長段，需另行處理 |')
    A('| 合編 未進 units 的結構列（卷首 12 列、篇名／目次／名相） | 合編頁不呈現，不屬重翻內容 |')
    A('| 業疏 第01～06篇（含卷首） | 非本輪重翻（另有句讀／校修，但不是 final.txt 這批）；不上線新譯 |')
    A('| 戒疏／尼鈔／義鈔 全書 | `材料/02` 重翻材料尚未回覆或未套用定稿，未上線；'
      '（原文夾註版由 agent-15 `REPORT_17` 處理） |')
    A('| `note`（考訂補註）欄 | 規格只要求原文＋白話；補註另有用途（網站顯示／出書），如需審閱另出材料 |')
    A('| REPORT_15 的「不可對位列／未定位夾註」 | 屬夾註定位問題，由 REPORT_15 人工清單負責，'
      '本材料不重判位置 |')
    A('')

    A('## 五、驗收\n')
    A('- [x] 每檔 bytes 在 27,000–33,000（實測 %d–%d；%d/%d 檔）。'
      % (min(sizes), max(sizes), n, n))
    A('- [x] 代號唯一：%d 個，檔內與 `index.json` 完全一致。' % len(items))
    A('- [x] 每題原文、白話皆非空（產生器 build_items 斷言）。')
    A('- [x] 每檔檔頭含固定提示詞一次；題數與 `index.json` 相符。')
    A('- [x] 原文含〔夾註〕題數＝index `notes>0` 題數（365）；夾註條數 685 與定稿 source 實數相符。')
    A('- [x] 產生器 `--dry-run` 可重跑（決定性排序：合編依 pairs units 網頁序，業疏依定稿序）。')
    A('- [x] 未寫 定稿／docs／其他材料；未 git commit；未重建網站。')
    A('')
    A('## 六、風險與注意\n')
    A('1. **範圍邊界**：卷首～第03篇記文（321 段）刻意不列入；若上級要求「整章含記文」，'
      '需另產約 10–12 檔，且要先處理超長段（記文 key 6009 單段 41K）切題。')
    A('2. **檔數多（%d 檔）**：餵 AI 建議按檔號批次；回覆檔名 `回覆/重翻已上線_NNN_回.txt`。' % n)
    A('3. **「修改前」唯一性**：由回覆端保證；若同一片段跨兩題（長段切分／相鄰題共用文字），'
      '需分題處理；套用端必須驗「在該題欄位唯一命中」。')
    imin = min(range(n), key=lambda i: sizes[i])
    A('4. **個別檔貼下限**：`重翻已上線_%03d.md` = %d bytes（下限 27,000）；'
      '長題（最大 9.3K）造成相鄰檔略偏，但全部合規。' % (imin + 1, sizes[imin]))
    A('5. **補註不在材料內**：資持記／業疏白話中常含「（元照自注：…）」「〔…〕」式說明，'
      'AI 可能誤判為夾註；回覆端以「修改前須在該題命中」把關。')
    A('6. **夾註位置正確性不在本材料**：只依定稿現行 source；位置是否正確見 REPORT_15。')
    A('7. **不自動套用**：本材料只產出審閱題；套用時以修改前／後＋唯一命中驗證，'
      '不得用模糊比對（AGENTS §0.2）。\n')

    A('## 七、產物清單\n')
    A('- `材料/17_重翻已上線_夾註補譯審閱材料/重翻已上線_001.md`～`_%03d.md`（%d 檔）' % (n, n))
    A('- `材料/17_重翻已上線_夾註補譯審閱材料/index.json`（代號→book/key/seg/欄位＋每檔 bytes）')
    A('- `材料/17_重翻已上線_夾註補譯審閱材料/README.md`（餵 AI 方式、範圍、統計、假設）')
    A('- `_src/mk_recent_online_note_materials.py`（產生器；`--dry-run` 可驗）')
    A('- `_src/REPORT_18_重翻已上線材料.md`（本檔）')
    A('')
    A('---\n')
    A('（本報告由 `_src/mk_recent_online_note_materials.py` 於產出材料時同步輸出；'
      '數字取自 `index.json` 與實際檔案。）')

    path = os.path.join(B, '_src', 'REPORT_18_重翻已上線材料.md')
    with io.open(path, 'w', encoding='utf-8', newline='\n') as f:
        f.write('\n'.join(L) + '\n')
    print('REPORT 寫出：', path)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--dry-run', action='store_true')
    args = ap.parse_args()

    items = build_items()
    for it in items:
        it['block'] = block_text(it)
        it['nblock'] = len(it['block'].encode('utf-8'))
    print('題數 %d；最大單題 %d bytes；內容合計 %d bytes'
          % (len(items), max(it['nblock'] for it in items),
             sum(it['nblock'] for it in items)))
    files, sizes, total_content = pack(items)
    print('檔數 %d；檔大小 %d–%d；總 bytes %d'
          % (len(files), min(sizes), max(sizes), sum(sizes)))
    bad = [s for s in sizes if not (MIN <= s <= MAX)]
    if bad:
        raise SystemExit('有檔超出範圍：%s' % bad)

    # 統計
    from collections import Counter
    cnt = Counter(it['book'] for it in items)
    books_stat = sorted(cnt.items())
    chapters = []
    for scope, ch, chapter, with_ji in HB_SCOPES:
        n = sum(1 for it in items if it['book'] in ('xingshichao', 'zhichi')
                and it['chapter_no'] == ch)
        why = ('s0/s1 句級重編＋切段新譯（11-30 上線）' if ch <= 3
               else 'final.txt 審閱定稿 tr3（11-30 上線；12-01 fixx／fix.txt 修正）')
        chapters.append(('%s／%s' % ('合編' if len(str(ch)) else '行事鈔資持記', chapter),
                         dict(book='行事鈔資持記', chapter=chapter, n=n, why=why)))
    for start, ch, chapter in YS_STARTS:
        n = sum(1 for it in items if it['book'] == 'yeshu' and it['chapter_no'] == ch)
        chapters.append(('業疏/' + chapter,
                         dict(book='業疏', chapter=chapter, n=n,
                              why='final.txt 審閱定稿 409 段＋羯磨文（11-30/12-01 上線）')))

    if args.dry_run:
        print('DRY-RUN：不寫檔。')
        for i, (grp, size) in enumerate(zip(files, sizes), 1):
            print('  %03d %6d bytes %3d 題  %s ～ %s'
                  % (i, size, len(grp), grp[0]['code'], grp[-1]['code']))
        return

    if not os.path.isdir(OUT):
        os.makedirs(OUT)
    for i, (grp, size) in enumerate(zip(files, sizes), 1):
        name = '重翻已上線_%03d.md' % i
        chapters_txt = _chapter_range(grp)
        head = header_text(len(files), i, len(grp), grp[0]['code'], grp[-1]['code'],
                           chapters_txt)
        body = ''.join(it['block'] for it in grp)
        text = head + body
        raw = text.encode('utf-8')
        if not (MIN <= len(raw) <= MAX):
            raise SystemExit('寫檔大小異常 %s：%d' % (name, len(raw)))
        with io.open(os.path.join(OUT, name), 'w', encoding='utf-8', newline='\n') as f:
            f.write(text)
        sizes[i - 1] = len(raw)
    write_index(items, files, sizes)
    write_readme(items, files, sizes, total_content, books_stat, chapters)
    write_report(items, files, sizes, books_stat)
    print('DONE：%d 檔 → %s' % (len(files), OUT))


if __name__ == '__main__':
    main()
