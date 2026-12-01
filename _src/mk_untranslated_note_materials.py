# -*- coding: utf-8 -*-
"""把「材料/02 四書重翻材料」中**未翻譯**（書別資料夾內）的【原文】重產為含夾註版。

唯一原文抽取器：`_src/extract_blocks.py`（不另寫抽取規則）。
- 業疏／戒疏：每段＝extract_blocks 的 segment block（display_source 優先，source 次之）。
- 尼鈔／義鈔：材料一段＝整個 row；原文取 row.display_source 優先、row.source 次之。

規則（嚴格）：
1. 只動【原文】文字；檔頭／提示詞／`## key`／段別標籤／〔前段接續〕/切檔、檔名一字不動。
2. 新原文去掉〔…〕後，必須與材料舊原文**逐字元相同**（唯一例外：該段無任何夾註可插時原樣保留，
   記入 exceptions）。因此新檔只可能多出〔…〕，不會有其他字元差異。
3. 每段夾註數不得減少。

用法：
    python -X utf8 _src/mk_untranslated_note_materials.py --dry-run
    python -X utf8 _src/mk_untranslated_note_materials.py --apply

備份：apply 前用 `_tmp/...` 或外部 PowerShell 把 `材料/02_四書_重翻材料` 整批複製到
`_備份_材料夾註版_20261201/`（本腳本不負責備份，避免與檔案紀律混淆）。
"""
import argparse
import io
import json
import os
import re
import sys

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(B, '_src'))
import extract_blocks as EB  # noqa: E402

MAT = os.path.join(B, '材料', '02_四書_重翻材料')
REPLIED = os.path.join(MAT, '已回覆')
BOOKS = [
    dict(name='業疏', src='yeshu', mode='unit'),
    dict(name='戒疏', src='jieshu', mode='unit'),
    dict(name='尼鈔', src='nicao', mode='flat'),
    dict(name='義鈔', src='yichao', mode='flat'),
]
LABELS = ('疏文', '記文', '註文', '律文', '序文', '羯磨文')
SEC_RE = re.compile(r'(?m)^## (.+?)[ \t]*$')
SEG_RE = re.compile(r'^【(' + '|'.join(LABELS) + r')】')
CONT_RE = re.compile(r'\n\n〔前段接續〕([^\n]+)$')
OWN_FILE = re.compile(r'^(.+?)_(\d{3})\.md$')


# ────────────────────────────── 文字工具
def read_text(path):
    return io.open(path, encoding='utf-8', newline='').read()


def write_text(path, text):
    with io.open(path, 'w', encoding='utf-8', newline='\n') as fh:
        fh.write(text)


def strip_notes(text):
    """去掉所有〔…〕（支援巢狀），回傳純原文。"""
    out, depth = [], 0
    for ch in text:
        if ch == '〔':
            depth += 1
            continue
        if ch == '〕':
            if depth:
                depth -= 1
                continue
        if depth == 0:
            out.append(ch)
    return ''.join(out)


def note_list(text):
    """回傳最外層〔…〕內容清單。"""
    out, depth, cur = [], 0, []
    for ch in text:
        if ch == '〔':
            depth += 1
            if depth == 1:
                cur = []
                continue
        elif ch == '〕' and depth:
            depth -= 1
            if depth == 0:
                out.append(''.join(cur))
            continue
        if depth:
            cur.append(ch)
    return out


def norm_ws(s):
    return re.sub(r'\s+', '', s or '')


# ────────────────────────────── 解析／還原材料檔
def parse_material(path, mode):
    """回傳 {header, items:[(key, cont, segs[(label,text)])]}；格式不容錯。"""
    txt = read_text(path)
    m = re.search(r'(?m)^---[ \t]*\n', txt)
    if not m:
        raise SystemExit('找不到檔頭 ---：' + path)
    header = txt[:m.end() + 1]
    if not header.endswith('---\n\n') and not header.endswith('---\r\n\r\n'):
        raise SystemExit('檔頭格式異常：' + path)
    body = txt[m.end() + 1:]
    ms = list(SEC_RE.finditer(body))
    if not ms:
        raise SystemExit('無 ## key：' + path)
    items = []
    for i, mm in enumerate(ms):
        key = mm.group(1).strip()
        start = mm.end()
        end = ms[i + 1].start() if i + 1 < len(ms) else len(body)
        chunk = body[start:end].lstrip('\n').rstrip('\n')
        cont = False
        cm = CONT_RE.search(chunk)
        if cm and i + 1 < len(ms):
            if cm.group(1).strip() == ms[i + 1].group(1).strip():
                cont = True
                chunk = chunk[:cm.start()].rstrip('\n')
        if mode == 'flat':
            items.append((key, cont, [(None, chunk)]))
            continue
        segs, cur_lab, cur_lines = [], None, []
        for ln in chunk.split('\n'):
            m2 = SEG_RE.match(ln)
            if m2:
                if cur_lab is not None:
                    segs.append((cur_lab, '\n'.join(cur_lines).rstrip('\n')))
                cur_lab, cur_lines = m2.group(1), [ln[m2.end():]]
            else:
                if cur_lab is None:
                    raise SystemExit('段前無標籤：%s %r' % (path, ln[:40]))
                cur_lines.append(ln)
        if cur_lab is not None:
            segs.append((cur_lab, '\n'.join(cur_lines).rstrip('\n')))
        if not segs:
            raise SystemExit('空 section：%s %s' % (path, key))
        items.append((key, cont, segs))
    return dict(path=path, header=header, items=items)


def rebuild(parsed, mode):
    parts = [parsed['header']]
    for key, cont, segs in parsed['items']:
        if cont:
            parts.append('〔前段接續〕%s\n\n' % key)
        parts.append('## %s\n\n' % key)
        if mode == 'flat':
            parts.append(segs[0][1])
        else:
            parts.append('\n\n'.join('【%s】%s' % (lab, tx) for lab, tx in segs))
        parts.append('\n\n')
    return ''.join(parts).rstrip('\n') + '\n'


# ────────────────────────────── 選原文
def pick_new_text(old, cands):
    """回傳 (new_text, tag)。cands = [(tag, text)]，優先序即參數序。

    - 去〔〕後**逐字元相同** → 採用（新文只多了〔…〕）。
    - 否則若所有候選都沒有任何夾註 → 原樣保留（tag='keep'；無註可插，
      例如定稿句末多一個「。」的資料層差異；列 exception，不動舊文）。
    - 都失敗回傳 (None, '')。
    """
    oldp = strip_notes(old)
    for tag, cand in cands:
        if strip_notes(cand) == oldp:
            return cand, tag
    if all(not note_list(cand) for _, cand in cands):
        return old, 'keep'
    return None, ''


def build_new_file(parsed, book, mode, stats, exceptions):
    """回傳新檔文字；同時累計統計。"""
    out_items = []
    for key, cont, segs in parsed['items']:
        stats['sections'] += 1
        try:
            blocks = EB.extract_blocks(book, key)
        except KeyError:
            raise SystemExit('定稿缺 key：%s %s' % (parsed['path'], key))
        if mode == 'unit':
            if len(blocks) != len(segs):
                raise SystemExit('段數不符：%s %s（材料 %d／定稿 %d）'
                                 % (parsed['path'], key, len(segs), len(blocks)))
            new_segs = []
            for (lab, old), blk in zip(segs, blocks):
                stats['segs'] += 1
                stats['old_notes'] += len(note_list(old))
                stats['old_han'] += EB.han_len(strip_notes(old))
                if lab != blk.label:
                    raise SystemExit('段別不符：%s %s（材料 %r／定稿 %r）'
                                     % (parsed['path'], key, lab, blk.label))
                new, tag = pick_new_text(old, [('display', blk.display_source),
                                               ('source', blk.source)])
                if new is None:
                    raise SystemExit('無法只靠新增夾註完成：%s %s %r'
                                     % (parsed['path'], key, old[:60]))
                if tag == 'keep':
                    exceptions.append(dict(kind='keep_no_note', book=book, file=parsed['path'],
                                           key=key, label=lab, old=old))
                elif new != old:
                    stats['changed_segs'] += 1
                new_segs.append((lab, new))
        else:
            row = EB.get_row(book, key)
            stats['segs'] += 1
            lab, old = segs[0]
            stats['old_notes'] += len(note_list(old))
            stats['old_han'] += EB.han_len(strip_notes(old))
            new, tag = pick_new_text(old, [
                ('display', EB.clean_display(row.get('display_source') or '')),
                ('source', EB.clean_source(row.get('source') or '')),
            ])
            if new is None:
                raise SystemExit('無法只靠新增夾註完成：%s %s %r'
                                 % (parsed['path'], key, old[:60]))
            if tag == 'keep':
                exceptions.append(dict(kind='keep_no_note', book=book, file=parsed['path'],
                                       key=key, label='', old=old))
            elif new != old:
                stats['changed_segs'] += 1
            new_segs = [(lab, new)]
        # 驗證與統計
        for (lab, old), (_, new) in zip(segs, new_segs):
            if strip_notes(new) != strip_notes(old):
                raise SystemExit('驗證失敗（去〔〕後不同）：%s %s' % (parsed['path'], key))
            if len(note_list(new)) < len(note_list(old)):
                raise SystemExit('驗證失敗（夾註變少）：%s %s' % (parsed['path'], key))
            stats['new_notes'] += len(note_list(new))
            stats['new_han'] += EB.han_len(strip_notes(new))
        out_items.append((key, cont, new_segs))
    return rebuild(dict(header=parsed['header'], items=out_items), mode)


# ────────────────────────────── 主流程
def untranslated_files(name):
    d = os.path.join(MAT, name)
    rep = set(os.listdir(REPLIED)) if os.path.isdir(REPLIED) else set()
    return sorted(f for f in os.listdir(d)
                  if OWN_FILE.match(f) and OWN_FILE.match(f).group(1) == name
                  and f not in rep)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--apply', action='store_true', help='實際覆蓋材料檔（預設 dry-run）')
    ap.add_argument('--book', default='', help='只處理一本（業疏／戒疏／尼鈔／義鈔）')
    ap.add_argument('--report-json', default=os.path.join(B, '_tmp', 'a14_apply_stats.json'))
    args = ap.parse_args(argv)
    books = [c for c in BOOKS if not args.book or c['name'] == args.book]
    if not books:
        raise SystemExit('未知 --book：%s' % args.book)

    all_stats, all_exc, file_log = [], [], []
    for cfg in books:
        name, src, mode = cfg['name'], cfg['src'], cfg['mode']
        files = untranslated_files(name)
        stats = dict(book=name, files=len(files), sections=0, segs=0,
                     old_notes=0, new_notes=0, old_han=0, new_han=0,
                     changed_segs=0, files_changed=0, files_unchanged=0,
                     rendered_bytes=0)
        exceptions = []
        for f in files:
            p = os.path.join(MAT, name, f)
            raw = read_text(p)
            parsed = parse_material(p, mode)
            if rebuild(parsed, mode) != raw:
                raise SystemExit('解析還原≠原檔（不寫）：%s' % p)
            before_segs = stats['changed_segs']
            new_txt = build_new_file(parsed, src, mode, stats, exceptions)
            # 整檔不變量：去掉所有〔…〕後，新檔必須與舊檔逐字元相同
            if strip_notes(new_txt) != strip_notes(raw):
                raise SystemExit('整檔去〔〕比對失敗（不寫）：%s' % p)
            if new_txt != raw:
                stats['files_changed'] += 1
            else:
                stats['files_unchanged'] += 1
            stats['rendered_bytes'] += len(new_txt.encode('utf-8'))
            file_log.append(dict(book=name, file=f, bytes=len(raw.encode('utf-8')),
                                 seg_changed=stats['changed_segs'] - before_segs,
                                 notes_after=None))
            if args.apply:
                write_text(p, new_txt)
                # 寫後立刻驗證：還原後＝原檔、且去〔〕後與原檔相同
                back = read_text(p)
                if rebuild(parse_material(p, mode), mode) != back:
                    raise SystemExit('寫後解析還原失敗：%s' % p)
                if strip_notes(back) != strip_notes(raw):
                    raise SystemExit('寫後去〔〕比對失敗：%s' % p)
        # 全檔骨架驗證：去〔〕後整檔應與舊檔相同（除了 keep_no_note 原樣保留）
        #（逐段已驗；此處再驗檔頭／key／標籤不變）
        all_stats.append(stats)
        all_exc.extend(exceptions)
        print('[%s] 檔 %d（改 %d、未改 %d）｜節 %d 段 %d｜夾註 %d→%d｜漢字 %d→%d｜%s'
              % (name, stats['files'], stats['files_changed'], stats['files_unchanged'],
                 stats['sections'], stats['segs'], stats['old_notes'], stats['new_notes'],
                 stats['old_han'], stats['new_han'],
                 '已套用' if args.apply else 'DRY-RUN 未寫'))
        for e in exceptions:
            print('   exception:', e['kind'], e['file'], e['key'], repr(e['old'][:50]))
    out = dict(apply=bool(args.apply), books=all_stats, exceptions=all_exc, files=file_log)
    with io.open(args.report_json, 'w', encoding='utf-8', newline='\n') as fh:
        fh.write(json.dumps(out, ensure_ascii=False, indent=1))
    print('統計 JSON：', args.report_json)
    if not args.apply:
        print('DRY-RUN：未寫入任何材料檔')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
