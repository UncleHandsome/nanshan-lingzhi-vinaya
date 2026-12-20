# -*- coding: utf-8 -*-
"""yf8：2026-12-19 新一輪 REVIEW 修正（業疏＋戒疏）。"""
import io
import json
import os
import shutil

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PY = os.path.join(B, '定稿', 'yeshu.jsonl')
PJ = os.path.join(B, '定稿', 'jieshu.jsonl')
BY = os.path.join(B, '定稿', '_舊_yeshu_before_yf8_20261219.jsonl')
BJ = os.path.join(B, '定稿', '_舊_jieshu_before_yf8_20261219.jsonl')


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
    rs = [x for x in rows if x['key'] == key]
    if not rs:
        raise KeyError(key)
    return rs[0]


def split_by_lines(r, seg_index, labels, sep=None):
    s = r['segments'][seg_index]
    sl = [x for x in s['source'].split('\n') if x.strip()]
    if sep is None:
        tl = [x for x in s['translation'].split('\n\n') if x.strip()]
        if len(tl) != len(labels):
            tl = [x for x in s['translation'].split('\n') if x.strip()]
    else:
        tl = [x.strip() for x in s['translation'].split(sep) if x.strip()]
    assert len(sl) == len(labels), (r['key'], len(sl), len(labels))
    assert len(tl) == len(labels), (r['key'], len(tl), len(labels))
    new = []
    for lab, a, b in zip(labels, sl, tl):
        new.append({'label': lab, 'source': a, 'display_source': a, 'translation': b})
    r['segments'] = r['segments'][:seg_index] + new + r['segments'][seg_index + 1:]
    resync(r)
    print('  split', r['key'], [(x['label'], len(x['source'])) for x in r['segments']])


def main():
    if not os.path.exists(BY):
        shutil.copy2(PY, BY)
    if not os.path.exists(BJ):
        shutil.copy2(PJ, BJ)
    Y = load(BY)
    J = load(BJ)

    # ===== 業疏 =====
    # 業疏-G11：3 疏 + 2 記，補標點並拆 5 段
    g11 = get(Y, '業疏-G11')
    s = g11['segments'][0]
    assert len(s['source'].split('\n')) == 5
    lines = [x.strip() for x in s['source'].split('\n') if x.strip()]
    punct = [
        '二、脫革屣，除慢相也。西梵南番多履此物，靳皮為底，上施綱系。有人以靴、屨當之，義通事別；或召為「革師」者，誤也。沙解反之，是也。',
        '脫屣中，初示意。「西」下，二顯相。靳，居焮反，固也。綱系，即皮帶。靴，謂皮靴；屨，即革履。「或」下，三正名。然今字書所綺反，之明通兩音，但未見平呼，故知是謬。',
        '三、禮僧足者，然通大小，但令盡集，儀軌和成。縱師乞法於資所，亦須盡敬，由成僧故有秉法功，闕師資義也。',
        '禮足中，初科，初明所敬。通大小者，不問夏次有前後也。「縱」下，次釋疑。以師敬資，反於常理；然而在眾，但論僧別。',
        '然律中相懺，大者於小，則具四儀，除禮足也；小者於大，方具五法。今此在僧別，非大小，無問長幼，皆須禮足。',
    ]
    for a, b in zip(lines, punct):
        assert ''.join(ch for ch in a if '\u4e00' <= ch <= '\u9fff') == ''.join(ch for ch in b if '\u4e00' <= ch <= '\u9fff'), (a[:20], b[:20])
    tl = [x.strip() for x in s['translation'].split('\n') if x.strip()]
    assert len(tl) == 5, len(tl)
    segs = []
    for lab, src, tr in zip(['疏文', '記文', '疏文', '記文', '疏文'], punct, tl):
        segs.append({'label': lab, 'source': src, 'display_source': src, 'translation': tr})
    g11['segments'] = segs
    resync(g11)
    print('  業疏-G11 ->', [(x['label'], x['source'][:12]) for x in segs])

    # 11b_0015：seg1 記文尾混入「一住」疏文＋記文 → 拆成 記文／疏文／記文
    r15 = get(Y, '11b_卷二之五_0015')
    s = r15['segments'][1]
    sl = [x.strip() for x in s['source'].split('\n') if x.strip()]
    tl = [x.strip() for x in s['translation'].split('\n\n') if x.strip()]
    assert len(sl) == 3 and len(tl) == 3, (len(sl), len(tl))
    segs = [
        {'label': '記文', 'source': sl[0], 'display_source': sl[0], 'translation': tl[0]},
        {'label': '疏文', 'source': sl[1], 'display_source': sl[1], 'translation': tl[1]},
        {'label': '記文', 'source': sl[2], 'display_source': sl[2], 'translation': tl[2]},
    ]
    r15['segments'] = [r15['segments'][0]] + segs
    resync(r15)
    print('  11b_0015 ->', [(x['label'], x['source'][:10]) for x in r15['segments']])

    # 標籤：卷首序題、記序
    get(Y, '00_卷首_0002')['label'] = '序文'
    get(Y, '00_卷首_0002')['segments'][0]['label'] = '序文'
    r = get(Y, '01a_卷一之一_0001')
    r['label'] = '序文'
    r['segments'][0]['label'] = '序文'
    print('  labels 00_0002 / 01a_0001 -> 序文')

    # ===== 戒疏 =====
    # JE-G04：疏文＋記文，重寫譯文
    je4 = get(J, 'JE-G04')
    s = je4['segments'][0]
    sl = [x.strip() for x in s['source'].split('\n') if x.strip()]
    assert len(sl) == 2, len(sl)
    tr1 = '又依（此義）推演出大妄語戒。妄語本是為了利益自己，由貪心、癡心而發起成犯；兼帶瞋心又有什麼不合呢？所以《善生經》說：「如果是為了財物利益，自己享受快樂，這叫貪；心懷怨念，這叫瞋；畏懼死亡（而妄說聖證），這叫癡。」'
    tr2 = '妄語這一段中，這是第一科，標示宗旨。說「依演出」，是仿照前面殺、盜二戒，同樣通於貪、瞋、癡三心。為求財利是「貪」，自稱得聖是「癡」；「兼瞋」這一句，是針對破除他人的異解。「故」字以下，引用經文顯示道理，容易了解。'
    je4['segments'] = [
        {'label': '疏文', 'source': sl[0], 'display_source': sl[0], 'translation': tr1},
        {'label': '記文', 'source': sl[1], 'display_source': sl[1], 'translation': tr2},
    ]
    resync(je4)
    print('  JE-G04 重譯 + 拆疏記')

    # JE-G06/G13/G15 → 律文
    for k in ['JE-G06', 'JE-G13', 'JE-G15']:
        r = get(J, k)
        r['label'] = '律文'
        r['segments'][0]['label'] = '律文'
    print('  JE-G06/G13/G15 -> 律文')

    # 20a 0080/0083/0085/0087 註文 → 疏文
    for k in ['20a_卷四下之二_0080', '20a_卷四下之二_0083', '20a_卷四下之二_0085', '20a_卷四下之二_0087']:
        r = get(J, k)
        r['label'] = '疏文'
        r['segments'][0]['label'] = '疏文'
    print('  20a 0080/0083/0085/0087 -> 疏文')

    # 01a 記序 → 序文
    r = get(J, '01a_卷一上之一_0002')
    r['label'] = '序文'
    r['segments'][0]['label'] = '序文'
    print('  01a_卷一上之一_0002 -> 序文')

    dump(PY, Y)
    dump(PJ, J)
    print('yeshu', len(Y), 'jieshu', len(J))


if __name__ == '__main__':
    main()
