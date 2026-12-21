# -*- coding: utf-8 -*-
"""把使用者改過的白話對照本 Word（.docx）回流成定稿回覆檔。

用法：
  python -X utf8 _src/docx_to_reply.py <docx路徑...> [--book <代號>] [--out <回覆txt>] [--report <md>]

流程設計（見 AGENTS.md 第 10 節）：
- 本腳本只讀 DOCX、只產出兩樣東西：(1) 既有 apply_reply_all.py 吃的回覆 txt；
  (2) 差異報告 md。絕不直寫定稿，套用一律走 apply_reply_all 的 dry-run → --apply。
- 對位方式：依定稿段落順序循序比對 DOCX 段落的「原文」欄（匯出時由定稿產生），
  對位成功才比對「白話」。使用者合併／拆分 Word 段落不影響對位（以文字對位，非數段落）。
- 支援：六書單書的單欄版（段落流）與雙欄版（表格列）。
  不支援：合編版與行事鈔資持記合排版（檔名含「合編」或「行事鈔資持記」）——
  資持記／合編修改請走審閱 txt 流程（mk_gepian_txt.py）。
- 戒疏律文段政策為不翻譯：若 DOCX 裡有律文譯文，一律略過並在報告註明。
"""
import argparse
import io
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

LABELS = ['疏文', '記文', '鈔文', '律文', '註文', '序文', '說明']
LABEL_RE = re.compile(r'^【([^】]+)】')
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def clean(s):
    """與 export_kaiti_books.clean() 相同：去段別標籤字串並 strip。"""
    s = (s or '').strip()
    for lab in LABELS:
        s = s.replace('【%s】' % lab, '')
    return s.strip()


def norm(s):
    """比對用：移除所有空白（含全形空白與換行）。"""
    return re.sub(r'\s+', '', s or '')


def parts(row):
    """複製 export_kaiti_books.parts() 的段落拆分（含資持記 row 層譯文回退）。"""
    segs = row.get('segments') or []
    if segs:
        out = [(s.get('label') or row.get('label') or '鈔文',
                s.get('display_source') or s.get('source') or '',
                s.get('translation') or '') for s in segs]
        row_tr = (row.get('translation') or '').strip()
        if row_tr and not any(t.strip() for _l, _s, t in out):
            lab, src, _old = out[0]
            out[0] = (lab, src, row.get('translation') or '')
        return out
    return [(row.get('label') or '鈔文',
             row.get('display_source') or row.get('source') or '',
             row.get('translation') or '')]


def load_template(book):
    path = os.path.join(ROOT, '定稿', book + '.jsonl')
    rows = [json.loads(ln) for ln in io.open(path, encoding='utf-8') if ln.strip()]
    segs = []
    for r in rows:
        ps = parts(r)
        for si, (lab, src, tr) in enumerate(ps):
            src_c = clean(src)
            segs.append({
                'key': r.get('key'), 'seg_idx': si, 'label': lab,
                'src_clean': src_c, 'src_lines': src_c.split('\n') if src_c else [],
                'tr_raw': tr, 'tr_clean': clean(tr),
            })
    return rows, segs


def infer_book(path):
    name = os.path.basename(path)
    if '合編' in name or '行事鈔資持記' in name:
        return None
    if '含注戒本疏' in name:
        return 'jieshu'
    if '隨機羯磨疏' in name:
        return 'yeshu'
    if '比丘尼鈔' in name:
        return 'nicao'
    if '拾毗尼義鈔' in name or '義鈔' in name:
        return 'yichao'
    if '行事鈔' in name:
        return 'xingshichao'
    return None


def strip_norm_prefix(text, src_clean):
    """從 text 開頭移除與 src_clean 正規化後等長的前綴（忽略空白差異），回傳其餘文字。"""
    target = norm(src_clean)
    out = []
    mi = 0
    for ch in text:
        if mi < len(target):
            if ch.isspace():
                continue
            mi += 1
            continue
        out.append(ch)
    return ''.join(out).strip()


def extract_paragraph_blocks(doc):
    """單欄版：依行首【段別】切塊，每塊 = 一個 segment 的段落清單（首段去標籤）。

    文末版權頁（書名＋「白話對照本」）不是正文，提取時截斷，避免黏到最後一段譯文。
    """
    raw = []
    for p in doc.paragraphs:
        text = p.text.strip()
        if not text:
            continue
        style = p.style.name if p.style else ''
        raw.append((text, style))
    # 版權頁截斷：最後一次出現恰為「白話對照本」的段落，其前一段即版權頁書名
    cut = len(raw)
    for i in range(len(raw) - 1, -1, -1):
        if raw[i][0] == '白話對照本':
            cut = max(i - 1, 0)
            break
    raw = raw[:cut]
    blocks = []
    cur = None
    for text, style in raw:
        if style.startswith('Heading'):
            cur = None
            continue
        m = LABEL_RE.match(text)
        if m and m.group(1) in LABELS:
            if cur is not None:
                blocks.append(cur)
            cur = {'label': m.group(1), 'paras': [text[m.end():].lstrip()]}
        elif cur is not None:
            cur['paras'].append(text)
    if cur is not None:
        blocks.append(cur)
    return blocks


def extract_table_segments(doc):
    """雙欄版：表格每列 = 一個 segment，左欄原文、右欄白話。"""
    segs = []
    for tbl in doc.tables:
        for row in tbl.rows:
            if len(row.cells) < 2:
                continue
            left = [p.text.strip() for p in row.cells[0].paragraphs if p.text.strip()]
            right = [p.text.strip() for p in row.cells[1].paragraphs if p.text.strip()]
            if not left and not right:
                continue
            src = '\n'.join(left)
            m = LABEL_RE.match(src)
            if m:
                src = src[m.end():].lstrip()
            segs.append({'src': src, 'tr': '\n'.join(right)})
    return segs


def _block_matches(block, seg):
    """塊的文字（去空白正規化）是否以該段原文為開頭。"""
    if not seg['src_clean']:
        return False
    return norm('\n'.join(block['paras'])).startswith(norm(seg['src_clean']))


def align_paragraph_mode(blocks, template, warnings):
    """段落流循序對位：以文字前綴對位（原文必為塊首），原文之後即白話。

    不依賴段落行數，故使用者在 Word 合併／拆分段落、或原文多行顯示都對得上。
    """
    results = []  # (template_seg, extracted_tr_text or None)
    bi = 0
    ti = 0
    while ti < len(template) and bi < len(blocks):
        seg = template[ti]
        if not seg['src_clean']:
            warnings.append(f"略過空原文段 {seg['key']}#{seg['seg_idx']}")
            ti += 1
            continue
        block = blocks[bi]
        if _block_matches(block, seg):
            joined = '\n'.join(block['paras'])
            tr_text = strip_norm_prefix(joined, seg['src_clean'])
            results.append((seg, tr_text))
            ti += 1
            bi += 1
            continue
        # 對不上：嘗試往後找定稿段落（本塊可能屬於後面的段落，或本段未出現在 DOCX）
        found = None
        for tj in range(ti + 1, min(ti + 6, len(template))):
            if _block_matches(block, template[tj]):
                found = ('skip_template', tj)
                break
        if found is None:
            for bj in range(bi + 1, min(bi + 4, len(blocks))):
                if _block_matches(blocks[bj], seg):
                    found = ('skip_block', bj)
                    break
        if found is None:
            warnings.append(f"對位失敗 key={seg['key']}#{seg['seg_idx']} label={seg['label']} block首段={block['paras'][0][:40]!r}")
            results.append((seg, None))
            ti += 1
            bi += 1
            continue
        kind, idx = found
        if kind == 'skip_template':
            warnings.append(f"DOCX 缺少定稿段落，略過定稿 {template[ti]['key']}#{template[ti]['seg_idx']} 起 {idx-ti} 段")
            ti = idx
        else:
            warnings.append(f"略過 DOCX 多餘區塊（第 {bi+1} 塊起 {idx-bi} 塊，首段={blocks[bi]['paras'][0][:40]!r}）")
            bi = idx
    return results


def align_table_mode(docx_segs, template, warnings):
    results = []
    ti = 0
    di = 0
    while ti < len(template) and di < len(docx_segs):
        seg = template[ti]
        if not seg['src_clean']:
            warnings.append(f"略過空原文段 {seg['key']}#{seg['seg_idx']}")
            ti += 1
            continue
        d = docx_segs[di]
        if norm(d['src']) == norm(seg['src_clean']):
            results.append((seg, d['tr']))
            ti += 1
            di += 1
            continue
        found = None
        for tj in range(ti + 1, min(ti + 6, len(template))):
            if template[tj]['src_clean'] and norm(d['src']) == norm(template[tj]['src_clean']):
                found = ('skip_template', tj)
                break
        if found is None:
            for dj in range(di + 1, min(di + 4, len(docx_segs))):
                if norm(docx_segs[dj]['src']) == norm(seg['src_clean']):
                    found = ('skip_docx', dj)
                    break
        if found is None:
            warnings.append(f"對位失敗 key={seg['key']}#{seg['seg_idx']} docx原文={d['src'][:40]!r}")
            results.append((seg, None))
            ti += 1
            di += 1
            continue
        kind, idx = found
        if kind == 'skip_template':
            warnings.append(f"DOCX 缺少定稿段落，略過定稿 {template[ti]['key']}#{template[ti]['seg_idx']} 起 {idx-ti} 段")
            ti = idx
        else:
            warnings.append(f"略過 DOCX 多餘列（第 {di+1} 列起 {idx-di} 列）")
            di = idx
    return results


def main():
    ap = argparse.ArgumentParser(description='更新過的白話對照本 Word (.docx) → 定稿回覆 txt + 差異報告')
    ap.add_argument('docx', nargs='+', help='.docx 路徑（可多個，須同書）')
    ap.add_argument('--book', default=None, help='書代號（不給則依檔名推斷）')
    ap.add_argument('--out', default=None, help='回覆 txt 輸出路徑')
    ap.add_argument('--report', default=None, help='差異報告 md 輸出路徑')
    args = ap.parse_args()

    from docx import Document

    book = args.book
    for p in args.docx:
        b = infer_book(p)
        if b is None:
            if book is not None:
                continue  # 已明確指定 --book，以指定為準（檔名可能被改過）
            print(f'[錯誤] 無法由檔名判斷書別或不支援回流：{p}', file=sys.stderr)
            print('  合編版／行事鈔資持記合排版不支援 Word 回流，請改走審閱 txt 流程（mk_gepian_txt.py）。', file=sys.stderr)
            print('  或明確指定 --book xingshichao|zhichi|jieshu|yeshu|nicao|yichao（僅限單書版 DOCX）。', file=sys.stderr)
            return 2
        if book is None:
            book = b
        elif book != b:
            print(f'[錯誤] DOCX 書別與指定不符：{p} 推斷為 {b}，指定為 {book}', file=sys.stderr)
            return 2
    if book is None:
        print('[錯誤] 無法判斷 --book', file=sys.stderr)
        return 2

    rows, template = load_template(book)
    row_by_key = {r.get('key'): r for r in rows}
    warnings = []
    changed = {}  # key -> {seg_idx: new_tr}
    matched = 0
    ignored_law = 0
    for path in args.docx:
        doc = Document(path)
        if doc.tables:
            pairs = align_table_mode(extract_table_segments(doc), template, warnings)
            mode = '雙欄(表格)'
        else:
            pairs = align_paragraph_mode(extract_paragraph_blocks(doc), template, warnings)
            mode = '單欄(段落)'
        print(f'{os.path.basename(path)} [{mode}] 對位段落 {len(pairs)}')
        for seg, tr_text in pairs:
            if tr_text is None:
                continue
            matched += 1
            new_tr = clean(tr_text)
            if norm(new_tr) == norm(seg['tr_clean']):
                continue
            if book == 'jieshu' and seg['label'] == '律文' and not seg['tr_clean'].strip():
                ignored_law += 1
                continue
            changed.setdefault(seg['key'], {})[seg['seg_idx']] = new_tr

    # 組回覆 txt：變更列全段輸出（未變更段沿用定稿現行譯文），格式同 mk_gepian_txt.py
    lines = []
    for key in sorted(changed, key=lambda k: [r.get('key') for r in rows].index(k) if k in row_by_key else 10 ** 9):
        r = row_by_key[key]
        ps = parts(r)
        lines.append(f'## {key}')
        lines.append('')
        lines.append('【原文】無修正')
        lines.append('')
        lines.append('【白話】')
        for si, (lab, _src, tr) in enumerate(ps):
            new_tr = changed[key].get(si, tr)
            if new_tr and new_tr.strip():
                lines.append(f'【{lab}】{new_tr}')
        lines.append('')
    reply_text = '\n'.join(lines).rstrip() + '\n'

    stem = os.path.splitext(os.path.basename(args.docx[0]))[0]
    out_path = args.out or os.path.join(os.path.dirname(os.path.abspath(args.docx[0])), stem + '_回覆.txt')
    report_path = args.report or os.path.splitext(out_path)[0] + '_差異報告.md'

    if changed:
        with io.open(out_path, 'w', encoding='utf-8') as f:
            f.write(reply_text)
    else:
        print('無變更：不產出回覆檔')

    with io.open(report_path, 'w', encoding='utf-8') as f:
        f.write(f'# Word 回流差異報告\n\n')
        f.write(f'- 書別：{book}\n- DOCX：{", ".join(os.path.basename(p) for p in args.docx)}\n')
        f.write(f'- 成功對位段落：{matched}\n- 變更列數：{len(changed)}\n- 略過戒疏律文段：{ignored_law}\n')
        f.write(f'- 警告數：{len(warnings)}\n\n')
        if warnings:
            f.write('## 對位警告（請人工確認）\n\n')
            for w in warnings[:200]:
                f.write(f'- {w}\n')
            f.write('\n')
        if changed:
            f.write('## 變更清單\n\n')
            for key in changed:
                r = row_by_key[key]
                ps = parts(r)
                for si, new_tr in sorted(changed[key].items()):
                    old_tr = ps[si][2]
                    f.write(f'### {key} #{si} 【{ps[si][0]}】\n\n')
                    f.write(f'- 定稿現行：{clean(old_tr)[:200]}\n- DOCX 新版：{new_tr[:200]}\n\n')
        else:
            f.write('## 結果\n\n無變更。\n')

    print(f'書別={book} 對位={matched} 變更列={len(changed)} 律文略過={ignored_law} 警告={len(warnings)}')
    if changed:
        print(f'回覆檔：{out_path}')
    print(f'差異報告：{report_path}')
    if len(warnings) > 20:
        print('[警告] 警告過多，請勿直接套用，先看差異報告。', file=sys.stderr)
        return 3
    return 0


if __name__ == '__main__':
    sys.exit(main())
