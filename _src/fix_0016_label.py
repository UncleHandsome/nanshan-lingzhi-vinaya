# -*- coding: utf-8 -*-
"""修正 `定稿/yeshu.jsonl` 單一列 `03b_卷一之三_0016` 的段別與白話前綴。

背景
----
該 unit 是【記文】（宋・元照律師記），但資料中：

* `label` 與 `segments[].label` 誤作「疏文」；
* 白話 `translation`（row 級與段級）開頭又自帶 `【記文】` 前綴。

網站因此顯示「【疏文】…」而白話卻以「【記文】」開頭，段別矛盾。

本程式只動這一個 key：

1. `label`：疏文 → 記文
2. 每個 `segments[].label`：疏文 → 記文
3. `translation` 開頭 `【記文】`（含前後空白）→ 清掉該前綴，其餘白話逐字不動
4. `source`／`display_source`／`raw_start`／`raw_end` 不動

檔案其他資料列一律原樣保留（byte 相同）。寫入採 tmp + `os.replace`。

修改前先把 `定稿/yeshu.jsonl` 備份到
`_備份_label0016_20261201/yeshu.jsonl`；若備份已存在且內容不同則中止，
不覆蓋既有備份。

用法
----
    python -X utf8 _src/fix_0016_label.py            # 備份＋套用＋自我驗證
    python -X utf8 _src/fix_0016_label.py --check    # 只檢查目前狀態，不寫檔
    python -X utf8 _src/fix_0016_label.py --dry-run  # 只印將做的修改，不備份不寫檔
"""
import argparse
import io
import json
import os
import re
import sys

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
JSONL = os.path.join(B, '定稿', 'yeshu.jsonl')
BACKUP_DIR = os.path.join(B, '_備份_label0016_20261201')
BACKUP = os.path.join(BACKUP_DIR, 'yeshu.jsonl')

KEY = '03b_卷一之三_0016'
OLD_LABEL = '疏文'
NEW_LABEL = '記文'
# 白話開頭「【記文】」前綴（含前後空白；只剝字串開頭，不動內文）
PREFIX = re.compile(r'^[ \t\u3000]*【記文】[ \t\u3000]*')
# 不動的欄位（row 級與段級都要比對）
FROZEN_ROW = ('source', 'display_source', 'raw_start', 'raw_end')
FROZEN_SEG = ('source', 'display_source')


def load_lines(path):
    """回傳 (text, lines)；lines 為 split('\\n') 結果（尾端換行會留最後空字串）。"""
    text = io.open(path, encoding='utf-8').read()
    return text, text.split('\n')


def find_key_line(lines):
    hits = [i for i, ln in enumerate(lines)
            if ln.strip() and ('"key": "%s"' % KEY) in ln]
    if len(hits) != 1:
        raise SystemExit('ERROR：%s 找到 %d 列，預期恰好 1 列' % (KEY, len(hits)))
    return hits[0]


def strip_prefix(s):
    return PREFIX.sub('', s, count=1)


def check_state(obj):
    """回傳狀態字串：'todo'／'done'；狀態不合法則 raise。"""
    label = obj.get('label')
    segs = obj.get('segments') or []
    trans = obj.get('translation') or ''
    seg_marked = [i for i, sg in enumerate(segs) if PREFIX.match(sg.get('translation') or '')]
    row_marked = bool(PREFIX.match(trans))

    if label == NEW_LABEL:
        if any((sg.get('label') or '') == OLD_LABEL for sg in segs):
            raise SystemExit('ERROR：row.label 已是記文，但仍有 segments[].label＝疏文')
        if row_marked or seg_marked:
            raise SystemExit('ERROR：row.label 已是記文，但 translation 仍有【記文】前綴')
        return 'done'
    if label != OLD_LABEL:
        raise SystemExit('ERROR：row.label 非預期：%r' % label)
    bad = [(i, sg.get('label')) for i, sg in enumerate(segs)
           if (sg.get('label') or '') != OLD_LABEL]
    if bad:
        raise SystemExit('ERROR：segments[].label 非預期：%r' % bad)
    if not (row_marked or seg_marked):
        # 標籤待改、但白話已無前綴：仍可改標籤（前綴只是「若有」）
        pass
    return 'todo'


def build_new(obj):
    """回傳 (new_obj, summary)；不改原物件。"""
    new = json.loads(json.dumps(obj, ensure_ascii=False))   # deep copy
    old_label = new.get('label')
    new['label'] = NEW_LABEL
    if 'translation' in new:
        new['translation'] = strip_prefix(new['translation'])
    seg_changed = 0
    for sg in new.get('segments') or []:
        if sg.get('label') == OLD_LABEL:
            sg['label'] = NEW_LABEL
            seg_changed += 1
        if 'translation' in sg:
            sg['translation'] = strip_prefix(sg['translation'])
    return new, dict(old_label=old_label, seg_changed=seg_changed,
                     n_segs=len(new.get('segments') or []))


def frozen_mismatch(old, new):
    out = []
    for f in FROZEN_ROW:
        if old.get(f) != new.get(f):
            out.append(('row.' + f, old.get(f), new.get(f)))
    so, sn = old.get('segments') or [], new.get('segments') or []
    if len(so) != len(sn):
        out.append(('segments.len', len(so), len(sn)))
    for i, (a, b) in enumerate(zip(so, sn)):
        for f in FROZEN_SEG:
            if a.get(f) != b.get(f):
                out.append(('segments[%d].%s' % (i, f), a.get(f), b.get(f)))
    return out


def backup(orig_bytes):
    """備份原檔；既有備份內容不同則中止。回傳備份路徑。"""
    os.makedirs(BACKUP_DIR, exist_ok=True)
    if os.path.exists(BACKUP):
        cur = io.open(BACKUP, 'rb').read()
        if cur != orig_bytes:
            raise SystemExit(
                'ERROR：備份檔已存在且與現行 定稿/yeshu.jsonl 不同，'
                '不覆蓋（避免蓋掉另一狀態的備份）：%s' % BACKUP)
        print('備份已存在且內容相同，沿用：%s' % BACKUP)
        return BACKUP
    with io.open(BACKUP, 'wb') as f:
        f.write(orig_bytes)
    print('已備份：%s（%d bytes）' % (BACKUP, len(orig_bytes)))
    return BACKUP


def verify_completed(orig_text, new_text, idx):
    """逐列比對備份與新檔：只允許第 idx 列不同，其他列 byte 完全相同。"""
    old_lines = orig_text.split('\n')
    new_lines = new_text.split('\n')
    if len(old_lines) != len(new_lines):
        raise SystemExit('ERROR：列數改變 %d → %d' % (len(old_lines), len(new_lines)))
    diff = [i for i in range(len(old_lines)) if old_lines[i] != new_lines[i]]
    if diff != [idx]:
        raise SystemExit('ERROR：差異列非預期：%r（預期只有第 %d 列）' % (diff, idx))
    # 明確核對 0015／0017 兩列（前後鄰居）完整不變
    for k in ('03b_卷一之三_0015', '03b_卷一之三_0017'):
        pos = [i for i, ln in enumerate(old_lines)
               if ln.strip() and ('"key": "%s"' % k) in ln]
        if len(pos) != 1:
            raise SystemExit('ERROR：找不到 %s 列' % k)
        i = pos[0]
        if old_lines[i] != new_lines[i]:
            raise SystemExit('ERROR：%s 被改動' % k)
        print('確認未動：%s（第 %d 列，byte 相同）' % (k, i + 1))
    print('逐列比對：全部 %d 列中僅第 %d 列變動，其餘 byte 相同'
          % (len(old_lines), idx + 1))


def show_change(old, new):
    print('\n── 變更內容 ──')
    print('label      ：%r → %r' % (old.get('label'), new.get('label')))
    for i, sg in enumerate(new.get('segments') or []):
        print('segments[%d].label：%r → %r'
              % (i, (old.get('segments') or [{}])[i].get('label'), sg.get('label')))
    ot = old.get('translation') or ''
    nt = new.get('translation') or ''
    print('translation 舊開頭：%r' % ot[:26])
    print('translation 新開頭：%r' % nt[:26])
    print('translation 長度：%d → %d（少 %d 字元，其餘逐字相同：%s）'
          % (len(ot), len(nt), len(ot) - len(nt),
             ot.endswith(nt) if len(nt) < len(ot) else 'n/a'))
    for i, sg in enumerate(new.get('segments') or []):
        ot, nt = ((old.get('segments') or [{}])[i].get('translation') or '',
                  sg.get('translation') or '')
        print('segments[%d].translation 長度：%d → %d（少 %d，其餘逐字相同：%s）'
              % (i, len(ot), len(nt), len(ot) - len(nt),
                 ot.endswith(nt) if len(nt) < len(ot) else 'n/a'))
    print('source／display_source／raw_start／raw_end：不變')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--check', action='store_true', help='只檢查目前狀態（不寫檔）')
    ap.add_argument('--dry-run', action='store_true', help='只印修改（不備份、不寫檔）')
    args = ap.parse_args()

    text, lines = load_lines(JSONL)
    idx = find_key_line(lines)
    old_line = lines[idx]
    old = json.loads(old_line)

    state = check_state(old)
    print('目標列：第 %d 列 key=%s；目前狀態：%s'
          % (idx + 1, KEY, '已修正' if state == 'done' else '待修正'))
    if state == 'done':
        print('無需修改。')
        return 0
    if args.check:
        print('（--check：待修正，未寫檔）')
        return 0

    new, summary = build_new(old)
    mism = frozen_mismatch(old, new)
    if mism:
        raise SystemExit('ERROR：凍結欄位被改動：%r' % mism)
    show_change(old, new)

    new_line = json.dumps(new, ensure_ascii=False)
    new_lines = list(lines)
    new_lines[idx] = new_line
    new_text = '\n'.join(new_lines)

    if args.dry_run:
        print('\n（--dry-run：不備份、不寫檔）')
        return 0

    orig_bytes = io.open(JSONL, 'rb').read()
    backup(orig_bytes)

    tmp = JSONL + '.tmp'
    with io.open(tmp, 'w', encoding='utf-8', newline='') as f:
        f.write(new_text)
    os.replace(tmp, JSONL)
    print('已寫入：%s' % JSONL)

    # 自我驗證：以備份為基準逐列比對
    back_text = io.open(BACKUP, encoding='utf-8').read()
    final_text = io.open(JSONL, encoding='utf-8').read()
    verify_completed(back_text, final_text, idx)
    # 再驗：新列狀態合法、無【記文】殘留
    final_obj = json.loads(final_text.split('\n')[idx])
    if check_state(final_obj) != 'done':
        raise SystemExit('ERROR：寫入後狀態仍非 done')
    print('驗證通過：狀態 done，已無【記文】前綴。')
    return 0


if __name__ == '__main__':
    sys.exit(main())
