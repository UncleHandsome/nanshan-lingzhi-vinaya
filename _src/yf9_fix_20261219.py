# -*- coding: utf-8 -*-
"""yf9：2026-12-19 卷四（18a/18b/19a）REVIEW 修正（業疏）。"""
import io
import json
import os
import re
import shutil

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PY = os.path.join(B, '定稿', 'yeshu.jsonl')
BY = os.path.join(B, '定稿', '_舊_yeshu_before_yf9_20261219.jsonl')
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
    return [x for x in rows if x['key'] == key][0]


def rep(r, old, new, must=True):
    TOUCHED.add(r['key'])
    hit = False
    for s in r['segments']:
        if old in (s.get('translation') or ''):
            s['translation'] = s['translation'].replace(old, new)
            hit = True
    if must and not hit:
        raise AssertionError((r['key'], old[:30]))


def rep_src(r, old, new):
    TOUCHED.add(r['key'])
    hit = False
    for s in r['segments']:
        for f in ('source', 'display_source'):
            if old in (s.get(f) or ''):
                s[f] = s[f].replace(old, new)
                hit = True
    if not hit:
        raise AssertionError((r['key'], old[:30]))


def main():
    if not os.path.exists(BY):
        shutil.copy2(PY, BY)
    Y = load(BY)

    # 1. 19a_0001：seg1 拆 記文/疏文；seg0 尾補「）」，seg1 頭去「）」
    r = get(Y, '19a_卷四之二_0001')
    s0, s1 = r['segments'][0], r['segments'][1]
    s0['translation'] = s0['translation'].rstrip() + '）'
    t1 = s1['translation'].lstrip()
    assert t1.startswith('）'), t1[:10]
    t1 = t1[1:].lstrip()
    lines = [x for x in s1['source'].split('\n') if x.strip()]
    assert len(lines) == 2, lines
    parts = [x for x in t1.split('\n\n') if x.strip()]
    assert len(parts) == 2, len(parts)
    head_src = lines[0]
    if not head_src.startswith('「'):
        head_src = '「' + head_src
    r['segments'] = [s0,
                     {'label': '記文', 'source': head_src, 'display_source': head_src, 'translation': parts[0]},
                     {'label': '疏文', 'source': lines[1], 'display_source': lines[1], 'translation': parts[1]}] + r['segments'][2:]
    resync(r)
    print('19a_0001 ->', [(x['label'], x['source'][:14]) for x in r['segments']])

    # 2. 18a_0001 seg1 序文 -> 卷題
    r = get(Y, '18a_卷四之一_0001')
    r['segments'][1]['label'] = '卷題'
    TOUCHED.add(r['key'])
    print('18a_0001 seg1 -> 卷題')

    # 3. 18b_0070 拆 記文
    r = get(Y, '18b_卷四之一_0070')
    s = r['segments'][0]
    sl = [x for x in s['source'].split('\n') if x.strip()]
    tl = [x for x in s['translation'].split('\n\n') if x.strip()]
    assert len(sl) == 2 and len(tl) == 2, (len(sl), len(tl))
    r['segments'] = [
        {'label': '疏文', 'source': sl[0], 'display_source': sl[0], 'translation': tl[0]},
        {'label': '記文', 'source': sl[1], 'display_source': sl[1], 'translation': tl[1]},
    ]
    resync(r)
    print('18b_0070 ->', [x['label'] for x in r['segments']])

    # 4. 業疏-G18 補標點（7 段，漢字序列不變）
    r = get(Y, '業疏-G18')
    punct = [
        '十中，初科，初敘敬護之意。「律」下，引示：初引律明制，道逢諸事皆須迴避。「稠人」謂多人處，更有泥途、門戶，門小側身，門低曲身。',
        '「凡」下，次準戒相以求必中。「不滿」謂減六年，乞法聽作。「敬如塔」者，如注所引；「同佛衣」者，知難當故。',
        '今時愚者，作惡不除；居屏不著，脫著不知襵疊；損壞不時補治，體色乖儀，短長無準。袴襦俗服，敬若身皮；正制法衣，視同棄物。祖師所謂「輕聖所重，重聖所輕」，現世剝除，他生永離，悲夫。',
        '若不持入聚犯者，律開五緣，非緣不合。著紐制者，為形露故。儀服有在，隨家過生，亦隨生罪。倒、反二著，不可常途，為緣須爾。',
        '次科為三：初、持入聚，據通三衣，律開五緣，且局大衣耳：一、疑怖；二、疑雨；二、經營大衣；四、浣染；五、藏舉。次、釋著紐，不著入俗，罪即犯吉。後、釋倒反，倒為下壞反，須村外，故云為緣。',
        '所以衣鉢常隨身者，由出家人虗懷為本，無有住著，有益便停，故制隨身。若任留者，更增餘習，於彼道分，曾無思擇，故有由也。',
        '三中，虗懷謂心無所累；無住即四海為居；留衣反之，故為道障；「由」即制意。',
    ]
    assert len(r['segments']) == 7
    for s, p in zip(r['segments'], punct):
        assert han(s['source']) == han(p), (s['source'][:20], p[:20])
        s['source'] = p
        s['display_source'] = p
    # seg4 補按：原文「二、經營大衣」當作「三」
    s4 = r['segments'][4]
    s4['translation'] = s4['translation'].rstrip() + '\n\n（按：原文「一疑怖、二疑雨、二經營大衣」，第二個「二」據文例當作「三」，白話已依文例作「三」。）'
    resync(r)
    print('業疏-G18 標點完成')

    # 5. 無標點記文補標點
    r = get(Y, '18a_卷四之一_0046')
    s = r['segments'][1]
    assert s['source'].startswith('三中初明成受')
    s['source'] = s['display_source'] = '三中，初明成受，且成衣數故。「著」下，次明用罪，由違違制度故。'

    r = get(Y, '18b_卷四之一_0025')
    s0, s1 = r['segments']
    p0 = '問：如今大衣竝非復作，又是正色，成受、用不？答：必有外緣，聽用無罪；無緣有財，故單者犯。如《善見》中，若見著五大色衣者，有智慧人知是失衣比丘，唯暫得著，後求如法，不可妄行；非複暫受，如上已說，可通覽也。'
    p1 = '問：雙牒二事，且據大衣；若論非色，餘二亦同。答中，初約緣有無以定開制。「如」下，引示初決非色；「有智慧人」即知教者。「非」下，次指非複，前第五門受成著犯。'
    assert han(s0['source']) == han(p0) and han(s1['source']) == han(p1)
    s0['source'] = s0['display_source'] = p0
    s1['source'] = s1['display_source'] = p1

    r = get(Y, '18b_卷四之一_0029')
    s = r['segments'][1]
    p = '次，縵安多會。如《五分》中開受服用，此通二眾衣也。皆是從攝，題名異耳，據體一也。若從人正，則沙彌服，受法如下也。'
    assert han(s['source']) == han(p)
    s['source'] = s['display_source'] = p

    r = get(Y, '18b_卷四之一_0053')
    s = r['segments'][1]
    p = '四中，初示律意。「今」下，斥非法之興廢在於一身，可不慎乎？違教則如病須藥，依教則病差藥有；二俱障道，情不可留也。注中諸相並見《鈔》《記》。'
    assert han(s['source']) == han(p)
    s['source'] = s['display_source'] = p
    for k in ('18a_卷四之一_0046','18b_卷四之一_0025','18b_卷四之一_0029','18b_卷四之一_0053'):
        TOUCHED.add(k)
    print('無標點記文 4 條補標點')

    # 6. 18b_0026 / 0027 句讀：受字前移逗號
    r = get(Y, '18b_卷四之一_0026')
    s = r['segments'][0]
    assert '此安陀會五條衣。受一長一短割截衣持' in s['source']
    s['source'] = s['display_source'] = s['source'].replace('此安陀會五條衣。受一長一短割截衣持', '此安陀會五條衣受，一長一短，割截衣持')
    r = get(Y, '18b_卷四之一_0027')
    s = r['segments'][0]
    assert '此安陀會二十五條衣。受四長一短割截衣持' in s['source']
    s['source'] = s['display_source'] = s['source'].replace('此安陀會二十五條衣。受四長一短割截衣持', '此安陀會二十五條衣受，四長一短，割截衣持')
    TOUCHED.update(['18b_卷四之一_0026','18b_卷四之一_0027'])
    print('18b_0026/0027 句讀')

    # 7. 引號「X下」 -> 「X」下（全書記文/疏文）
    n = 0
    pat = re.compile(r'「([\u4e00-\u9fff])下」')
    for r in Y:
        for s in r['segments']:
            for f in ('source', 'display_source'):
                if f not in s or not s[f]:
                    continue
                new = pat.sub(r'「\1」下', s[f])
                if new != s[f]:
                    n += 1
                    s[f] = new
                    TOUCHED.add(r['key'])
    print('「X下」修正', n)

    # 8. 譯文修正
    r = get(Y, '18a_卷四之一_0032')
    rep(r, '生疏（未經熟練、織紋稀疏）', '生疏（未經熟煉、織紋稀疏）')
    rep(r, '向養蠶人家乞得蠶綿絲帛，律中制為捨墮罪', '向養蠶人家乞得蠶綿（作臥具、敷具），律中制為捨墮罪')

    r = get(Y, '18a_卷四之一_0038')
    s = r['segments'][2]
    s['translation'] = s['translation'].rstrip() + '\n\n（按：此處疏記所說「長」「廣」與羯磨文相反。羯磨文作「長二肘、廣四肘」，以長為上下、廣為橫闊；疏記則以從肩至踝的上下為「廣」（約五尺），以周裹身體的橫向為「長」（九尺），各依其文脈，並非矛盾。）'

    r = get(Y, '18b_卷四之一_0043')
    rep(r, '不足數的人（不能充當作法對象）', '不入僧數的人（戒行有缺，不能充當作法對象）')

    r = get(Y, '18b_卷四之一_0012')
    rep(r, '細分之下三衣各有二十三品，這是因為同一件縵衣通於三衣、不重複計入的緣故。', '細分之下，三衣各有二十三品：因為同一件縵衣通於三衣，扣除共通的那一件縵衣，各衣另有二十三品（十八品大衣＋二品中衣＋三品下衣）。')

    r = get(Y, '18b_卷四之一_0019')
    rep(r, '緋、紅、紫、綠、硫黃等上等鮮麗顏色', '緋、紅、紫、綠、硫黃等五間色，以及真紫等上色')

    r = get(Y, '18b_卷四之一_0004')
    for s in r['segments']:
        s['translation'] = s['translation'].replace('缽', '鉢')

    r = get(Y, '18b_卷四之一_0058')
    rep(r, '洗鉢時可用樹葉或果汁擦洗，務必去除油膩', '洗鉢時可用樹葉或能去油膩的汁液（如皂莢汁、灰汁等）擦洗，務必去除油膩')

    r = get(Y, '18b_卷四之一_0063')
    rep(r, '〔三〕周升約相當於現今一升', '原典作「周升似今一升」，疑脫「三」字；按唐制一斗為周三斗，則三周升約相當於現今（唐制）一升')

    r = get(Y, '19a_卷四之二_0015')
    rep(r, '疏文舉了「腹破」（原文誤作「服破」）', '疏文舉了「腹破」（《濟緣記》原刊本記文誤作「服破」，已校）')

    r = get(Y, '18a_卷四之一_0040')
    rep(r, '再者，作重層是就受持衣的時節而定的，因為佛制通於三時的緣故。', '再者，大衣之所以作重層，是取它受持之後須通應春、夏、冬三時之用（若作單層則冬不能蔽寒），所以佛制通於三時。')

    r = get(Y, '18b_卷四之一_0049')
    rep(r, '（世人說這是「為尼師而制的」，又不認識坐具上縫貼的舊布塊〔揲〕，所以稱它為「壇」，這些說法都是謬誤的。）',
        '（世人說這是「為尼師而制的」，又不認識它是梵音音譯〔「揲」疑為「譯」字形近之訛〕，所以望文生義稱它為「壇」，這些說法都是謬誤的。）')

    r = get(Y, '18b_卷四之一_0043')
    rep(r, '這不同於說戒、自恣——那是彼此共同奉行的眾法，必須待眾；受衣屬別法，可以隨自己的情形安立。',
        '這不同於說戒、自恣——說戒、自恣是彼此共同奉行的眾法，豈能任情隨意而不等待大眾呢？')

    for r in Y:
        if r['key'] in TOUCHED:
            resync(r)
    print('touched', len(TOUCHED))
    dump(PY, Y)
    print('yeshu', len(Y))


if __name__ == '__main__':
    main()
