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
LIMIT = 600

HAN = re.compile(r'[\u4e00-\u9fff]')
HEAD_RE = re.compile(r'^(\d+\s*)?釋[\u4e00-\u9fff]{1,8}篇(?:\([^)]*\))?\s*釋[\u4e00-\u9fff]{1,8}篇\s*')

PROMPT = '''## 提示詞（把整份材料交給 AI，照下面做）

請將下面佛典翻譯為自然、好懂的白話文。

【基本原則】
1. 考據求真：主動搜尋母本與本宗正統疏記核對，依本宗正釋保持一貫；背景釋義宜置於「（）」或名相辭典內且須有實據，查無把握處切勿猜寫（暫維持原譯或依字面直譯，並標記為「存疑待查」）。
2. 保留結構：完整保留既有的階層標記與段落結構（如【經文】、【鈔文】、【記】、【小注】等），原典自注須保留並譯出，勿擅自增寫引言或閱讀提醒。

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
    if os.path.isdir(OUT):
        import shutil
        shutil.rmtree(OUT)
    os.makedirs(OUT)

    all_files = []
    for ch in mat['chapters']:
        no = ch['no']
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

        # 裝檔：目標約 600 字；小單元合併，不硬切、不切斷任何一段內文。
        # 單元超過 600 時，在 CBETA 段落（記文 P）邊界分檔（鈔文留在第一檔），
        # 平均分成最少檔數，不為了湊整齊而亂切。
        files = []  # list of dict(secs, units, cont, big, part, nparts)
        cur, curh, curunits = [], 0, []

        def flush():
            nonlocal cur, curh, curunits
            if cur:
                files.append(dict(secs=cur, units=curunits[:], cont='', big=False, part=0, nparts=0))
                cur, curh, curunits = [], 0, []

        for u in units:
            if u['h'] <= LIMIT:
                if curh + u['h'] > LIMIT:
                    flush()
                cur += u['secs']
                curh += u['h']
                curunits.append(u['id'])
                continue
            flush()
            chao = [x for x in u['secs'] if x['key'].startswith('鈔')]
            ji = [x for x in u['secs'] if not x['key'].startswith('鈔')]
            jn = len(ji)
            nparts = min(-(-u['h'] // LIMIT), jn) if jn else 1
            best = None
            combos = [()] if nparts <= 1 else itertools.combinations(range(1, jn), nparts - 1)
            for cuts in combos:
                groups, prev = [], 0
                for c in list(cuts) + [jn]:
                    groups.append(ji[prev:c])
                    prev = c
                sizes = [sum(x['h'] for x in groups[0]) + sum(x['h'] for x in chao)]
                sizes += [sum(x['h'] for x in g) for g in groups[1:]]
                mx = max(sizes)
                if best is None or mx < best[0]:
                    best = (mx, groups)
            _, groups = best
            for pi, g in enumerate(groups):
                pp = (chao if pi == 0 else []) + g
                files.append(dict(secs=pp, units=[u['id']], cont=u['id'] if pi else '',
                                  big=True, part=pi + 1, nparts=len(groups), chao=u['chao']))
        flush()

        total = len(files)
        ch_files = []
        for i, f in enumerate(files, 1):
            title = '第%02d篇 翻譯材料（%02d／%02d）' % (no, i, total)
            lines = ['# ' + title, '', PROMPT, '---', '',
                     '## 材料說明（勿輸出）', '',
                     '- 依「鈔文＋記文」對位順序排列；`##` 後面是代號，就是 JSONL 的 key。',
                     '- 【鈔文】是《行事鈔》原文，【記文】是《資持記》原文，**兩者都要翻**。',
                     '- 原文照錄，不改字；同一段落的鈔文與記文排在一起。',
                     '- 本檔原文合計約 %d 字。' % sum(s['h'] for s in f['secs'])]
            if head and any(s['key'] == 'P' + first['p'] for s in f['secs']):
                lines.append('- 記文篇首科文（不譯）：%s' % head)
            if f['big']:
                lines.append('- 本組（%s）原文超過 600 字，只在 CBETA 段落（P）邊界分成 %d 檔；本檔是第 %d/%d 檔。'
                             % ('、'.join(f['units']), f['nparts'], f['part'], f['nparts']))
                if f['cont']:
                    lines.append('- 本檔接續上一檔（所釋鈔文：%s）。' % '、'.join('鈔' + c for c in f['chao']))
            lines += ['', '---', '']
            for s in f['secs']:
                lines += ['## %s' % s['key'], '', s['label'] + s['text'], '']
            fname = '第%02d篇_%02d.md' % (no, i)
            io.open(os.path.join(OUT, fname), 'w', encoding='utf-8',
                    newline='\n').write('\n'.join(lines).rstrip() + '\n')
            ch_files.append(fname)
            all_files.append(fname)
            print(fname, 'sections', len(f['secs']), 'han', sum(s['h'] for s in f['secs']), 'units', f['units'])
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
              '每檔以約 **600 漢字**為目標：小單元合併；單元超過 600 時，**只沿 CBETA 段落（記文 P）邊界分檔**，不切斷任何一段內文，鈔文留在第一檔。',
              '「鈔文＋其記文」成對的單元不會被拆開；只有單元本身超過 600 字，才會在 P 段邊界分成兩檔以上。',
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
