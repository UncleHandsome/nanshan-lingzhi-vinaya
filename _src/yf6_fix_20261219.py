# -*- coding: utf-8 -*-
"""yf6：2026-12-19 業疏（為主）＋戒疏 本輪 REVIEW 修正。"""
import io
import json
import os
import re
import shutil

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PY = os.path.join(B, '定稿', 'yeshu.jsonl')
PJ = os.path.join(B, '定稿', 'jieshu.jsonl')
BY = os.path.join(B, '定稿', '_舊_yeshu_before_yf6_20261219.jsonl')
BJ = os.path.join(B, '定稿', '_舊_jieshu_before_yf6_20261219.jsonl')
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
    r['source'] = ''.join(s.get('source', '') for s in segs)
    r['display_source'] = ''.join(s.get('display_source', s.get('source', '')) for s in segs)
    r['translation'] = ''.join(s.get('translation', '') for s in segs)
    r['raw_end'] = r['raw_start'] + len(han(r['source']))


def rep(r, old, new, must=True):
    hit = False
    for s in r['segments']:
        if old in (s.get('translation') or ''):
            s['translation'] = s['translation'].replace(old, new)
            hit = True
        if old in (s.get('source') or ''):
            s['source'] = s['source'].replace(old, new)
            hit = True
        if old in (s.get('display_source') or ''):
            s['display_source'] = s['display_source'].replace(old, new)
            hit = True
    if old in r['translation']:
        r['translation'] = r['translation'].replace(old, new)
        hit = True
    if must and not hit:
        MISS.append((r['key'], old[:40]))
        print('  ! 未命中:', r['key'], repr(old[:40]))
    return hit


def add_note(r, note, seg_index=-1):
    txt = '\n\n（按：' + note + '）'
    segs = r.get('segments') or []
    if not segs:
        if note[:14] not in r['translation']:
            r['translation'] = r['translation'].rstrip() + txt
        return
    seg = segs[seg_index]
    if note[:14] in seg['translation']:
        return
    seg['translation'] = seg['translation'].rstrip() + txt
    r['translation'] = ''.join(s['translation'] for s in r['segments'])


def split_g(rows, key, specs):
    """specs: [(label, i0, i1)] 0-indexed line ranges (i1 exclusive)"""
    r = [x for x in rows if x['key'] == key][0]
    sl = r['source'].splitlines(True)
    tl = r['translation'].split('\n')
    assert len(sl) == len(tl), (key, len(sl), len(tl))
    segs = []
    for lab, a, b in specs:
        segs.append({
            'label': lab,
            'source': ''.join(sl[a:b]),
            'display_source': ''.join(sl[a:b]),
            'translation': '\n'.join(tl[a:b]),
        })
    r['segments'] = segs
    r['label'] = segs[0]['label']
    resync(r)
    print('  split', key, [(s['label'], len(s['source'])) for s in segs])


def strip_brackets(r):
    for s in r['segments']:
        s['source'] = re.sub(r'\[\d+\]\s?', '', s['source'])
        if 'display_source' in s:
            s['display_source'] = re.sub(r'\[\d+\]\s?', '', s['display_source'])
        s['translation'] = re.sub(r'\[\d+\]\s?', '', s['translation'])
    r['source'] = re.sub(r'\[\d+\]\s?', '', r['source'])
    if 'display_source' in r:
        r['display_source'] = re.sub(r'\[\d+\]\s?', '', r['display_source'])
    r['translation'] = re.sub(r'\[\d+\]\s?', '', r['translation'])


LABEL_PREFIX = {
    '疏文': ['【疏文白話】', '（疏文）', '【疏文】'],
    '記文': ['【記文白話】', '（記文）', '【記文】'],
    '律文': ['【律文白話】', '（律文）', '【律文】'],
    '註文': ['【註文白話】', '（註文）', '【註文】'],
    '羯磨文': ['【羯磨文白話】', '（羯磨文）', '【羯磨文】'],
}


def strip_label_prefix(r):
    ch = False
    for s in r['segments']:
        lab = s.get('label')
        tr = s['translation'].lstrip()
        for p in LABEL_PREFIX.get(lab, []):
            if tr.startswith(p):
                s['translation'] = tr[len(p):].lstrip('\n')
                ch = True
                break
    if ch:
        r['translation'] = ''.join(s['translation'] for s in r['segments'])
    return ch


def main():
    ys = load(PY)
    js = load(PJ)
    if not os.path.exists(BY):
        shutil.copyfile(PY, BY)
    if not os.path.exists(BJ):
        shutil.copyfile(PJ, BJ)
    by = {r['key']: r for r in ys}
    bj = {r['key']: r for r in js}

    # ================= 業疏 =================
    # 1. G 行拆段
    split_g(ys, '業疏-G19', [('疏文', 0, 2), ('記文', 2, 5)])
    split_g(ys, '業疏-G04', [('疏文', 0, 1), ('記文', 1, 2), ('疏文', 2, 3), ('記文', 3, 4), ('疏文', 4, 5)])
    split_g(ys, '業疏-G05', [('疏文', 0, 2), ('記文', 2, 3), ('疏文', 3, 4), ('記文', 4, 5)])

    # 2. AA-業疏-G02-11 末段改記文
    r = by['AA-業疏-G02-11']
    assert r['segments'][8]['label'] == '疏文'
    r['segments'][8]['label'] = '記文'
    print('  G02-11 seg8 -> 記文')

    # 3. 業疏-G03
    r = by['業疏-G03']
    rep(r, '五百弓合計六百步，就是二里，大約是以二百步算作一里。',
        '五百弓合計六百步，就是二里，大約是以三百步算作一里（按：底本作「二百步」，與「五百弓六百步為二里」之數不合，當為「三百步」之訛，今依義校正）。')
    rep(r, '取界應取常年流水之處，水深或水淺都可以；隨潮水漲落淹及的林木處（潮木）則不合用。',
        '取界應取常年流水之處，水深或水淺都可以；隨潮水忽漲而溢及之處（底本作「潮木」，「木」疑為「水」之形訛）則不合用，因為潮水忽然溢漲的緣故。')

    # 4. 06a_0001 前補三塊（底本 69567..69697）
    A = '二明眾多法初舉名相二依相解若具成法如十緣中已略示訖就文但一二法解'
    Bk = '二眾多人法標中分文可解若下指具緣如前對首心念並須具十是也就下示註文'
    C = '對首作法義通二界人唯別者若對二人反為非法小眾問邊此但對一故開別成縱懺墮下例亦一人僧中白和因捨故也'
    base = 69584  # 69567..69584 為卷題「四分律刪補隨機羯磨疏濟緣記卷一之六」（結構行，不入定稿）
    nA, nB, nC = len(han(A)), len(han(Bk)), len(han(C))
    assert nA + nB + nC == 113 and base + 113 == 69697, (nA, nB, nC)
    new_rows = [
        {
            'book': '業疏', 'book_id': 'yeshu', 'chunk': '卷一之四', 'vol': '卷一',
            'key': '06a_卷一之六_0001a', 'label': '疏文', 'revised': True,
            'raw_start': base, 'raw_end': base + nA,
            'source': A,
            'display_source': '二明眾多法：初舉名相，二依相解。若具成法，如十緣中已略示訖；就文但一二法解。',
            'translation': '第二、說明「眾多人法」：初舉名相，二依相解。若就具足因緣而成法來說，前面「十緣」中已經略為顯示過了；這裡就文義只解說一、二種法。',
        },
        {
            'book': '業疏', 'book_id': 'yeshu', 'chunk': '卷一之四', 'vol': '卷一',
            'key': '06a_卷一之六_0001b', 'label': '記文', 'revised': True,
            'raw_start': base + nA, 'raw_end': base + nA + nB,
            'source': Bk,
            'display_source': '二眾多人法標中，分文可解。若下指具緣如前，對首心念並須具十是也。就下示註文。',
            'translation': '「二眾多人法」的標目中，分文可解。「若」字以下是指出具緣如前文所說，對首心念也必須具足十緣，就是這個意思。「就」字以下是顯示註文。',
        },
        {
            'book': '業疏', 'book_id': 'yeshu', 'chunk': '卷一之四', 'vol': '卷一',
            'key': '06a_卷一之六_0001c', 'label': '疏文', 'revised': True,
            'raw_start': base + nA + nB, 'raw_end': base + nA + nB + nC,
            'source': C,
            'display_source': '對首作法，義通二界，人唯別者，若對二人反為非法；小眾問邊，此但對一，故開別成；縱懺墮下，例亦一人，僧中白和，因捨故也。',
            'translation': '對首的作法，在界的分際上通於自然界與作法界二界；在人方面只限於對一人而作——若是對著兩個人，反而成為非法。小眾法中徵問在場者的作法，這裡但對一人，所以開許別眾而能成法。「縱」字以下，舉懺捨墮為例，比例上也是一人對首，僧中作白和合，因為是捨墮的緣故。',
        },
    ]
    for nr in new_rows:
        nr['segments'] = [{
            'label': nr['label'], 'source': nr['source'],
            'display_source': nr['display_source'], 'translation': nr['translation'],
        }]
    idx = [i for i, x in enumerate(ys) if x['key'] == '06a_卷一之六_0001'][0]
    ys[idx:idx] = new_rows
    print('  inserted 3 rows before 06a_0001')

    # 5. 06b_0055 加註（底本略二法非、三事非）
    add_note(by['06b_卷一之六_0055'],
             '底本此處由「一人非」直接跳至「四、人法非」，未出「二法非」「三事非」二項。《隨機羯磨》心念羯磨本具七非：二法非謂但心念而不口言、雖言而不明了或增減錯忘；三事非謂由事緣故誤犯輕重、或境通眾多未了前相（見本書卷四之五）。此處蓋疏主從略，或原刻脫文。')

    # 6. 03a
    rep(by['03a_卷一之三_0002'], '僧眾與別眾個人的作法都能成辦', '僧眾（眾法）與個人（別法）的作法都能成辦')
    rep(by['03a_卷一之三_0002'], '（僧眾與別眾個人的作法兩皆成辦）', '（即僧法與別法兩種作法都能成辦）')
    add_note(by['03a_卷一之三_0008'], '「互」即「遍」；疑「互」為「亙」之借字或形訛，「亙」有周遍之意，故記釋為「徧」。')
    rep(by['03a_卷一之三_0009'], '、正式論法與論毘尼白〔《大正藏》原將「白」字誤移下句首〕', '、正式論法與論毘尼白')
    rep(by['03a_卷一之三_0009'], '向一切去上座提問的白〔《大正藏》原誤作「白問一切法上座白」，今依律文及《業疏》《濟緣記》正〕', '向一切去上座提問的白')
    add_note(by['03a_卷一之三_0019'], '「三略」謂一說、再說、三說（廣說）；此是難事略自恣，隨難緣緩急而漸開，非謂廣誦自恣全文。')
    add_note(by['03a_卷一之三_0048'], '底本作「因施致得」，文意不暢，疑為「致貧」之形訛（上文云「施多貧乏」，世人譏其因施而致貧）。今仍存底本原文。')
    add_note(by['03a_卷一之三_0051'], '底本作「以事陶治」，「治」當為「冶」之形訛；陶冶，謂藉事磨鍊調伏。今仍存底本原文。')

    # 7. 03b
    add_note(by['03b_卷一之三_0012'], '「䩭連」底本如此，即「羈連」聚落之異寫。')
    rep(by['03b_卷一之三_0026'], '破正命。〔非法乞求〕彼皆破言不破', '破正命〔非法乞求〕。彼皆破言不破')
    add_note(by['03b_卷一之三_0042'], '「淨」指淨地；「處分淨」即處分淨地，見下文結界篇。')
    add_note(by['03b_卷一之三_0052'], '今核《羯磨文》注所列實為三十一法（受、捨三衣等各別計數），與前標「二十八」及記文所云「注列三十」皆不相合，蓋古今分合或傳寫有異。今仍依底本。')
    rep(by['03b_卷一之三_0061'], '根器銳利的人，每一口飲食、每一次著衣，都不忘內心的觀照。', '根器銳利的人，每一入口、每一觸著，都不忘內心的觀照。')

    # 8. 04a / 04b
    add_note(by['04a_卷一之四_0020'], '「七緣」即單三、複三、具一，共七種組合：人、法、事三單；人法、人事、法事三雙；人法事具足一句。')
    rep(by['04a_卷一之四_0035'], '無情物，就是捶打舊衣那一條戒', '無情物，就是「使非親里比丘尼浣、染、打故衣」那一條戒（所打的是故衣，不是有情眾生）')
    rep(by['04a_卷一之四_0051'], '但因他的自然界與自己的界相互相侵涉', '但因他的自然界與自己的界互相侵涉')
    rep(by['04b_卷一之四_0008'], '《摩德勒伽論》', '《摩得勒伽論》')
    add_note(by['04b_卷一之四_0008'], '底本作「摩德勒伽論」，即《摩得勒伽論》之異寫。')

    # 9. 05a
    r = by['05a_卷一之五_0001']
    rep(r, '《十誦律》說，把欲託付給行覆藏等這三種治罰法的人，也算失欲。',
        '《十誦律》說，把欲託付給「行覆藏竟、本日治竟、六夜竟」這三種已行罰完畢的人，也算失欲。')
    rep(r, '或是持欲後中途退出僧眾的人，全都不成受欲',
        '或是持欲之後未及說欲便轉身退出屋舍的人（「倒出」），全都不成受欲')
    add_note(r, '「與覆藏等三人」即行覆藏竟、本日治竟、六夜（摩那埵）竟三種人（參前文「不足數」所引《十誦律》）。「性相名類」，「性」通「姓」，謂姓氏；相謂相貌，名謂名字，類謂事類。底本羯磨文作「不得輙爾與人欲」，下文疏文作「不得趣爾與欲」，「輙」「趣」義同，皆謂倉卒、隨便。')
    add_note(by['05a_卷一之五_0014'], '鎧師即曹魏康僧鎧（一說《曇無德羯磨》譯者），諦師即曹魏曇諦；《業疏》前文（卷一之三）云「古本曹魏者，鎧本竝不立緣，諦本首云……」，記文亦云「鎧諦二本竝是單翻，俱出曹魏」，可互參。')

    # 10. 06b_0038
    add_note(by['06b_卷一之六_0038'], '底本作「本律四十三」，今《四分律》卷四十四（說戒犍度）載此事，「四十三」或為傳寫之訛。')

    # 11. 19b
    add_note(by['19b_卷四之二_0017'], '底本作「至時人謂一篇盡」，「謂」當為「誦」之形訛，謂到說戒時各人誦畢一篇，再依次接誦。')
    rep(by['19b_卷四之二_0019'], '那些比丘在稟白之後便當懺悔，應當這樣稟白說：', '那些比丘在表白之後便當懺悔，表白時應這樣說：')
    rep(by['19b_卷四之二_0054'], '《五百問經》', '《五百問事》')

    # 12. 21b
    rep(by['21b_卷四之四_0025'], '——《正源記》進一步解釋，這是使施主的福業不生於良田，反而變成汙澤，故稱為「非地」。',
        '（按：《正源記》進一步解釋，這是使施主的福業不生於良田，反而變成汙澤，故稱為「非地」。）')
    add_note(by['21b_卷四之四_0020'], '「四句」者：一尼滿僧不滿，二僧滿尼不滿，三俱滿，四俱不滿。所謂「二句廣法，二句略法」，記文未詳指哪兩句；據上下文，僧尼俱滿五人以上方行差人自恣羯磨（廣法），其餘不行差法，但以口差或往大僧所禮拜問訊（略法）。')
    rep(by['21b_卷四之四_0031'],
        '其餘人數不足五人時，二至四人則用「對首分法」，一人則用「心念分法」（按：若依《隨機羯磨》準《毘尼母經》，則四人作「直分羯磨」，二至三人對首，一人心念；此處疏文從略說之）。',
        '其餘四人以下，則用對首法與心念法（按：依《毘尼母經》，四人仍作「直分羯磨」，屬僧法；二至三人用對首，一人用心念。此處疏文係概略言之，與下文「四人分法」作直分羯磨相參）。')
    for k in ['21b_卷四之四_0051-10', '21b_卷四之四_0051-11', '21b_卷四之四_0051-12']:
        rep(by[k], '白告完畢。', '稟白如是。')
    r = by['21b_卷四之四_0051-12']
    rep(r, '（至於〔瞻病者先〕捨衣歸眾、分配輕物，以及遇有客比丘到來等處理原則，都比照上文。）',
        '（至於捨衣、分衣，以及有客比丘到來時的處理原則，都比照上文。）')
    add_note(r, '底本作「與某甲着病比丘」，「着」當為「看」之形訛；據文義及《四分律》當作「看病比丘」。')
    add_note(by['21b_卷四之四_0051-13'], '底本作「大德僧聽」，然此是眾多人（二、三人）對首法，非僧法；依對首常式當作「大德憶念」（下輕物文即作「二大德聽」），疑傳寫涉僧法而訛。今存底本原文，譯文從對首通式。')

    # 13. 全域清理： [n] 殘留、標籤前綴
    cnt = 0
    for r in ys:
        if re.search(r'\[\d\]', r['source'] + r['translation']):
            strip_brackets(r)
            cnt += 1
    print('  yeshu strip [n] rows:', cnt)
    cnt = 0
    for r in ys:
        if strip_label_prefix(r):
            cnt += 1
    print('  yeshu strip label prefix rows:', cnt)

    # ================= 戒疏 =================
    # 15d_0053 去尾段；15d_0054 夾註歸位
    r = bj['15d_卷三下之三_0053']
    tail = '\n如果超過了這個期限（第七夜明相出現時仍未做到上述三者之一），就犯尼薩耆波逸提（捨墮罪）。〔夾註：本戒的開緣，同於前面的「聚落離衣戒」。〕'
    for s in r['segments']:
        if tail in s['translation']:
            s['translation'] = s['translation'].replace(tail, '')
    r['translation'] = ''.join(s['translation'] for s in r['segments'])
    r = bj['15d_卷三下之三_0054']
    assert r['segments'][0]['label'] == '律文'
    lu_tr = r['segments'][0]['translation']
    nr53b = {
        'book': '戒疏', 'book_id': 'jieshu', 'chunk': '15d_卷三下之三', 'vol': '卷三',
        'key': '15d_卷三下之三_0053b', 'label': '律文', 'revised': True,
        'raw_start': 302933, 'raw_end': 302943,
        'source': '【律】若過者，尼薩耆波逸提。',
        'display_source': '【律】若過者，尼薩耆波逸提。',
        'translation': lu_tr,
    }
    nr53b['segments'] = [{
        'label': '律文', 'source': nr53b['source'],
        'display_source': nr53b['display_source'], 'translation': nr53b['translation'],
    }]
    r['segments'] = r['segments'][1:]
    r['raw_start'] = 302944
    i53 = [i for i, x in enumerate(js) if x['key'] == '15d_卷三下之三_0053'][0]
    js.insert(i53 + 1, nr53b)
    print('  inserted 15d_0053b (律文)')
    s1 = r['segments'][0]
    assert s1['label'] == '疏文' and s1['source'].startswith('就《戒本》中')
    s1['source'] = '〔開緣如前「離衣戒」。〕' + s1['source']
    if not s1.get('display_source', '').startswith('〔開緣如前'):
        s1['display_source'] = '〔開緣如前「離衣戒」。〕' + s1.get('display_source', s1['source'][len('〔開緣如前「離衣戒」。〕'):])
    assert s1['translation'].startswith('就《戒本》的條文')
    s1['translation'] = '〔夾註：本戒的開緣，同於前面的「聚落離衣戒」。〕' + s1['translation']
    r['label'] = '疏文'
    resync(r)
    print('  0054 ->', r['raw_start'], r['raw_end'], len(han(r['source'])))

    # 新增 15d_0072b
    nr = {
        'book': '戒疏', 'book_id': 'jieshu', 'chunk': '15d_卷三下之三', 'vol': '卷三',
        'key': '15d_卷三下之三_0072b', 'label': '律文', 'revised': True,
        'raw_start': 304260, 'raw_end': 304267,
        'source': '【律】尼薩耆波逸提。',
        'display_source': '【律】尼薩耆波逸提。',
        'translation': '【律】犯尼薩耆波逸提（捨墮）罪。',
    }
    nr['segments'] = [{
        'label': '律文', 'source': nr['source'],
        'display_source': nr['display_source'], 'translation': nr['translation'],
    }]
    i72 = [i for i, x in enumerate(js) if x['key'] == '15d_卷三下之三_0072'][0]
    js.insert(i72 + 1, nr)
    print('  inserted 15d_0072b')

    # 刪 15d_0078（與 10a_0055 重疊的重複列），10a_0055 改歸 15d chunk 並改名
    before = len(js)
    js = [x for x in js if x['key'] != '15d_卷三下之三_0078']
    print('  deleted rows:', before - len(js))
    r = [x for x in js if x['key'] == '10a_卷三上之一_0055'][0]
    r['key'] = '15d_卷三下之三_0078'
    r['chunk'] = '15d_卷三下之三'
    r['vol'] = '卷三'
    print('  renamed 10a_0055 -> 15d_0078')

    # 15d 文字修正
    rep(bj['15d_卷三下之三_0029'], '出兵征討叛亂', '出兵征討')
    add_note(bj['15d_卷三下之三_0037'], '疏云「至臘月十五日應說」，記則云「臘月即八月，且據不受迦絺為言」，是記以「臘月」指八月（未受功德衣者衣時盡於八月十五日）；若受功德衣，則依前文可延至十二月十五日。二說相參，義乃完備。')
    rep(bj['15d_卷三下之三_0037'], '可一直蓄存到十二月（臘月）十五日才應說淨', '可一直蓄存到臘月十五日才應說淨')
    rep(bj['15d_卷三下之三_0047'], '是指農曆八月十六日到十二月十五日這四個月', '是指印度古曆八月十六日到十二月十五日這四個月')
    add_note(bj['15d_卷三下之三_0023'], '此明閏月求衣、用衣之限；印度置閏之法與中土不同，今仍依論說。')
    r = bj['15d_卷三下之三_0062']
    rep(r, '（使疑為盜賊者知道比丘身邊已無貴衣可搶）', '（按：此謂反寄衣於可疑之家，令其知比丘身邊已無貴衣可圖）')
    rep(r, '（因比丘不敢離衣過宿，賊便守候其回來取衣時下手）', '（按：此為推釋，謂諸人不出，賊遂入蘭若害諸比丘）')
    rep(r, '（使對方知道比丘身邊已無貴衣可劫，且衣服既已委託其保管，自無劫奪之憂）', '（按：此謂反寄衣於可疑之家，一則示以身邊無衣，一則既相委託，自無劫奪之憂）')
    rep(bj['15d_卷三下之三_0075'], '三、「物已許僧」者：決非屬己', '三、（一）「物已許僧」者：決非屬己')

    # 全域清理
    cnt = 0
    for r in js:
        if re.search(r'\[\d\]', r['source'] + r['translation']):
            strip_brackets(r)
            cnt += 1
    print('  jieshu strip [n] rows:', cnt)
    cnt = 0
    for r in js:
        if strip_label_prefix(r):
            cnt += 1
    print('  jieshu strip label prefix rows:', cnt)

    dump(PY, ys)
    dump(PJ, js)
    print('DONE yeshu', len(ys), 'jieshu', len(js), 'miss', len(MISS))


if __name__ == '__main__':
    main()
