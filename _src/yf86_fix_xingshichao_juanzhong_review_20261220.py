# -*- coding: utf-8 -*-
"""yf86：依 _REVIEW_new_48~49 修正行事鈔卷中定稿（含 segments 同步）。"""
import io
import json
import os
import re

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(B, '定稿', 'xingshichao.jsonl')
rows = [json.loads(x) for x in io.open(P, encoding='utf-8') if x.strip()]
idx = {r['key']: i for i, r in enumerate(rows)}
changes = []


def apply_text(r, old, new, fields=('source', 'display_source', 'translation')):
    n = 0
    for f in fields:
        v = r.get(f) or ''
        if old in v:
            r[f] = v.replace(old, new)
            n += 1
    for s in (r.get('segments') or []):
        for f in fields:
            v = s.get(f) or ''
            if old in v:
                s[f] = v.replace(old, new)
                n += 1
    return n


def apply_all(old, new, fields=('source', 'display_source', 'translation')):
    n = 0
    for r in rows:
        n += apply_text(r, old, new, fields)
    return n


# ---------- 一、刪除來源檔名篇題列 ----------
drop = {'563'}
rows = [r for r in rows if r['key'] not in drop]
idx = {r['key']: i for i, r in enumerate(rows)}
changes.append('刪除來源檔名篇題列 %s' % ','.join(sorted(drop)))

# ---------- 二、篇名、反切、夾註 ----------
n = apply_text(rows[idx['GAP32']], '〈眾網〉（即〈僧網大綱篇〉）', '〈僧綱大綱篇〉', fields=('translation',))
n += apply_text(rows[idx['GAP32']], '〈眾網〉', '〈僧綱〉')
changes.append('GAP32 〈眾網〉改〈僧綱大綱篇〉 %d 處' % n)

n = apply_text(rows[idx['GAP50-17']], '叉摘却牙目淨', '又摘却牙目淨', fields=('source', 'display_source'))
n += apply_text(rows[idx['GAP50-17']],
                '或者（又；原文作「叉」，當為「又」字之訛）',
                '或者（又；《大正藏》等作「叉」，形訛）',
                fields=('translation',))
changes.append('GAP50-17 叉摘→又摘並改按語 %d 處' % n)

n = apply_text(rows[idx['951']], '（*parivāsa*）', '（parivāsa）', fields=('translation',))
n += apply_text(rows[idx['951']], '（*mānatva*）', '（mānatva）', fields=('translation',))
n += apply_text(rows[idx['951']], '（*abbhāna*／*āhvāna*）', '（abbhāna／āhvāna）', fields=('translation',))
changes.append('951 梵語斜體星號清除 %d 處' % n)

# ---------- 三、譯義失準與校註落差 ----------
n = apply_text(rows[idx['565']],
               '善於辨識它的六種相狀（別本作「種相」，即戒的種類與相狀）',
               '善於辨識它的種相（戒的種類與相狀）',
               fields=('translation',))
changes.append('565 刪除無中生有的「六種相狀」 %d 處' % n)

n = apply_text(rows[idx['GAP28']],
               '所以只要是在正淫道上行淫，都依淫戒結犯（偷蘭遮）。因此《善見律毘婆沙》說：縱使死屍的頭已經被砍斷，只要在死人的口中或（斷）頸中行淫，也一樣犯重罪（波羅夷）。',
               '所以只要是在正淫道上行淫，都依淫戒判犯：其中半壞、多壞、骨間行淫犯偷蘭遮；若屍體未壞或少壞（包括緊接所引斷頭死人的情況），則犯波羅夷重罪。因此《善見律毘婆沙》說：縱使死屍的頭已經被砍斷，只要在死人的口中或（斷）頸中行淫，也一樣犯波羅夷重罪。',
               fields=('translation',))
changes.append('GAP28 死屍條波羅夷／偷蘭遮判別修正 %d 處' % n)

n = apply_text(rows[idx['622']],
               '如果沒有見、聞、疑三根，卻去遮止犯了『無餘（波羅夷）』且『作（確實曾犯過）』的人參與說戒，不僅遮止不能成立，還要治他的誣謗罪。',
               '如果沒有見、聞、疑三根，卻以對方犯「無餘（波羅夷）」罪而造作遮止說戒之事，遮止不能成立，還要治他的誣謗罪。',
               fields=('translation',))
changes.append('622 無根遮譯義修正 %d 處' % n)

n = apply_text(rows[idx['723']],
               '（《行事鈔》傳本作「且」，依《行宗記》等所引當作「旦」字）',
               '（依《資持記》等所引校改為「旦」；傳本原作「且」）',
               fields=('translation',))
changes.append('723 旦／且校註改依《資持記》 %d 處' % n)

n = apply_text(rows[idx['596']],
               '如果「盜取」是為了恭敬供養',
               '如果（「必」作假設語，意為「假若」）盜取是為了恭敬供養',
               fields=('translation',))
changes.append('596 補「必」作假設語說明 %d 處' % n)

n = apply_text(rows[idx['560']],
               '這是因為算數有「大數」與「小數」的分別——所謂「大數」，也就是以「萬萬為億」來進位的計量標準。',
               '這是因為兩部經所採用的進位制不同：上段《目連問罪報經》用的是「千萬為億、十萬為千」的計法；《大般涅槃經》此處則以「萬萬為億」為大數，故數字不能逕相比較。',
               fields=('translation',))
n += apply_text(rows[idx['560']],
                '換算成人間的年數是「九百千歲」。',
                '換算成人間的年數是「九百千歲」（此處「千」當作一萬，即九百萬年；若依下文「十萬為千」則成九千萬年，傳本異數，宜分別觀之）。',
                fields=('translation',))
n += apply_text(rows[idx['560']],
                '折合人間的年數，是二十一億四十千歲。',
                '折合人間的年數，是二十一億四十千歲（傳本異數，依上述進位制換算有出入，此處存原數）。',
                fields=('translation',))
n += apply_text(rows[idx['560']],
                '折合人間的年數，是五十億六十千歲。',
                '折合人間的年數，是五十億六十千歲（傳本異數，依上述進位制換算有出入，此處存原數）。',
                fields=('translation',))
changes.append('560 大數進位與傳本異數按語 %d 處' % n)

n = apply_text(rows[idx['546']],
               '「學悔沙彌如果犯了僧殘罪',
               '「學悔沙彌（此指懺悔僧殘重罪後、處於學悔位的比丘，並非一般受十戒的小沙彌）如果犯了僧殘罪',
               fields=('translation',))
changes.append('546 學悔沙彌首見簡註 %d 處' % n)

n = apply_text(rows[idx['GAP45-4']],
               '如果是像似寶物的銅、鐵、',
               '如果是似寶物（仿若珍寶之物）的銅、鐵、',
               fields=('translation',))
changes.append('GAP45-4 似寶物表述調整 %d 處' % n)

n = apply_text(rows[idx['GAP62-3']],
               '其實就是燒融滾燙的洋銅器',
               '其實就是燒融滾燙的洋銅器（「洋銅」通「烊銅」，即熔化的銅液）',
               fields=('translation',))
changes.append('GAP62-3 洋銅通假按語 %d 處' % n)

# ---------- 四、GAP52 兩處夾註開合括號 ----------
r = rows[idx['GAP52']]
n = apply_text(r, '儉故開成〕今京輦設供', '儉故開成。〔今京輦設供', fields=('source', 'display_source'))
n += apply_text(r, '廣如〈訃請法〉中。七者', '廣如〈訃請法〉中。〕七者', fields=('source', 'display_source'))
n += apply_text(r, '他犯別眾也〕律中若無如上諸緣', '他犯別眾也〕。〔律中若無如上諸緣', fields=('source', 'display_source'))
n += apply_text(r, '若有緣不白者，吉羅。不犯者', '若有緣不白者，吉羅。〕不犯者', fields=('source', 'display_source'))
n += apply_text(r, '不算犯戒。〕\n\n如今在京城長安', '不算犯戒。〕\n\n〔如今在京城長安', fields=('translation',))
n += apply_text(r, '（訃請法）中。\n\n第七', '（訃請法）中。〕\n\n第七', fields=('translation',))
n += apply_text(r, '犯別眾食罪。〕\n\n《四分律》中規定', '犯別眾食罪。〕\n\n〔《四分律》中規定', fields=('translation',))
n += apply_text(r, '犯突吉羅罪。\n\n不犯戒的情況', '犯突吉羅罪。〕\n\n不犯戒的情況', fields=('translation',))
segs = r.get('segments') or []
if len(segs) > 5:
    v = segs[5].get('translation') or ''
    if v.startswith('如今在京城長安'):
        segs[5]['translation'] = '〔' + v
        n += 1
    if v.endswith('（訃請法）中。'):
        segs[5]['translation'] += '〕'
        n += 1
if len(segs) > 10:
    v = segs[10].get('translation') or ''
    if v.startswith('《四分律》中規定'):
        segs[10]['translation'] = '〔' + v
        n += 1
    if v.endswith('犯突吉羅罪。'):
        segs[10]['translation'] += '〕'
        n += 1
changes.append('GAP52 兩處夾註補回開合括號 %d 處' % n)

# ---------- 五、全書體例統一 ----------
changes.append('全書 恒→恆 %d 處' % apply_all('恒', '恆'))
changes.append('全書 磔手→搩手 %d 處' % apply_all('磔手', '搩手'))
changes.append('全書譯文 婬→淫 %d 處' % apply_all('婬', '淫', fields=('translation',)))

# ---------- 寫回 ----------
with io.open(P, 'w', encoding='utf-8', newline='\n') as f:
    for r in rows:
        f.write(json.dumps(r, ensure_ascii=False, sort_keys=False) + '\n')

print('行事鈔卷中定稿修正完成，列數 %d（2119→%d）' % (len(rows), len(rows)))
for c in changes:
    print('  -', c)
