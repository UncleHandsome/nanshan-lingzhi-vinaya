# -*- coding: utf-8 -*-
"""把《業疏》卷四之四・諸眾自恣法篇第七 單獨抽出成一個工作資料夾。"""
import io
import json
import os
import shutil

B = '.'
YS = os.path.join(B, '定稿', 'yeshu.jsonl')
XS = os.path.join(B, '定稿', 'xingshichao.jsonl')
OLD = os.path.join(B, '材料', '03_自恣篇_參考')
OUT = os.path.join(B, '材料', '03_業疏_自恣法篇第七')


def load(p):
    return [json.loads(l) for l in io.open(p, encoding='utf-8') if l.strip()]


def find_bounds(rows, start_kw, end_kw):
    s = e = None
    for i, r in enumerate(rows):
        t = r.get('display_source') or r.get('source') or ''
        if s is None and start_kw in t:
            s = i
        elif s is not None and end_kw in t:
            e = i
            break
    return s, e


def dump(rows, path, label_names):
    lines = []
    for r in rows:
        lab = r.get('label') or ''
        if label_names and lab not in label_names:
            continue
        lines += ['### %s（%s）' % (r['key'], lab), '',
                  (r.get('display_source') or r.get('source') or '').strip(), '']
    io.open(path, 'w', encoding='utf-8', newline='\n').write('\n'.join(lines).rstrip() + '\n')
    return len(lines)


def main():
    os.makedirs(OUT, exist_ok=True)
    ys = load(YS)
    s, e = find_bounds(ys, '諸眾自恣法篇第七', '諸分衣法篇第八')
    if s is None:
        raise SystemExit('找不到業疏 自恣法篇第七 起點')
    if e is None:
        e = len(ys)
    part = ys[s:e]
    io.open(os.path.join(OUT, '業疏_自恣篇_rows.jsonl'), 'w', encoding='utf-8',
            newline='\n').write('\n'.join(json.dumps(r, ensure_ascii=False) for r in part) + '\n')
    for fn, labs in (('疏文.txt', ('疏文',)), ('記文.txt', ('記文',)),
                     ('註文.txt', ('註文',)), ('其他_序文等.txt', None)):
        dump(part, os.path.join(OUT, fn), labs)

    # 鈔文：行事鈔 自恣宗要篇第十二
    xs = load(XS)
    s2, e2 = find_bounds(xs, '自恣宗要篇第十二', '篇聚名報篇第十三')
    if s2 is not None:
        part2 = xs[s2:(e2 if e2 else len(xs))]
        io.open(os.path.join(OUT, '鈔文_行事鈔自恣篇.jsonl'), 'w', encoding='utf-8',
                newline='\n').write('\n'.join(json.dumps(r, ensure_ascii=False) for r in part2) + '\n')
        lines = []
        for r in part2:
            lines += ['### 鈔%s' % r['key'], '', (r.get('display_source') or r.get('source') or '').strip(), '']
        io.open(os.path.join(OUT, '鈔文.txt'), 'w', encoding='utf-8',
                newline='\n').write('\n'.join(lines).rstrip() + '\n')

    # 母本、對照表：沿用 03_自恣篇_參考
    for fn in ('母本_隨機羯磨.txt', '00_對照表.md'):
        src = os.path.join(OLD, fn)
        if os.path.isfile(src):
            shutil.copyfile(src, os.path.join(OUT, fn))
    # 其他 test 抽出的檔一併帶過來
    if os.path.isdir(OLD):
        for fn in os.listdir(OLD):
            if fn in ('test.txt', '母本_隨機羯磨.txt', '00_對照表.md'):
                continue
            src = os.path.join(OLD, fn)
            if os.path.isfile(src) and not os.path.exists(os.path.join(OUT, fn)):
                shutil.copyfile(src, os.path.join(OUT, fn))

    print('業疏篇 rows', len(part), '→', OUT)
    for fn in sorted(os.listdir(OUT)):
        p = os.path.join(OUT, fn)
        print('  ', fn, os.path.getsize(p))


if __name__ == '__main__':
    main()
