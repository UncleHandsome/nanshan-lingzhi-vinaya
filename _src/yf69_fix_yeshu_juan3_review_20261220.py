# -*- coding: utf-8 -*-
"""yf69：業疏卷三 _REVIEW_new_34~37 源頭修正（只改 display_source/translation，不動 source）。"""
import io
import json
import os
from collections import Counter

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(B, '定稿', 'yeshu.jsonl')
rows = [json.loads(x) for x in io.open(P, encoding='utf-8') if x.strip()]
before = len(rows)

# ---------- 1. 刪除重複抽出的夾註 g 列 ----------
DROP = {
    '12b_卷三之一_0022-g163404',   # p.46 四無畏夾註，誤標疏文且重複
    '12a_卷三之一_0027-g156763',   # p.18 十受夾註重複
    '14a_卷三之三_0041-g184414',   # p.140 論語夾註重複
    '14b_卷三之三_0045-g190563',   # p.170 膝下夾註重複
    '16a_卷三之五_0023-g215783',   # p.276 舊醫舊戒夾註重複
}
rows = [r for r in rows if r['key'] not in DROP]
print('刪除重複夾註列 %d' % (before - len(rows)))
idx = {r['key']: r for r in rows}

# ---------- 2. 顯示層通用替換 ----------
def apply_text(r, old, new, fields=('display_source', 'translation')):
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

changed = Counter()

# CJK 擴充 A 異體字造成字型回退：顯示層統一為標準「跋」
for r in rows:
    changed['䟦→跋'] += apply_text(r, '䟦', '跋')

# 半形括號統一為全形（原 REVIEW 指出【羯磨文】中半形／全形混用）
for r in rows:
    changed['半形括號→全形'] += apply_text(r, '(', '（')
    changed['半形括號→全形'] += apply_text(r, ')', '）')

# ---------- 3. 指定列修正 ----------
FIXES = [
    # key, old, new, name, fields
    ('15b_卷三之四_0003',
     '與後文 16a_0003 引《雜心》', '與後文（卷三之五）引《雜心》', '內部ID-後文', ('translation',)),
    ('15b_卷三之四_0003',
     '16a_0003 另以「不妨彼天亦有果色」調和', '下文另以「不妨彼天亦有果色」調和', '內部ID-下文', ('translation',)),
    ('21a_卷四之四_0016',
     '詳見 21a_0006。', '詳見下文（卷四之四）受日法校記。', '內部ID-卷四', ('translation',)),

    ('15a_卷三之四_0040',
     '\n\n（按：原文「造善具三業」之「見」，據《記文》「彼云『備具三種業』，今此易之」及《資持記》《律宗會元》所引，當作「具」。）',
     '', '重複按語', ('translation',)),
    ('12a_卷三之一_0020',
     '意思是：如果比丘尼在有疑慮、恐怖危險的邊遠地區往來遊行，就犯波逸提罪。',
     '', '重複翻譯', ('translation',)),
    ('17a_卷三之六_0000',
     '第一、就出家在家士女所受五戒', '第一、就在家士女所受五戒', '誤譯-出家', ('translation',)),
    ('17b_卷三之六_0084',
     '二根二道合道小大小便常漏涕唾常出。', '二根、二道合、道小、大小便常漏、涕唾常出。', '二根斷句', ('display_source',)),
    ('17b_卷三之六_0096',
     '前二戒分提，是威儀之首', '前二戒分，提是威儀之首', '前二戒分提', ('display_source',)),
    ('17b_卷三之六_0092',
     '顯己〔疑當作「已」〕越滅聖心也', '顯己越滅聖心也', '己已撞字註', ('display_source',)),
    ('17b_卷三之六_0095',
     '麤弊，去著靡也。', '麤弊，去奢靡也。', '奢靡-原文', ('display_source',)),
    ('17b_卷三之六_0095',
     '是要去除貪著與奢靡。', '是要去除奢靡。', '奢靡-譯文', ('translation',)),
    ('14b_卷三之三_0026',
     '去聲，今讀ㄇㄥˊ）', '去聲，今讀ㄇㄥˋ；今讀ㄇㄥˊ者，蓋古今音變，宜並存）', '武亘反音變', ('translation',)),
    ('17a_卷三之六_0059',
     '（食時，依律宗約當上午七至九點的辰時）',
     '（食時，依律宗約當上午七至九點的辰時；與前文《濟緣記》所釋「食時即中時」脈絡不同，此處約叢林早齋／開飯時間而言）',
     '食時異同', ('translation',)),
    ('12b_卷三之一_0029',
     '律中說三語受具的人未曾承習威儀，著衣、受食都不如法，',
     '律中說三語受具的人「不接威儀」（原文本如此；《南山律學辭典》校作「不按威儀」），即未曾承習威儀，著衣、受食都不如法，',
     '不接威儀校記', ('translation',)),
    ('17b_卷三之六_0016',
     '〔夾註中的「魔」字是誤寫，應作「摩」字。〕',
     '〔夾註中的「魔」字是誤寫，應作「摩」字；本書前文羯磨文已逕改正為「摩」。〕',
     '魔摩校記', ('translation',)),
    ('16a_卷三之五_0016-6',
     '又有人立為思種通慧。僧錄謂', '又有人立為思種。通慧僧錄謂', '通慧僧錄', ('display_source',)),
    ('16a_卷三之五_0015',
     '造黑業、白業，成就善報、惡報', '造黑業、白業，成就惡報、善報', '善惡報順序', ('translation',)),
    ('16a_卷三之五_0000',
     '就通指三宗；若依照後面的問答',
     '就通指三宗（底本「三」下有「問」字，疑衍，或讀作「若問：準後問……」）；若依照後面的問答',
     '通指三問', ('translation',)),
]
for key, old, new, name, fields in FIXES:
    r = idx.get(key)
    if not r:
        print('MISSING %s (%s)' % (key, name))
        continue
    n = apply_text(r, old, new, fields)
    changed[name] += n
    if n == 0:
        print('NO-HIT %s (%s)' % (key, name))

# ---------- 寫回 ----------
with io.open(P, 'w', encoding='utf-8') as f:
    for r in rows:
        f.write(json.dumps(r, ensure_ascii=False) + '\n')

print('共 %d 列（原 %d）' % (len(rows), before))
print('修正統計：', dict(changed))
