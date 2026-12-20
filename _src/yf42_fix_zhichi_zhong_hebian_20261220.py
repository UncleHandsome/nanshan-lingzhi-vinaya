# -*- coding: utf-8 -*-
"""yf42：資持記卷中／合編三批 REVIEW 的結構與機械修正（只改定稿）。

1. 行事鈔 chunk 依真正卷別重標（修正合編卷次錯置：卷上之一夾帶上二、卷上之三夾帶上四等）。
2. 資持記卷界列拆分：上一上/上一下、上一下/上二、上四/中一上、中一上終/中一下、
   中一下終/中二、中二/中三上、下一/下二、下二終/下三、中四下/下一。
3. 資持記卷界列 chunk 修正：10947→05a_上四、12744→11a_中四上、9217→12a_中四下、14211→16a_下四。
4. 錯位斷簡 14507、14508 歸位並修座標。
5. 內部編號／第 N 則／五位數 ID／程式碼圍欄／重複占位行／重複九句清單清除。
6. 譯文前綴、二五〇、重複標題等文字修正；星號條列改「・」。
"""
import io, json, os, re, shutil

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PZ = os.path.join(B, '定稿', 'zhichi.jsonl')
PX = os.path.join(B, '定稿', 'xingshichao.jsonl')
for p, tag in ((PZ, 'zhichi'), (PX, 'xingshichao')):
    bk = os.path.join(B, '定稿', '_舊_%s_before_yf42_20261220.jsonl' % tag)
    if not os.path.exists(bk):
        shutil.copy2(p, bk)

zh = [json.loads(x) for x in io.open(PZ, encoding='utf-8') if x.strip()]
xs = [json.loads(x) for x in io.open(PX, encoding='utf-8') if x.strip()]
log = []

# ── 1. 行事鈔 chunk 依真正卷別重標 ──────────────────────────────
BOUND = [
    (0, '卷首'), (82, '卷上之一'), (274, '卷上之二'), (397, '卷上之三'),
    (513, '卷上之四'), (636, '卷中之一'), (803, '卷中之二'), (949, '卷中之三'),
    (1158, '卷中之四'), (1376, '卷下之一'), (1563, '卷下之二'),
    (1750, '卷下之三'), (1954, '卷下之四'),
]
n_chunk = 0
for i, r in enumerate(xs):
    if i < 82:
        continue  # 卷首序文維持
    new = '卷上之一'
    for off, name in BOUND:
        if i >= off:
            new = name
    if r.get('chunk') != new:
        r['chunk'] = new
        n_chunk += 1
log.append('xingshichao chunk 重標 %d 列' % n_chunk)


def split_row(rows, key, cut_marker, keep='next', new_key=None,
              a_src=None, a_trans=None, a_chunk=None, a_vol=None,
              b_trans_prefix=None, b_trans_replace=None):
    """把 key 列依 cut_marker 切成前後兩列；keep 指定原 key 保留給前或後。"""
    idx = next(i for i, r in enumerate(rows) if r['key'] == key)
    r = rows[idx]
    src = r['source']
    pos = src.find(cut_marker)
    assert pos > 0, (key, cut_marker)
    partA, partB = src[:pos], src[pos:]
    rawA_end = r['raw_start'] + len(partA)
    tr = r.get('translation') or ''
    if keep == 'next':
        new = json.loads(json.dumps(r, ensure_ascii=False))
        new['key'] = new_key
        new['source'] = partA.rstrip('\n')
        new['display_source'] = partA.rstrip('\n')
        new['translation'] = a_trans if a_trans is not None else ''
        if new.get('segments'):
            new['segments'] = [{
                'label': r.get('label') or '記文',
                'source': new['source'],
                'translation': new['translation'],
                'display_source': new['source'],
            }]
        new['raw_start'] = r['raw_start']; new['raw_end'] = rawA_end
        if a_chunk: new['chunk'] = a_chunk
        if a_vol: new['vol'] = a_vol
        # 原列改為後半
        r['source'] = partB
        r['display_source'] = partB
        r['raw_start'] = rawA_end
        if b_trans_prefix is not None:
            assert tr.startswith(b_trans_prefix), (key, tr[:60])
            tr = tr[len(b_trans_prefix):]
        if b_trans_replace:
            old, newv = b_trans_replace
            tr = tr.replace(old, newv)
        r['translation'] = tr
        if r.get('segments'):
            for s in r['segments']:
                s['source'] = partB
                s['display_source'] = partB
                s['translation'] = tr
        rows.insert(idx, new)
        return new
    raise NotImplementedError


# ── 2. 資持記卷界列拆分 ────────────────────────────────────────
# 6144：上一上（尾）＋上一下（首）
split_row(zh, '6144', '四分律行事鈔資持記上一下',
          keep='next', new_key='6144a',
          a_trans='《四分律行事鈔資持記》上一上（卷尾題名）',
          a_chunk='01f_上一上', a_vol='卷上',
          b_trans_prefix='《四分律行事鈔資持記》上一上（卷尾題名）\n')
# 10473：上一下（尾）＋上二＋6 釋結界篇（首）
split_row(zh, '10473', '四分律行事鈔資持記上二',
          keep='next', new_key='10473a',
          a_trans='《四分律行事鈔資持記》卷上之一下（卷尾題名）',
          a_chunk='02f_上一下', a_vol='卷上',
          b_trans_prefix='（《四分律行事鈔資持記》卷上一下終／卷上二始：6 釋結界篇〔上二〕）\n\n')
zh_row = next(r for r in zh if r['key'] == '10473')
zh_row['chunk'] = '03a_上二'
zh_row['translation'] = '《四分律行事鈔資持記》卷上之二：6 釋結界篇（上二）\n\n' + zh_row['translation']
for s in zh_row['segments']:
    s['translation'] = zh_row['translation']
# 7280：上四（尾）＋中一上（首）
split_row(zh, '7280', '四分律行事鈔資持記中一上',
          keep='next', new_key='7280a',
          a_trans='《四分律行事鈔資持記》卷上之四（終）',
          a_chunk='05f_上四', a_vol='卷上',
          b_trans_prefix='《四分律行事鈔資持記》卷上之四（終）\n')
r = next(x for x in zh if x['key'] == '7280')
r['vol'] = '卷中'; r['chunk'] = '06a_中一上'
# 11449：中一上終＋中一下（首）
split_row(zh, '11449', '四分律行事鈔資持記中一下',
          keep='next', new_key='11449a',
          a_trans='《四分律行事鈔資持記》卷中一上（終）',
          a_chunk='06d_中一上', a_vol='卷中')
r = next(x for x in zh if x['key'] == '11449')
r['chunk'] = '07a_中一下'
# 11740：中一下終＋中二＋釋十三僧殘（首）
split_row(zh, '11740', '四分律行事鈔資持記中二',
          keep='next', new_key='11740a',
          a_trans='《四分律行事鈔資持記》卷中一下（終）',
          a_chunk='07e_中一下', a_vol='卷中')
r = next(x for x in zh if x['key'] == '11740')
r['chunk'] = '08a_中二'
r['translation'] = r['translation'].replace(
    '（以上《四分律行事鈔資持記》卷中一下結束；以下為《四分律行事鈔資持記》卷中二，「釋十三僧殘」篇。）',
    '《四分律行事鈔資持記》卷中二「釋十三僧殘」篇。\n\n')
for s in r['segments']:
    s['translation'] = r['translation']
# 12152：中二（尾）＋中三上（首）
split_row(zh, '12152', '四分律行事鈔資持記中三上',
          keep='next', new_key='12152a',
          a_trans='《四分律行事鈔資持記》卷中二（終）',
          a_chunk='08e_中二', a_vol='卷中')
r = next(x for x in zh if x['key'] == '12152')
r['chunk'] = '09a_中三上'
# 12744：中四上＋釋持犯篇（首）
r = next(x for x in zh if x['key'] == '12744'); r['chunk'] = '11a_中四上'
# 9217：中四下＋釋懺六聚法篇（首）
r = next(x for x in zh if x['key'] == '9217'); r['chunk'] = '12a_中四下'
# 9382：中四下（尾）＋下一（首）→ 原 key 留前半，後半新列
r = next(x for x in zh if x['key'] == '9382')
src = r['source']; pos = src.find('四分律行事鈔資持記下一')
partA, partB = src[:pos], src[pos:]
tr = r['translation']
trA, trB = tr.split('\n', 1)
new = json.loads(json.dumps(r, ensure_ascii=False))
new['key'] = '9382-2'; new['vol'] = '卷下'; new['chunk'] = '13a_下一'
new['source'] = partB; new['display_source'] = partB
new['raw_start'] = r['raw_start'] + len(partA); new['raw_end'] = r['raw_end']
new['translation'] = trB
new['segments'] = [{'label': r.get('label') or '記文', 'source': partB,
                    'translation': trB, 'display_source': partB}]
r['source'] = partA.rstrip('\n'); r['display_source'] = partA.rstrip('\n')
r['raw_end'] = new['raw_start']; r['translation'] = trA
r['segments'] = [{'label': r.get('label') or '記文', 'source': r['source'],
                  'translation': trA, 'display_source': r['source']}]
zh.insert(zh.index(r) + 1, new)
# 13692：下一（尾）＋下二（首）
split_row(zh, '13692', '四分律行事鈔資持記下二',
          keep='next', new_key='13692a',
          a_trans='《四分律行事鈔資持記》卷下之一（終）',
          a_chunk='13e_下一', a_vol='卷下',
          b_trans_prefix='〔此處原含《四分律行事鈔資持記》卷下之一卷尾題及卷下之二卷首題，以下為正文：〕\n\n')
r = next(x for x in zh if x['key'] == '13692')
r['chunk'] = '14a_下二'
# 13947：下二終＋下三＋釋頭陀篇（首）
split_row(zh, '13947', '四分律行事鈔資持記下三',
          keep='next', new_key='13947a',
          a_trans='《四分律行事鈔資持記》卷下之二（終）',
          a_chunk='14c_下二', a_vol='卷下')
r = next(x for x in zh if x['key'] == '13947')
r['chunk'] = '15a_下三'
r['translation'] = '《四分律行事鈔資持記》卷下之三：釋頭陀篇\n' + r['translation'].lstrip('\n')
for s in r['segments']:
    s['translation'] = r['translation']
# 14211：下四＋釋瞻病篇（首）
r = next(x for x in zh if x['key'] == '14211'); r['chunk'] = '16a_下四'
# 10947：上四＋釋說戒篇（首）
r = next(x for x in zh if x['key'] == '10947'); r['chunk'] = '05a_上四'
log.append('zhichi 卷界拆分完成')

# ── 3. 錯位斷簡歸位 ────────────────────────────────────────────
def move_before(rows, key, before_key, raw_start, raw_end):
    r = next(x for x in rows if x['key'] == key)
    rows.remove(r)
    r['raw_start'] = raw_start; r['raw_end'] = raw_end
    j = next(i for i, x in enumerate(rows) if x['key'] == before_key)
    rows.insert(j, r)

move_before(zh, '14507', '12878', 278066, 278179)
move_before(zh, '14508', '11998', 215613, 215734)
log.append('14507/14508 歸位')

# ── 4. 內部編號、圍欄、重複清單清理 ────────────────────────────
REP_Z = [
    ('（12322 夾註）', '（前文夾註）'),
    ('（參見 549-5）', '（參見前文）'),
    ('（承前第233則第三位圖表：）', '（承接上文第三位圖表：）'),
    ('下接第234則續完。', '下文接續。'),
    ('（第377–382則）', '（前文）'),
    ('（即下文第385–406則）', '（即下文圖表）'),
    ('（第454–455則）', '（下文）'),
    ('（見前第445則記文所計二十六戒）', '（見前文所計二十六戒）'),
    ('見第650則「媒麁竝人想五句」', '見前文「媒麁竝人想五句」'),
    ('（與第255–256則合為一條）', ''),
    ('（下起「中品」括線「┌」，接續 12892 至 12895。）', '（下接中品四句。）'),
    ('（末附「└」下接 12895 第四句。）', '（下接第四句。）'),
    ('（下起「下品」括線「┌」，接續 12896 至 12899。）', '（下接下品四句。）'),
    ('（末附「└」下接 12899 第四句。）', '（下接第四句。）'),
    ('（下文第2條）', '（下文篇題夾注）'),
    ('二五〇戒', '二百五十戒'),
    ('三四八戒', '三百四十八戒'),
    ('能辦之緣，「辨」通「辦」', '能辨之緣，「辨」通「辦」'),
]
for r in zh:
    for f in ('translation',):
        v = r.get(f) or ''
        for old, newv in REP_Z:
            v = v.replace(old, newv)
        v = v.replace('《資持記》解釋：', '')
        r[f] = v
    for s in r.get('segments') or []:
        v = s.get('translation') or ''
        for old, newv in REP_Z:
            v = v.replace(old, newv)
        v = v.replace('《資持記》解釋：', '')
        s['translation'] = v
# 11048 重複標題行
r = next(x for x in zh if x['key'] == '11048')
old_src = '釋安居篇（上四）\n釋安居篇\n'
new_src = '釋安居篇（上四）\n'
assert r['source'].startswith(old_src)
r['source'] = r['source'].replace(old_src, new_src, 1)
r['display_source'] = r['display_source'].replace(old_src, new_src, 1)
for s in r['segments']:
    s['source'] = s['source'].replace(old_src, new_src, 1)
    s['display_source'] = s['display_source'].replace(old_src, new_src, 1)
# 12845：去圍欄與重複占位行
r = next(x for x in zh if x['key'] == '12845')
lines = [ln for ln in r['translation'].split('\n')
         if not ln.startswith('```') and not ln.startswith('（與')]
r['translation'] = '\n'.join(lines).strip()
for s in r['segments']:
    s['translation'] = r['translation']
# 12786/12792：去圍欄
for k in ('12786', '12792'):
    r = next(x for x in zh if x['key'] == k)
    v = r['translation'].replace('```text\n', '').replace('\n```', '')
    r['translation'] = v
    for s in r['segments']:
        s['translation'] = v
# 12923 重寫
r = next(x for x in zh if x['key'] == '12923')
r['translation'] = (
    '一、作犯「可學九句」（依止持原序排列；「一提一吉」指一波逸提〔重位無知罪〕、一突吉羅〔不學罪〕；'
    '「二吉」指二突吉羅〔一不學罪、一疑（輕位無知）罪〕）：\n\n'
    '上品（1句）：\n・認識「事」、認識「犯相」〔犯根本罪，無不學、無知的枝條罪〕\n\n'
    '中品（4句）：\n'
    '1. 認識「事」〔犯根本罪〕、懷疑「犯相」〔犯二吉羅〕\n'
    '2. 認識「事」〔犯根本罪〕、不認識「犯相」〔犯一波逸提、一吉羅〕\n'
    '3. 認識「犯相」、懷疑「事」〔犯根本罪、二吉羅〕\n'
    '4. 認識「犯相」、不認識「事」〔犯根本罪、一波逸提、一吉羅〕\n\n'
    '下品（4句）：\n'
    '1. 懷疑「事」〔犯根本罪、二吉羅〕、懷疑「犯相」〔犯二吉羅〕\n'
    '2. 懷疑「事」〔犯根本罪、二吉羅〕、不認識「犯相」〔犯一波逸提、一吉羅〕\n'
    '3. 不認識「事」〔犯根本罪、一波逸提、一吉羅〕、懷疑「犯相」〔犯二吉羅〕\n'
    '4. 不認識「事」〔犯根本罪、一波逸提、一吉羅〕、不認識「犯相」〔犯一波逸提、一吉羅〕\n\n'
    '二、作犯「不可學九句」（「開根條」指對「事」本身開除該戒的根本正罪，也免除「事」這方面的不學、無知枝條罪——'
    '至於「疑事」或「轉想」是否另有律中「境想」之方便罪，詳見後文《鈔文》及《記文》〈委釋〉；'
    '而對「犯相」起疑或不識仍照結枝條罪）：\n\n'
    '上品（3句）：\n'
    '1. 認識「事」〔犯根本罪〕、認識「犯相」（無枝條罪）\n'
    '2. 認識「事」〔犯根本罪〕、懷疑「犯相」〔犯二吉羅〕\n'
    '3. 認識「事」〔犯根本罪〕、不認識「犯相」〔犯一波逸提、一吉羅〕\n\n'
    '中品（3句）：\n'
    '1. 懷疑「事」〔開除事的根本罪與枝條罪〕、認識「犯相」（無枝條罪）\n'
    '2. 懷疑「事」〔開除事的根本罪與枝條罪〕、懷疑「犯相」〔犯二吉羅〕\n'
    '3. 懷疑「事」〔開除事的根本罪與枝條罪〕、不認識「犯相」〔犯一波逸提、一吉羅〕\n\n'
    '下品（3句）：\n'
    '1. 不認識「事」〔開除事的根本罪與枝條罪〕、認識「犯相」（無枝條罪）\n'
    '2. 不認識「事」〔開除事的根本罪與枝條罪〕、懷疑「犯相」〔犯二吉羅〕\n'
    '3. 不認識「事」〔開除事的根本罪與枝條罪〕、不認識「犯相」〔犯一波逸提、一吉羅〕')
for s in r['segments']:
    s['translation'] = r['translation']
# 12944
r = next(x for x in zh if x['key'] == '12944')
r['translation'] = '下品第3句（圖表末句）：不認識「事」〔開除事的根本罪與枝條罪〕、不認識「犯相」〔犯一波逸提、一吉羅〕。'
for s in r['segments']:
    s['translation'] = r['translation']
log.append('zhichi 內部編號清理完成')

# ── 5. 行事鈔文字修正 ──────────────────────────────────────────
REP_X = [
    ('後文第633條「四中與一」之義', '後文「四中與一」之義'),
    ('過去南齊的文宣王（蕭子良）', '過去南齊竟陵文宣王蕭子良'),
]
for r in xs:
    for f in ('translation',):
        v = r.get(f) or ''
        for old, newv in REP_X:
            v = v.replace(old, newv)
        r[f] = v
    for s in r.get('segments') or []:
        v = s.get('translation') or ''
        for old, newv in REP_X:
            v = v.replace(old, newv)
        s['translation'] = v
# GAP14 去開頭重複的〔便作禮散〕
r = next(x for x in xs if x['key'] == 'GAP14')
old = '〔便作禮散〕就中雜相。'
assert r['source'].startswith(old)
r['source'] = '就中雜相。' + r['source'][len(old):]
r['display_source'] = '就中雜相。' + r['display_source'][len(old):]
r['raw_start'] += len('〔便作禮散〕')
tr = r['translation']
tr = tr.replace('（說完自慶偈後，眾僧隨即頂禮而散。）', '', 1)
r['translation'] = tr
for s in r['segments']:
    if s['source'].startswith(old):
        s['source'] = '就中雜相。' + s['source'][len(old):]
        s['display_source'] = '就中雜相。' + s['display_source'][len(old):]
    if '（說完自慶偈後，眾僧隨即頂禮而散。）' in (s.get('translation') or ''):
        s['translation'] = s['translation'].replace('（說完自慶偈後，眾僧隨即頂禮而散。）', '', 1)
log.append('xingshichao 文字修正完成')

# ── 6. 星號條列改「・」 ─────────────────────────────────────────
def conv_star(t):
    return re.sub(r'(?m)^\s*\*\s+', '・', t)

n_star = 0
for r in zh + xs:
    for f in ('translation',):
        v = r.get(f) or ''
        v2 = conv_star(v)
        if v2 != v:
            n_star += 1
            r[f] = v2
    for s in r.get('segments') or []:
        v = s.get('translation') or ''
        v2 = conv_star(v)
        if v2 != v:
            n_star += 1
            s['translation'] = v2
log.append('星號條列改「・」 %d 欄' % n_star)

for p, rows in ((PZ, zh), (PX, xs)):
    with io.open(p, 'w', encoding='utf-8', newline='\n') as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + '\n')
print('\n'.join(log))
print('zhichi rows', len(zh), 'xingshichao rows', len(xs))
