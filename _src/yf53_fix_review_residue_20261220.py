# -*- coding: utf-8 -*-
"""yf53：新一批 REVIEW 殘留問題綜合修正（定稿層）。

處理：
  1. xingshichao GAP87-2：譯文末尾「以下為逐條反覆核校 CBETA…」工作紀錄 → 刪除。
  2. zhichi 14030：譯文開頭「（本段註釋《行事鈔》…大意為：…）」冗餘草稿摘要 → 刪除。
  3. jieshu 00_卷首_0004：「近護（末田地）」→「近護（優波毱多）」（REVIEW：近護即優波毱多）。
  4. zhichi 12205：「尼說太僧」→「尼說大僧」（形近誤字，REVIEW batch_42）。
  5. jieshu 19b_卷四下之一_0009-g366631：display_source「皃律」→「皃」（「律」為下一列殘標）。

所有改動同步 row 與 segments；不改 source 漢字座標（守門底本比對）。

執行：python -X utf8 _src/yf53_fix_review_residue_20261220.py
"""
import io, json, os, re

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

def load(book):
    p = os.path.join(B, '定稿', book + '.jsonl')
    return [json.loads(x) for x in io.open(p, encoding='utf-8') if x.strip()]

def save(book, rows):
    p = os.path.join(B, '定稿', book + '.jsonl')
    with io.open(p, 'w', encoding='utf-8') as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + '\n')

def apply_text(r, field, old, new, label):
    v = r.get(field) or ''
    if old not in v:
        return 0
    nv = v.replace(old, new)
    r[field] = nv
    for s in (r.get('segments') or []):
        if field in s and old in (s.get(field) or ''):
            s[field] = s[field].replace(old, new)
    print('  %s %s: %s' % (label, r['key'], field))
    return 1

# ---------- 1. xingshichao GAP87-2 ----------
xs = load('xingshichao')
n = 0
for r in xs:
    if r['key'] == 'GAP87-2':
        t = r.get('translation') or ''
        marker = '以下為逐條反覆核校 CBETA'
        p = t.find('\n\n' + marker)
        if p >= 0:
            r['translation'] = t[:p].rstrip()
            for s in (r.get('segments') or []):
                st = s.get('translation') or ''
                q = st.find('\n\n' + marker)
                if q >= 0:
                    s['translation'] = st[:q].rstrip()
            n += 1
            print('  GAP87-2 工作紀錄已刪')
save('xingshichao', xs)

# ---------- 2. zhichi 14030 ----------
zc = load('zhichi')
for r in zc:
    if str(r.get('key')) == '14030':
        t = r.get('translation') or ''
        m = re.match(r'^（本段註釋《行事鈔》.*?）\s*\n', t, re.S)
        if m:
            r['translation'] = t[m.end():]
            for s in (r.get('segments') or []):
                st = s.get('translation') or ''
                if st.startswith('（本段註釋《行事鈔》'):
                    mm = re.match(r'^（本段註釋《行事鈔》.*?）\s*\n', st, re.S)
                    if mm:
                        s['translation'] = st[mm.end():]
            n += 1
            print('  14030 冗餘摘要已刪')
save('zhichi', zc)

# ---------- 3. jieshu 近護 ----------
js = load('jieshu')
for r in js:
    if r['key'] == '00_卷首_0004':
        n += apply_text(r, 'translation', '近護（末田地）', '近護（優波毱多）', 'jieshu')
save('jieshu', js)

# ---------- 4. zhichi 12205 尼說太僧 ----------
zc = load('zhichi')
for r in zc:
    if str(r.get('key')) == '12205':
        for f in ('source', 'display_source', 'translation'):
            n += apply_text(r, f, '尼說太僧', '尼說大僧', 'zhichi')
save('zhichi', zc)

# ---------- 5. jieshu g366631 皃律 ----------
js = load('jieshu')
for r in js:
    if r['key'] == '19b_卷四下之一_0009-g366631':
        n += apply_text(r, 'display_source', '皃律', '皃', 'jieshu')
save('jieshu', js)

print('共處理 %d 處' % n)
