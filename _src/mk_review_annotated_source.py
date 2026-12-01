# -*- coding: utf-8 -*-
"""把既有「校閱／審閱材料」的【原文】欄，重產為定稿含〔夾註〕版。

本次範圍（只寫這兩個路徑）
----------------------------
1. `材料/02_四書_重翻材料/審閱版/*.md`（業疏／尼鈔／義鈔，113 檔）
2. `材料/12_業疏羯磨文審閱材料/第*.md`（業疏羯磨文，2 檔）

做法
----
* 原文基準＝產生審閱材料當時的「重翻材料」規則（與 `mk_other_books_translate_materials.py`
  相同）：業疏走 unit（每 row 一段，段內依 segments 標【疏文】【記文】…）、
  尼鈔／義鈔走 flat（每 row 取 row.display_source，超長 row 沿句末切成數段）。
* 新原文＝用 `_src/extract_blocks.py` 讀現行 `定稿/<book>.jsonl`（source／display_source
  已由 `apply_annotated_source.py` 寫入〔夾註〕）重產同一格式。
* 只替換每段的「原文核心」（heading 與 `**【白話】**`／`**【補註】**` 之間），
  白話／補註／其他區塊一字不動。
* 提示詞行「審核校閱 把備註併回各段後直接照此格式輸出：」
  → 「補譯夾註 審核校閱 把備註併回各段後直接照此格式輸出：」（其餘格式照舊）。
* 逐段驗證：新原文去掉所有〔…〕後，必須與舊原文**逐字元完全相同**；不合者
  不改該段並列入未處理清單（例如定稿在材料產生後另有非夾註修訂）。

CLI
---
python -X utf8 _src/mk_review_annotated_source.py                 # dry-run（只算不寫）
python -X utf8 _src/mk_review_annotated_source.py --apply         # 實際寫入
python -X utf8 _src/mk_review_annotated_source.py --json out.json  # 另存統計 JSON

不改：定稿／docs／材料其餘目錄（含 `已回覆/`、`材料/05`、`材料/09~11`）。
"""
from __future__ import annotations

import argparse
import collections
import difflib
import io
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, '_src'))
import extract_blocks as EB  # noqa: E402

MAT = os.path.join(ROOT, '材料')
REVIEW_DIR = os.path.join(MAT, '02_四書_重翻材料', '審閱版')
JM_DIR = os.path.join(MAT, '12_業疏羯磨文審閱材料')
BACKUP = os.path.join(ROOT, '_備份_校閱材料夾註版_20261201')

OLD_PROMPT = '審核校閱 把備註併回各段後直接照此格式輸出：'
NEW_PROMPT = '補譯夾註 ' + OLD_PROMPT

HEAD = re.compile(r'(?m)^## (.+?)[ \t]*$')
MARK = re.compile(r'(?m)^\*\*【(?:白話|補註)】\*\*')
ANNOT = re.compile(r'〔[^〔〕]*〕', re.S)

# 02_四書 各書 → 定稿 book_id／材料形態
BOOKS = collections.OrderedDict([
    ('業疏', dict(src='yeshu', mode='unit')),
    ('尼鈔', dict(src='nicao', mode='flat')),
    ('義鈔', dict(src='yichao', mode='flat')),
])
FILE_RE = re.compile(r'^(業疏|尼鈔|義鈔)_(\d{3})\.md$')
JM_FILE_RE = re.compile(r'^第[\d\-]+篇_審閱材料_\d+\.md$')


# ─────────────────────────────────────────────────────────── 原文基準
def material_text(row, mode):
    """依重翻材料規則，從定稿 row 重產該段的原文（含〔夾註〕）。

    與 `mk_other_books_translate_materials.py` 的 segs_of／row_text 相同：
    * flat：row.display_source，空才退回 row.source。
    * unit：segments 逐段「【label】display_source（空才 source）」，段間空行。
    """
    if mode == 'flat':
        return (row.get('display_source') or row.get('source') or '').strip()
    segs = row.get('segments') or []
    parts = []
    if segs:
        for s in segs:
            lab = (s.get('label') or row.get('label') or '').strip()
            txt = (s.get('display_source') or s.get('source') or '').strip()
            if txt:
                parts.append('【%s】%s' % (lab, txt))
    if not parts:
        lab = (row.get('label') or '').strip()
        txt = (row.get('display_source') or row.get('source') or '').strip()
        if txt:
            parts.append('【%s】%s' % (lab, txt))
    return '\n\n'.join(parts)


def count_annot(s):
    return len(ANNOT.findall(s or ''))


def strip_annot(s):
    return ANNOT.sub('', s or '')


# ─────────────────────────────────────────────────────────── 材料檔解析
def load_text(path):
    with io.open(path, encoding='utf-8') as f:
        return f.read()


def save_text(path, text):
    with io.open(path, 'w', encoding='utf-8', newline='\n') as f:
        f.write(text)


def parse_sections(text):
    """→ [{key, head_start, head_end, end, body}]；heading 不含 `## `。"""
    heads = list(HEAD.finditer(text))
    out = []
    for i, m in enumerate(heads):
        out.append(dict(
            key=m.group(1).strip(),
            head_start=m.start(),
            head_end=m.end(),
            end=heads[i + 1].start() if i + 1 < len(heads) else len(text),
            body=text[m.end():heads[i + 1].start() if i + 1 < len(heads) else len(text)],
        ))
    return out


def core_span(sec):
    """回傳（core 起, core 迄, core 字串）：heading 與 白話/補註 標記之間去掉外圍空白。"""
    base = sec['head_end']
    mk = MARK.search(sec['body'])
    raw = sec['body'][:mk.start()] if mk else sec['body']
    left = len(raw) - len(raw.lstrip())
    right = len(raw.rstrip())
    if right <= left:
        return base, base, ''
    return base + left, base + right, raw[left:right]


# ─────────────────────────────────────────────────────────── 分段切回
def split_annotated(full, boundary_counts):
    """把含〔夾註〕的 full 依「base 字元數」邊界切成數段（夾註算 0 字元）。

    boundary_counts 必須嚴格遞增、都 < len(base)。
    """
    pieces, positions = [], []
    want = list(boundary_counts)
    wi, cnt, i = 0, 0, 0
    while i < len(full) and wi < len(want):
        ch = full[i]
        if ch == '〔':
            j = full.find('〕', i + 1)
            i = (j + 1) if j >= 0 else min(i + 1, len(full))
            continue
        cnt += 1
        i += 1
        if cnt == want[wi]:
            positions.append(i)
            wi += 1
            while wi < len(want) and want[wi] == cnt:
                wi += 1
    if wi < len(want):
        raise ValueError('邊界超出 base 長度：需要 %r，只到 %d' % (want, cnt))
    starts = [0] + positions
    ends = positions + [len(full)]
    pieces = [full[a:b] for a, b in zip(starts, ends)]
    return pieces


def base_offsets(pieces_base):
    """各段 base 長度的累計邊界（不含最後一段）。"""
    out, acc = [], 0
    for p in pieces_base[:-1]:
        acc += len(p)
        out.append(acc)
    return out


# ─────────────────────────────────────────────────────────── 逐檔處理
def book_files(book):
    files = []
    for fn in os.listdir(REVIEW_DIR):
        m = FILE_RE.match(fn)
        if m and m.group(1) == book:
            files.append(os.path.join(REVIEW_DIR, fn))
    files.sort(key=lambda p: int(FILE_RE.match(os.path.basename(p)).group(2)))
    return files


def build_entries(book, rows):
    """掃一本書全部審閱檔，回傳（檔案→section 清單、key 群組、extra 段）。"""
    files = book_files(book)
    per_file = collections.OrderedDict()
    groups = []
    extra = []
    for path in files:
        text = load_text(path)
        secs = []
        for sec in parse_sections(text):
            if sec['key'] in ('提示詞', '代號'):
                secs.append(dict(sec, kind='meta'))
                continue
            if sec['key'] not in rows:
                secs.append(dict(sec, kind='extra'))
                extra.append(dict(sec, file=os.path.basename(path)))
                continue
            cs, ce, core = core_span(sec)
            item = dict(sec, kind='key', core=core, cs=cs, ce=ce,
                        path=path, file=os.path.basename(path))
            secs.append(item)
            if groups and groups[-1]['key'] == sec['key']:
                groups[-1]['entries'].append(item)
            else:
                groups.append(dict(key=sec['key'], entries=[item]))
        per_file[path] = dict(text=text, secs=secs)
    return per_file, groups, extra


def process_book(book, cfg, apply):
    rows = {str(r.get('key')): r for r in EB.load_book(cfg['src'])}
    per_file, groups, extra = build_entries(book, rows)
    stats = dict(book=book, src=cfg['src'], mode=cfg['mode'],
                 files=len(per_file), sections=0, groups=0,
                 changed_groups=0, changed_sections=0,
                 already_annotated=0, mismatch=0, extra_sections=len(extra),
                 annot_before=0, annot_after=0, prompt_changed_old=0,
                 prompt_already_new=0, prompt_missing=0,
                 mismatch_detail=[], extra_detail=[],
                 file_changes=collections.OrderedDict())
    for path, info in per_file.items():
        for sec in info['secs']:
            if sec['kind'] == 'key':
                stats['sections'] += 1
    for e in extra:
        stats['extra_detail'].append(dict(file=e['file'], key=e['key'],
                                          head=e['key']))
    # 逐 key 群組比對、產生替換
    replacements = collections.defaultdict(list)  # path → [(cs,ce,new_core)]
    for g in groups:
        key = g['key']
        ents = g['entries']
        stats['groups'] += 1
        old = (''.join(e['core'] for e in ents) if cfg['mode'] == 'flat'
               else '\n\n'.join(e['core'] for e in ents))
        row = rows[key]
        full = material_text(row, cfg['mode'])
        base = strip_annot(full)
        n_before = count_annot(old)
        if old == full:
            # 材料已是含夾註版（例：定稿原本就有〔〕的段）
            stats['already_annotated'] += 1
            new_pieces = [e['core'] for e in ents]
        elif old == base:
            boundaries = base_offsets([e['core'] for e in ents])
            try:
                new_pieces = split_annotated(full, boundaries)
            except ValueError as ex:
                stats['mismatch'] += 1
                stats['mismatch_detail'].append(dict(
                    key=key, reason='切段失敗：%s' % ex,
                    old=old[:120], new=base[:120]))
                continue
            stats['changed_groups'] += 1
            stats['changed_sections'] += len(ents)
        else:
            stats['mismatch'] += 1
            sm = difflib.SequenceMatcher(None, old, base)
            ops = [op for op in sm.get_opcodes() if op[0] != 'equal'][:3]
            detail = []
            for op, i1, i2, j1, j2 in ops:
                detail.append('%s 舊%r→定稿%r' % (op, old[i1:i2][:40], base[j1:j2][:40]))
            stats['mismatch_detail'].append(dict(
                key=key, reason='；'.join(detail) or '內容不同',
                old=old[:120], new=base[:120]))
            continue
        n_after = sum(count_annot(p) for p in new_pieces)
        stats['annot_before'] += n_before
        stats['annot_after'] += n_after
        for e, new_core in zip(ents, new_pieces):
            if new_core != e['core']:
                replacements[e['path']].append(
                    (e['cs'], e['ce'], e['core'], new_core, key, e['file']))
    # 逐檔套用替換＋提示詞
    for path, info in per_file.items():
        text = info['text']
        reps = sorted(replacements.get(path, []), key=lambda x: x[0], reverse=True)
        prev_start = len(info['text'])
        for cs, ce, old_core, new_core, key, fn in reps:
            if text[cs:ce] != old_core:
                raise RuntimeError('%s / %s：替換區間與舊原文不符' % (fn, key))
            if ce > prev_start:  # 由後往前套用，上一段起點之前不得重疊
                raise RuntimeError('%s / %s：替換區間重疊' % (fn, key))
            prev_start = cs
            text = text[:cs] + new_core + text[ce:]
        prompt_changed = False
        if NEW_PROMPT in text:
            stats['prompt_already_new'] += 1
        elif OLD_PROMPT in text:
            text = text.replace(OLD_PROMPT, NEW_PROMPT, 1)
            stats['prompt_changed_old'] += 1
            prompt_changed = True
        else:
            stats['prompt_missing'] += 1
        if text != info['text']:
            stats['file_changes'][os.path.basename(path)] = dict(
                reps=len(reps), prompt=prompt_changed)
            if apply:
                save_text(path, text)
    stats['annot_delta'] = stats['annot_after'] - stats['annot_before']
    stats['file_changes'] = dict(stats['file_changes'])
    return stats


def process_jm(apply):
    """材料/12 業疏羯磨文審閱材料：原文＝羯磨文段，定稿【羯磨文】段（無〔夾註〕）。"""
    files = sorted(fn for fn in os.listdir(JM_DIR) if JM_FILE_RE.match(fn))
    stats = dict(path='材料/12_業疏羯磨文審閱材料', files=len(files),
                 sections=0, groups=0, changed_groups=0, changed_sections=0,
                 already_annotated=0, mismatch=0, annot_before=0, annot_after=0,
                 prompt_changed_old=0, prompt_already_new=0, prompt_missing=0,
                 mismatch_detail=[], file_changes=collections.OrderedDict())
    entries = []
    per_file = collections.OrderedDict()
    for fn in files:
        path = os.path.join(JM_DIR, fn)
        text = load_text(path)
        secs = []
        for sec in parse_sections(text):
            if not re.match(r'^J\d', sec['key']):
                secs.append(dict(sec, kind='meta'))
                continue
            cs, ce, core = core_span(sec)
            item = dict(sec, kind='key', core=core, cs=cs, ce=ce, file=fn)
            secs.append(item)
            entries.append(item)
            stats['sections'] += 1
        per_file[path] = dict(text=text, secs=secs)
    # 定稿【羯磨文】段（依 row/seg 順序）
    seg_texts = []
    for r in EB.load_book('yeshu'):
        for s in r.get('segments') or []:
            if s.get('label') == '羯磨文':
                txt = (s.get('display_source') or s.get('source') or '').strip()
                if txt:
                    seg_texts.append(txt)
    full = ''.join(seg_texts)
    old = ''.join(e['core'] for e in entries)
    stats['draft_jm_segments'] = len(seg_texts)
    stats['annot_before'] = count_annot(old)
    if old == full:
        stats['already_annotated'] += 1
        new = old
    elif old == strip_annot(full):
        new = full
        stats['changed_groups'] += 1
        stats['changed_sections'] += len(entries)
    else:
        stats['mismatch'] += 1
        sm = difflib.SequenceMatcher(None, old, full)
        ops = [op for op in sm.get_opcodes() if op[0] != 'equal'][:3]
        stats['mismatch_detail'].append(dict(
            key='（羯磨文全體）', reason='；'.join(
                '%s 舊%r→定稿%r' % (op, old[i1:i2][:40], full[j1:j2][:40])
                for op, i1, i2, j1, j2 in ops) or '內容不同'))
        new = old
    stats['annot_after'] = count_annot(new)
    # 各段切回
    if new == old:
        new_pieces = [e['core'] for e in entries]
    else:
        boundaries = base_offsets([e['core'] for e in entries])
        new_pieces = split_annotated(new, boundaries)
    replacements = collections.defaultdict(list)
    for e, np in zip(entries, new_pieces):
        if np != e['core']:
            replacements[os.path.join(JM_DIR, e['file'])].append(
                (e['cs'], e['ce'], e['core'], np, e['key']))
    for path, info in per_file.items():
        text = info['text']
        reps = sorted(replacements.get(path, []), key=lambda x: x[0], reverse=True)
        prev_start = len(info['text'])
        for cs, ce, old_core, nc, key in reps:
            if text[cs:ce] != old_core:
                raise RuntimeError('%s / %s：替換區間與舊原文不符' % (info and path, key))
            if ce > prev_start:
                raise RuntimeError('%s / %s：替換區間重疊' % (path, key))
            prev_start = cs
            text = text[:cs] + nc + text[ce:]
        prompt_changed = False
        if NEW_PROMPT in text:
            stats['prompt_already_new'] += 1
        elif OLD_PROMPT in text:
            text = text.replace(OLD_PROMPT, NEW_PROMPT, 1)
            stats['prompt_changed_old'] += 1
            prompt_changed = True
        else:
            stats['prompt_missing'] += 1
        if text != info['text']:
            stats['file_changes'][os.path.basename(path)] = dict(
                reps=len(reps), prompt=prompt_changed)
            if apply:
                save_text(path, text)
    stats['annot_delta'] = stats['annot_after'] - stats['annot_before']
    stats['file_changes'] = dict(stats['file_changes'])
    return stats


# ─────────────────────────────────────────────────────────── 驗收
def verify_book(book, cfg):
    """重讀已寫入材料，逐段驗：去〔〕後 == 備份原檔原文；段數不變；提示詞已更新。"""
    backup_dir = os.path.join(BACKUP, '02_四書_重翻材料_審閱版')
    rows = {str(r.get('key')): r for r in EB.load_book(cfg['src'])}
    old_files = book_files(book)
    res = dict(book=book, files=0, sections_old=0, sections_new=0,
               sections_changed=0, unchanged_ok=0, bad=[], prompt_ok=0,
               prompt_bad=[], annot_old=0, annot_new=0)
    # 舊檔（備份）
    old_groups, old_sec_total = {}, 0
    for path in old_files:
        fn = os.path.basename(path)
        bpath = os.path.join(backup_dir, fn)
        if not os.path.isfile(bpath):
            res['bad'].append('%s：備份缺檔' % fn)
            continue
        text = load_text(bpath)
        for sec in parse_sections(text):
            if sec['key'] in ('提示詞', '代號') or sec['key'] not in rows:
                continue
            old_sec_total += 1
            _cs, _ce, core = core_span(sec)
            old_groups.setdefault(sec['key'], []).append(core)
    # 新檔
    new_sec_total = 0
    for path in old_files:
        fn = os.path.basename(path)
        text = load_text(path)
        res['files'] += 1
        if NEW_PROMPT in text:
            res['prompt_ok'] += 1
        else:
            res['prompt_bad'].append(fn)
        for sec in parse_sections(text):
            if sec['key'] in ('提示詞', '代號') or sec['key'] not in rows:
                continue
            new_sec_total += 1
            _cs, _ce, core = core_span(sec)
            olds = old_groups.get(sec['key']) or []
            if not olds:
                res['bad'].append('%s / %s：備份找不到同 key' % (fn, sec['key']))
                continue
            # 同一 key 多段時按順序取出
            old = olds.pop(0)
            res['annot_old'] += count_annot(old)
            res['annot_new'] += count_annot(core)
            if core == old:
                res['unchanged_ok'] += 1
            elif strip_annot(core) == old:
                res['sections_changed'] += 1
            else:
                res['bad'].append('%s / %s：去〔〕後與舊原文不同' % (fn, sec['key']))
    res['sections_old'] = old_sec_total
    res['sections_new'] = new_sec_total
    return res


def verify_jm():
    backup_dir = os.path.join(BACKUP, '12_業疏羯磨文審閱材料')
    res = dict(path='材料/12_業疏羯磨文審閱材料', files=0, sections_old=0,
               sections_new=0, sections_changed=0, unchanged_ok=0,
               bad=[], prompt_ok=0, prompt_bad=[], annot_old=0, annot_new=0)
    old_all, new_all = [], []
    for fn in sorted(os.listdir(JM_DIR)):
        if not JM_FILE_RE.match(fn):
            continue
        new_text = load_text(os.path.join(JM_DIR, fn))
        old_text = load_text(os.path.join(backup_dir, fn))
        res['files'] += 1
        if NEW_PROMPT in new_text:
            res['prompt_ok'] += 1
        else:
            res['prompt_bad'].append(fn)
        old_secs = {s['key']: core_span(s)[2] for s in parse_sections(old_text)
                    if re.match(r'^J\d', s['key'])}
        for s in parse_sections(new_text):
            if not re.match(r'^J\d', s['key']):
                continue
            _cs, _ce, core = core_span(s)
            res['sections_new'] += 1
            old = old_secs.get(s['key'])
            if old is None:
                res['bad'].append('%s / %s：備份找不到同 key' % (fn, s['key']))
                continue
            res['annot_old'] += count_annot(old)
            res['annot_new'] += count_annot(core)
            if core == old:
                res['unchanged_ok'] += 1
            elif strip_annot(core) == old:
                res['sections_changed'] += 1
            else:
                res['bad'].append('%s / %s：去〔〕後與舊原文不同' % (fn, s['key']))
            old_all.append(old)
            new_all.append(core)
    res['sections_old'] = len(old_all)
    # 與定稿【羯磨文】段對帳
    seg_texts = []
    for r in EB.load_book('yeshu'):
        for s in r.get('segments') or []:
            if s.get('label') == '羯磨文':
                txt = (s.get('display_source') or s.get('source') or '').strip()
                if txt:
                    seg_texts.append(txt)
    res['jm_segments'] = len(seg_texts)
    res['join_matches_final'] = (''.join(new_all) == ''.join(seg_texts))
    res['join_strip_matches'] = (strip_annot(''.join(new_all))
                                 == strip_annot(''.join(seg_texts)))
    return res


# ─────────────────────────────────────────────────────────── 主程式
def main(argv=None):
    ap = argparse.ArgumentParser(description='校閱／審閱材料原文重產為含〔夾註〕版')
    ap.add_argument('--apply', action='store_true', help='實際寫入（預設 dry-run）')
    ap.add_argument('--json', default='', help='另存統計 JSON 路徑')
    ap.add_argument('--no-verify', action='store_true', help='跳過寫入後驗收')
    args = ap.parse_args(argv)

    if not os.path.isdir(BACKUP):
        print('ERROR：找不到備份資料夾 %s（請先備份）' % BACKUP, file=sys.stderr)
        return 2

    print('模式：%s' % ('APPLY（寫入）' if args.apply else 'DRY-RUN（只算不寫）'))
    all_stats = dict(mode='apply' if args.apply else 'dry-run',
                     books=[], jm=None, verify=None, jm_verify=None)
    for book, cfg in BOOKS.items():
        st = process_book(book, cfg, args.apply)
        all_stats['books'].append(st)
        print('[%s] 檔 %d／段 %d（key 群組 %d）｜改 %d 群組／%d 段｜'
              '已含夾註 %d｜不符 %d｜夾註 %d→%d（+%d）｜提示詞改 %d 檔'
              % (book, st['files'], st['sections'], st['groups'],
                 st['changed_groups'], st['changed_sections'],
                 st['already_annotated'], st['mismatch'],
                 st['annot_before'], st['annot_after'], st['annot_delta'],
                 st['prompt_changed_old']))
        for d in st['mismatch_detail']:
            print('    ! 未處理 %s：%s' % (d['key'], d['reason']))
        for d in st['extra_detail']:
            print('    - 非原文段（回覆附錄，不動）：%s' % d['key'])
    st = process_jm(args.apply)
    all_stats['jm'] = st
    print('[材料/12 羯磨文] 檔 %d／段 %d｜改 %d 段｜夾註 %d→%d（+%d）｜'
          '提示詞改 %d 檔｜定稿羯磨文段 %d'
          % (st['files'], st['sections'], st['changed_sections'],
             st['annot_before'], st['annot_after'], st['annot_delta'],
             st['prompt_changed_old'], st.get('draft_jm_segments', 0)))
    for d in st['mismatch_detail']:
        print('    ! 未處理 %s：%s' % (d['key'], d['reason']))

    if args.apply and not args.no_verify:
        print('\n=== 寫入後驗收（重讀材料，逐段比對備份）===')
        ver = []
        for book, cfg in BOOKS.items():
            r = verify_book(book, cfg)
            ver.append(r)
            print('[%s] 段 舊 %d／新 %d｜有改 %d、未改 %d｜夾註 %d→%d｜'
                  '提示詞 OK %d 檔｜失敗 %d'
                  % (book, r['sections_old'], r['sections_new'],
                     r['sections_changed'], r['unchanged_ok'],
                     r['annot_old'], r['annot_new'], r['prompt_ok'],
                     len(r['bad']) + len(r['prompt_bad'])))
            for b in r['bad'][:10]:
                print('    !', b)
        jv = verify_jm()
        all_stats['jm_verify'] = jv
        print('[材料/12] 段 舊 %d／新 %d｜有改 %d、未改 %d｜夾註 %d→%d｜'
              '提示詞 OK %d 檔｜接定稿羯磨文段 %d（全等=%s）'
              % (jv['sections_old'], jv['sections_new'], jv['sections_changed'],
                 jv['unchanged_ok'], jv['annot_old'], jv['annot_new'],
                 jv['prompt_ok'], jv.get('jm_segments', 0),
                 jv.get('join_matches_final')))
        for b in jv['bad'][:10]:
            print('    !', b)
        all_stats['verify'] = ver
        ok = (all(not r['bad'] and not r['prompt_bad'] for r in ver)
              and not jv['bad'] and not jv['prompt_bad'])
        print('驗收：%s' % ('PASS' if ok else 'FAIL'))
        all_stats['verify_pass'] = ok
    if args.json:
        with io.open(args.json, 'w', encoding='utf-8', newline='\n') as f:
            f.write(json.dumps(all_stats, ensure_ascii=False, indent=2))
        print('JSON →', args.json)
    if not args.apply:
        print('DRY-RUN：未寫入任何檔案')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
