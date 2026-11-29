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

PROMPT = '''## 提示詞（把整份材料交給 AI，照下面做）

請將下面古典佛典翻譯為準確、自然、像白話講解一樣好懂的現代漢語。

【基本原則】
1. 考據求真：先核對母本經律與南山宗疏記（如《行事鈔》《羯磨疏》《資持記》《濟緣記》）以確保名相與典故精準；真無實據、沒把握處維持原意並標「存疑待查」，不要猜寫。
2. 層次與段落：保留【鈔文】、【記文】標記與原典自注（以〔原注：……〕譯出），勿把後代記文預先塞進前層鈔文；善用「（）」作白話補註，譯文長段請適度使用換行（\\n\\n）分段，務求口語流暢（疏記略引前文如「某下」時，直接還原該句再譯）。
3. 續檔對照（若材料末附有對位參考或已收詞目）：僅供核對用勿重譯，專名與前檔統一，已收詞目不重複收錄。

【輸出格式】
先簡要條列各段（依 ## 後代號標示）的考據依據或「存疑待查」說明（無問題寫「無誤」），再於文末輸出 JSONL（勿加 code fence；凡含「存疑待查」者 status 填 "uncertain"，translation 留空、glossary 填 []）：

<<<JSONL_START>>>
{"key":"僅填##後的純代號","status":"ok|uncertain","note":"ok留空；uncertain簡述存疑處","translation":"ok時填完整白話（可含\\n\\n分段）；否則留空","glossary":[{"term":"純詞目（無難詞時填[]）","desc":"依本宗正釋之獨立簡明釋義"}]}
<<<JSONL_END>>>
'''


def han(s):
    return len(HAN.findall(s or ''))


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
            secs.append(dict(key='P' + p, kind='記', text=jmap[p]))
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
    blocks = []
    for u in units:
        if u['h'] <= LIMIT:
            blocks.append(dict(secs=u['secs'], units=[u['id']]))
            continue
        chao = [s for s in u['secs'] if s['kind'] == '鈔']
        ji = [s for s in u['secs'] if s['kind'] == '記']
        parts, cur, curh = [], list(chao), sum(s['h'] for s in chao)
        for s in ji:
            if s['h'] > LIMIT:
                if cur:
                    parts.append(cur)
                    cur, curh = [], 0
                parts.append([s])
                continue
            if curh + s['h'] > LIMIT and any(x['kind'] == '記' for x in cur):
                parts.append(cur)
                cur, curh = [], 0
            cur.append(s)
            curh += s['h']
        if cur:
            parts.append(cur)
        for p in parts:
            blocks.append(dict(secs=p, units=[u['id']]))
    return blocks


def pack(blocks):
    bh = [sum(s['h'] for s in b['secs']) for b in blocks]
    nb = len(blocks)
    cum = [0]
    for x in bh:
        cum.append(cum[-1] + x)
    INF = 10 ** 9
    dp, prev = {0: 0}, {}
    for e in range(1, nb + 1):
        best, bs = INF, None
        if bh[e - 1] > LIMIT:
            if e - 1 in dp and dp[e - 1] + 1 < best:
                best, bs = dp[e - 1] + 1, e - 1
        else:
            total, st = 0, e - 1
            while st >= 0 and total + bh[st] <= LIMIT:
                total += bh[st]
                if st in dp:
                    cand = dp[st] + 1
                    if cand < best or (cand == best and (bs is None or st < bs)):
                        best, bs = cand, st
                st -= 1
        if bs is not None:
            dp[e] = best
            prev[e] = bs
    groups, e = [], nb
    while e > 0:
        groups.append((prev[e], e))
        e = prev[e]
    groups.reverse()
    return [blocks[a:b] for a, b in groups]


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
              '- 每檔上限 1000 漢字；大單元只沿 CBETA 段落邊界分檔，單一段落過大不切。',
              '- 若本檔只有記文、而所釋鈔文已分在前檔，檔末會附〔對位參考鈔文（勿譯）〕供 AI 對照，不翻譯、不輸出。',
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

            # 對位參考：本檔單元中被拆在前檔（不在本檔）的鈔文
            refs, seen = [], set()
            for b in group:
                for uid in b['units']:
                    u = [x for x in units if x['id'] == uid][0]
                    if not any(s['kind'] == '記' and s['key'] in sec_keys for s in u['secs']):
                        continue  # 本檔沒有這個單元的記文，不用參考
                    for s in u['secs']:
                        if s['kind'] == '鈔' and s['key'] not in sec_keys and s['key'] not in seen:
                            seen.add(s['key'])
                            refs.append(s)

            lines = ['# %s 重翻材料（%02d／%02d）' % (scope, i, total), '', PROMPT, '---', '',
                     '## 材料說明（勿輸出）', '',
                     '- 依《行事鈔資持記》%s 的編排對位順序；`##` 後面是代號（JSONL 的 key）。' % scope,
                     '- 【鈔文】是《行事鈔》舊分段，【記文】是《資持記》CBETA 段落；都要翻。',
                     '- 原文照錄，不改字；本檔原文合計約 %d 字。' % hsum,
                     '- 本檔單元：%s' % '、'.join(uids)]
            if sc['head_note'] and ('P' + sc['first_p']) in sec_keys:
                lines.append('- （篇首科文，不譯）' + sc['head_note'])
            lines += ['', '---', '']
            for s in secs:
                label = '【鈔文】' if s['kind'] == '鈔' else '【記文】'
                lines += ['## %s' % s['key'], '', label + s['text'], '']
            if refs:
                lines += ['---', '', '〔對位參考鈔文（勿譯）〕',
                          '', '以下鈔文是本檔記文所解釋、但原文已在前檔的內容，只供對照：',
                          '請不要翻譯、也不要輸出這幾段；只用在核對用詞與名相。', '']
                for s in refs:
                    lines += ['〔參考：%s〕' % s['key'], '', '【鈔文】' + s['text'], '']
            fn = '%s_%02d.md' % (scope, i)
            io.open(os.path.join(OUT, fn), 'w', encoding='utf-8', newline='\n').write(
                '\n'.join(lines).rstrip() + '\n')
        print('%s: units %d, sections %d, files %d' % (scope, len(units), all_secs, total))

    io.open(os.path.join(OUT, 'README.md'), 'w', encoding='utf-8', newline='\n').write(
        '\n'.join(readme) + '\n')
    print('WROTE', OUT)


if __name__ == '__main__':
    main()
