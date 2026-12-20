# -*- coding: utf-8 -*-
"""yf18：修正 yf17 新列 key 後綴、補列業疏最後 41 處底本重出/科判 gap。"""
import io
import json
import os
import re

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PY = os.path.join(B, '定稿', 'yeshu.jsonl')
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


def slice_txt(s, a, b):
    out = []
    n = 0
    started = False
    for ch in s:
        if HAN.match(ch):
            if a <= n < b:
                out.append(ch)
                started = True
            n += 1
            if n >= b and started:
                break
        else:
            if started and n < b:
                out.append(ch)
    return ''.join(out).strip()


TR = {
    8089: ('疏文', '前文所述。'),
    8112: ('卷題', '始從〈集法〉至〈緣成篇〉。'),
    9308: ('疏文', '首先解釋名稱。'),
    15484: ('疏文', '這是說羯磨一分；不稱「忍」者，默然等即是問聽不足。'),
    17288: ('疏文', '所說僧體者。'),
    24778: ('疏文', '條目之事容易明白。'),
    52361: ('疏文', '四句。'),
    52729: ('記文', '昔日記文妄解，學者應知。'),
    57550: ('記文', '昔日說「與、受、說」三者，是不對的。'),
    71919: ('記文', '昔日約所發無作來解釋的，是不對的。'),
    74685: ('疏文', '第一、法是……'),
    75900: ('記文', '合起來應有人、事、處四句，今只說三句，不知所以。'),
    78620: ('記文', '昔日說「使眾同知」屬於有心領納者，是不對的。'),
    81372: ('卷題', '〈諸界結解篇〉第二。'),
    81386: ('卷題', '〈諸界結解篇〉。'),
    89826: ('疏文', '有、無者。'),
    94381: ('記文', '以上二種只說明互結，反解可知。'),
    102753: ('記文', '講說者只說古師三小界，建立的相狀濫矣。'),
    132637: ('記文', '以上三十五句，每句一種；有說三十六種的，是不對的。'),
    156763: ('記文', '舊說十受中除去三語、八敬，是不對的。'),
    163404: ('疏文', '佛說：我所說的聖道能出世間，若有人說此道不能盡苦，我也沒有絲毫畏懼。'),
    178739: ('疏文', '其次、諍名之中。'),
    184414: ('記文', '說人的性情若如此，就不必再教了。'),
    190563: ('記文', '膝下，指孩幼之時；等到年長，便日益尊敬，能致敬於父母。'),
    195605: ('疏文', '第一門。'),
    197816: ('疏文', '第一門之中。'),
    198366: ('疏文', '第二、陳述體狀。'),
    200461: ('疏文', '攝三種無為：虛空、擇滅、非擇滅。'),
    206525: ('疏文', '第三、列出異執。'),
    215783: ('記文', '或者舊業即輪王十善，即《涅槃》所謂舊醫、舊戒之例。'),
    220345: ('疏文', '最初一段。'),
    256631: ('記文', '舊說「受前受後」者，是不對的。'),
    261833: ('記文', '世間說是為尼師而制；又不識「揲」字，所以稱之為「壇」，錯了。'),
    270955: ('卷題', '〈諸說戒法篇〉第五。'),
    280751: ('記文', '近來閏四月，僧錄司曉告令於閏四月十六結夏，荒謬啊！'),
    283228: ('疏文', '首先標示緣起。'),
    287732: ('疏文', '二界可以明白。'),
    297950: ('卷題', '〈諸眾自恣法篇〉第七。'),
    302733: ('卷題', '〈諸分衣法篇〉第八。'),
    308583: ('疏文', '最初一段。'),
    326420: ('卷題', '〈雜法住持篇〉第十。'),
}


def main():
    rows = load(PY)
    base = io.open(os.path.join(B, 'TXT_句讀校定', 'yeshu.txt'), encoding='utf-8').read()
    bh = han(base)
    rows.sort(key=lambda r: r['raw_start'])

    # 1) 修正 key 後綴
    for r in rows:
        if '-g' in r['key']:
            m = re.match(r'^(.*?)-g\d+(?:-g\d+)*$', r['key'])
            r['key'] = m.group(1) + '-g%d' % r['raw_start']
    # 去重檢查
    ks = [r['key'] for r in rows]
    assert len(ks) == len(set(ks)), [k for k in ks if ks.count(k) > 1][:5]

    # 2) 補最後 41 處
    cov = [False] * len(bh)
    for r in rows:
        for i in range(r['raw_start'], r['raw_end']):
            cov[i] = True
    gaps = []
    i = 0
    while i < len(bh):
        if not cov[i]:
            j = i
            while j < len(bh) and not cov[j]:
                j += 1
            gaps.append((i, j))
            i = j
        else:
            i += 1
    added = 0
    for a, b in gaps:
        if a not in TR:
            continue
        label, tr = TR[a]
        src = slice_txt(base, a, b)
        assert han(src) == bh[a:b], (a, b, han(src), bh[a:b])
        prev = [r for r in rows if r['raw_end'] <= a and '-g' not in r['key']]
        ref = prev[-1]
        key = ref['key'] + '-g%d' % a
        r = {
            'book': '業疏', 'book_id': 'yeshu', 'key': key, 'label': label,
            'source': src, 'translation': tr, 'revised': False,
            'segments': [{'label': label, 'source': src, 'translation': tr,
                          'display_source': src}],
            'raw_start': a, 'raw_end': b, 'vol': ref['vol'], 'chunk': ref['chunk'],
            'display_source': src,
        }
        rows.append(r)
        added += 1
    rows.sort(key=lambda r: r['raw_start'])
    for r in rows:
        assert han(r['source']) == bh[r['raw_start']:r['raw_end']], (r['key'], r['raw_start'], r['raw_end'])
    assert all(rows[i]['raw_start'] <= rows[i + 1]['raw_start'] for i in range(len(rows) - 1))
    dump(PY, rows)
    print('added', added, 'rows', len(rows))
    # 剩餘 gap
    cov = [False] * len(bh)
    for r in rows:
        for i in range(r['raw_start'], r['raw_end']):
            cov[i] = True
    left = []
    i = 0
    while i < len(bh):
        if not cov[i]:
            j = i
            while j < len(bh) and not cov[j]:
                j += 1
            left.append((i, j, bh[i:j]))
            i = j
        else:
            i += 1
    print('left gaps', len(left), 'chars', sum(b - a for a, b, _ in left))
    for x in left[:20]:
        print(' ', x)


if __name__ == '__main__':
    main()
