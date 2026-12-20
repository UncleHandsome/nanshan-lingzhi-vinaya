# -*- coding: utf-8 -*-
"""yf15：收尾——底本 unresolved 2 列、譯文引號不配 25 列、譯文錯位 2 列。"""
import io
import json
import os
import re
import shutil

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PY = os.path.join(B, '定稿', 'yeshu.jsonl')
PJ = os.path.join(B, '定稿', 'jieshu.jsonl')
BY = os.path.join(B, '定稿', '_舊_yeshu_before_yf15_20261219.jsonl')
BJ = os.path.join(B, '定稿', '_舊_jieshu_before_yf15_20261219.jsonl')
HAN = re.compile(r'[\u4e00-\u9fff]')
TOUCHED = set()


def han(s):
    return ''.join(HAN.findall(s or ''))


def load(p):
    with io.open(p, encoding='utf-8') as f:
        return [json.loads(x) for x in f if x.strip()]


def dump(p, rows):
    with io.open(p, 'w', encoding='utf-8', newline='\n') as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + '\n')


def resync(r):
    segs = r['segments']
    if segs:
        r['source'] = ''.join(s.get('source', '') for s in segs)
        r['display_source'] = ''.join(s.get('display_source', s.get('source', '')) for s in segs)
        r['translation'] = ''.join(s.get('translation', '') for s in segs)
        r['label'] = segs[0].get('label', r.get('label'))


def get(rows, key):
    for r in rows:
        if r['key'] == key:
            return r
    raise KeyError(key)


def rep(r, old, new, count=1, seg=None):
    TOUCHED.add(r['key'])
    segs = r['segments'] if seg is None else [r['segments'][seg]]
    hit = 0
    for s in segs:
        t = s.get('translation') or ''
        c = t.count(old)
        if c:
            s['translation'] = t.replace(old, new)
            hit += c
    assert hit == count, (r['key'], old[:30], hit, count)


def close_tail(r, seg, n=1):
    TOUCHED.add(r['key'])
    s = r['segments'][seg]
    t = s['translation']
    stripped = t.rstrip()
    tail = t[len(stripped):]
    s['translation'] = stripped + '」' * n + tail


def open_head(r, seg, n=1):
    TOUCHED.add(r['key'])
    s = r['segments'][seg]
    s['translation'] = '「' * n + s['translation']


def main():
    if not os.path.exists(BY):
        shutil.copy2(PY, BY)
    if not os.path.exists(BJ):
        shutil.copy2(PJ, BJ)
    Y = load(PY)
    J = load(PJ)

    # ============ A. 09a_0023：底本開頭 57 字（重複段+已上十六戒）對齊 ============
    r = get(J, '09a_卷二下之二_0023')
    base_han = han(io.open(os.path.join(B, 'TXT_句讀校定', 'jieshu.txt'), encoding='utf-8').read())
    # 切片 174082 起為重複段 52 字＋「已上十六戒」5 字，接「汙家」
    seg_ok = base_han[174082:174297]
    idx = seg_ok.index('汙家')
    r['raw_start'] = 174082 + idx
    # source 末「十二戒」改底本「十六戒」
    for s in r['segments']:
        for f in ('source', 'display_source'):
            if s.get(f):
                s[f] = s[f].replace('已上十二戒', '已上十六戒')
    TOUCHED.add(r['key'])
    rep(r, '（以上共十二戒', '（以上共十六戒')
    rep(r,
        '（按：此「十二戒」當為「十一戒」之訛；下條 09a_0025 記文總計「九十三戒」，正可印證：淫 26＋盜 16＋殺 11＋妄 40＝93。）',
        '（按：底本作「已上十六戒」，與前列所舉不合；依前文實計十一戒（下條 09a_0025 記文總計「九十三戒」可證：淫 26＋盜 16＋殺 11＋妄 40＝93），「十六」、「十二」並訛，當作「十一」。）')

    # ============ B. 16c_0046：依底本重排為 4 段（疏/記/疏/記） ============
    r = get(J, '16c_卷四上之一_0046')
    s0, s1 = r['segments']
    t0 = s0['translation']
    t1 = s1['translation']
    # 現 seg0 譯文三段（\n\n 分隔）：A+B, C；seg1 兩段：D, E
    p = t0.split('\n\n')
    assert len(p) == 2, len(p)
    q = t1.split('\n\n')
    assert len(q) == 2, len(q)
    a_src = '戒本五句：一、人；二、女，除異趣；三、過語；四、有智男子；五、結罪。\n就注解，女人「如上」，即「同宿」中「女未命終」者，不同「婬」「觸」女也。'
    b_src = '戒本，釋女中。注文但云「如上」，恐人濫用，故須簡別。以婬、觸二戒，覺、睡、死、壞，並通犯故。'
    c_src = '所言「說法」者，俱非世中一夜樂說也。謂所說法，除倒去執，所以解中「五陰無我」、「六根無常」也。若汎論世論，雖多無罪。故《僧祇》中：「說五語己，『願速盡苦』者，提；『願安樂住』，無罪。」據此可類知也。'
    d_src = '釋說法中。初簡所說法。「非一夜說」者，如謝尚鎮牛渚，乘月泛舟與袁宏談論達旦，此皆世論，故曰「俱非」。「除倒去執」，即出世之教。「故」下，引證。「願速盡苦犯提」者，證法語也。「願安樂住無罪」者，證世論也。'
    new_src = a_src + b_src + c_src + d_src
    assert han(new_src) == base_han[r['raw_start']:r['raw_end']], '16c han'
    TOUCHED.add(r['key'])
    c_tr = p[1] + '\n\n（按：底本作「說五語己」，「己」當為「已」之形訛。）'
    r['segments'] = [
        {'label': '疏文', 'source': a_src, 'display_source': a_src, 'translation': p[0]},
        {'label': '記文', 'source': b_src, 'display_source': b_src, 'translation': q[0]},
        {'label': '疏文', 'source': c_src, 'display_source': c_src, 'translation': c_tr},
        {'label': '記文', 'source': d_src, 'display_source': d_src, 'translation': q[1]},
    ]

    # ============ C. 業疏譯文引號不配 ============
    # C1. 羯磨文三句結構：稟白、白二、結尾 各缺一個」
    for k in ('08b_卷二之二_0051', '08b_卷二之二_0056', '09a_卷二之三_0044', '業疏-G09'):
        r = get(Y, k)
        rep(r, '稟白到此。', '稟白到此。」', seg=0)
        rep(r, '請發言說明。', '請發言說明。」', seg=0)

    # C2. 12b_0021 十大願（seg2、seg3 尾補」）
    r = get(Y, '12b_卷三之一_0021')
    close_tail(r, 2)
    close_tail(r, 3)

    # C3. 15a_0016 seg0、seg1 尾補」
    r = get(Y, '15a_卷三之四_0016')
    close_tail(r, 0)
    close_tail(r, 1)

    # C4. AA-業疏-G08-1 seg13 尾補」
    r = get(Y, 'AA-業疏-G08-1')
    close_tail(r, 13)

    # C5. 17b_0038 seg0 尾補」
    r = get(Y, '17b_卷三之六_0038')
    close_tail(r, 0)

    # C6. 17b_0040 六法：前五段尾補」
    r = get(Y, '17b_卷三之六_0040')
    rep(r, '（受戒者回答說：『能持守。』）\n\n', '（受戒者回答說：『能持守。』）」\n\n', seg=0)
    rep(r, '（回答說：『能持守。』）\n\n', '（回答說：『能持守。』）」\n\n', count=4, seg=0)

    # C7. 17b_0087 seg0 尾補」
    r = get(Y, '17b_卷三之六_0087')
    close_tail(r, 0)

    # C8. 17b_0088 seg0 開頭補「
    r = get(Y, '17b_卷三之六_0088')
    open_head(r, 0)

    # C9. 17b_0095 seg1：四段「都可以接受。」補」＋尾補」
    r = get(Y, '17b_卷三之六_0095')
    rep(r, '都可以接受。\n\n', '都可以接受。」\n\n', count=4, seg=1)
    rep(r, '一同離去。）', '一同離去。）」', seg=1)

    # C10. 22b_0036 多一個「：）」
    r = get(Y, '22b_卷四之五_0036')
    rep(r, '三類物品：）在捨財', '三類物品：在捨財')

    # ============ D. 戒疏譯文引號不配 ============
    r = get(J, '02a_卷一上之二_0022')
    rep(r, '但隨義理可以推說。\n「化相', '但隨義理可以推說。」\n「化相', seg=1)
    rep(r, '稱之為本。\n「理體', '稱之為本。」\n「理體', seg=1)
    rep(r, '這才是本。\n「一體', '這才是本。」\n「一體', seg=1)

    r = get(J, '04c_卷一下之二_0058')
    close_tail(r, 0)
    close_tail(r, 1)

    r = get(J, '10a_卷三上之一_0017')
    rep(r, '結罪都相同。\n\n「不能', '結罪都相同。」\n\n「不能', seg=0)
    rep(r, '是指三根之想真實。\n\n「所以', '是指三根之想真實。」\n\n「所以', seg=0)

    r = get(J, '10a_卷三上之一_0027')
    for i in (1, 2, 3, 4, 5):
        close_tail(r, i)

    r = get(J, '10c_卷三上之一_0049')
    close_tail(r, 0)
    close_tail(r, 1)

    r = get(J, '21b_卷四下之三_0059')
    close_tail(r, 0)

    r = get(J, '21b_卷四下之三_0060')
    open_head(r, 0)
    open_head(r, 1)

    for k in ('21c_卷四下之三_0047', '21c_卷四下之三_0049', '21c_卷四下之三_0050'):
        r = get(J, k)
        close_tail(r, 0)

    # ============ E. 18a_0006 譯文錯位重切 ============
    r = get(J, '18a_卷四上之三_0006')
    segs = r['segments']
    t0 = segs[0]['translation']
    t1 = segs[1]['translation']
    t3 = segs[3]['translation']
    t4 = segs[4]['translation']
    t5 = segs[5]['translation']
    a, b = t0.split('\n', 1)
    assert b.startswith('第一、如果是依「僧次」'), b[:30]
    segs[0]['translation'] = a
    segs[1]['translation'] = b + t1
    x, y = t3.split('\n', 1)
    assert y.startswith('從「若僧次請來」以下'), y[:30]
    segs[3]['translation'] = x
    segs[4]['translation'] = y
    segs[5]['translation'] = t4 + t5
    TOUCHED.add(r['key'])

    # ============ F. 18a_0026 譯文錯位重切 ============
    r = get(J, '18a_卷四上之三_0026')
    segs = r['segments']
    p = [x for x in segs[0]['translation'].split('\n') if x.strip()]
    assert len(p) == 3, len(p)
    assert p[0].startswith('問（'), p[0][:20]
    assert p[1].startswith('答：'), p[1][:20]
    segs[0]['translation'] = p[0] + '\n'
    segs[1]['translation'] = p[1] + '\n'
    segs[2]['translation'] = p[2] + '\n'
    t3 = segs[3]['translation']
    q = [x for x in t3.split('\n') if x.strip()]
    assert len(q) == 4, len(q)
    assert q[0].endswith('第一句先承接對方的詰難。')
    segs[3]['translation'] = '這段是在釋除疑難，因為前面用「長一人為患」來解釋，表面上與「開緣」' + q[0] + '\n'
    segs[4]['translation'] = q[1] + '\n'
    segs[5]['translation'] = q[2] + '\n'
    segs[6]['translation'] = q[3] + '再者，' + segs[6]['translation']
    TOUCHED.add(r['key'])

    for r in Y:
        if r['key'] in TOUCHED:
            resync(r)
    for r in J:
        if r['key'] in TOUCHED:
            resync(r)
    dump(PY, Y)
    dump(PJ, J)
    print('yf15 done: yeshu touched', len([r for r in Y if r['key'] in TOUCHED]),
          'jieshu touched', len([r for r in J if r['key'] in TOUCHED]))


if __name__ == '__main__':
    main()
