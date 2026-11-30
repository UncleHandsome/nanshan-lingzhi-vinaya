# -*- coding: utf-8 -*-
"""卷首～第03篇「補註（note）」建檔與套用。

來源（都是現成定稿檔，不跨檔拼補、不補抓）：
* 卷首＋第01篇：
  `三大部_ARCHIVE_20261122/行事鈔資持記_翻譯材料_卷首_第03篇_20261129/
   xz01_卷首篇1_合併定稿候選.jsonl`
  每行 {key, translation, note}；只取 note 非空者（160 筆）。
* 第02＋第03篇：
  同資料夾 `xz233.txt`（校閱定稿）；`## <key>` 段內若有
  `**補註**：…`／`**附註**：…` 就取該段（52 筆）。
  （xz23.txt 無此標籤，故不用；xz233 的「附註」都出現在白話正文裡，不是標籤。）

輸出：
1. `材料/01_行事鈔資持記_句級重編/補註_卷首_第03篇.json`
   `{"_meta": {…}, "notes": {key: note}}`（key 用材料檔的 鈔N／PN 寫法）
2. `定稿/zhichi.jsonl`：P<n> → 新 row key `6000+n`（P1–321 → 6001–6321）
3. `定稿/xingshichao.jsonl`：鈔<n> → key `<n>`（GAP 用同 key 字串，如 `GAP01-4`）

規則：
* 寫入前備份兩本定稿到 `_tmp_notes_backup/`（不合版控）。
* 同一 key 已有相同 note 就跳過（idempotent）；內容不同才覆寫。
* note 文字清掉 markdown 殘留（`**`、`*斜體*`、`---` 分隔線）與多餘空行。
* `鈔11～鈔40` 是合併 key，定稿沒有對應 row（三十篇篇名不進 pair），略過並回報。

用法：
  python -X utf8 _src/apply_notes_pian0123.py             # 建 notes（若無）＋寫入定稿
  python -X utf8 _src/apply_notes_pian0123.py --build     # 只重建 notes 資料檔
  python -X utf8 _src/apply_notes_pian0123.py --dry-run   # 只檢查，不寫任何檔
  python -X utf8 _src/apply_notes_pian0123.py --force     # 已有相同 note 也重寫一次
"""
import argparse
import io
import json
import os
import re
import shutil
import time

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ARC = os.path.join(B, '三大部_ARCHIVE_20261122',
                   '行事鈔資持記_翻譯材料_卷首_第03篇_20261129')
SRC_JSONL = os.path.join(ARC, 'xz01_卷首篇1_合併定稿候選.jsonl')
SRC_TXT = os.path.join(ARC, 'xz233.txt')
NOTES = os.path.join(B, '材料', '01_行事鈔資持記_句級重編', '補註_卷首_第03篇.json')
C = os.path.join(B, '定稿')
BACKUP = os.path.join(B, '_tmp_notes_backup')

# 校閱定稿 xz233.txt 的補註標籤（含「附註／附注」寫法；目前實測全為「補註」）
NOTE_RE = re.compile(r'^\s*\*\*(補註|補注|附註|附注)\*\*\s*[:：]\s*', re.M)


def clean_note(s):
    """補註顯示用純文字：去 markdown 殘留與分隔線。"""
    s = (s or '').replace('\r\n', '\n').replace('\r', '\n').replace('\ufeff', '')
    s = s.replace('**', '')          # 粗體
    s = s.replace('*', '')           # 斜體（只剩 *…* 成對標記；正文無單獨星號）
    s = s.replace('`', '')
    s = re.sub(r'(?m)^\s*-{3,}\s*$', '', s)     # 分隔線
    s = re.sub(r'(?m)^\s*>\s?', '', s)          # 引用標記
    s = re.sub(r'[ \t]+\n', '\n', s)
    s = re.sub(r'\n{3,}', '\n\n', s)
    return s.strip()


def parse_xz233():
    """回傳 {key: note}：xz233.txt 各 ## key 段內的補註標籤。"""
    t = io.open(SRC_TXT, encoding='utf-8').read()
    parts = re.split(r'(?m)^## (\S+)\s*$', t)
    out = {}
    for i in range(1, len(parts), 2):
        key = parts[i].strip()
        body = parts[i + 1]
        m = NOTE_RE.search(body)
        if not m:
            continue
        note = clean_note(body[m.end():])
        if note:
            out[key] = note
    return out


def build_notes():
    """由兩個定稿來源建 notes（卷首/01 用 jsonl，02/03 用 xz233）。"""
    notes = {}
    n_jsonl = 0
    if os.path.isfile(SRC_JSONL):
        rows = [json.loads(x) for x in io.open(SRC_JSONL, encoding='utf-8') if x.strip()]
        for r in rows:
            note = clean_note(r.get('note'))
            if not note:
                continue
            notes[str(r['key'])] = note
            n_jsonl += 1
    xz = parse_xz233()
    for k, v in xz.items():
        if k in notes and notes[k] != v:
            print('WARN 同 key 兩來源內容不同，保留 jsonl：%s' % k)
            continue
        notes[k] = v
    meta = {
        'title': '行事鈔資持記 卷首～第03篇 補註',
        'generated': time.strftime('%Y-%m-%d %H:%M:%S'),
        'sources': {
            '卷首/第01篇': 'xz01_卷首篇1_合併定稿候選.jsonl（note 非空）',
            '第02/第03篇': 'xz233.txt（## key 段內 **補註**／**附註**）',
        },
        'counts': {
            '卷首/第01篇（jsonl）': n_jsonl,
            '第02/第03篇（xz233）': len(xz),
            'total': len(notes),
        },
    }
    return dict(_meta=meta, notes=notes)


def target_of(book, key):
    """材料 key → (定稿檔, row key)；無對應回 (None, None)。"""
    if book == 'zhichi' and key.startswith('P'):
        return 'zhichi', str(6000 + int(key[1:]))
    if book == 'xingshichao' and key.startswith('鈔'):
        k = key[1:]
        if k.isdigit() or k.startswith('GAP'):
            return 'xingshichao', k
    return None, None


def load_jsonl(p):
    return [json.loads(x) for x in io.open(p, encoding='utf-8') if x.strip()]


def dump_jsonl(rows, p):
    with io.open(p, 'w', encoding='utf-8', newline='\n') as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + '\n')


def backup(path, stamp):
    if not os.path.isdir(BACKUP):
        os.makedirs(BACKUP)
    dst = os.path.join(BACKUP, os.path.basename(path)[:-6] + '_before_notes_%s.jsonl' % stamp)
    if not os.path.exists(dst):          # 同一分鐘重跑不重複備份
        shutil.copyfile(path, dst)
    return dst


def apply_notes(notes, dry_run=False, force=False):
    stamp = time.strftime('%Y%m%d_%H%M%S')
    stats = {}
    changed_any = False
    todo = {'zhichi': {}, 'xingshichao': {}}
    skipped = []
    for key, note in notes.items():
        for book in ('zhichi', 'xingshichao'):
            b, tk = target_of(book, key)
            if b:
                todo[b][tk] = note
                break
        else:
            skipped.append(key)

    for book in ('zhichi', 'xingshichao'):
        path = os.path.join(C, book + '.jsonl')
        rows = load_jsonl(path)
        by_key = {str(r.get('key')): r for r in rows}
        missing = [k for k in todo[book] if k not in by_key]
        same = upd = add = 0
        for tk, note in sorted(todo[book].items()):
            if tk not in by_key:
                continue
            row = by_key[tk]
            old = row.get('note')
            if old == note and not force:
                same += 1
                continue
            if dry_run:
                if old:
                    upd += 1
                else:
                    add += 1
                changed_any = True
                continue
            row['note'] = note
            if old:
                upd += 1
            else:
                add += 1
            changed_any = True
        stats[book] = dict(rows=len(rows), targets=len(todo[book]), same=same,
                           add=add, update=upd, missing=missing)
        if not dry_run and (add or upd):
            bak = backup(path, stamp)
            dump_jsonl(rows, path)
            stats[book]['backup'] = bak
            print('%s 寫入：新增 %d、更新 %d（備份 %s）'
                  % (book, add, upd, os.path.relpath(bak, B)))
        elif not dry_run:
            print('%s 無變更（相同 %d）' % (book, same))
        if stats[book]['missing']:
            print('WARN %s 找不到 row：%s' % (book, stats[book]['missing']))

    if skipped:
        print('無對應定稿 row（略過）：%s' % '、'.join(skipped))
    return stats, skipped


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--build', action='store_true', help='只重建 notes 資料檔')
    ap.add_argument('--dry-run', action='store_true', help='只檢查，不寫任何檔')
    ap.add_argument('--force', action='store_true', help='已有相同 note 也重寫')
    a = ap.parse_args()

    data = build_notes()
    notes = data['notes']
    print('notes 來源：%s' % data['_meta']['sources'])
    print('notes 筆數：%s' % data['_meta']['counts'])
    if not a.dry_run:
        if a.build or not os.path.isfile(NOTES):
            os.makedirs(os.path.dirname(NOTES), exist_ok=True)
            with io.open(NOTES, 'w', encoding='utf-8', newline='\n') as f:
                f.write(json.dumps(data, ensure_ascii=False, indent=1) + '\n')
            print('寫出 %s（%d 筆）' % (os.path.relpath(NOTES, B), len(notes)))
        else:
            old = json.load(io.open(NOTES, encoding='utf-8'))
            if old.get('notes') != notes:
                with io.open(NOTES, 'w', encoding='utf-8', newline='\n') as f:
                    f.write(json.dumps(data, ensure_ascii=False, indent=1) + '\n')
                print('更新 %s（內容有變）' % os.path.relpath(NOTES, B))
            else:
                print('%s 已是最新（%d 筆）' % (os.path.relpath(NOTES, B), len(notes)))
    if a.build:
        return
    stats, _skipped = apply_notes(notes, dry_run=a.dry_run, force=a.force)
    print('RESULT ' + json.dumps(stats, ensure_ascii=False))


if __name__ == '__main__':
    main()
