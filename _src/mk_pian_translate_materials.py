# -*- coding: utf-8 -*-
"""第02、03篇 翻譯材料（批次腳本 JSONL 版）

依「鈔記對位表」的順序分段：一個單元＝一段（或數段）鈔文＋其記文，鈔文與記文同檔。
每檔原文（漢字）不超過 600 字；不足 600 的相鄰單元合併；單元本身超過 600 才切成兩檔。
"""
import io
import itertools
import json
import os
import re

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(B, '行事鈔資持記_原文重編材料_第02_03篇_20261129')
OUT = os.path.join(B, '行事鈔資持記_翻譯材料_第02_03篇_20261129')
LIMITS = {2: 600, 3: 1000}   # 第03篇 上限改 1000 字

HAN = re.compile(r'[\u4e00-\u9fff]')
HEAD_RE = re.compile(r'^(\d+\s*)?釋[\u4e00-\u9fff]{1,8}篇(?:\([^)]*\))?\s*釋[\u4e00-\u9fff]{1,8}篇\s*')

PROMPT = '''## 提示詞（把整份材料交給 AI，照下面做）

請將下面古典佛典翻譯為準確、自然、好懂的白話文；請徹底化為現代流暢語氣，不要保留半文言腔，也不要在「（）」內重複回貼沒有解釋功能的文言原詞。

【基本原則】
1. 考據求真：主動搜尋母本與本宗正統疏記核對，依其正釋保持一貫；「（）」與小辭典的補充皆須有實據（勿憑印象編造舉例或義理），查無把握處切勿猜寫（維持原意並標「存疑待查」）。
2. 保留結構：保留既有的階層標記（如【鈔文】、【記文】）與原典自注（須一併譯出），勿把後代記文重複塞進前層鈔疏裡，也勿擅增引言或閱讀提醒。

【輸出格式】
先簡要條列各段（附有 ## 代號時依 ## 後代號標示；未附時為〔未標號段落〕）的關鍵修正／補註依據或「存疑待查」說明（無問題簡註「無誤」），再於文末輸出固定 JSONL 區塊（勿加 code fence；凡含任何「存疑待查」處，為避免未確認譯文自動發布，status 一律填 "uncertain"，translation 留空且 glossary 填 []）：

<<<JSONL_START>>>
{"key":"僅填##後的純代號（若含「書名/」則去除書名與斜線；未附##時留空）","status":"ok|uncertain","note":"翻譯ok留空；uncertain簡述存疑處","translation":"翻譯ok時填完整白話；否則留空","glossary":[{"term":"純詞目（不含編號或簡稱括號；非uncertain且無難解專詞時整體填[]）","desc":"依本宗正釋、有實據之獨立簡明釋義（勿寫「本段中……」等依賴上下文語句）"}]}
<<<JSONL_END>>>
'''


def han(s):
    return len(HAN.findall(s or ''))


def main():
    mat = json.load(io.open(os.path.join(SRC, '材料對照.json'), encoding='utf-8'))
    # 只清掉本程式產生的「第0X篇_NN.md」舊檔；資料夾裡其他檔案（例如使用者放的 new2.txt）一律保留
    if not os.path.isdir(OUT):
        os.makedirs(OUT)
    else:
        for fn in os.listdir(OUT):
            if re.match(r'^第0\d篇_\d+\.md$', fn):
                os.remove(os.path.join(OUT, fn))

    all_files = []
    for ch in mat['chapters']:
        no = ch['no']
        LIMIT = LIMITS.get(no, 600)
        al = json.load(io.open(os.path.join(SRC, '對位_第%02d篇.json' % no), encoding='utf-8'))
        cmap = {r['key']: r['source'] for r in ch['chao']}
        jmap = {u['p']: u for u in ch['ji']}
        # 篇首科文（從第一段 full 拆出）
        head = ''
        first = ch['ji'][0]
        m = HEAD_RE.match(first.get('full') or '')
        if m:
            head = m.group(0).strip()

        units = []
        for u in al['units']:
            secs = []
            for k in u['chao']:
                secs.append(dict(key='鈔' + k, label='【鈔文】', text=cmap[k], h=han(cmap[k])))
            for p in u['ji']:
                secs.append(dict(key='P' + p, label='【記文】', text=jmap[p]['source'], h=han(jmap[p]['source'])))
            units.append(dict(id=u['id'], secs=secs,
                              h=sum(s['h'] for s in secs),
                              chao=list(u['chao']), ji=list(u['ji'])))

        # 先切「大單元」：超過 600 字的單元，照使用者指定檔數，只在記文 P 段邊界切。
        # 其餘單元整組不動；再把相鄰的組（含大單元切出來的各段）合併成 ≤600 字一檔。
        blocks = []  # dict(secs, units, bigparts=[(uid,pi,n)])
        for u in units:
            chao = [x for x in u['secs'] if x['key'].startswith('鈔')]
            ji = [x for x in u['secs'] if not x['key'].startswith('鈔')]
            if u['h'] <= LIMIT or not ji:
                blocks.append(dict(secs=u['secs'], units=[u['id']], parts=[]))
                continue
            nparts = min(-(-u['h'] // LIMIT), len(ji))
            best = None
            combos = itertools.combinations(range(1, len(ji)), nparts - 1) if nparts > 1 else [()]
            for cuts in combos:
                groups, prev = [], 0
                for c in list(cuts) + [len(ji)]:
                    groups.append(ji[prev:c])
                    prev = c
                sizes = [sum(x['h'] for x in groups[0]) + sum(x['h'] for x in chao)]
                sizes += [sum(x['h'] for x in g) for g in groups[1:]]
                mx = max(sizes)
                if best is None or mx < best[0]:
                    best = (mx, groups)
            groups = best[1]
            for pi, g in enumerate(groups, 1):
                pp = (chao if pi == 1 else []) + g
                blocks.append(dict(secs=pp, units=[u['id']], parts=[(u['id'], pi, len(groups))]))

        # 用 DP 合併相鄰的組，求「檔數最少、每檔 ≤600 字」
        bh = [sum(x['h'] for x in b['secs']) for b in blocks]
        nb = len(blocks)
        cum = [0]
        for x in bh:
            cum.append(cum[-1] + x)
        INF = 10 ** 9
        dp, prev = {0: 0}, {}
        for e in range(1, nb + 1):
            best, bs = INF, None
            # 單獨一個超大組（本身 >600）自成檔案
            if bh[e - 1] > LIMIT:
                if e - 1 in dp and dp[e - 1] + 1 < best:
                    best, bs = dp[e - 1] + 1, e - 1
            # 連續幾個小組合併成一檔（總和 ≤600；途中不得含超大組）
            if bh[e - 1] <= LIMIT:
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
        files = []
        for st, e2 in groups:
            fs, fu, fp = [], [], []
            for b in blocks[st:e2]:
                fs += b['secs']
                for uid in b['units']:
                    if not fu or fu[-1] != uid:
                        fu.append(uid)
                fp += b['parts']
            files.append(dict(secs=fs, units=fu, parts=fp,
                              cont=[p for p in fp if p[1] > 1]))

        total = len(files)
        ch_files = []
        for i, f in enumerate(files, 1):
            title = '第%02d篇 翻譯材料（%02d／%02d）' % (no, i, total)
            lines = ['# ' + title, '', PROMPT, '---', '',
                     '## 材料說明（勿輸出）', '',
                     '- 依「鈔文＋記文」對位順序排列；## 後面是代號，就是 JSONL 的 key。',
                     '- 【鈔文】是《行事鈔》原文，【記文】是《資持記》原文，**兩者都要翻**。',
                     '- 原文照錄，不改字；同一段落的鈔文與記文排在一起。',
                     '- 本檔原文合計約 %d 字。' % sum(sx['h'] for sx in f['secs'])]
            if f['units']:
                lines.append('- 本檔單元：%s' % '、'.join(f['units']))
            if head and any(sx['key'] == 'P' + first['p'] for sx in f['secs']):
                lines.append('- 記文篇首科文（不譯）：%s' % head)
            for uid, pi, np in f['parts']:
                if pi == 1:
                    lines.append('- 單元 %s 原文超過 600 字，照 CBETA 段落（P）邊界分 %d 檔：本檔是第 1/%d 檔。'
                                 % (uid, np, np))
                else:
                    lines.append('- 單元 %s 超過 600 字，分 %d 檔；本檔是第 %d/%d 檔（接續上一檔，所釋鈔文見第一檔）。'
                                 % (uid, np, pi, np))
            lines += ['', '---', '']
            for sx in f['secs']:
                lines += ['## %s' % sx['key'], '', sx['label'] + sx['text'], '']
            fname = '第%02d篇_%02d.md' % (no, i)
            io.open(os.path.join(OUT, fname), 'w', encoding='utf-8',
                    newline='\n').write('\n'.join(lines).rstrip() + '\n')
            ch_files.append(fname)
            all_files.append(fname)
            print(fname, 'han', sum(sx['h'] for sx in f['secs']), 'units', f['units'])
        print('第%02d篇: %d 檔' % (no, total))

    # 共用提示詞檔
    io.open(os.path.join(OUT, 'Step1_翻譯提示詞.md'), 'w', encoding='utf-8', newline='\n').write(
        '# Step 1｜逐段翻譯提示詞（批次腳本 JSONL 版）\n\n' + PROMPT)

    step2 = '''# Step 2｜名相辭典整理提示詞

請幫我把下面從佛典白話校對／翻譯過程中逐段蒐集到的名相辭典原始條目，整理、去重並編輯為可正式出版的《名相小辭典》。

【輸入資料說明】
每筆資料包含詞目（term）、初步釋義（desc）以及出現段落代號（key / keys）。

【整理原則】
1. 同義合併、定於一尊：
   - 將本質相同的簡稱、別名或異譯合併為同一詞條（例如「三種別」與「三種別眾」、「《業疏》」與《隨機羯磨疏》、《七位》與「七種僧」），選定最標準通用的名稱作為「主詞目（term）」，其餘歸入「別名（aliases）」。
   - 過於空泛瑣碎、非專有名相的日常字詞可刪除；具查考價值的專有名相、律制法數、典籍簡稱、重要人名與科判術語請予以保留。
2. 去語境化、融會精煉：
   - 去除「本段中」「前文」「下文」等依賴單段上下文的指涉語，改寫為獨立、清楚、精簡的辭典體白話釋義。
   - 若同一詞條有多筆相近釋義，融合成一段流暢且不重複的說明。
3. 區分一詞多義與衝突裁決：
   - 若同一詞目在不同處確有多重義涵（如廣義與狹義、不同宗派或不同篇目用法），請於釋義內分點（①、②……）列明，勿混成一句含糊之詞。
   - 若同一詞目出現彼此矛盾的說法，請主動搜尋母本與本宗正統疏記核對裁決；仍無法確定者勿猜寫，請將該筆標記為存疑（uncertain: true）並於 note 說明歧異處。
4. 彙整出處與分類：
   - 將合併後的來源段落代號去重彙整至 keys；並為每條辭典標註一個簡明的類別（如：律制儀軌、戒相罪聚、界相處所、僧位職事、教義法數、典籍人物、科判訓詁等，可視實際內容調整）。

【輸出格式】
先簡要條列本次合併之重要同義詞、已刪除之無效瑣詞，以及任何「存疑待人工確認」的歧異詞條（無則寫「整理無歧異」），隨後在文末輸出標準化 JSONL（每筆詞條一行，勿加 code fence）：

<<<GLOSSARY_START>>>
{"term":"標準主詞目","aliases":["別名或簡稱，無則填[]"],"category":"主題分類","desc":"定稿後的獨立完整釋義（多義分①②）","keys":["彙整後的來源key列表"],"uncertain":false,"note":"uncertain為true時說明衝突或待核對原因；否則留空"}
<<<GLOSSARY_END___
'''
    step2 = step2.replace('<<<GLOSSARY_END___', '<<<GLOSSARY_END>>>')
    io.open(os.path.join(OUT, 'Step2_名相辭典整理提示詞.md'), 'w', encoding='utf-8',
            newline='\n').write(step2)

    readme = ['# 行事鈔資持記 翻譯材料（第02、03篇）', '',
              '依「鈔記對位表」順序分段；每檔一個提示詞＋一批原文；一個單元＝鈔文＋其記文（同檔）。',
              '每檔上限：**第02篇 600 字、第03篇 1000 字**；用最佳化合併把相鄰小單元盡量併滿。',
              '單元超過上限時，**只沿 CBETA 段落（記文 P）邊界分檔**，不切斷任何一段內文，鈔文留在第一檔；「鈔文＋其記文」成對的單元不會被拆開。',
              '第02篇指定切法：1119→2 檔、1700→3 檔、921→2 檔、674→2 檔、630→2 檔；受段落限制，少數檔會略超 600 字（603、644），不再硬切。',
              '',
              '| 篇 | 檔數 |', '|:--|--:|',
              '| 第02篇 | %d |' % sum(1 for f in all_files if f.startswith('第02')),
              '| 第03篇 | %d |' % sum(1 for f in all_files if f.startswith('第03')),
              '',
              '- `Step1_翻譯提示詞.md`：批次翻譯提示詞（每檔開頭也有同一份）。',
              '- `Step2_名相辭典整理提示詞.md`：翻完後整理 glossary 用。',
              '- 材料內 `## 鈔114`、`## P207` 的後半就是 JSONL 的 key（翻完 key 不用改）。',
              '- 每段【鈔文】【記文】標記要保留，翻好也照樣帶著。']
    io.open(os.path.join(OUT, 'README.md'), 'w', encoding='utf-8', newline='\n').write(
        '\n'.join(readme) + '\n')
    print('WROTE', OUT)


if __name__ == '__main__':
    main()
