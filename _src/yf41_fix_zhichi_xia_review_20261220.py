# -*- coding: utf-8 -*-
"""yf41：資持記卷下四輪 REVIEW 源頭修正（只改定稿，不產生交付物）。"""
import io, json, os, re, shutil
B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
p = os.path.join(B, '定稿', 'zhichi.jsonl')
bk = os.path.join(B, '定稿', '_舊_zhichi_before_yf41_20261220.jsonl')
if not os.path.exists(bk): shutil.copy2(p, bk)
rows = [json.loads(x) for x in io.open(p, encoding='utf-8') if x.strip()]
before = len(rows)
rows = [r for r in rows if r['key'] != '4144']  # 卷末崩壞校注列，全文為 OCR 對字串且譯文空
assert len(rows) == before - 1

REPL = [
    ('一鼓聲間', '一鼓聲聞'),
    ('茶毘經', '荼毘經'),
    ('圖障', '圌障'),
    ('第62則', '前文'),
    ('原大正藏本記文中「一體二寶」為「一體三寶」之訛誤，今據《南山律學辭典》及文義於原文校改為「一體三寶」',
     '底本原作「一體二寶」，今記文已校改為「一體三寶」'),
    ('作「但除式又」，「又」乃「叉」字之訛，今據文義及《南山律學辭典》校改為「式叉」',
     '底本原作「但除式又」，「又」乃「叉」字之訛，今記文已校改為「式叉」'),
    ('「用受可為」之「可」為「何」字之誤，今據文義及《南山律學辭典》校改為「用受何為」',
     '底本原作「用受可為」，今記文已校改為「用受何為」'),
    ('「皮質」為「反質」之誤，今據文義及《南山律學辭典》校改為「反質」',
     '底本原作「皮質」，今記文已校改為「反質」'),
    ('（底本作「次利」，為「次科」之誤）', '（底本原作「次利」，今記文已校改為「次科」）'),
    ('原文「通祭二位」，「祭」字應為「示」字之訛，即「通示二位」',
     '底本原作「通祭二位」，今記文已校改為「通示二位」'),
    ('「賊注」（當為「賊住」之誤）', '「賊注」（底本原誤，今記文已校改為「賊住」）'),
    ('「遂」誤作「道」、「舍」誤作「合」，今依《資持記》校本及《四分律》訂正',
     '底本原作「道」「合」，今記文已校改為「遂」「舍」'),
    ('使我（「戒」為「我」之誤）', '使我（底本原誤作「戒」，今記文已校改為「我」）'),
]
ID_RE = re.compile(r'（即 (?:GAP72|1104)-[^）]*）')
NUM_RE = re.compile(r'^\d+\s+(釋)')
n = 0
for r in rows:
    for f in ('source', 'display_source', 'translation'):
        v = r.get(f) or ''
        for old, new in REPL:
            if old in v: r[f] = v.replace(old, new); n += 1; v = r[f]
        v2 = ID_RE.sub('', v)
        if v2 != v: r[f] = v2; n += 1; v = v2
        if f in ('source', 'display_source'):
            v2 = NUM_RE.sub(r'\1', v)
            if v2 != v: r[f] = v2; n += 1
        if f == 'translation':
            v2 = v.replace('大藏經', '大正藏')
            if v2 != v: r[f] = v2; n += 1
    for s in (r.get('segments') or []):
        for f in ('source', 'display_source', 'translation'):
            v = s.get(f) or ''
            for old, new in REPL:
                if old in v: s[f] = v.replace(old, new); n += 1; v = s[f]
            v2 = ID_RE.sub('', v)
            if v2 != v: s[f] = v2; n += 1; v = v2
            if f in ('source', 'display_source'):
                v2 = NUM_RE.sub(r'\1', v)
                if v2 != v: s[f] = v2; n += 1
            if f == 'translation':
                v2 = v.replace('大藏經', '大正藏')
                if v2 != v: s[f] = v2; n += 1
with io.open(p, 'w', encoding='utf-8', newline='\n') as f:
    for r in rows: f.write(json.dumps(r, ensure_ascii=False) + '\n')
print('deleted 4144; fixes', n, 'rows', len(rows))
