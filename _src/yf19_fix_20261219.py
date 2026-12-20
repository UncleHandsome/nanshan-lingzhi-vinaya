# -*- coding: utf-8 -*-
"""yf19：戒疏補列 57 處真漏列（卷首標題、目錄條目、卷題、律文/註/疏欄目碎片、校註重文）。"""
import io
import json
import os
import re

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PJ = os.path.join(B, '定稿', 'jieshu.jsonl')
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


CN = {'一': 1, '二': 2, '三': 3, '四': 4, '五': 5, '六': 6, '七': 7, '八': 8, '九': 9, '十': 10,
      '百': 100}


def cn2int(s):
    if s == '百':
        return 100
    total = 0
    cur = 0
    for ch in s:
        if ch == '十':
            cur = (cur or 1) * 10
            total += cur
            cur = 0
        elif ch == '百':
            cur = (cur or 1) * 100
            total += cur
            cur = 0
        else:
            cur = CN[ch]
    return total + cur


def int2cn(n):
    digits = '一二三四五六七八九'
    if n == 100:
        return '百'
    if n < 10:
        return digits[n - 1]
    if n == 10:
        return '十'
    if n < 20:
        return '十' + digits[n - 11]
    if n % 10 == 0:
        return digits[n // 10 - 1] + '十'
    return digits[n // 10 - 1] + '十' + digits[n % 10 - 1]


def gen_list(src, prefix, extra=''):
    """把「一X戒二Y戒…」整理成「一、X戒；二、Y戒；…」。"""
    body = src
    items = re.findall(r'([一二三四五六七八九十百]+)([^一二三四五六七八九十百]*?戒)', body)
    out = []
    for num, name in items:
        out.append('%s、%s' % (int2cn(cn2int(num)), name))
    return prefix + '：' + '；'.join(out) + '。' + extra


TR = {
    0: ('疏文', '《四分律含注戒本疏》。'),
    2329: ('序文', '《四分律含註戒本疏行宗記》目錄條目。'),
    2673: ('序文', None),
    3343: ('序文', None),
    4860: ('卷題', '《四分律含注戒本疏行宗記》卷一上之一。'),
    29124: ('卷題', '《四分律含注戒本疏行宗記》卷一上之二。'),
    47653: ('疏文', '愚惑想。疏作「除倒去愚」，即慧學。'),
    55253: ('卷題', '《四分律含注戒本疏行宗記》卷一下之一。'),
    67745: ('律文', '律：諸大德！我已說戒經序，今問諸大德：是中清淨不？諸大德！是中清淨，默然故，是事如是持。'),
    74648: ('卷題', '《四分律含注戒本疏行宗記》卷一下之二。'),
    95429: ('卷題', '如是。《四分律含注戒本疏行宗記》卷二上之一。'),
    121384: ('卷題', '《四分律含注戒本疏行宗記》卷二上之二。'),
    123853: ('律文', '律：五、顯是律共比丘。'),
    127304: ('疏文', '三惡道也。疏：十善、十惡各分三品。'),
    130908: ('律文', '律：二、大盜戒。'),
    134471: ('疏文', '疏：其義如上。'),
    136467: ('卷題', '《四分律含注戒本疏行宗記》卷二上之三。'),
    136922: ('疏文', '疏：如今多有私務，帶領人僕食用僧食，明文判犯重，應戒之。'),
    148293: ('律文', '（後二）存始終。律：不共住。'),
    148414: ('卷題', '《四分律含注戒本疏行宗記》卷二下之一。／律：三、大殺戒。'),
    160417: ('律文', '律：是比丘波羅夷。'),
    160962: ('律文', '律：不共住。／律：四、大妄語戒。'),
    170071: ('律文', '律：是比丘波羅夷。'),
    171446: ('卷題', '《四分律含注戒本疏行宗記》卷二下之二。'),
    174081: ('疏文',
             '疏：覆食（即以飯覆羹）、草水（即生草、淨水）二戒。《十誦》：因六群從守園人索令浣衣，彼不與及不浣衣，'
             '乃於淨水中大小便，由壞他物，故落盜中。已上十六戒。'),
    180872: ('律文', '註：愛染汙心。'),
    184467: ('律文', '律：五、媒人戒。'),
    195436: ('疏文', '難無妨。疏：各得一殘。'),
    196464: ('律文', '律：無妨處。註中問：容草車迴轉者。'),
    196644: ('卷題',
             '《四分律含注戒本疏行宗記》卷三上之一　宋代餘杭沙門元照述。／《四分律含注戒本疏》卷第三　'
             '終南山沙門釋道宣撰。'),
    200447: ('律文', '律：若比丘。／疏：第一可知。'),
    205398: ('律文', '註：如上所說。'),
    221406: ('卷題', '可分也。《四分律含注戒本疏行宗記》卷三上之二。'),
    231725: ('律文', '律：露處不定戒。'),
    239540: ('卷題', '《四分律含注戒本疏行宗記》卷三上之三。'),
    248164: ('卷題', '《四分律含注戒本疏行宗記》卷三下之一。'),
    259122: ('卷題', '《四分律含注戒本疏行宗記》卷三下之二。'),
    260502: ('律文', '律：四、取非親尼衣戒。'),
    261424: ('律文', '是。律：尼薩耆波逸提。'),
    266101: ('律文', '僧戒。'),
    280219: ('卷題', '《四分律含注戒本疏行宗記》卷三下之三。／律：二十、販賣戒。'),
    280945: ('律文', '律：尼薩耆波逸提。'),
    282886: ('律文', '律：過者，尼薩耆波逸提。'),
    290409: ('疏文', '疏：有說瓜、菜並是時藥，所以今說豆、穀、藕、果，難道不是時藥嗎？'),
    300912: ('律文', '律：若過畜者，尼薩耆波逸提。'),
    303935: ('律文', '律：三十、迴僧物戒。'),
    324693: ('卷題', '《四分律含注戒本疏行宗記》卷四上之二。'),
    326392: ('律文', '犯墮。律：波逸提。'),
    328581: ('律文', '律：波逸提（底本作「披」）。'),
    341759: ('卷題', '《四分律含注戒本疏行宗記》卷四上之三。'),
    343525: ('律文', '律：沙門施衣時。'),
    356520: ('律文', '是謂時。律：是謂時。'),
    360104: ('卷題', '《四分律含注戒本疏行宗記》卷四下之一。'),
    384198: ('卷題', '《四分律含注戒本疏行宗記》卷四下之二。'),
    387702: ('律文', '律：作如是因緣非餘。'),
    388503: ('律文', '律：若比丘非時。'),
    405219: ('卷題', '《四分律含注戒本疏行宗記》卷四下之三。'),
}


def main():
    rows = load(PJ)
    base = io.open(os.path.join(B, 'TXT_句讀校定', 'jieshu.txt'), encoding='utf-8').read()
    bh = han(base)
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
        if tr is None:
            if a == 2673:
                tr = gen_list(src.replace('十單提法', '', 1), '【條目】九十單提法')
            elif a == 3343:
                tr = gen_list(src.replace('百眾學法', '', 1), '【條目】一百眾學法')
        prev = [r for r in rows if r['raw_end'] <= a]
        ref = prev[-1] if prev else [r for r in rows if r['raw_start'] >= b][0]
        key = ref['key'] + '-g%d' % a
        r = {
            'book': '戒疏', 'book_id': 'jieshu', 'key': key, 'label': label,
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
    ks = [r['key'] for r in rows]
    assert len(ks) == len(set(ks))
    dump(PJ, rows)
    print('added', added, 'rows', len(rows))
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
    for x in left[:10]:
        print(' ', x)


if __name__ == '__main__':
    main()
