# -*- coding: utf-8 -*-
"""yf7：2026-12-19 業疏＋戒疏 第四輪 REVIEW 修正。
- 標籤/分段（G07/G09 疏記交錯、JE-G08、0086-12/20、戒疏-G09 前綴）
- 夾註錯切（07a_0019 重複、08a_0058/0059）
- 22b 譯文錯位（譯文段落前移歸回前一段）
- 缺口補行（各卷卷首漏列之疏文/記文）
"""
import io
import json
import os
import re
import shutil

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PY = os.path.join(B, '定稿', 'yeshu.jsonl')
PJ = os.path.join(B, '定稿', 'jieshu.jsonl')
BY = os.path.join(B, '定稿', '_舊_yeshu_before_yf7_20261219.jsonl')
BJ = os.path.join(B, '定稿', '_舊_jieshu_before_yf7_20261219.jsonl')
HAN = re.compile(r'[\u4e00-\u9fff]')
MISS = []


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
    r['raw_end'] = r['raw_start'] + len(han(r['source']))


def get(rows, key):
    rs = [x for x in rows if x['key'] == key]
    if not rs:
        raise KeyError(key)
    return rs[0]


def split_seg_lines(r, seg_index, labels):
    """把第 seg_index 段的 source 按行、translation 按空行切成多段。"""
    s = r['segments'][seg_index]
    sl = [x for x in s['source'].split('\n') if x.strip()]
    tl = [x for x in s['translation'].split('\n\n') if x.strip()]
    if len(tl) != len(labels):
        tl = [x for x in s['translation'].split('\n') if x.strip()]
    assert len(sl) == len(labels), (r['key'], len(sl), len(labels))
    assert len(tl) == len(labels), (r['key'], len(tl), len(labels))
    new = []
    for lab, a, b in zip(labels, sl, tl):
        new.append({'label': lab, 'source': a, 'translation': b, 'display_source': a})
    r['segments'] = r['segments'][:seg_index] + new + r['segments'][seg_index + 1:]
    resync(r)
    print('  split_seg', r['key'], [(x['label'], len(x['source'])) for x in r['segments']])


def shift_paras(r, plan):
    """plan: {seg_index: own_start_para}；把每段開頭不屬於自己的段落移到前一段尾。"""
    segs = r['segments']
    for i in sorted(plan, reverse=True):
        own = plan[i]
        paras = segs[i]['translation'].split('\n\n')
        # 保留尾部空段
        nonempty = [p for p in paras if p.strip()]
        assert own <= len(nonempty), (r['key'], i, own, len(nonempty))
        prefix = nonempty[:own]
        rest = nonempty[own:]
        if prefix:
            prev = segs[i - 1]
            prev['translation'] = prev['translation'].rstrip() + '\n\n' + '\n\n'.join(prefix)
            segs[i]['translation'] = '\n\n'.join(rest)
    resync(r)
    print('  shift', r['key'], {k: len(v['translation']) for k, v in enumerate(segs)})


def make_row(tmpl, key, raw_start, segs, vol=None, chunk=None):
    r = {
        'book': tmpl['book'], 'book_id': tmpl['book_id'], 'key': key,
        'label': segs[0]['label'],
        'source': ''.join(s['source'] for s in segs),
        'translation': ''.join(s['translation'] for s in segs),
        'revised': False,
        'segments': [{'label': s['label'], 'source': s['source'], 'translation': s['translation'],
                      'display_source': s['source']} for s in segs],
        'raw_start': raw_start, 'raw_end': raw_start + len(han(''.join(s['source'] for s in segs))),
        'vol': vol or tmpl.get('vol'), 'chunk': chunk or tmpl.get('chunk'),
        'display_source': ''.join(s['source'] for s in segs),
    }
    return r


def main():
    if not os.path.exists(BY):
        shutil.copy2(PY, BY)
    if not os.path.exists(BJ):
        shutil.copy2(PJ, BJ)
    Y = load(BY)
    J = load(BJ)
    RAWY = han(io.open(os.path.join(B, 'TXT_句讀校定', 'yeshu.txt'), encoding='utf-8').read())

    # ============ 業疏 ============
    # 1. 業疏-G07：去掉 seg0 殘缺開括號；seg1 疏記交錯切成 5 段
    g7 = get(Y, '業疏-G07')
    s0 = g7['segments'][0]
    if s0['source'].startswith('('):
        s0['source'] = s0['source'][1:]
        s0['display_source'] = s0['display_source'].lstrip('(')
    split_seg_lines(g7, 1, ['疏文', '記文', '疏文', '記文', '疏文'])

    # 2. 業疏-G09：seg1 切成 5 段
    g9 = get(Y, '業疏-G09')
    split_seg_lines(g9, 1, ['疏文', '記文', '疏文', '記文', '疏文'])

    # 3. 業疏-G08：seg5+seg6 合併為一段疏文，去尾空白
    g8 = get(Y, '業疏-G08')
    a, b = g8['segments'][5], g8['segments'][6]
    assert a['label'] == b['label'] == '疏文'
    a['source'] = a['source'].rstrip()
    a['display_source'] = a['display_source'].rstrip()
    a['translation'] = a['translation'].rstrip() + '\n\n' + b['translation'].lstrip()
    g8['segments'] = g8['segments'][:6]
    resync(g8)
    print('  merge G08 ->', len(g8['segments']))

    # 4. 07a_0019 夾註（底本原有，重複）拆為獨立記文段，不再混入疏文
    r19 = get(Y, '07a_卷二之一_0019')
    s = r19['segments'][0]
    old_s = '〔以界寬廣，於中安居，容可避難〕'
    old_t = '〔因為界域寬廣，在其中安居，可以躲避災難。〕'
    assert s['source'].startswith(old_s), s['source'][:40]
    assert s['translation'].startswith(old_t), s['translation'][:40]
    r19['segments'] = [
        {'label': '記文', 'source': old_s, 'display_source': old_s, 'translation': old_t},
        {'label': '疏文', 'source': s['source'][len(old_s):], 'display_source': s['display_source'].replace(old_s, '', 1).lstrip(),
         'translation': s['translation'][len(old_t):].lstrip()},
    ] + r19['segments'][1:]
    resync(r19)
    print('  07a_0019 ->', [(x['label'], x['source'][:14]) for x in r19['segments']])

    # 5. 08a_0059 夾註（底本原有）拆為獨立記文段
    r59 = get(Y, '08a_卷二之二_0059')
    s = r59['segments'][0]
    assert s['source'].startswith('【記文夾註】〔即移水中兩標令遠也〕')
    head = '【記文夾註】〔即移水中兩標令遠也〕'
    head_t = '【記文夾註】（也就是移動水中的兩處界標，使其距離更遠。）'
    assert s['translation'].startswith(head_t), s['translation'][:50]
    r59['segments'] = [
        {'label': '記文', 'source': head, 'display_source': head, 'translation': head_t},
        {'label': '疏文', 'source': s['source'][len(head):], 'display_source': s['display_source'].replace(head, '', 1).lstrip(),
         'translation': s['translation'][len(head_t):].lstrip()},
    ] + r59['segments'][1:]
    resync(r59)
    print('  08a_0059 ->', [(x['label'], x['source'][:14]) for x in r59['segments']])

    # 6. 22b 譯文錯位：把每段開頭屬前一段的譯文段落移回
    plan = {
        '22b_卷四之五_0009': {1: 1},
        '22b_卷四之五_0067': {1: 1},
        '22b_卷四之五_0068': {1: 1, 2: 1, 3: 1, 4: 1},
        '22b_卷四之五_0074': {2: 1, 3: 1, 4: 1, 5: 1, 6: 1},
        '22b_卷四之五_0075': {1: 1},
        '22b_卷四之五_0076': {1: 1},
        '22b_卷四之五_0077': {1: 1, 2: 1},
        '22b_卷四之五_0078': {1: 1, 2: 1},
        '22b_卷四之五_0079': {1: 1, 2: 1, 3: 1, 5: 4, 6: 1},
    }
    for k, pl in plan.items():
        shift_paras(get(Y, k), pl)

    # 7. 0080-47 維基文庫殘留、0080-63 斷句
    r47 = get(Y, '22b_卷四之五_0080-47')
    r47['source'] = '四分律刪補隨機羯磨卷上／四分律刪補隨機羯磨卷002（略）'
    r47['display_source'] = r47['source']
    r63 = get(Y, '22b_卷四之五_0080-63')
    r63['source'] = '若解，只改「結」字作「解」字喚，諸文如前。'
    print('  0080-63 old:', r63['segments'][0]['source'] if r63['segments'] else r63['source'])

    # 8. 缺口補行
    NEW = [
        ('04a_卷一之四_0001', '04a_卷一之四_0000', 41872, [
            ('疏文', '已前明緣集者，結前文也。夫羯磨綱領，舉位有三，毛目往分，隨位自顯。以所集者，各有部類，不可混亂；必不依作，則自他相撓，彼我同陷，可不明耶？後辨緣成壞者，生下文也。',
             '「已前明緣集者」是總結前文。大凡羯磨的綱領，所列的位次有三；枝末條目隨位展開，隨各類而自顯。因為所集錄的內容各有所屬的部類，不可混亂；若不依此而作，便會自他互相擾亂，彼此俱皆墮失，怎能不明白呢？後文辨明「緣成壞」，是生起下文的緣由。'),
            ('記文', '第二辨緣成中，初科二段：初敘結前綱領。毛目如上已分，各有部類；部即三位，類即八品。自他相撓，謂勞而無功；彼我同陷，謂二俱墮負。撓，奴巧反，亂也。後「下」次明生後。就分為二，即成、壞字：初顯作法之始，具緣辨成，反則不成；後「僧法具七非」下，明不成相，反則成矣。',
             '第二「辨緣成」中，第一科分二段：先敘述總結前面的綱領。「毛目如上已分，各有部類」：部就是三位，類就是八品。「自他相撓」是說徒勞而無功；「彼我同陷」是說兩方都墮於失敗。「撓」，奴巧反，是擾亂的意思。其次「後辨緣成壞」以下，是說明生起下文。分為二，就是「成」「壞」二字：先顯明作法之始，眾緣具足則成，相反則不成；後面「僧法具七非」以下，說明不成的相狀，反過來便成。'),
        ]),
        ('05a_卷一之五_0001', '05a_卷一之五_0000', 56654, [
            ('疏文', '上明不應法者，非足數收；餘同法者，義須盡集。今既不來，必有所以，故次第七欲清淨緣。先以義分五門料簡：初、制意釋名體門；二、定緣是非門；三、作法成壞門；四、持說應緣門；五、雜相分別門。',
             '上面已說明「不應法」的情形：不是足數的比丘不納入僧數；其餘同法的比丘，依義必須全部集會。如今既然不來，必有緣故，所以其次第七門說明「欲清淨」的因緣。先依義理分五門來料簡：一、制意、釋名、辨體門；二、判定緣的是非門；三、作法成壞門；四、持說應緣門；五、雜相分別門。'),
            ('記文', '第七欲法中，義門有五，下文自點。今先對文：從初「律云」至「清淨」，是第一門；從「於中」至「結界一法」，即第二門；從「有五種」至「清淨亦得」，即第三門；從「二明受欲」下至「餘詞同上」，竝第四門；從「佛言若受欲」下盡末文，竝第五門。就文分三，如文自別。',
             '第七「欲法」中，義門有五，下文自會點出。現在先對照文句：從最初「律云」到「清淨」，是第一門；從「於中」到「結界一法」，是第二門；從「有五種」到「清淨亦得」，是第三門；從「二明受欲」以下到「餘詞同上」，都是第四門；從「佛言若受欲」以下直到文末，都是第五門。就文句分為三段，如文中所自別。'),
        ]),
        ('08a_卷二之二_0001', '08a_卷二之二_0000', 92621, [
            ('疏文', '八、法起有無者。\n有人言：「無也。然以造業發生無作，與行者心俱，謂於心邊有得可得，故有業也。今此結界，非別所為，能作是情，所為非情，何有法起？誰領繫者？故知但是約界集處，如律本中『界現前者，作羯磨有制限者』是也。謂是作法之處，簡異自然；乃至衣、鉢、藥、地，但曾作法，得無罪累，非有法起。」',
             '第八、法起有無者。有人說：「沒有法起。然而因為造業會發生無作，這無作與行者的心同時俱起，就是說在心邊有『得』可得，所以有業。如今這個結界，並非別有所為；能作的是有情，所作的界是非情，哪裡有法生起？又有誰領受繫縛呢？所以知道只是就著界相集眾之處，如律本中所說『界現前者，作羯磨有制限者』就是這樣。意思是說：這是作法的處所，簡別不同於自然界的界限；乃至衣、鉢、藥、地等，只要曾經作過法，便得無罪之益，並不是有法生起。」'),
            ('記文', '第八門，初師解中，初句判定。「然」下，申所以，又二：初、敘有情有法：無作是所得，心為能得，故云「有得可得」。「今」下，正明無情無法：初、立理；「如」下，引據，即五現文，但作制限，顯知無法；「乃」下，例通，持衣、受鉢、加藥、淨地等義並同也。',
             '第八門中，第一師的解釋：開頭一句是判定。「然」以下，申明理由，又分二：先敘述有情才有法——無作是所獲得的，心是能得的，所以說「有得可得」。「今」以下，正面說明無情就沒有法：先建立義理；「如」以下，引文為據，就是五現文中所說，只是作制限，由此顯知沒有法；「乃」以下，舉例會通，持衣、受鉢、加藥、淨地等義都是一樣。'),
        ]),
        ('09a_卷二之三_0001', '09a_卷二之三_0000', 108293, [
            ('疏文', '大段第三，結解食界。義文為二：初義又二：結、護分之。\n第三、攝食界分科中，初分義文；次於義中又分結、護：結有六門，兼上義文；護有五門，唯是義說。\n就結淨中，六意分門：一、制意辨名；二、列數定體；三、分自他；四、院有周缺；五、法有作不；六、解結差別。',
             '第三大段，結解食界。義文分為二：初是義，義中又分二：結、護。\n第三「攝食界」分科中，先分別義文；其次在義中又分結、護：結有六門，兼上義文；護有五門，唯是義說。\n就結淨中，以六意分門：一、制意辨名；二、列數定體；三、分自他；四、院有周缺；五、法有作不；六、解結差別。'),
        ]),
        ('11a_卷二之五_0001', '11a_卷二之五_0000', 138003, [
            ('疏文', '次明出家授戒法，就分為二：初、標舉宗致；二、隨相解之。初義七門，如文所列。',
             '其次說明出家授戒法，分為二：一、標舉宗旨；二、隨相解釋。第一科義門有七，如文中所列。'),
            ('記文', '次明道眾標舉宗致。總舉中，次列七門，統明出家始終行相。學者至此，當須自撿；若唯徒說，於己何益？說食數寶，目擊多矣。',
             '其次說明道眾「標舉宗致」。總舉之中，次第列出七門，統括說明出家從始至終的行相。學者讀到這裡，應當自己檢點；如果只是空談，對自己有何益處？說食數寶（空說而不實行），親眼見到這種人太多了。'),
        ]),
        ('13a_卷三之二_0001', '13a_卷三之二_0000', 167342, [
            ('疏文', '就比丘戒緣，義如前。約文從事，又分為三，謂緣、法、相也。\n第二、就緣標分中，緣義如前，即上第五「藉緣多少」四門分別。\n前緣又二，謂法、事也。',
             '就比丘戒的因緣，義理如前。約文從事的次第，又分為三，就是緣、法、相。\n第二「就緣標分」中，緣的義理如前，就是上面第五「藉緣多少」的四門分別。\n前「緣」又分二，就是法與事。'),
        ]),
        ('14a_卷三之三_0001', '14a_卷三之三_0000', 179393, [
            ('疏文', '四、收難中，三門分之：初、總明盡不；二、以八難收；三、以三障收。\n就初門中，言不盡者，如《多論》云：凡受戒法，要以勇猛決誓斷惡為先，後依緣受，方發戒也。諸天著樂，善心微弱；餓鬼身心常焦熱惱；地獄苦楚；畜生業障，雖經說齋，但得善行。如上諸趣，皆無得戒也。四天下言北方難地，以福報障，又愚癡故，無有佛法；唯三天下，人有四種：男、女、黃、根，唯二具得，黃、根則障。就男女中，五逆、汙尼、賊住、越濟、婬母、斷善，俱不得戒。大而言之，受佛法者，葢不足言；如上人畜，成受三歸，無感戒也。',
             '第四、收難中，分為三門：一、總明盡與不盡；二、以八難收攝；三、以三障收攝。\n就第一門中，說「不盡」者，如《薩婆多論》所說：凡受戒法，要以勇猛決誓斷惡為先，然後依緣而受，才能發戒。諸天耽著欲樂，善心微弱；餓鬼身心常焦熱苦惱；地獄苦楚；畜生業障，雖然經過說齋，也只不過得些善行。如上諸趣，都不能得戒。就四天下而言，北方是難地，因為福報障礙，又愚癡，沒有佛法；只有三天下有人，人有四種：男、女、黃門、二根，只有男、女二種能得戒，黃門、二根就是障難。就男女之中，五逆、污尼、賊住、越濟、婬母、斷善，都不得戒。大體而言，受佛法的人，實在不足稱說；如上所列人畜，即使能受三歸，也不能感發戒體。'),
        ]),
        ('15a_卷三之四_0001', '15a_卷三之四_0000', 192598, [
            ('疏文', '大段第二，正授戒體，分三：緣、正、結也。\n第二、釋法標中：緣即初教發戒，正即羯磨正受，結即受已結詞。\n就初戒緣，廣如《鈔》顯。有師別出一卷戒方便相，每至將受，依說引化，此即末代如來，同《十誦》也。',
             '第二大段「正授戒體」，分為三：緣、正、結。\n第二「釋法標」中：緣就是最初教導發戒；正就是羯磨正受；結就是受戒之後的結詞。\n就最初戒緣，廣說如《行事鈔》所顯。有法師別出一卷「戒方便相」，每到將要受戒時，依此宣說引導教化，這就是末代如來，與《十誦律》所說相同。'),
        ]),
        ('16a_卷三之五_0001', '16a_卷三之五_0000', 208463, [
            ('疏文', '四、立正義。\n四、正義中，問：下列三宗，何為正義？答：若對兩論諸師談體，未有指歸，則通指三；問若準後問，如正義論熏本藏等，則別指圓教。\n夫戒體者何耶？所謂納聖法於心胸，即法是所納之戒體；然後依體起用，防邊緣非。今論此法，三宗分別。',
             '第四、立正義。\n第四「正義」中，問：下面所列三宗，哪一宗是正義？答：如果對照兩論諸師談論戒體，都未有指歸，就通指三宗；若依照後面的問答，如正義論「熏本藏」等，就別指圓教。\n什麼是戒體呢？就是納聖法於心胸之中，這法就是所納的戒體；然後依體起用，防護邊際、遮止過非。現在論述此法，分三宗來辨別。'),
        ]),
        ('17a_卷三之六_0001', '17a_卷三之六_0000', 226846, [
            ('疏文', '大門第四，約境明量。戒不可分，隨人立四。\n第四、數量標中：戒不可分，境量同故；隨人立四、五、八、十具。\n初、就在家士女五戒所獲多少。',
             '大門第四，約境明量。戒體不可分割，隨人分為四類。\n第四「數量標」中：戒不可分，因為所緣境的數量相同；隨人所受，立四戒、五戒、八戒、十戒、具足戒。\n第一、就出家在家士女所受五戒，明其所獲戒量的多少。'),
        ]),
        ('19a_卷四之二_0001', '19a_卷四之二_0000', 264231, [
            ('疏文', '二、明聽教，即衣藥受淨也。\n二、聽門標中，即衣藥等合前題也。衣唯對淨，更收長鉢；三藥但受七日兼二，若通金粟，時藥亦二。\n藥濟形命，無時不須，故先明之。就前內資四藥分二：初、緣；後、法。',
             '第二、說明聽許的教法，就是衣藥受淨。\n第二「聽門標」中，就是衣、藥等合前面的題目。衣唯是對淨（說淨），另外還收長鉢；三藥只受七日，兼帶二種；若通金粟，時藥也有二種。\n藥能濟助形命，無時不需，所以先說明。就前面內資四藥分二：先因緣，後作法。'),
        ]),
        ('21a_卷四之四_0001', '21a_卷四之四_0000', 292743, [
            ('疏文', '七、隨緣長短者。\n七中，謂事容長短，三法楷定。若事法互望，事長過月，則退就短法；事短一日，則進從長法。\n但令事是，正須一夕，竝修七日，以法收緣。如文不及即日，義開七日也。',
             '第七、隨緣長短。\n第七中，是說事緣容有長短，而三法各有楷定。若事與法互相對望：事長超過一月，就退而用短法；事短只有一日，就進而從長法。\n只要事緣是正的，正需一夕，也都修七日，以法來收攝事緣。如文中事緣不及即日往返，依義開七日。'),
        ]),
    ]
    for after_key, key, raw_start, specs in NEW:
        tmpl = get(Y, after_key)
        segs = [{'label': lab, 'source': src, 'translation': tr} for lab, src, tr in specs]
        r = make_row(tmpl, key, raw_start, segs)
        hs = han(r['source'])
        ref = RAWY[raw_start:raw_start + len(hs)]
        if hs != ref:
            for n, (x, y) in enumerate(zip(hs, ref)):
                if x != y:
                    print('  !! diff', key, 'at', n, repr(hs[max(0, n - 10):n + 10]), 'vs', repr(ref[max(0, n - 10):n + 10]))
                    break
            raise SystemExit('han mismatch ' + key)
        assert r['raw_end'] <= tmpl['raw_start'], (key, r['raw_end'], tmpl['raw_start'])
        idx = Y.index(tmpl)
        Y.insert(idx, r)
        print('  new', key, r['raw_start'], r['raw_end'], [s['label'] for s in r['segments']])

    # ============ 戒疏 ============
    # JE-G08 分成疏文＋記文，改名 戒疏-G08
    je8 = get(J, 'JE-G08')
    split_seg_lines(je8, 0, ['疏文', '記文'])
    je8['key'] = '戒疏-G08'
    print('  rename JE-G08 -> 戒疏-G08')

    # 0086-12 / 0086-20 改記文
    for k in ['10d_卷三上之一_0086-12', '10d_卷三上之一_0086-20']:
        r = get(J, k)
        r['label'] = '記文'
        r['segments'][0]['label'] = '記文'
        print('  label->記文', k)

    # 戒疏-G09 去「兩別。【疏】」前綴
    g9j = get(J, '戒疏-G09')
    s = g9j['segments'][0]
    assert s['source'].startswith('兩別。')
    s['source'] = s['source'].replace('兩別。\n　　【疏】', '', 1)
    s['display_source'] = s['source']
    g9j['raw_start'] += len(han('兩別')) + 1  # 底本【疏】的「疏」字亦佔座標
    resync(g9j)
    print('  戒疏-G09 ->', g9j['raw_start'], repr(g9j['source'][:30]))

    dump(PY, Y)
    dump(PJ, J)
    print('yeshu', len(Y), 'jieshu', len(J))


if __name__ == '__main__':
    main()
