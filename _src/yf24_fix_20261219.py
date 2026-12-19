# -*- coding: utf-8 -*-
"""yf24：定稿結構收尾——segments 與 row.source 不一致（戒疏 108 列重複、業疏 1 列異文、86 列空 segments）、
戒疏卷首 0015/0016 座標重疊 2 字。"""
import io
import json
import os
import re
import shutil

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HAN = re.compile(r'[\u4e00-\u9fff]')


def han(s):
    return ''.join(HAN.findall(s or ''))


def load(p):
    with io.open(p, encoding='utf-8') as f:
        return [json.loads(x) for x in f if x.strip()]


def dump(p, rows):
    with io.open(p, 'w', encoding='utf-8', newline='\n') as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + '\n')


def strip_han_prefix(s, k):
    """刪去字串前 k 個漢字（含其前後非漢字字元），保留第 k 個漢字起。"""
    if k <= 0:
        return s
    n = 0
    for i, ch in enumerate(s):
        if HAN.match(ch):
            if n == k:
                return s[i:]
            n += 1
    return ''


def main():
    for book in ('yeshu', 'jieshu'):
        p = os.path.join(B, '定稿', book + '.jsonl')
        bk = os.path.join(B, '定稿', '_舊_%s_before_yf24_20261219.jsonl' % book)
        if not os.path.exists(bk):
            shutil.copy2(p, bk)
    # ── 戒疏：segments 去重 + 0015 overlap ──
    pj = os.path.join(B, '定稿', 'jieshu.jsonl')
    rows = load(pj)
    nfix = 0
    for r in rows:
        segs = r['segments']
        if not segs:
            continue
        s = ''.join(x.get('source', '') for x in segs)
        if han(s) == han(r['source']):
            continue
        R = han(r['source'])
        pos = 0
        for i, seg in enumerate(segs):
            hs = han(seg.get('source', ''))
            if R.startswith(hs, pos):
                pos += len(hs)
                continue
            k = None
            for kk in range(1, len(hs) + 1):
                if R.startswith(hs[kk:], pos):
                    k = kk
                    break
            assert k is not None, (r['key'], i)
            seg['source'] = strip_han_prefix(seg['source'], k)
            if seg.get('display_source'):
                seg['display_source'] = strip_han_prefix(seg['display_source'], k)
            # 譯文：若以某前段譯文（strip）為前綴，刪去重複
            tr = seg.get('translation', '')
            for j in range(i - 1, -1, -1):
                prev = (segs[j].get('translation') or '').strip()
                if prev and tr.strip().startswith(prev):
                    rest = tr.strip()[len(prev):].lstrip()
                    seg['translation'] = rest
                    break
            pos += len(hs) - k
        assert pos == len(R), (r['key'], pos, len(R))
        r['source'] = ''.join(x.get('source', '') for x in segs)
        r['display_source'] = ''.join(x.get('display_source', x.get('source', '')) for x in segs)
        r['translation'] = ''.join(x.get('translation', '') for x in segs)
        nfix += 1
    print('jieshu segdedupe', nfix)

    # 0015 overlap：raw_end 1921→1919，source 去尾「目錄」
    for r in rows:
        if r['key'] == '00_卷首_0015':
            assert r['raw_start'] == 1906 and r['raw_end'] == 1921
            r['raw_end'] = 1919
            for k in ('source', 'display_source'):
                assert r[k].endswith('行宗記目錄'), r[k]
                r[k] = r[k][:-2]
            r['segments'][0].setdefault('display_source', r['source'])
            s0 = r['segments'][0]
            s0['source'] = s0['source'][:-2]
            if s0.get('display_source'):
                s0['display_source'] = s0['display_source'][:-2]
            print('0015 fixed:', r['source'], r['raw_start'], r['raw_end'])
    dump(pj, rows)

    # ── 業疏：04b_0008 異文 + 空 segments 補齊 ──
    py = os.path.join(B, '定稿', 'yeshu.jsonl')
    rows = load(py)
    nseg = 0
    for r in rows:
        if r['key'] == '04b_卷一之四_0008':
            s0 = r['segments'][0]
            assert '摩得勒伽論' in s0['source']
            s0['source'] = s0['source'].replace('摩得勒伽論', '摩德勒伽論')
            if '摩得勒伽論' in s0.get('display_source', ''):
                s0['display_source'] = s0['display_source'].replace('摩得勒伽論', '摩德勒伽論')
            r['source'] = ''.join(x.get('source', '') for x in r['segments'])
            r['display_source'] = ''.join(x.get('display_source', x.get('source', '')) for x in r['segments'])
            print('04b_0008 fixed')
        if not r['segments']:
            r['segments'] = [{
                'label': r.get('label') or '疏文',
                'source': r.get('source', ''),
                'translation': r.get('translation', ''),
                'display_source': r.get('display_source', r.get('source', '')),
            }]
            nseg += 1
    print('yeshu empty-seg filled', nseg)
    dump(py, rows)

    # 驗證
    for book in ('yeshu', 'jieshu'):
        rows = load(os.path.join(B, '定稿', book + '.jsonl'))
        base = han(io.open(os.path.join(B, 'TXT_句讀校定', book + '.txt'), encoding='utf-8').read())
        for r in rows:
            assert han(r['source']) == base[r['raw_start']:r['raw_end']], (r['key'],)
            assert han(''.join(x.get('source', '') for x in r['segments'])) == han(r['source']), (book, r['key'])
        for i in range(1, len(rows)):
            assert rows[i]['raw_start'] >= rows[i - 1]['raw_end'], (rows[i]['key'],)
        print(book, 'ok', len(rows))


if __name__ == '__main__':
    main()
