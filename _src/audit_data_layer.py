# -*- coding: utf-8 -*-
"""全書資料層通用稽核（唯讀，零單科常數）：以不變量掃所有書的極簡樹與定稿正文，
統計各類待裁定／待處理數量，回答「除了已點名的，還有多少沒被查到」。

用法：python -X utf8 _src/audit_data_layer.py
"""
import collections
import io
import json
import os
import re

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DING = os.path.join(B, '定稿')
DOCS = os.path.join(B, 'docs')
BOOKS = ('yichao', 'nicao', 'xingshichao', 'yeshu', 'jieshu', 'beilan', 't1895')
CN = '一二三四'


def load(p):
    with io.open(p, encoding='utf-8') as f:
        return json.load(f)


def rows(book):
    return [json.loads(l) for l in io.open(os.path.join(DING, book + '.jsonl'), encoding='utf-8')]


def walk(ns):
    for n in ns:
        yield n
        yield from walk(n.get('c', ()))


def major_vol(v):
    m = re.match(r'^卷([1-4一二三四])', v or '')
    if not m:
        return ''
    c = m.group(1)
    return '卷' + (CN[int(c) - 1] if c.isdigit() else c)


def main():
    pvm = load(os.path.join(DOCS, 'pian_volume_map.json'))
    tot = collections.Counter()
    for book in BOOKS:
        fp = os.path.join(DING, book + '_kepan_tree.json')
        if not os.path.exists(fp):
            continue
        tree = load(fp)
        roots = tree['roots']
        nodes = list(walk(roots))
        stem_vol = {e['stem']: major_vol((e.get('vols') or [''])[0])
                    for e in pvm.get(book, [])}
        vol_of_root = {r['id']: '卷' + CN[int(r['id'][1:]) - 1]
                       for r in roots if re.match(r'^[yj]\d+$', r['id'])}

        c = collections.Counter()
        c['nodes'] = len(nodes)
        c['roots'] = len(roots)
        c['no_at'] = sum(1 for n in nodes if not n.get('at'))
        c['split'] = sum(1 for n in nodes if n.get('split'))
        c['unsure'] = sum(1 for n in nodes if n.get('unsure'))
        c['note'] = sum(1 for n in nodes if n.get('note'))
        c['tail_circle'] = sum(1 for n in nodes if n['t'].rstrip().endswith('○'))
        c['bracket_N'] = sum(1 for n in nodes
                             if re.search(r'[（(][一二三四五六七八九十廿卅\d]+[）)]\s*$', n['t']))

        # 同 at 兄弟 >=3
        def sib_check(ns):
            g = collections.Counter(n.get('at') for n in ns if n.get('at'))
            c['sib_stack_ge3'] += sum(1 for v in g.values() if v >= 3)
            for n in ns:
                sib_check(n.get('c', ()))
        sib_check(roots)

        # 跨卷子樹（最大）
        if vol_of_root:
            cross = []
            for root in roots:
                rv = vol_of_root.get(root['id'])
                if not rv:
                    continue
                for nd in walk(root.get('c', ())):
                    stems = {n.get('at', '').split('#')[0] for n in walk([nd])
                             if '#' in (n.get('at') or '')}
                    vols = {stem_vol[s] for s in stems if stem_vol.get(s)}
                    if len(vols) == 1 and next(iter(vols)) != rv:
                        cross.append((id(nd), nd, next(iter(vols))))
            desc = set()
            for _i, nd, _v in cross:
                for x in walk(nd.get('c', ())):
                    desc.add(id(x))
            c['crossvol_max'] = sum(1 for i, nd, _v in cross if i not in desc)

        # 根無 at 或只落在首頁（可能誤塞卷首／同源頁面）
        first_stem = (pvm.get(book) or [{}])[0].get('stem')
        for r in roots:
            ats = [n.get('at', '').split('#')[0] for n in walk([r]) if '#' in (n.get('at') or '')]
            if not ats:
                c['root_no_at'] += 1
            elif set(ats) == {first_stem} and r['id'] != roots[0]['id']:
                c['root_only_first_stem'] += 1

        # 定稿正文層：按語段、句讀／底本漢字序列不一致
        rs = rows(book)
        c['ding_rows'] = len(rs)
        for r in rs:
            for si, s in enumerate(r.get('segments') or (), 1):
                src = s.get('source') or ''
                if re.search(r'[（(〔]按[：:]', src):
                    c['seg_with_note'] += 1
                han_src = ''.join(re.findall(r'[\u4e00-\u9fff]', src))
                han_dsp = ''.join(re.findall(r'[\u4e00-\u9fff]', s.get('display_source') or ''))
                if han_src != han_dsp:
                    c['display_source_diff'] += 1

        print('%-12s %s' % (book, dict(c)))
        for k, v in c.items():
            tot[k] += v
    print('TOTAL        %s' % dict(tot))


if __name__ == '__main__':
    main()
