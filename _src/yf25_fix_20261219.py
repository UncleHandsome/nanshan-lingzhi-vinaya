# -*- coding: utf-8 -*-
"""yf25：回退 yf24 對戒疏 108 列 segments 的誤去重（那些是段首「律文」引文，非重複前綴），
只保留 0015 座標重疊修正；yeshu 的 yf24 修正（04b_0008 異文、86 列空 segments 補齊）不變。"""
import io, json, os, shutil, re

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HAN = re.compile(r'[\u4e00-\u9fff]')
han = lambda s: ''.join(HAN.findall(s or ''))

def load(p):
    with io.open(p, encoding='utf-8') as f:
        return [json.loads(x) for x in f if x.strip()]

def dump(p, rows):
    with io.open(p, 'w', encoding='utf-8', newline='\n') as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + '\n')

pj = os.path.join(B, '定稿', 'jieshu.jsonl')
bk = os.path.join(B, '定稿', '_舊_jieshu_before_yf24_20261219.jsonl')
rows = load(bk)   # 回到 yf24 前
n15 = 0
for r in rows:
    if r['key'] == '00_卷首_0015':
        assert r['raw_start'] == 1906 and r['raw_end'] == 1921
        r['raw_end'] = 1919
        for k in ('source', 'display_source'):
            assert r[k].endswith('行宗記目錄'), r[k]
            r[k] = r[k][:-2]
        s0 = r['segments'][0]
        s0['source'] = s0['source'][:-2]
        if s0.get('display_source'):
            s0['display_source'] = s0['display_source'][:-2]
        n15 += 1
        print('0015 fixed:', r['source'], r['raw_start'], r['raw_end'])
assert n15 == 1
dump(pj, rows)
# 備份目前（yf24 誤改版）另存
cur = os.path.join(B, '定稿', '_舊_jieshu_yf24_bad_20261219.jsonl')
if not os.path.exists(cur):
    shutil.copy2(pj, cur)

# 驗證
base = han(io.open(os.path.join(B, 'TXT_句讀校定', 'jieshu.txt'), encoding='utf-8').read())
for r in rows:
    assert han(r['source']) == base[r['raw_start']:r['raw_end']], r['key']
for i in range(1, len(rows)):
    assert rows[i]['raw_start'] >= rows[i - 1]['raw_end'], rows[i]['key']
print('jieshu ok', len(rows))
