# -*- coding: utf-8 -*-
"""清掉定稿 JSONL 內殘留的 markdown 粗體記號 `**`（只刪星號，不改任何文字）。

範圍：定稿/zhichi_cbeta.jsonl、定稿/zhichi.jsonl、定稿/xingshichao.jsonl
（遞迴掃所有字串值，含 segments 內的 source/translation/display_source）。

用法：
  python -X utf8 _src/clean_md_stars.py          # 只報告
  python -X utf8 _src/clean_md_stars.py --apply  # 寫回
"""
import argparse
import io
import json
import os

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FILES = ['定稿/zhichi_cbeta.jsonl', '定稿/zhichi.jsonl', '定稿/xingshichao.jsonl']


def load(p):
    return [json.loads(l) for l in io.open(p, encoding='utf-8') if l.strip()]


def dump(rows, p):
    with io.open(p, 'w', encoding='utf-8', newline='\n') as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + '\n')


def clean_tree(o):
    """回傳 (新結構, 刪掉星號數)；只動字串值。"""
    if isinstance(o, str):
        n = o.count('**')
        return (o.replace('**', ''), n) if n else (o, 0)
    if isinstance(o, dict):
        out, n = {}, 0
        for k, v in o.items():
            out[k], m = clean_tree(v)
            n += m
        return out, n
    if isinstance(o, list):
        out, n = [], 0
        for v in o:
            c, m = clean_tree(v)
            out.append(c)
            n += m
        return out, n
    return o, 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--apply', action='store_true')
    args = ap.parse_args()
    for rel in FILES:
        p = os.path.join(B, rel)
        rows = load(p)
        before = 0
        for r in rows:
            before += clean_tree(r)[1]
        n_rows = sum(1 for r in rows if '**' in json.dumps(r, ensure_ascii=False))
        cleaned = []
        after = 0
        for r in rows:
            c, n = clean_tree(r)
            cleaned.append(c)
            after += n
        # after 是「清掉幾個」，真正剩餘數要再掃
        left = sum(1 for r in cleaned if '**' in json.dumps(r, ensure_ascii=False))
        print('%-28s rows %d｜含** row %d｜** 共 %d 個｜剩餘 row %d'
              % (rel, len(rows), n_rows, before, left))
        if left:
            raise SystemExit('%s 仍有 ** 殘留' % rel)
        if args.apply and before:
            dump(cleaned, p)
            print('    WROTE', p)


if __name__ == '__main__':
    main()
