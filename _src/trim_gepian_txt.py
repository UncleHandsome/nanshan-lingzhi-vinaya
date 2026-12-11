# -*- coding: utf-8 -*-
"""各篇txt 回覆套用後：刪除／精簡已回覆的 txt 檔（先備份），剩餘檔重新連續編號。

規則（沿用 xf/xf2/xff/xf3/xf4 慣例）：
- 回覆代號全部涵蓋的檔案 → 整檔備份後刪除。
- 只有部分代號有回覆的檔案 → 只移除「已回覆」的區塊，保留未回覆段落待審。
- 未回覆的檔案 → 原樣保留。
- 剩餘檔依原全域序號重新命名為 `<label>_001…`（章節名保留）。
- 若同層有 README.md，更新 `<label>` 的刪檔紀錄與檔數列。

用法：
  python -X utf8 _src/trim_gepian_txt.py --reply 各篇txt_合併_20261203/xf5.txt
  python -X utf8 _src/trim_gepian_txt.py --reply ... --apply
  # 其他書：--txt-dir 各篇txt_合併_20261203/戒疏 --label 戒疏 --book jieshu
"""
import argparse
import datetime
import hashlib
import importlib.util
import io
import json
import os
import re
import shutil
import sys

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APPLY_MOD = os.path.join(B, '_src', 'apply_gepian_reply.py')
HDR_RE = re.compile(r'(?m)^##\s+(\S+)\s*$')
NAME_RE = re.compile(r'^(.+?)_(\d{3})_(.+)\.txt$')


def _load_apply_module():
    spec = importlib.util.spec_from_file_location('agr', APPLY_MOD)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def sha256(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def read_codes(path):
    t = io.open(path, encoding='utf-8').read()
    return [m.group(1) for m in HDR_RE.finditer(t) if m.group(1) != '代號']


def reply_codes(reply_path, books):
    """用 apply_gepian_reply 的解析器（含補標頭）取得回覆代號集合。"""
    mod = _load_apply_module()
    rowmap = {}
    for b in books:
        for line in io.open(mod.PATHS[b], encoding='utf-8'):
            r = json.loads(line)
            rowmap[str(r['key'])] = (b, r)
    blocks, _added = mod.parse_blocks(os.path.abspath(reply_path), rowmap)
    return {x['code'] for x in blocks}


def run(reply_path, txt_dir=None, label='合編', book='hebian', tag=None,
        backup_name=None, readme=None, apply=False, quiet=False):
    reply_path = os.path.abspath(reply_path)
    tag = tag or os.path.splitext(os.path.basename(reply_path))[0]
    stamp = datetime.datetime.now().strftime('%Y%m%d')
    txt_dir = txt_dir or os.path.join(B, '各篇txt_合併_20261203', '合編')
    txt_dir = os.path.abspath(txt_dir)
    if not os.path.isdir(txt_dir):
        raise SystemExit('找不到 txt 目錄：%s' % txt_dir)
    readme = readme or os.path.join(os.path.dirname(txt_dir), 'README.md')
    bk = os.path.join(B, backup_name or '_備份_%stxt_%s_%s' % (label, tag, stamp))

    mod = _load_apply_module()
    books = mod.BOOKSETS.get(book)
    if not books:
        raise SystemExit('未知 --book：%s' % book)
    rset = reply_codes(reply_path, books)
    files = sorted(os.listdir(txt_dir))
    bad = [f for f in files if not NAME_RE.match(f)]
    if bad:
        raise SystemExit('不合命名規則：%s' % bad)
    files = [f for f in files if f.endswith('.txt')]

    full, partial, none = [], [], []
    for f in files:
        codes = read_codes(os.path.join(txt_dir, f))
        hit = [c for c in codes if c in rset]
        if hit and len(hit) == len(codes):
            full.append((f, codes, hit))
        elif hit:
            partial.append((f, codes, hit))
        else:
            none.append(f)
    allcodes = set(c for f in files for c in read_codes(os.path.join(txt_dir, f)))
    uncovered = sorted(rset - allcodes)
    print('=== trim：%s（%s）===' % (label, os.path.relpath(txt_dir, B)))
    print('回覆代號 %d；txt 共 %d 檔 → 全回覆 %d 檔、部分回覆 %d 檔、未回覆 %d 檔'
          % (len(rset), len(files), len(full), len(partial), len(none)))
    if uncovered:
        print('  注意：回覆代號不在任何 txt 檔：%s' % uncovered[:20])
    for f, codes, hit in partial:
        miss = [c for c in codes if c not in rset]
        print('  部分回覆 %s：%d 段中已回覆 %d（%s），保留 %d 段'
              % (f, len(codes), len(hit), ','.join(hit[:6]), len(miss)))

    kept = list(none) + [f for f, _c, _h in partial]
    kept.sort(key=lambda f: int(NAME_RE.match(f).group(2)))
    plan = []
    for i, f in enumerate(kept, 1):
        m = NAME_RE.match(f)
        plan.append((f, '%s_%03d_%s.txt' % (m.group(1), i, m.group(3))))
    changed = [(a, b) for a, b in plan if a != b]
    print('保留重新編號 %d 檔（需改名 %d）' % (len(plan), len(changed)))
    if not full and not partial:
        print('無可刪除／精簡的檔案（回覆代號皆不在現有 txt），不動檔')
        return dict(ok=True, total=len(files), full=0, partial=0,
                    none=len(none), kept=len(kept), backup=None)
    if not apply:
        print('（dry-run，未動檔）')
        return dict(ok=True, total=len(files), full=len(full), partial=len(partial),
                    none=len(none), kept=len(kept), backup=bk)

    os.makedirs(bk, exist_ok=True)
    meta = []
    for f, codes, hit in full:
        src = os.path.join(txt_dir, f)
        dst = os.path.join(bk, f)
        shutil.copy2(src, dst)
        size, h = os.path.getsize(src), sha256(src)
        assert os.path.getsize(dst) == size and sha256(dst) == h
        meta.append(dict(file=f, mode='deleted', codes=codes, size=size, sha256=h))
    for f, codes, hit in partial:
        src = os.path.join(txt_dir, f)
        dst = os.path.join(bk, f)
        shutil.copy2(src, dst)
        meta.append(dict(file=f, mode='trimmed', codes=codes, replied=hit,
                         size=os.path.getsize(src), sha256=sha256(src)))
        t = io.open(src, encoding='utf-8').read()
        ms = [m for m in HDR_RE.finditer(t) if m.group(1) != '代號']
        pre = t[:ms[0].start()] if ms else t
        out = [pre.rstrip('\n')]
        for i, m in enumerate(ms):
            code = m.group(1)
            end = ms[i + 1].start() if i + 1 < len(ms) else len(t)
            if code in rset:
                continue
            out.append(t[m.start():end].rstrip('\n'))
        io.open(src, 'w', encoding='utf-8', newline='\n').write('\n\n'.join(out) + '\n')
        left = read_codes(src)
        assert left == [c for c in codes if c not in rset], (f, left)
        print('  已精簡 %s → 留 %d 段' % (f, len(left)))
    json.dump(meta, io.open(os.path.join(bk, '_備份清單.json'), 'w',
                            encoding='utf-8', newline='\n'), ensure_ascii=False, indent=1)
    print('已備份 %d 檔（刪除 %d、精簡 %d）→ %s'
          % (len(meta), len(full), len(partial), os.path.relpath(bk, B)))

    for f, _c, _h in full:
        os.remove(os.path.join(txt_dir, f))
    tmpnames = []
    for a, b in plan:
        tmp = os.path.join(txt_dir, '__ren_tmp_' + a)
        os.rename(os.path.join(txt_dir, a), tmp)
        tmpnames.append((tmp, b))
    for tmp, b in tmpnames:
        os.rename(tmp, os.path.join(txt_dir, b))
    now = sorted(f for f in os.listdir(txt_dir) if f.endswith('.txt'))
    nums = [int(NAME_RE.match(f).group(2)) for f in now]
    assert nums == list(range(1, len(now) + 1)), nums[:10]
    print('完成：%s 剩 %d 檔（%s … %s）' % (label, len(now), now[0], now[-1]))

    # README（可選）
    if os.path.exists(readme):
        s = io.open(readme, encoding='utf-8').read()
        note = ('；%s.txt 回覆對應的 %d 檔已刪除%s（%s，先備份於 `%s/`），保留 %d 檔（重新連續編號）。'
                % (tag, len(full),
                   ('、%d 檔部分回覆已精簡' % len(partial)) if partial else '',
                   datetime.date.today().isoformat(), os.path.basename(bk), len(now)))
        bullet_re = re.compile(r'(?m)^- %s：.*$' % re.escape(label))
        if bullet_re.search(s):
            s = bullet_re.sub(lambda m: m.group(0).rstrip('。') + note, s, count=1)
        else:
            s = s.rstrip('\n') + '\n- %s：%s' % (label, note.lstrip('；'))
        row_re = re.compile(r'\| %s \| \d+ \| [^|]*\|' % re.escape(label))
        if row_re.search(s):
            s = row_re.sub('| %s | %d | （%s 回覆過的已刪） |' % (label, len(now), tag), s, count=1)
        io.open(readme, 'w', encoding='utf-8', newline='\n').write(s)
        print('README 已更新：%s' % os.path.relpath(readme, B))
    return dict(ok=True, total=len(files), full=len(full), partial=len(partial),
                none=len(none), kept=len(now), backup=bk)


def main(argv=None):
    ap = argparse.ArgumentParser(description='各篇txt：刪除已回覆檔案並重新編號')
    ap.add_argument('--reply', required=True)
    ap.add_argument('--txt-dir', default=os.path.join(B, '各篇txt_合併_20261203', '合編'))
    ap.add_argument('--label', default='合編')
    ap.add_argument('--book', default='hebian')
    ap.add_argument('--tag', default=None)
    ap.add_argument('--backup-name', default=None)
    ap.add_argument('--readme', default=None)
    ap.add_argument('--apply', action='store_true')
    args = ap.parse_args(argv)
    res = run(args.reply, txt_dir=args.txt_dir, label=args.label, book=args.book,
              tag=args.tag, backup_name=args.backup_name, readme=args.readme,
              apply=args.apply)
    return 0 if res.get('ok') else 1


if __name__ == '__main__':
    sys.exit(main())
