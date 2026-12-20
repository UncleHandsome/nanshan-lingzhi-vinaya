# -*- coding: utf-8 -*-
"""yf64：業疏 _REVIEW_new_28~30 源頭修正。

處理：
  1. 移除重複抽出的 g 列與工作紀錄列。
  2. 把 key=卷一但实际属卷二～四的 g 列改 key/vol/chunk，避免卷一冊混入跨卷殘片。
  3. 以 key 小卷重建 chunk，修掉狀態機落後一卷的問題。
  4. 清理卷題重複、孤立星號、孤立「序」、重複按語/cross-volume 參照。
  5. 修正 REVIEW 指出的具體字詞（只改 display_source/translation，source 受底本守門保護）。
"""
import io, json, os, re
from collections import Counter

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(B, '定稿', 'yeshu.jsonl')
rows = [json.loads(x) for x in io.open(P, encoding='utf-8') if x.strip()]

# ---------- 1. 删除解析残渣列 ----------
DROP = {
    'YE-G01-1-g8089',              # 空泛「前文」占位
    '04b_卷一之四_0030-g52729',     # 括注重复抽出
    '05a_卷一之五_0001-g57550',
    '06a_卷一之六_0018-g71919',
    '06b_卷一之六_0010-g75900',
    '06b_卷一之六_0035-g78620',
    '06a_卷一之六_0046-g74685',     # 「一者法是」重复
    '01a_卷一之一_0003-g233079',    # 「底本重出」工作纪录
}
before = len(rows)
rows = [r for r in rows if r['key'] not in DROP]
print('刪除解析殘渣列 %d：%s' % (before - len(rows), sorted(DROP)))

# ---------- helpers ----------
def apply_text(r, old, new, where='text'):
    """只改顯示層與譯文；yeshu 的 source 受底本比值保護。"""
    count = 0
    for f in ('display_source', 'translation'):
        if where in ('text', f):
            v = r.get(f) or ''
            if old in v:
                r[f] = v.replace(old, new)
                count += 1
    for s in (r.get('segments') or []):
        for f in ('display_source', 'translation'):
            if where in ('text', f):
                v = s.get(f) or ''
                if old in v:
                    s[f] = v.replace(old, new)
                    count += 1
    return count

def apply_regex(r, pat, new, where='text'):
    count = 0
    rx = re.compile(pat)
    for f in ('display_source', 'translation'):
        if where in ('text', f):
            v = r.get(f) or ''
            nv = rx.sub(new, v)
            if nv != v:
                r[f] = nv
                count += 1
    for s in (r.get('segments') or []):
        for f in ('display_source', 'translation'):
            if where in ('text', f):
                v = s.get(f) or ''
                nv = rx.sub(new, v)
                if nv != v:
                    s[f] = nv
                    count += 1
    return count

idx = {r['key']: r for r in rows}
changed = Counter()

# ---------- 2. 具體字詞／按語修正 ----------
FIXES = [
    ('00_卷首_0000-1', '底本卍新纂大日本續藏經第冊。', '底本卍新纂大日本續藏經第41冊。', 'text', '冊數'),
    ('03b_卷一之三_0001', '半尸迦國', '半迦尸國', 'text', '迦尸國'),
    ('03b_卷一之三_0001', '半個尸迦國', '半個迦尸國', 'text', '迦尸國譯'),
    ('業疏-G02', '解善惡。言議律差阿難', '解善惡言議。律差阿難', 'text', '言議句讀'),
    ('業疏-G02', '善惡言義（原文「議」字，《資持記》指出律本作「義」）',
     '善惡言議（原文「議」字，《資持記》指出律本作「義」）', 'text', '言議譯'),
    ('04b_卷一之四_0030', '昔記謾解', '昔記謖解', 'text', '謖解'),
    ('06b_卷一之六_0055', '（見本書卷四之五）', '', 'text', '跨冊參照'),
    ('05a_卷一之五_0014', '《業疏》前文（卷一之三）云', '《濟緣記》下文（卷一之六）云',
     'translation', '校按出處'),
    ('01a_卷一之一_0012', '當作「願師」〕', '當作「願師」，今依之逕改〕', 'translation', '順師按'),
    ('01a_卷一之一_0003-g28718', '集法緣成篇第一。集法緣成篇第一。',
     '集法緣成篇第一。', 'text', '重複篇題'),
    ('01a_卷一之一_0003-g121337', '諸戒受法篇第三。諸戒受法篇第三。',
     '諸戒受法篇第三。', 'text', '重複篇題'),
    ('01a_卷一之一_0003-g278646', '諸眾安居法篇第六。諸眾安居法篇第六。',
     '諸眾安居法篇第六。', 'text', '重複篇題'),
    ('01a_卷一之一_0003-g307940', '懺六聚法篇第九。懺六聚法篇第九。',
     '懺六聚法篇第九。', 'text', '重複篇題'),
]
for key, old, new, where, note in FIXES:
    r = idx.get(key)
    if not r:
        continue
    n = apply_text(r, old, new, where)
    if n:
        changed[note] += n
        print('  %s %s' % (key, note))

# 卷首孤立「序」與目錄星號
r = idx.get('00_卷首_0003-1')
if r:
    apply_text(r, '\n\n序', '', 'display_source')
    apply_text(r, '述　序', '述', 'translation')
    changed['孤立序'] += 1
r = idx.get('01a_卷一之一_0003-g2471')
if r:
    changed['星號'] += apply_regex(r, r'。\*', '。')

# 「就事是中」誤譯（只改譯文，原文保留底本）
r = idx.get('01a_卷一之一_0003-g75155')
if r:
    n = apply_text(r, '就事而言，此是中品。',
                   '在「事是」（所辦之事如法）這一門之中。', 'translation')
    changed['就事是中'] += n

# ---------- 3. 重建 vol / chunk / g 列 key ----------
VOLNUM = {'一': '一', '二': '二', '三': '三', '四': '四'}
CHUNK_BASE = {
    '卷一之一': '01', '卷一之二': '02', '卷一之三': '03', '卷一之四': '04',
    '卷一之五': '05', '卷一之六': '06',
    '卷二之一': '07', '卷二之二': '08', '卷二之三': '09', '卷二之四': '10',
    '卷二之五': '11',
    '卷三之一': '12', '卷三之二': '13', '卷三之三': '14', '卷三之四': '15',
    '卷三之五': '16', '卷三之六': '17',
    '卷四之一': '18', '卷四之二': '19', '卷四之三': '20', '卷四之四': '21',
    '卷四之五': '22',
}
KEY_CHUNK = re.compile(r'^\d+[a-z]?_卷([一二三四])(之[一二三四五六])?')
SRC_CHUNK = re.compile(r'卷([一二三四])(之[一二三四五六])?')

def key_vol_chunk(key):
    m = KEY_CHUNK.match(key or '')
    if not m:
        return None, None
    v = '卷' + m.group(1)
    c = v + (m.group(2) or '')
    return v, c

def src_vol_chunk(src):
    m = SRC_CHUNK.search(src or '')
    if not m:
        return None, None
    v = '卷' + m.group(1)
    if not m.group(2):
        return v, None
    return v, v + m.group(2)

# 锚点：有明确 key 小卷的非 g 列
anchors = []
for r in rows:
    v, c = key_vol_chunk(r['key'])
    if v and c and '-g' not in r['key']:
        anchors.append((r['raw_start'], v, c))

def nearest(raw):
    best = None
    for a, v, c in anchors:
        if a <= raw:
            best = (v, c)
        else:
            break
    return best or ('卷一', '卷一之一')

# 第一個明確卷二殘片；之後 key=卷一 但無卷題的 g 列，一律依前後文小卷歸位
FIRST_FOREIGN_RAW = 80771

def new_key_for(oldkey, vol, chunk):
    m = re.match(r'^(\d+[a-z]?)_卷[一二三四]之[一二三四五六]_(\d+)(.*)$', oldkey)
    if not m:
        return oldkey
    old_prefix, num, tail = m.groups()
    letter = old_prefix[2:] or 'a'
    return '%s_%s_%s%s' % (CHUNK_BASE[chunk] + letter, chunk, num, tail)

seen_keys = set(r['key'] for r in rows)
reclassified = []
chunk_fixed = 0
for r in rows:
    oldkey = r['key']
    kv, kc = key_vol_chunk(oldkey)
    sv, sc = src_vol_chunk(r.get('source') or '')
    if not sc:
        sv = None
    if '-g' in oldkey:
        # g 列優先信任 source 內明確卷題；跨過卷二起點後，key=卷一 的無題殘片依前後文歸位
        if sc:
            vol, chunk = sv, sc
        elif kv == '卷一' and r['raw_start'] > FIRST_FOREIGN_RAW:
            vol, chunk = nearest(r['raw_start'])
        else:
            vol, chunk = ((kv, kc) if kc else None) or nearest(r['raw_start'])
        nk = new_key_for(oldkey, vol, chunk)
        if nk != oldkey:
            if nk in seen_keys:
                nk += '-x'
            seen_keys.add(nk)
            r['key'] = nk
            reclassified.append((oldkey, nk))
    else:
        vol, chunk = ((kv, kc) if kc else None) or (('卷首' in oldkey) and ('卷一', '卷首')) or nearest(r['raw_start'])
    if oldkey.startswith('00_卷首'):
        vol, chunk = '卷一', '卷首'
    if r.get('vol') != vol:
        r['vol'] = vol
    if r.get('chunk') != chunk:
        r['chunk'] = chunk
        chunk_fixed += 1

print('g 列改卷/小卷 %d，chunk 重標 %d' % (len(reclassified), chunk_fixed))
for a, b in reclassified:
    print('  %s -> %s' % (a, b))

# ---------- 寫回 ----------
with io.open(P, 'w', encoding='utf-8') as f:
    for r in rows:
        f.write(json.dumps(r, ensure_ascii=False) + '\n')

print('共 %d 列（原 %d）' % (len(rows), before))
print('修正統計：', dict(changed))
