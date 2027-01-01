# -*- coding: utf-8 -*-
"""依 CBETA 卷題切頁，不用 row 的 vol 過濾；跨頁 row 以重疊方式選入。

2026-11-23 網站改善
-------------------
* 直接輸出完整頁面（頁尾／卷末導覽由 site_assets 產生，且在 `</main>` 之外）。
* 戒疏（jieshu）用既有 21 個卷題 marks 分節（每卷 4–6 節），不再一卷一標題。
* 篇名統一 `第N篇　短名`；跨卷續篇加 `（續）`／`（續一）`。
* 段別標籤只標原文欄；整卷只有一種段別時改在 byline 說明「本卷：鈔文」。
* 每個 pair 加由定稿 key 衍生的穩定 id（`u…`），搜尋錨點可分享、重建不漂移。
* 空譯不再靜默丟段：輸出 `.pair.missing` 並如實計數。

2026-12-01 P0 接線（與 `extract_blocks.py` 共用抽取規則）
---------------------------------------------------------
* 戒疏／業疏／尼鈔／義鈔四書的「row → pairs」（段別／原文顯示／白話／補註）
  改由 `extract_blocks.extract_blocks(book, row)` 提供，`pairs()` 只剩轉接。
* pair 順序、pair 數、`make_id()` 的錨點規則、標籤政策（整卷單一段別改 byline 說明）、
  section／卷篇切法全部不變；原文與白話只多了抽取器的 metadata／markdown 清理
  （段別標記外洩、程式圍欄、`> `、`* `／`- ` 項目符號、反引號、`**` 粗體）。
* `pairs_legacy()` 是接線前的舊邏輯，凍結保留，只供 `--compare` 離線對照；
  行事鈔（網站由合編本生成器負責）不在本輪接線範圍，仍走 legacy。
* 離線對照：`python -X utf8 _src/render_canonical_cb.py --compare`
  逐 row 比較 pair 數／段別／原文／白話／補註／錨點並分類差異；
  有真差異回傳非 0。`--compare-json PATH` 可另存完整結果（只讀，不寫頁）。
"""
import argparse
import collections
import html
import io
import json
import os
import re

import canon_titles as CT
import extract_blocks as EB
import site_assets as SA

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
C = os.path.join(B, '定稿')

# 渲染時順帶收集 key → (vol, 篇顯示名)，供下載頁「按篇找」與篇頁「下載本篇」用。
# 只收集、不改動任何頁面輸出；於 main() 末尾寫出 定稿/<book>_key_pian.json。
KEY_PIAN = {}

BOOKS = {
    'xingshichao': dict(
        name='四分律刪繁補闕行事鈔', short='行事鈔',
        author='唐·道宣律師　撰',
        raw='TXT/01_四分律刪繁補闕行事鈔.txt',
        vols=('卷上', '卷中', '卷下'),
        pat=r'【四分律刪繁補闕行事鈔(卷[上中下](?:之[一二三四])?)】'),
    'jieshu': dict(
        name='四分律含注戒本疏行宗記', short='戒疏',
        author='唐·道宣律師　疏／宋·元照律師　記',
        # 定稿 raw_start/raw_end 以 TXT_句讀校定 為準；TXT/02_... 與之相差約一萬字，
        # 若用舊檔算篇界會把「眾學」誤標成「滅諍」（A15 檔名錯位根源）。
        raw='TXT_句讀校定/jieshu.txt',
        vols=('卷一', '卷二', '卷三', '卷四'),
        pat=r'【四分律含注戒本疏(?:行宗記)?(卷[一二三四](?:[上下])?之?[一二三四]?)】'),
    'yeshu': dict(
        name='四分律刪補隨機羯磨疏濟緣記', short='業疏',
        author='唐·道宣律師　疏／宋·元照律師　記',
        # 定稿 raw_start/raw_end 以 TXT_句讀校定 為準；TXT/03_... 與之相差約四萬字，
        # 若用舊檔算篇界會使篇名整體提前（第2篇從「六、解法異」開始）。
        # 底本無【卷…】標記，卷界改由定稿 rows 的 vol 欄位推得（rows_vol）。
        raw='TXT_句讀校定/yeshu.txt',
        vols=('卷一', '卷二', '卷三', '卷四'),
        pat=r'【四分律刪補隨機羯磨疏(?:濟緣記)?(卷[一二三四](?:之[一二三四])?)】',
        rows_vol=True),
    'nicao': dict(
        name='四分比丘尼鈔', short='尼鈔',
        author='唐·道宣律師　述',
        raw='TXT_句讀校定/nicao.txt',
        vols=('卷上', '卷中', '卷下'),
        pat=r'【四分律比丘尼鈔(卷[上中下](?:之[上中下])?)】',
        rows_vol=True),
    'yichao': dict(
        name='四分律拾毗尼義鈔', short='義鈔',
        author='唐·道宣律師　撰',
        raw='TXT_句讀校定/yichao.txt',
        vols=('卷上', '卷中'),
        pat=r'【四分律拾毗尼義鈔(卷[上中下](?:之[一二三四])?)】',
        rows_vol=True),
    'beilan': dict(
        name='南山律在家備覽略編', short='備覽略編',
        author='民國·弘一法師　編輯',
        raw='TXT_句讀校定/beilan.txt',
        vols=('全書',),
        pat=r'$^',
        rows_vol=True),
    't1895': dict(
        name='量處輕重儀', short='量處輕重儀',
        author='唐·道宣律師　緝敘',
        raw='TXT_句讀校定/t1895.txt',
        vols=('全書',),
        pat=r'$^',
        rows_vol=True),
}

LABELS = ('疏文', '記文', '鈔文', '律文', '註文', '序文', '羯磨文', '說明')
PC = {'疏文': 's', '記文': 'j', '註文': 'z', '律文': 'lv', '序文': 'x', '鈔文': 'c', '羯磨文': 'jm'}
OC = {'疏文': 'shu', '記文': 'ji', '鈔文': 'chao', '註文': 'zhu', '律文': 'lv', '序文': 'xu', '羯磨文': 'jm'}
PUNCT = re.compile(r'[，。；：！？、]')
BOX_RE = re.compile(r'[┌┐└┘│─├┤┬┴┼]')  # 圖表框線：pair 加 diagram 類別保留逐行版式


def norm(v):
    m = re.match(r'卷([上中下]|[一二三四])', v)
    return '卷' + m.group(1) if m else v


def cn_num(s):
    vals = {'一': 1, '二': 2, '三': 3, '四': 4, '五': 5,
            '六': 6, '七': 7, '八': 8, '九': 9, '十': 10}
    if s in vals:
        return vals[s]
    if s.startswith('十'):
        return 10 + vals.get(s[1:], 0)
    if '十' in s:
        a, b = s.split('十', 1)
        return vals.get(a, 0) * 10 + vals.get(b, 0)
    return 0


def fmt(s, keep_ideo=False):
    s = html.escape(s)
    if keep_ideo:
        return re.sub(r'\n+', '<br>', s)
    return re.sub(r'(?:\u3000{2,}|\n)+', '<br>', s)


def pick(src, disp):
    # 圖表段（純科判圖可能無任何標點，如「宗體中分為四門┬…」）也須用 display_source，
    # 否則退回單行 source 會把逐行圖表壓成一行。
    return disp if disp and (PUNCT.search(disp) or BOX_RE.search(disp)) else src


def fmt_mixed(s, oc, ld):
    """混合段（散文＋圖表）：散文行與圖表行分塊，散文用正常字級可讀排版、
    圖表行才用 pre-wrap 保留逐行對齊；純圖表段只產生 chart 區塊。
    外層仍是一個 .o，不改變 pair 數與 id。"""
    lines = (s or '').split('\n')
    groups = []
    for ln in lines:
        is_c = bool(BOX_RE.search(ln))
        if groups and groups[-1][0] == is_c:
            groups[-1][1].append(ln)
        else:
            groups.append((is_c, [ln]))
    parts = []
    for is_c, gl in groups:
        txt = re.sub(r'\n+', '<br>', html.escape('\n'.join(gl)))
        parts.append('<div class="%s">%s</div>'
                     % ('seg-chart' if is_c else 'seg-prose', txt))
    return '<div class="o %s">%s%s</div>' % (oc, ld, ''.join(parts))


def clean_tr(tr):
    """定稿譯文有時帶「【鈔文】」前綴；那是段別 metadata，不是譯文內容。"""
    return re.sub(r'^\s*(?:【(?:疏文|記文|鈔文|律文|註文|序文|羯磨文)】\s*)+', '', tr or '')


LEAD_WS_RE = re.compile(r'^[ \u3000\t]')
MD_ITEM_RE = re.compile(r'^(?:[-*]\s|・)')
TREE_RE = re.compile(r'[┌┐└┘│├┤┬┴┼]')   # 不含 ─：散文中的破折號不算圖表


def fmt_tr(s):
    """譯文排版：含圖表框線或縮排／清單結構的譯文比照原文分塊——
    散文行正常排版（seg-prose），圖表／縮排行 pre-wrap 保留空白與層級（seg-chart）。
    否則 HTML 會把連續空白壓成一個，白話圖表結構就壞掉。
    平坦的「・」條列（無縮排、無框線）不需分塊，維持一般排版。"""
    lines = (s or '').split('\n')
    if not any(TREE_RE.search(ln) or LEAD_WS_RE.match(ln) for ln in lines):
        return fmt(s)

    def is_c(ln):
        return bool(TREE_RE.search(ln) or LEAD_WS_RE.match(ln) or MD_ITEM_RE.match(ln))

    groups = []
    for ln in lines:
        c = is_c(ln)
        if groups and groups[-1][0] == c:
            groups[-1][1].append(ln)
        else:
            groups.append((c, [ln]))
    parts = []
    for c, gl in groups:
        joined = '\n'.join(gl)
        if c:
            txt = re.sub(r'\n+', '<br>', html.escape(joined))
            parts.append('<div class="seg-chart">%s</div>' % txt)
        else:
            txt = re.sub(r'(?:\u3000{2,}|\n)+', '<br>', html.escape(joined))
            parts.append('<div class="seg-prose">%s</div>' % txt)
    return ''.join(parts)


def pairs_legacy(row):
    """P0 接線前的 row → pairs（凍結，只供 --compare 對照；不再上線）。"""
    segs = row.get('segments') or []
    if segs:
        res = [((s.get('label') or '疏文').strip(),
                pick(s.get('source', ''), s.get('display_source')),
                clean_tr(s.get('translation')),
                (s.get('note') or '').strip()) for s in segs]
    else:
        res = [((row.get('label') or '疏文').strip(),
                pick(row.get('source', ''), row.get('display_source')),
                clean_tr(row.get('translation')), '')]
    # row 級 note 只掛在該 row 最後一個 pair 之後；段級 note 各自掛
    note = (row.get('note') or '').strip()
    out = []
    for i, (lab, src, tr, snote) in enumerate(res):
        parts = [x for x in (snote, note if i == len(res) - 1 else '') if x]
        out.append((lab, src, tr, '\n'.join(parts)))
    return out


# P0 接線範圍：四書（先切 yeshu 實測通過，再切 jieshu／nicao／yichao）。
# 行事鈔仍留在 legacy（網站由合編本生成器輸出，不是本檔）。
WIRED_BOOKS = ('jieshu', 'yeshu', 'nicao', 'yichao')


def pairs(book, row):
    """定稿 row → [(段別, 原文顯示, 白話, 補註)]。

    P0 接線（2026-12-01）：四書呼叫 `extract_blocks.extract_blocks()`，與網站
    其他路徑共用同一套「清段別／選 display／掛補註」規則。pair 順序、數量、
    錨點（main() 的 make_id）、標籤政策、section／卷篇邏輯均不變。
    """
    if book in WIRED_BOOKS:
        res = [(b.label, b.display_source, b.translation, b.note)
               for b in EB.extract_blocks(book, row)]
        if book == 'yichao':
            # 義鈔卷首的編者「版本說明」段別是「說明」，但
            # extract_blocks.LABEL_SET 白名單沒有它，會被退回「疏文」；
            # 這裡依定稿 segments 原 label 還原段別，只動標籤欄位，
            # 原文／白話／補註／錨點皆不變（其他書沒有「說明」，不受影響）。
            segs = row.get('segments') or []
            seg_labs = ([(s.get('label') or '').strip() for s in segs]
                        if segs else [(row.get('label') or '').strip()])
            res = [((('說明' if seg_labs[i] == '說明' else lab) if i < len(seg_labs) else lab),
                    s, t, n) for i, (lab, s, t, n) in enumerate(res)]
        return res
    return pairs_legacy(row)


# ─────────────────────────────────────────────────────────────── 離線對照器（--compare）
# 接線驗收用：逐 row 比較凍結的 pairs_legacy() 與 extract_blocks()，只讀不寫頁。
COMPARE_BOOKS = ('jieshu', 'yeshu', 'nicao', 'yichao')  # P0 四書
# 差異分類：
#   exact／outer_ws（只差頭尾空白）／ws_only（只差空白或換行）／
#   seg_label（多了段別標記 metadata）／markdown（markdown 殘留）／
#   seg_label+markdown／punct_format（漢字相同、標點格式不同）／TRUE_DIFF（真差異）。
_SEG_LABEL = re.compile(r'【(?:疏文|記文|鈔文|律文|註文|序文|羯磨文)】')
_MD_FENCE = re.compile(r'(?m)^[ \t]*```[^\n]*$')
_MD_QUOTE = re.compile(r'(?m)^[ \t]*>[ \t]?')
_MD_BULLET = re.compile(r'(?m)^[ \t]*[*+\-][ \t]+')
_MD_BOLD = re.compile(r'\*\*(.+?)\*\*', re.S)
_COMPARE_FIELDS = ('display', 'translation', 'note')


def _norm_ws(s):
    return re.sub(r'[\s\u3000]+', '', s or '')


def _md_strip(s):
    s = _MD_FENCE.sub('', s or '')
    s = _MD_QUOTE.sub('', s)
    s = _MD_BULLET.sub('', s)
    s = _MD_BOLD.sub(r'\1', s)
    return s.replace('`', '')


def classify_display(old, new):
    if old == new:
        return 'exact'
    if old.strip() == new:
        return 'outer_ws'
    if _norm_ws(old) == _norm_ws(new):
        return 'ws_only'
    if _norm_ws(_SEG_LABEL.sub('', old)) == _norm_ws(new):
        return 'seg_label'
    if EB.han_key(old) == EB.han_key(new):
        return 'punct_format'
    return 'TRUE_DIFF'


def classify_translation(old, new):
    if old == new:
        return 'exact'
    if _norm_ws(old) == _norm_ws(new):
        return 'ws_only'
    if _norm_ws(_SEG_LABEL.sub('', old)) == _norm_ws(new):
        return 'seg_label'
    if _norm_ws(_md_strip(old)) == _norm_ws(_md_strip(new)):
        return 'markdown'
    if (_norm_ws(_SEG_LABEL.sub('', _md_strip(old)))
            == _norm_ws(_SEG_LABEL.sub('', _md_strip(new)))):
        return 'seg_label+markdown'
    if EB.han_key(old) == EB.han_key(new):
        return 'punct_format'
    return 'TRUE_DIFF'


def classify_note(old, new):
    if old == new:
        return 'exact'
    if old.replace('\r\n', '\n').replace('\r', '\n') == new:
        return 'crlf'
    return 'TRUE_DIFF'


def _legacy_anchor(row, seg):
    """舊 renderer 的錨點 base（頁內去重前）：site_assets.uid('u', key, seg+1)。"""
    return SA.uid('u', str(row.get('key')), (seg + 1) if seg else '')


def compare_books(books):
    """四書全 row 對照；回傳 report dict（可 JSON 化）。"""
    report = collections.OrderedDict()
    for book in books:
        rows = EB.load_book(book)
        cats = {f: collections.Counter() for f in _COMPARE_FIELDS}
        samples = {f: [] for f in _COMPARE_FIELDS}
        paircount_bad = []
        label_bad = []
        anchor_bad = []
        st = dict(rows=len(rows), pairs_legacy=0, pairs_extract=0,
                  rows_with_segments=0)
        for row in rows:
            key = str(row.get('key'))
            old = pairs_legacy(row)
            try:
                new = EB.extract_blocks(book, row)
            except Exception as exc:                 # 抽取器錯誤＝真差異
                paircount_bad.append((key, 'EXTRACT_ERROR', repr(exc)))
                continue
            if row.get('segments'):
                st['rows_with_segments'] += 1
            st['pairs_legacy'] += len(old)
            st['pairs_extract'] += len(new)
            if len(old) != len(new):
                paircount_bad.append((key, len(old), len(new)))
            for seg, (op, nb) in enumerate(zip(old, new)):
                olab, odisp, otr, onote = op
                if olab != nb.label:
                    label_bad.append((key, seg, olab, nb.label))
                if _legacy_anchor(row, seg) != nb.anchor_id:
                    anchor_bad.append((key, seg, _legacy_anchor(row, seg),
                                       nb.anchor_id))
                for field, val_old, val_new in (
                        ('display', odisp, nb.display_source),
                        ('translation', otr, nb.translation),
                        ('note', onote, nb.note)):
                    fn = {'display': classify_display,
                          'translation': classify_translation,
                          'note': classify_note}[field]
                    cat = fn(val_old, val_new)
                    cats[field][cat] += 1
                    if cat != 'exact':
                        samples[field].append({
                            'key': key, 'seg': seg, 'category': cat,
                            'old': val_old, 'new': val_new})
        report[book] = dict(
            stats=st,
            categories={f: dict(cats[f]) for f in _COMPARE_FIELDS},
            samples={f: samples[f] for f in _COMPARE_FIELDS},
            paircount_bad=paircount_bad,
            label_bad=label_bad,
            anchor_bad=anchor_bad,
        )
    return report


def _true_diffs(report):
    """回傳 [(book, kind, detail)]；空 list＝PASS。"""
    out = []
    for book, rec in report.items():
        for kind in ('paircount_bad', 'label_bad', 'anchor_bad'):
            for item in rec[kind]:
                out.append((book, kind, item))
        for field in _COMPARE_FIELDS:
            for s in rec['samples'][field]:
                if s['category'] == 'TRUE_DIFF':
                    out.append((book, field, s))
    return out


def print_compare(report):
    """印出對照摘要；回傳 True（PASS）／False（有真差異）。"""
    print('pairs() 離線對照：pairs_legacy()（接線前） vs extract_blocks()（接線後）')
    print('書籍：' + '、'.join('%s=%s' % (EB.BOOKS[b], b) for b in report))
    print('=' * 108)
    hdr = '%-10s %6s %8s %8s %8s %8s' % (
        'book', 'rows', 'pairs舊', 'pairs新', '段別差', '錨點差')
    print(hdr)
    for book, rec in report.items():
        st = rec['stats']
        print('%-10s %6d %8d %8d %8d %8d' % (
            book, st['rows'], st['pairs_legacy'], st['pairs_extract'],
            len(rec['label_bad']), len(rec['anchor_bad'])))
    print()
    print('原文顯示（display）分類：')
    for book, rec in report.items():
        print('  %-10s %s' % (book, '，'.join(
            '%s %d' % (k, v) for k, v in sorted(rec['categories']['display'].items()))))
    print('白話（translation）分類：')
    for book, rec in report.items():
        print('  %-10s %s' % (book, '，'.join(
            '%s %d' % (k, v) for k, v in sorted(
                rec['categories']['translation'].items()))))
    print('補註（note）分類：')
    for book, rec in report.items():
        print('  %-10s %s' % (book, '，'.join(
            '%s %d' % (k, v) for k, v in sorted(rec['categories']['note'].items()))))
    print()
    # 每類抽 2 筆，供報告引用
    for field in _COMPARE_FIELDS:
        shown = 0
        for book, rec in report.items():
            for s in rec['samples'][field]:
                if shown >= 4:
                    break
                if s['category'] == 'exact':
                    continue
                shown += 1
                print('  [樣本 %s/%s] %s seg %d：' % (
                    field, s['category'], s['key'], s['seg']))
                print('     舊 %r' % s['old'][:90])
                print('     新 %r' % s['new'][:90])
        if shown:
            print()
    true_diffs = _true_diffs(report)
    if true_diffs:
        print('！真差異 %d 筆（前 20）：' % len(true_diffs))
        for book, kind, item in true_diffs[:20]:
            print('  ', book, kind, repr(item)[:220])
        print('VERDICT: FAIL')
        return False
    n = sum(rec['stats']['pairs_extract'] for rec in report.values())
    print('pair 數／段別／錨點全部相同，內容差異全部屬可接受格式差；共 %d pairs。' % n)
    print('VERDICT: PASS')
    return True


def section_label(book, mark, occ, total):
    """節標題顯示：統一 `第N篇　短名（續）`；卷首、流通分等非篇名原樣顯示。"""
    if mark == '卷首':
        return mark
    parsed = CT.parse_mark(mark)
    if not parsed:
        return mark
    n, short = parsed
    return '第%d篇　%s%s' % (n, short, CT.suffix(occ, total))


def build_section_marks(book, raw, hpos, body_start):
    marks = []
    if book == 'xingshichao':
        for m in re.finditer(r'(?m)^\s*(\d+)\s+([^\n(]+?篇)(?:\s*\([^\n)]*\))?\s*$', raw):
            if m.start() > body_start:
                marks.append((hpos[m.start()], '%s %s' % (m.group(1), m.group(2).strip())))
    elif book == 'nicao':
        # 底本篇題行（如「勸學篇第一　　」）無 ○ 前綴、行末帶全角空格
        for m in re.finditer(r'(?m)^\s*○?\s*([^\n]{1,16}?篇)第([一二三四五六七八九十]+)[\s\u3000]*$', raw):
            if m.start() > body_start:
                marks.append((hpos[m.start()], '%d %s' % (cn_num(m.group(2)), m.group(1).strip())))
    elif book == 'yeshu':
        for m in re.finditer(r'(?m)^\s*([^\n]{1,16}?篇)第([一二三四五六七八九十]+)\s*$', raw):
            if m.start() > body_start:
                marks.append((hpos[m.start()], '%d %s' % (cn_num(m.group(2)), m.group(1).strip())))
    elif book == 'yichao':
        titles = ['毗尼大綱', '起戒差別', '十三難', '不學無知', '轉業變根', '破僧大意', '時非時',
                  '四波羅夷', '十三僧殘', '二不定', '三十捨墮', '九十單提', '四提舍尼', '眾學',
                  '七滅諍', '四諍']
        for i, t in enumerate(titles, 1):
            m = re.search(r'(?m)^' + re.escape(t) + r'\s*$', raw[body_start:])
            if m:
                marks.append((hpos[body_start + m.start()], '%d %s' % (i, t)))
    elif book == 'beilan':
        # 按篇合併（2026-12-23）：節界取 G 版一級標題（篇）的漢字位置（定稿 raw 座標）；
        # 篇界落在段中間時該段歸前篇。定稿 chunk 仍為最深綱目標題（Word 目錄用），網站只以篇分頁。
        marks = [(0, '卷首'), (4390, '宗體篇'), (45004, '持犯篇'),
                 (87312, '懺悔篇'), (90885, '別行篇'), (114579, '附文')]
    elif book == 't1895':
        # 節界取定稿 chunk 第一次出現的 raw_start（與材料章節標籤一致）
        rows = [json.loads(x) for x in io.open(os.path.join(C, 't1895.jsonl'), encoding='utf-8') if x.strip()]
        seen = set()
        for r in rows:
            ch = r.get('chunk') or ''
            if ch and ch not in seen:
                seen.add(ch)
                marks.append((r['raw_start'], ch))
    marks.sort()
    return marks


def chunk_of(raw_start, marks, default):
    ch = default
    for pos, label in marks:
        if raw_start >= pos:
            ch = label
        else:
            break
    return ch


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--book', choices=sorted(BOOKS))
    ap.add_argument('--apply', action='store_true', help='把已產生的 .new 原子替換成 .html')
    ap.add_argument('--map-only', action='store_true',
                    help='只更新 定稿/<book>_key_pian.json（供影印版分篇），不產生、不改動任何網頁')
    ap.add_argument('--compare', action='store_true',
                    help='離線對照：四書全 row 比較 pairs_legacy() 與 extract_blocks()'
                         '（只讀，不寫頁；有真差異回傳非 0）')
    ap.add_argument('--compare-json', metavar='PATH',
                    help='--compare 的完整結果另存 JSON（預設只印摘要）')
    args = ap.parse_args()

    if args.compare:
        books = [args.book] if args.book else list(COMPARE_BOOKS)
        report = compare_books(books)
        ok = print_compare(report)
        if args.compare_json:
            io.open(args.compare_json, 'w', encoding='utf-8', newline='\n').write(
                json.dumps(report, ensure_ascii=False, indent=1) + '\n')
            print('（完整對照 JSON：%s）' % args.compare_json)
        return 0 if ok else 1

    todo = [args.book] if args.book else list(BOOKS)
    total_pairs = total_missing = 0
    print('BOOKS ' + ' '.join('%s=%s' % (b, BOOKS[b]['name']) for b in todo))

    for book in todo:
        cfg = BOOKS[book]
        name, short, author = cfg['name'], cfg['short'], cfg['author']
        raw = io.open(os.path.join(B, cfg['raw']), encoding='utf-8').read()
        hpos = [0] * (len(raw) + 1)
        c = 0
        for i, ch in enumerate(raw):
            if '\u4e00' <= ch <= '\u9fff':
                c += 1
            hpos[i + 1] = c

        rows = [json.loads(x) for x in io.open(os.path.join(C, book + '.jsonl'), encoding='utf-8')
                if x.strip()]
        rows = [r for r in rows if r.get('raw_start', -1) >= 0]
        rows.sort(key=lambda r: (r['raw_start'], r['raw_end']))

        if cfg.get('rows_vol'):
            # 底本座標：底本沒有【卷…】標記，卷界由定稿 rows 的 vol 欄位推得
            vol_start = {}
            for r in rows:
                v = r.get('vol')
                if v and v not in vol_start:
                    vol_start[v] = r['raw_start']
            order = [v for v in cfg['vols'] if v in vol_start]
            intervals = []
            for i, v in enumerate(order):
                a = vol_start[v]
                b = vol_start[order[i + 1]] if i + 1 < len(order) else len(raw)
                intervals.append((v, a, b))
            if intervals:
                intervals[0] = (intervals[0][0], 0, intervals[0][2])
            body_start = 0
            if book == 'yichao':
                j = raw.find('卷上之一')
                if j >= 0:
                    body_start = j
        else:
            marks = [(hpos[m.start()], norm(m.group(1)), m.group(1))
                     for m in re.finditer(cfg['pat'], raw)]
            starts = {}
            for pos, v, txt in marks:
                starts.setdefault(v, pos)
            order = [v for v in cfg['vols'] if v in starts]
            intervals = []
            for i, v in enumerate(order):
                a = starts[v]
                b = starts[order[i + 1]] if i + 1 < len(order) else len(raw)
                intervals.append((v, a, b))
            if intervals:
                intervals[0] = (intervals[0][0], 0, intervals[0][2])

            first = re.search(cfg['pat'], raw)
            body_start = first.start() if first else 0
        if book == 'jieshu':
            # 依「卷 → 篇」切節：以各篇「義門分別／總義」起點為界，不以戒本總唱
            # （【律】諸大德！是…法）為界——總唱之前已屬本篇總義，若抓總唱會把
            # 篇前總義割給上一篇（波羅夷十門落入卷首、僧殘八門落入波羅夷篇）。
            PIAN_JI = [
                ('1 波羅夷篇', '就正宗，初、約文分位'),
                ('2 僧殘篇', '就解《戒本》廣宗八篇，次解第二'),
                ('3 不定篇', '諸大德！是二不定法'),
                ('4 捨墮篇', '諸大德！是三十尼薩耆波逸提法'),
                ('5 單提篇', '諸大德！是九十波逸提法'),
                ('6 提舍尼篇', '諸大德！是四波羅提提舍尼法'),
                ('7 眾學篇', '諸大德！是眾式叉迦羅尼法'),
                ('8 滅諍篇', '諸大德！是七滅諍法'),
                ('流通分', '諸大德！我已說七滅諍法'),
            ]
            sec_marks = []
            for lab, pat in PIAN_JI:
                i = raw.find(pat)
                if i >= 0:
                    sec_marks.append((hpos[i], lab))
            sec_marks.sort()
            per_vol_marks = {}
            for v, a, b in intervals:
                per_vol_marks[v] = [(p, t) for p, t in sec_marks if a <= p < b]
        else:
            sec_marks = build_section_marks(book, raw, hpos, body_start)
            # 每卷只認該卷範圍內的篇門：卷首（第一個篇門之前）一律歸「卷首」，
            # 避免卷首署名／目次被算成上一卷最後一篇的（續）篇。
            per_vol_marks = {}
            for v, a, b in intervals:
                per_vol_marks[v] = [(p, t) for p, t in sec_marks if a <= p < b]
            # 業疏 卷三 無篇題，實際是第3篇諸戒受法的續卷（否則整卷只能標成「卷首」）
            if book == 'yeshu':
                for v, a, b in intervals:
                    if v == '卷三' and not per_vol_marks[v]:
                        per_vol_marks[v] = [(a, '3 諸戒受法篇')]
            # 卷題等開卷行落在該卷首篇界標之前時歸入該卷首篇（與既有映射一致），
            # 避免書中段出現「卷首」節；第一卷（真卷首）維持「卷首」。
            first_v = intervals[0][0] if intervals else None
            for v, a, b in intervals:
                if v == first_v:
                    continue
                local = per_vol_marks[v]
                if local and local[0][0] > a:
                    per_vol_marks[v] = [(a, local[0][1])] + local

        # 戒疏：篇被卷切開時，下一卷開頭是上一篇的延續，需在卷首補一個續篇界標，
        # 否則該卷前段會被誤歸「卷首」。
        if book == 'jieshu':
            for v, a, b in intervals:
                sel = [r for r in rows if r['raw_start'] < b and r['raw_end'] > a]
                if not sel:
                    continue
                ck0 = chunk_of(sel[0]['raw_start'], sec_marks, '卷首')
                if ck0 == '卷首':
                    continue
                local = per_vol_marks[v]
                if not local or local[0][0] > sel[0]['raw_start']:
                    # 卷四卷首（含卷題前書名行）是第5篇單提義門，不應回退成上一篇「4 捨墮篇」
                    fill = local[0][1] if (v == '卷四' and local) else ck0
                    per_vol_marks[v] = [(min(a, sel[0]['raw_start']), fill)] + local

        # ── 第一遍：每卷節序，計算同篇出現次數（續篇標記） ──
        vol_rows = {}
        vol_chunks = {}
        chunk_counts = {}
        for v, a, b in intervals:
            sel = [r for r in rows if r['raw_start'] < b and r['raw_end'] > a]
            vol_rows[v] = sel
            local = per_vol_marks[v]
            chunks = []
            for r in sel:
                ck = chunk_of(r['raw_start'], local, '卷首')
                if not chunks or chunks[-1] != ck:
                    chunks.append(ck)
            vol_chunks[v] = chunks
            for ck in set(chunks):
                chunk_counts[ck] = chunk_counts.get(ck, 0) + 1

        # 每卷指派「第幾次出現」→ 顯示標題
        seen_occ = {}
        vol_display = {}
        for v, _a, _b in intervals:
            disp = {}
            for ck in vol_chunks[v]:
                if ck in disp:
                    continue
                seen_occ[ck] = seen_occ.get(ck, 0) + 1
                disp[ck] = section_label(book, ck, seen_occ[ck], chunk_counts.get(ck, 1))
            vol_display[v] = disp

        # 2026-12-25：卷題列常落在下一篇起始標記之前，chunk_of 會把它判給上一篇，
        # 致影印版「卷題孤懸上一篇末」（業疏 4 處：卷一之三、卷二之四、卷四之三、卷四之五）。
        # 若卷題原文含「下一篇」篇名核心且下一篇與目前歸屬不同，改歸下一篇；
        # 只修正 key→篇映射（下載頁導航與影印版分篇同源），不改網站頁面分節／pair 數。
        pian_override = {}
        for v, sel in vol_rows.items():
            local = per_vol_marks[v]
            for i, r in enumerate(sel[:-1]):
                if r.get('label') != '卷題':
                    continue
                cur = chunk_of(r['raw_start'], local, '卷首')
                nxt = chunk_of(sel[i + 1]['raw_start'], local, '卷首')
                if nxt == cur:
                    continue
                title = (vol_display[v].get(nxt) or '')
                core = title.split('　', 1)[-1].replace('（續）', '').strip()
                if core and core in (r.get('source') or ''):
                    pian_override[str(r.get('key'))] = vol_display[v].get(nxt, nxt)

        if args.map_only:
            # 只收集 key→(卷,篇) 映射（與頁面第二遍同源），不輸出任何頁面；
            # 供不重建網站的 PDF 流程刷新影印版分篇依據。
            for v, _a, _b in intervals:
                local = per_vol_marks[v]
                for r in vol_rows[v]:
                    ck = chunk_of(r['raw_start'], local, '卷首')
                    KEY_PIAN.setdefault(book, {})[str(r.get('key'))] = dict(
                        vol=v, pian=pian_override.get(str(r.get('key')),
                                                       vol_display[v].get(ck, ck)))
            print('%s key→篇映射（map-only，不寫頁面）：%d 列'
                  % (short, len(KEY_PIAN.get(book, {}))))
            continue

        # ── 第二遍：輸出頁面 ──
        for v, a, b in intervals:
            sel = vol_rows[v]
            labels = set()
            for r in sel:
                for lab, _s, _t, _n in pairs(book, r):
                    lab = lab if lab in LABELS else '疏文'
                    if lab != '說明':
                        labels.add(lab)
            show_labels = len(labels) > 1
            body = ['<h1>%s・%s</h1>' % (html.escape(name), html.escape(v))]
            pairs_n = 0
            missing = 0
            empty_src = 0
            used_ids = set()

            def make_id(key, seg_i):
                base = SA.uid('u', key, (seg_i + 1) if seg_i else '')
                if not base:
                    return ''
                cand, n = base, 1
                while cand in used_ids:
                    n += 1
                    cand = base + '-%d' % n
                used_ids.add(cand)
                return cand

            # 標籤政策：整卷只有一種段別 → 不逐段標，改 byline 說明
            byline = html.escape(author) + '｜略稱：' + html.escape(short)
            if not show_labels and labels:
                byline += '｜本卷：' + html.escape('、'.join(l for l in LABELS if l in labels))
            body.append('<p class="byline">%s｜共 %d 段</p>' % (byline, 0))

            last_ck = None
            sec_no = 0
            for r in sel:
                ck = chunk_of(r['raw_start'], per_vol_marks[v], '卷首')
                # 篇→卷映射（供下載頁「按篇找」與篇頁「下載本篇」用）：
                # 記錄每個定稿 key 所屬的卷與篇顯示名；只收集不改頁面內容。
                KEY_PIAN.setdefault(book, {})[str(r.get('key'))] = dict(
                    vol=v, pian=pian_override.get(str(r.get('key')),
                                                   vol_display[v].get(ck, ck)))
                if ck != last_ck:
                    # 戒疏：卷題前的書名／作者頁不另立「卷首」節，維持每卷 4–6 節
                    if not (book == 'jieshu' and ck == '卷首'):
                        sec_no += 1
                        body.append('<h2 class="sec" id="p%d">%s</h2>'
                                    % (sec_no, html.escape(vol_display[v].get(ck, ck))))
                    last_ck = ck
                for si, (lab, s, tr, note) in enumerate(pairs(book, r)):
                    lab = lab if lab in LABELS else '疏文'
                    if not s:
                        empty_src += 1
                        continue
                    pc, oc = PC.get(lab, ''), OC.get(lab, '')
                    pc_d = pc + (' diagram' if BOX_RE.search(s or '') else '')
                    ld = ('【%s】' % lab) if (show_labels or lab == '說明') else ''
                    pid = make_id(r.get('key'), si)
                    idattr = (' id="%s"' % pid) if pid else ''
                    note_html = SA.note_html(note)
                    o_html = fmt_mixed(s, oc, ld)
                    # 原文含框線 → diagram（雙欄上下堆疊＋原文 pre 對齊，與備覽一致）；
                    # 僅譯文含圖表／縮排清單 → stack（雙欄上下堆疊，原文散文仍正常換行）
                    if not tr:
                        missing += 1
                        body.append('<div class="pair missing %s"%s>'
                                    '%s'
                                    '<div class="t">（本段尚未白話）%s</div></div>'
                                    % (pc_d, idattr, o_html, note_html))
                        continue
                    t_html = fmt_tr(tr)
                    cls_d = pc_d + ('' if ' diagram' in pc_d or 'seg-chart' not in t_html else ' stack')
                    body.append('<div class="pair %s"%s>%s'
                                '<div class="t">%s%s</div></div>'
                                % (cls_d, idattr, o_html, t_html, note_html))
                    pairs_n += 1
            pairs_n += missing
            body[1] = '<p class="byline">%s｜共 %d 段</p>' % (byline, pairs_n)

            i = order.index(v)
            prev = order[i - 1] if i > 0 else None
            nxt = order[i + 1] if i + 1 < len(order) else None
            out = SA.page(name + '　' + v, ''.join(body), prefix='../',
                          prev_url=(prev + '.html' if prev else None),
                          next_url=(nxt + '.html' if nxt else None),
                          prev_label=prev, next_label=nxt, current_label=v,
                          book_label=name, book_short=short,
                          pager=True, tools=True,
                          description='%s　%s：原文與白話逐段對照。' % (name, v),
                          style_suffix=('&d=3' if book == 'beilan' else ''))
            page_path = os.path.join(B, 'docs', book, v + '.html')
            os.makedirs(os.path.dirname(page_path), exist_ok=True)
            io.open(page_path + '.new', 'w', encoding='utf-8', newline='\n').write(out)
            total_pairs += pairs_n
            total_missing += missing
            print('%s %s pairs %d（篇 %d，未譯 %d，空原文 %d）-> %s.new'
                  % (short, v, pairs_n, len(vol_chunks[v]), missing, empty_src, page_path))

        if args.apply:
            for v, _a, _b in intervals:
                p = os.path.join(B, 'docs', book, v + '.html')
                os.replace(p + '.new', p)
                print('applied ' + p)

    print('TOTAL pairs %d missing %d' % (total_pairs, total_missing))

    # 匯出 key→(卷,篇) 映射：與頁面同源，渲染一次即更新，供下載頁導航用。
    for book, kp in KEY_PIAN.items():
        out = os.path.join(C, book + '_key_pian.json')
        io.open(out, 'w', encoding='utf-8', newline='\n').write(
            json.dumps(kp, ensure_ascii=False, indent=1) + '\n')
        print('key→篇映射 %s：%d 列 → %s' % (book, len(kp), out))


if __name__ == '__main__':
    main()
