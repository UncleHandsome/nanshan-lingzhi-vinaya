# -*- coding: utf-8 -*-
"""yf59：盤點所有 REVIEW 後，補修仍存在的具體錯字（約 30 項）。

底本保護：jieshu/yeshu 的 source 漢字受 canonical_guard 比值，改 display_source；
其餘四書 source 不受比值，可改 source + display_source + translation。

每項：(book, key, mode, [(欄位, 舊, 新), ...])
mode: 'src' = 改 source/display_source/translation；'dsp' = 只改 display_source/translation
"""
import io, json, os

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# (書, key, 舊, 新, 註解)
FIX = [
    # ===== zhichi（source 不受底本比對）=====
    ('zhichi', '11789', '一棵神剛命終', '一棵樹神剛命終', 'batch39 漏「樹」'),
    ('zhichi', '6024', '音麵。', '音面。', 'batch33 眄音面'),
    ('zhichi', '12279', '即「梐」', '即「陛」', 'batch42 陛→梐'),
    ('zhichi', '6010', '泌部山', '沁部山', 'batch10 泌→沁 地名'),
    # ===== yichao（source 不受底本比對）=====
    ('yichao', '1', '南山五大部之四', '南山五大部之五', 'batch27/39 排序'),
    ('yichao', 'GAP13-14-11', '鼻奈邪', '鼻奈耶', 'batch10 律部經名'),
    # ===== xingshichao（source 不受底本比對）=====
    ('xingshichao', '525', '二四人已下，至對首法', '四人已下，至對首法', 'batch23 衍「二」'),
    # ===== nicao（source 不受底本比對）=====
    ('nicao', 'GAP09-1', '柘復誤作，以「柘」、「招」兩字形濫相似',
     '柘復誤作，以「柘」、「招」兩字形濫相似', 'batch27 此處為說明訛字，保留不改'),
    # ===== yeshu（source 受底本比對 → 改 display_source + translation）=====
    ('yeshu', '09b_卷二之三_0047', '破戒故捉', '破戒故觸', 'batch24 觸→捉'),
    ('yeshu', '18a_卷四之一_0046', '由違違制度故', '由違制度故', 'batch14 衍「違」'),
    ('yeshu', '18b_卷四之一_0025', '非復作', '非複作', 'batch14 複→復'),
    ('yeshu', '18b_卷四之一_0026', '加授文時', '加受文時', 'batch14 受→授'),
    ('yeshu', '18b_卷四之一_0053', '病差藥有', '病差藥存', 'batch14 存→有'),
    ('yeshu', '15a_卷三之四_0040', '造善見三業', '造善具三業', 'batch18/20 具→見'),
    ('yeshu', '02b_卷一之二_0045', '獨檀', '獨擅', 'batch12 擅→檀'),
    ('yeshu', '10b_卷二之四_0041', '迦旋延', '迦旃延', 'batch12 旃→旋'),
    ('yeshu', '11b_卷二之五_0043', '犍陀若提子', '尼犍陀若提子', 'batch12 脫「尼」'),
    ('yeshu', '22b_卷四之五_0080-1', '泌部綿上縣', '沁部綿上縣', 'batch10 泌→沁'),
    ('yeshu', '22b_卷四之五_0074', '念自訃', '赴', 'batch10 訃→赴'),
    # ===== jieshu（source 受底本比對 → 改 display_source + translation）=====
    ('jieshu', '01b_卷一上之一_0043', '鼻奈邪', '鼻奈耶', 'batch10 律部經名'),
    ('jieshu', '10b_卷三上之一_0065', '鼻奈邪', '鼻奈耶', 'batch10 律部經名'),
    ('jieshu', '11b_卷三上之二_0059', '針箇', '針筩', 'batch04 箇→筩'),
]

# 底本保護書：source 不改
PROTECTED = {'jieshu', 'yeshu'}

# 依書分組
bybook = {}
for item in FIX:
    b = item[0]
    bybook.setdefault(b, []).append(item)

total = 0
for b, items in bybook.items():
    P = os.path.join(B, '定稿', b + '.jsonl')
    rows = [json.loads(x) for x in io.open(P, encoding='utf-8') if x.strip()]
    idx = {str(r.get('key')): r for r in rows}
    for book, key, old, new, note in items:
        if book != b:
            continue
        r = idx.get(str(key))
        if not r:
            print('  !! %s %s 找不到' % (b, key))
            continue
        if old == new:
            continue  # 註記保留項
        fields = ['display_source', 'translation']
        if b not in PROTECTED:
            fields.insert(0, 'source')
        changed = False
        for f in fields:
            v = r.get(f) or ''
            if old in v:
                r[f] = v.replace(old, new)
                changed = True
        for s in (r.get('segments') or []):
            for f in fields:
                if f in s:
                    v = s.get(f) or ''
                    if old in v:
                        s[f] = v.replace(old, new)
        if changed:
            total += 1
            print('  %s %s (%s)' % (b, key, note))
    with io.open(P, 'w', encoding='utf-8') as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + '\n')

print('共修正 %d 列' % total)
