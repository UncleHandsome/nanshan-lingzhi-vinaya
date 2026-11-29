# -*- coding: utf-8 -*-
"""行事鈔資持記 第04–30篇（篇4～篇30）重翻材料，2200 字上限，四階段合併。

資料：
* 鈔文：定稿/xingshichao.jsonl（raw_start > 資持記 P321 結尾之後）
* 記文：定稿/zhichi_cbeta.jsonl unit 322–4506（4507 為卷末校注，不譯）
* 對位：unit 的 chao 候選（舊 row 對位），貪婪配給、每筆鈔文只用一次
四階段：
  1) 鈔文＋記文合成單位（依序）
  2) 拆大單元（>2200；後半塊附鈔文勿譯參考）
  3) 照順序合成單元包（≤2200）
  4) 不照順序湊成 ≤2200 字一檔
"""
import importlib.util
import io
import json
import os

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
spec = importlib.util.spec_from_file_location(
    'mat0003', os.path.join(B, '_src', 'mk_pian_0003_translate_materials.py'))
M = importlib.util.module_from_spec(spec)
spec.loader.exec_module(M)
M.LIMIT = 2200

OUT = os.path.join(B, '行事鈔資持記_翻譯材料_第04_30篇_20261130')
CB = os.path.join(B, '定稿', 'zhichi_cbeta.jsonl')
XS = os.path.join(B, '定稿', 'xingshichao.jsonl')
PROMPT = '''## 提示詞

翻成白話文　沒把握的地方去查母本經律與南山宗疏記
'''

HAN = M.han


def load(p):
    return [json.loads(l) for l in io.open(p, encoding='utf-8') if l.strip()]


def num(k):
    d = ''.join(ch for ch in str(k) if ch.isdigit())
    return int(d) if d else -1


def main():
    cb = {str(u['key']): u for u in load(CB)}
    xs = load(XS)
    # 鈔文：排除已做過的篇1–3（P321 結尾之前）；以 raw_start 分界
    z = {str(r['key']): r for r in load(os.path.join(B, '定稿', 'zhichi.jsonl'))}
    cut_raw = 56386  # P321 raw_end（資持記座標）
    # 行事鈔 row 的座標不可與資持記比較；改用「已用過的最大鈔 key」
    used_keys = set()
    for uk in list(cb):
        pass
    # 篇1–3 用過的鈔 key：取舊 pairs 對位的 chao keys
    pj = json.load(io.open(os.path.join(B, '定稿', '對位結果_20261125',
                                        'pairs_v2_index_before_pian23web_20261130.json'),
                           encoding='utf-8'))
    for k in pj['chao2ji']:
        used_keys.add(str(k))
    rows = []
    for r in xs:
        k = str(r.get('key'))
        n = num(k)
        # 已做過的篇1–3：鈔1–179 及 GAP01／GAP02 補段
        if (n > 0 and n <= 179) or k.startswith('GAP01') or k == 'GAP02':
            continue
        rows.append(r)
    rows.sort(key=lambda r: num(r['key']))
    row_by_key = {str(r['key']): r for r in rows}
    print('剩餘鈔文 rows', len(rows))

    units_cb = [cb[str(i)] for i in range(322, 4507)]
    print('剩餘記文 units', len(units_cb))

    # 1) 合成單位（貪婪配鈔）
    used = set()
    units = []
    for u in units_cb:
        cand = []
        for c in (u.get('chao') or []):
            c = str(c)
            if c in used or c not in row_by_key:
                continue
            cand.append(c)
        cand.sort(key=num)
        # 只取本地鄰近的候選（避免舊對位跨段殘留）
        if cand:
            base = num(cand[0])
            cand = [c for c in cand if num(c) <= base + 40]
        claimed = [row_by_key[c] for c in cand]
        claimed.sort(key=lambda r: int(r.get('raw_start') or 0))
        for c in cand:
            used.add(c)
        secs = []
        for r in claimed:
            txt = (r.get('display_source') or r.get('source') or '').strip()
            secs.append(dict(key='鈔' + str(r['key']), kind='鈔', text=txt, h=HAN(txt)))
        txt = (u.get('source') or '').strip()
        secs.append(dict(key='P' + str(u['key']), kind='記', text=txt, h=HAN(txt)))
        units.append(dict(id='u%04d' % len(units), secs=secs,
                          h=sum(s['h'] for s in secs), _rows=claimed))

    # 以單位第一個記文 key 作位置（單位本身依 322→4506 書序）
    def first_chao_raw(u):
        ch = [int(r['raw_start'] or 0) for r in u['_rows']] if u.get('_rows') else []
        return min(ch) if ch else None

    for u in units:
        # 保留原 rows 供排序
        pass
    # 重新以「申報之鈔 row 的 raw_start」把多餘鈔文插回書序
    left = [r for r in rows if str(r['key']) not in used]
    print('未配到單位的鈔文', len(left))
    left.sort(key=lambda r: int(r.get('raw_start') or 0))
    li = 0
    seq = []
    for u in units:
        firsts = [int(r.get('raw_start') or 0) for r in u.get('_rows') or []]
        if firsts:
            lim = min(firsts)
            while li < len(left) and int(left[li].get('raw_start') or 0) < lim:
                txt = (left[li].get('display_source') or left[li].get('source') or '').strip()
                seq.append(dict(id='x%04d' % li,
                                secs=[dict(key='鈔' + str(left[li]['key']), kind='鈔',
                                           text=txt, h=HAN(txt))], h=HAN(txt)))
                li += 1
        seq.append(u)
    while li < len(left):
        txt = (left[li].get('display_source') or left[li].get('source') or '').strip()
        seq.append(dict(id='x%04d' % li,
                        secs=[dict(key='鈔' + str(left[li]['key']), kind='鈔',
                                   text=txt, h=HAN(txt))], h=HAN(txt)))
        li += 1
    units = seq

    # 2–4) 四階段
    blocks = M.make_blocks(units)
    files = M.pack(blocks)
    print('units %d、sections %d、files %d' % (
        len(units), sum(len(u['secs']) for u in units), len(files)))

    if not os.path.isdir(OUT):
        os.makedirs(OUT)
    for fn in os.listdir(OUT):
        if fn.endswith('.md'):
            os.remove(os.path.join(OUT, fn))
    total_han = 0
    for i, group in enumerate(files, 1):
        secs = []
        for b in group:
            secs += b['secs']
        hsum = sum(s['h'] for s in secs)
        total_han += hsum
        sec_keys = {s['key'] for s in secs}
        refs, seen = [], set()
        for b in group:
            for s in (b.get('refs') or []):
                if s['key'] not in sec_keys and s['key'] not in seen:
                    seen.add(s['key'])
                    refs.append(s)
        lines = ['# 第04–30篇 重翻材料（%02d／%02d）' % (i, len(files)), '', PROMPT,
                 '---', '']
        if refs:
            lines += ['〔對位參考鈔文（勿譯）〕', '',
                      '以下鈔文是本檔記文所解釋、但原文在別處的內容，只供對照：',
                      '請不要翻譯、也不要輸出。', '']
            for s in refs:
                lines += ['〔參考：%s〕' % s['key'], '', '【鈔文】' + s['text'], '']
            lines += ['---', '']
        for s in secs:
            label = '【鈔文】' if s['kind'] == '鈔' else '【記文】'
            lines += ['## %s' % s['key'], '', label + s['text'], '']
        io.open(os.path.join(OUT, '合編_%03d.md' % i), 'w', encoding='utf-8',
                newline='\n').write('\n'.join(lines).rstrip() + '\n')
    readme = ['# 行事鈔資持記 第04–30篇 重翻材料（2200 字上限）', '',
              '- 鈔文＋記文（CBETA 段落）依對位順序合併，四階段合併成檔。',
              '- 記文＝CBETA 段落整段不切；>2200 的單段仍自成一檔。',
              '- 檔數 %d、漢字 %d。' % (len(files), total_han), '']
    io.open(os.path.join(OUT, 'README.md'), 'w', encoding='utf-8',
            newline='\n').write('\n'.join(readme))
    print('WROTE', OUT, 'files', len(files), 'han', total_han)


if __name__ == '__main__':
    main()
