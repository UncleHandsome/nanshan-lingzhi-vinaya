# -*- coding: utf-8 -*-
"""yf7 检视辅助：python yf7_look.py <book> key1 key2 ... 或 --grep 文本"""
import io
import json
import os
import sys

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = {'yeshu': os.path.join(B, '定稿', 'yeshu.jsonl'), 'jieshu': os.path.join(B, '定稿', 'jieshu.jsonl')}


def load(p):
    with io.open(p, encoding='utf-8') as f:
        return [json.loads(x) for x in f if x.strip()]


def main():
    book = sys.argv[1]
    rows = load(P[book])
    args = sys.argv[2:]
    if args and args[0] == '--grep':
        pat = args[1]
        for r in rows:
            if pat in r['source'] or pat in r['translation'] or pat in r['key']:
                print('##', r['key'], r.get('label'), r['raw_start'], r['raw_end'])
                print('  S:', r['source'][:200].replace('\n', '\\n'))
                print('  T:', r['translation'][:200].replace('\n', '\\n'))
        return
    for k in args:
        rs = [r for r in rows if r['key'] == k]
        if not rs:
            print('!! missing', k)
            continue
        r = rs[0]
        print('=' * 20, r['key'], r.get('label'), r['raw_start'], r['raw_end'], r.get('vol'), r.get('chunk'))
        print('[source]')
        print(r['source'])
        print('[translation]')
        print(r['translation'])
        if r.get('segments'):
            print('[segments]')
            for i, s in enumerate(r['segments']):
                print(f'  seg{i} <{s.get("label")}> len={len(s.get("source",""))}')
                print('    S:', s.get('source', '')[:300].replace('\n', '\\n'))
                print('    T:', s.get('translation', '')[:300].replace('\n', '\\n'))


if __name__ == '__main__':
    main()
