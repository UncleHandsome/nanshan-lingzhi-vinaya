# -*- coding: utf-8 -*-
"""行事鈔資持記 卷首～第03篇：重翻翻譯材料（依 AI 對位）。

重點：
* 新翻譯提示詞（白話講解版，續檔對照規則）。
* 每檔照對位順序：`## 鈔N` / `## Pxxx`。
* 上限 1000 漢字/檔；大單元只沿 CBETA 段落邊界分檔，單一段落過大不切。
* 若某單元的鈔文被切在前檔、本檔只有記文，則在本檔末尾附
  〔對位參考鈔文（勿譯）〕，讓 AI 對照用（不翻譯、不輸出）。
"""
import io
import json
import os
import re
import sys

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(B, '_src'))

SRC01 = os.path.join(B, '行事鈔資持記_分段材料_卷首_第01篇_20261129')
SRC23 = os.path.join(B, '行事鈔資持記_原文重編材料_第02_03篇_20261129')
OUT = os.path.join(B, '行事鈔資持記_翻譯材料_卷首_第03篇_20261129')
LIMIT = 1000

HAN = re.compile(r'[\u4e00-\u9fff]')
HEAD_RE = re.compile(r'^(\d+\s*)?釋[\u4e00-\u9fff]{1,8}篇(?:\([^)]*\))?\s*釋[\u4e00-\u9fff]{1,8}篇\s*')

PROMPT = '''## 提示詞

翻成白話文　沒把握的地方去查母本經律與南山宗疏記
'''


def han(s):
    return len(HAN.findall(s or ''))


def chunk_text(text, limit):
    """超過上限的單一 CBETA 段落：沿句末標點切成 ≤limit 漢字的片段；切不開才硬切。"""
    units = [u for u in re.findall(r'[^。！？；…]*[。！？；…]*', text or '') if u]
    chunks, cur, curh = [], '', 0
    for u in units:
        hu = han(u)
        if hu > limit:
            if cur:
                chunks.append(cur)
                cur, curh = '', 0
            buf, bh = '', 0
            for ch in u:
                is_han = '\u4e00' <= ch <= '\u9fff'
                inc = 1 if is_han else 0
                if bh + inc > limit and buf:
                    chunks.append(buf)
                    buf, bh = '', 0
                buf += ch
                bh += inc
            if buf:
                cur, curh = buf, bh
            continue
        if curh + hu > limit and cur:
            chunks.append(cur)
            cur, curh = '', 0
        cur += u
        curh += hu
    if cur:
        chunks.append(cur)
    return [c for c in chunks if han(c)]


def load_scope_0001(scope):
    mat = json.load(io.open(os.path.join(SRC01, '%s_分段對照.json' % scope), encoding='utf-8'))
    al = json.load(io.open(os.path.join(SRC01, '%s_對位.json' % scope), encoding='utf-8'))
    cmap = {c['key']: c['source'] for c in mat['chao']}
    jmap = {u['p']: u['source'] for u in mat['ji']}
    head_note = ''
    first_p = mat['ji'][0]['p']
    if scope == '第01篇':
        m = HEAD_RE.match(jmap[first_p])
        if m:
            head_note = m.group(0).strip()
            jmap[first_p] = jmap[first_p][m.end():].strip()
    units = []
    for u in al['units']:
        secs = []
        for k in u['chao']:
            secs.append(dict(key='鈔' + k, kind='鈔', text=cmap[k]))
        for p in u['ji']:
            txt = jmap[p]
            if han(txt) > LIMIT:
                for ci, ch in enumerate(chunk_text(txt, LIMIT), 1):
                    secs.append(dict(key='P%s-%d' % (p, ci), kind='記', text=ch))
            else:
                secs.append(dict(key='P' + p, kind='記', text=txt))
        for s in secs:
            s['h'] = han(s['text'])
        units.append(dict(id=u['id'], secs=secs, h=sum(s['h'] for s in secs)))
    return dict(scope=scope, units=units, first_p=first_p, head_note=head_note)


def load_scope_0203(no):
    mat = json.load(io.open(os.path.join(SRC23, '材料對照.json'), encoding='utf-8'))
    ch = [c for c in mat['chapters'] if c['no'] == no][0]
    al = json.load(io.open(os.path.join(SRC23, '對位_第%02d篇.json' % no), encoding='utf-8'))
    cmap = {r['key']: r['source'] for r in ch['chao']}
    jmap = {u['p']: u['source'] for u in ch['ji']}
    first_p = ch['ji'][0]['p']
    m = HEAD_RE.match(ch['ji'][0].get('full') or '')
    head_note = m.group(0).strip() if m else ''
    units = []
    for u in al['units']:
        secs = []
        for k in u['chao']:
            secs.append(dict(key='鈔' + k, kind='鈔', text=cmap[k]))
        for p in u['ji']:
            secs.append(dict(key='P' + p, kind='記', text=jmap[p]))
        for s in secs:
            s['h'] = han(s['text'])
        units.append(dict(id=u['id'], secs=secs, h=sum(s['h'] for s in secs)))
    return dict(scope='第%02d篇' % no, units=units, first_p=first_p, head_note=head_note)


def make_blocks(units):
    """步驟2：拆大單元（>1000）成數塊；後半塊前面附上所屬鈔文（勿譯參考）。"""
    blocks = []
    for u in units:
        chao = [s for s in u['secs'] if s['kind'] == '鈔']
        if u['h'] <= LIMIT:
            blocks.append(dict(secs=u['secs'], units=[u['id']], refs=[]))
            continue
        parts, cur, curh = [], [], 0
        for s in u['secs']:
            if curh + s['h'] > LIMIT and cur:
                parts.append(cur)
                cur, curh = [], 0
            cur.append(s)
            curh += s['h']
        if cur:
            parts.append(cur)
        for pi, p in enumerate(parts):
            need_ref = pi > 0 and not any(x['kind'] == '鈔' for x in p)
            blocks.append(dict(secs=p, units=[u['id']],
                               refs=list(chao) if need_ref else []))
    return blocks


def pack(blocks):
    """三段式：
    1) 先照順序把 block 合併成「單元」(packet，≤1000 字)。
    2) 再把這些單元不照順序湊成 ≤1000 字一檔（不再拆）。
    """
    order = {id(b): i for i, b in enumerate(blocks)}

    def bh(b):
        return sum(s['h'] for s in b['secs'])

    # 1) 照順序合併成單元
    packets, cur, curh = [], [], 0
    for b in blocks:
        h = bh(b)
        if h > LIMIT:
            if cur:
                packets.append(cur)
                cur, curh = [], 0
            packets.append([b])
            continue
        if curh + h > LIMIT:
            packets.append(cur)
            cur, curh = [], 0
        cur.append(b)
        curh += h
    if cur:
        packets.append(cur)

    # 2) 不照順序把單元湊成檔
    bins, normal = [], []
    for p in packets:
        h = sum(bh(b) for b in p)
        if h > LIMIT:
            bins.append(dict(packets=[p], used=h))
        else:
            normal.append((h, p))
    normal.sort(key=lambda x: (-x[0], order[id(x[1][0])]))
    for h, p in normal:
        placed = False
        for bn in bins:
            if bn['used'] + h <= LIMIT:
                bn['packets'].append(p)
                bn['used'] += h
                placed = True
                break
        if not placed:
            bins.append(dict(packets=[p], used=h))

    for bn in bins:
        bn['packets'].sort(key=lambda p: order[id(p[0])])
    bins.sort(key=lambda bn: order[id(bn['packets'][0][0])])
    files = []
    for bn in bins:
        fs = []
        for p in bn['packets']:
            fs += p
        files.append(fs)
    return files


def main():
    if not os.path.isdir(OUT):
        os.makedirs(OUT)
    for fn in os.listdir(OUT):
        if fn.endswith('.md'):
            os.remove(os.path.join(OUT, fn))

    io.open(os.path.join(OUT, 'Step1_翻譯提示詞.md'), 'w', encoding='utf-8',
            newline='\n').write('# Step 1｜逐段翻譯提示詞（批次腳本 JSONL 版）\n\n' + PROMPT)
    step2 = os.path.join(B, '行事鈔資持記_翻譯材料_第02_03篇_20261129',
                         'Step2_名相辭典整理提示詞.md')
    if os.path.isfile(step2):
        io.open(os.path.join(OUT, 'Step2_名相辭典整理提示詞.md'), 'w', encoding='utf-8',
                newline='\n').write(io.open(step2, encoding='utf-8').read())

    scopes = [load_scope_0001('卷首'), load_scope_0001('第01篇'),
              load_scope_0203(2), load_scope_0203(3)]

    readme = ['# 行事鈔資持記 卷首～第03篇 重翻翻譯材料', '',
              '- 依 AI 編排對位；每檔：新提示詞＋該批原文（`## 鈔N`／`## Pxxx`，鈔文在前、記文在後）。',
              '- 步驟：對位單位 → 拆大單元（>1000；單一 CBETA 段落本身過大時沿句末切成 -1、-2…）→ 照順序合併成單元包 → 不照順序湊成 ≤1000 字一檔。',
              '- 被拆開的後半，檔前會附〔對位參考鈔文（勿譯）〕，只供對照、不用翻。',
              '']

    for sc in scopes:
        scope = sc['scope']
        units = sc['units']
        blocks = make_blocks(units)
        files = pack(blocks)
        total = len(files)
        all_secs = sum(len(u['secs']) for u in units)
        all_h = sum(u['h'] for u in units)
        readme += ['## %s' % scope, '',
                   '- 單元 %d、段 %d、原文 %d 字、%d 檔。' % (len(units), all_secs, all_h, total), '']
        for i, group in enumerate(files, 1):
            secs, uids = [], []
            for b in group:
                secs += b['secs']
                for uid in b['units']:
                    if uid not in uids:
                        uids.append(uid)
            hsum = sum(s['h'] for s in secs)
            sec_keys = set(s['key'] for s in secs)

            # 對位參考：拆大單元時後半塊要附上它所屬的鈔文（前面，勿譯）
            refs, seen = [], set()
            for b in group:
                for s in b.get('refs') or []:
                    if s['key'] not in sec_keys and s['key'] not in seen:
                        seen.add(s['key'])
                        refs.append(s)

            lines = ['# %s 重翻材料（%02d／%02d）' % (scope, i, total), '', PROMPT, '---', '']
            if refs:
                lines += ['〔對位參考鈔文（勿譯）〕', '',
                          '以下鈔文是上面被拆開的記文所解釋的原文，只供對照：',
                          '請不要翻譯、也不要輸出這幾段；只用在核對用詞與名相。', '']
                for s in refs:
                    lines += ['〔參考：%s〕' % s['key'], '', '【鈔文】' + s['text'], '']
                lines += ['---', '']
            for s in secs:
                label = '【鈔文】' if s['kind'] == '鈔' else '【記文】'
                lines += ['## %s' % s['key'], '', label + s['text'], '']
            fn = '%s_%02d.md' % (scope, i)
            io.open(os.path.join(OUT, fn), 'w', encoding='utf-8', newline='\n').write(
                '\n'.join(lines).rstrip() + '\n')
        print('%s: units %d, sections %d, files %d' % (scope, len(units), all_secs, total))

    io.open(os.path.join(OUT, 'README.md'), 'w', encoding='utf-8', newline='\n').write(
        '\n'.join(readme) + '\n')
    print('WROTE', OUT)


if __name__ == '__main__':
    main()
