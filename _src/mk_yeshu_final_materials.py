# -*- coding: utf-8 -*-
"""業疏羯磨 J↔S 剩餘處理材料：
  03_J0317_重切修正.md  — J0317 切段漏「實。若實言」5 字，要求重切
  07_第07篇_J對S重對位.md — 舊 rt 對位較粗（可選重做；S2552–S2581）
  01_J0113核對.md       — J0113 過文是否有獨立疏文
輸出：材料/23_業疏羯磨剩餘材料/
"""
import io
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mk_yeshu_hebian_materials as H

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(B, '材料', '23_業疏羯磨剩餘材料')
RT = os.path.join(B, '材料', '03_業疏羯磨文/合編重編材料', 'rt.txt')
RT2 = os.path.join(B, '材料', '03_業疏羯磨文/合編重編材料', 'rt2.txt')

PROMPT_JS = ('把【羯磨文】J 段對到【疏文】S 段：依文意、換科／換義處；可一對多、多對一；'
             '無對應疏文寫 shu:[] 並在 note 說明。只輸出 JSON：'
             '{"scope":"…","segs":{},"units":[{"jm":["J…"],"shu":["S…"],"note":"…"}]}')


def parse_rt(path):
    t = io.open(path, encoding='utf-8').read()
    arrs = []
    out = []
    depth = 0
    start = None
    instr = esc = False
    for i, ch in enumerate(t):
        if instr:
            if esc:
                esc = False
            elif ch == '\\':
                esc = True
            elif ch == '"':
                instr = False
            continue
        if ch == '"':
            instr = True
            continue
        if ch in '[{':
            if depth == 0:
                start = i
            depth += 1
        elif ch in ']}':
            depth -= 1
            if depth == 0 and start is not None:
                try:
                    v = json.loads(t[start:i + 1])
                except Exception:
                    v = None
                if v is not None:
                    for x in (v if isinstance(v, list) else [v]):
                        if isinstance(x, dict):
                            out.append(x)
                start = None
    return out


def main():
    jm = H.parse_jm()
    segs, _ = H.build_ys()
    jtxt = {}
    for pi, (name, paras) in enumerate(jm, 1):
        cl = [p for p in paras if len(H.han(p)) >= 4]
        for j, p in enumerate(cl, 1):
            jtxt['J%02d%02d' % (pi, j)] = p
    os.makedirs(OUT, exist_ok=True)

    # ---------- J0317 ----------
    sc3 = [o for o in parse_rt(RT2) if '第03篇' in (o.get('scope') or '')][0]
    j317 = sc3['segs']['J0317']
    units317 = [u for u in sc3['units'] if any('J0317' in str(x) for x in (u.get('jm') or []))]
    L = ['# 業疏 第03篇 J0317 重切修正', '',
         '## 提示詞', '',
         'J0317 的切段漏了 5 個字（原文有「實。若實言」，切段串接卻沒有）。'
         '請依下面 12 個 S 群的界線重新切段，只輸出 JSON：'
         '{"scope":"J0317","segs":{"J0317":["段1","段2",…]},"units":[{"jm":["J0317-1"],"shu":[…],"note":""}]}', '',
         '規則：segs 各段串接（去空白）必須等於下面 J0317 原文全文；段數＝12，對應現有 J0317-1…12 的 S 群；'
         '不可改字、不可漏字。', '',
         '## J0317 原文（797 字）', '', jtxt['J0317'].strip(), '',
         '## 現有切段（漏字，要修）', '']
    for i, p in enumerate(j317, 1):
        L += ['### 第%d段（J0317-%d）' % (i, i), '', p.strip(), '']
    L += ['## 現有 S 群對應', '']
    for u in units317:
        L.append('- %s → %s' % (u.get('jm'), '、'.join(u.get('shu') or [])))
    L += ['', '---', '']
    io.open(os.path.join(OUT, '03_J0317_重切修正.md'), 'w', encoding='utf-8',
            newline='\n').write('\n'.join(L) + '\n')

    # ---------- 第07篇 ----------
    j7 = ['J07%02d' % i for i in range(1, 10)]
    sc7 = [o for o in parse_rt(RT) if '第07篇' in (o.get('scope') or '')]
    old7 = []
    if sc7:
        for u in sc7[0].get('units') or []:
            old7.append('- %s → %s｜%s' % (u.get('jm'), '、'.join(u.get('shu') or []),
                                            (u.get('note') or '')[:40]))
    L = ['# 業疏 第07篇 諸眾自恣法 J↔S 重對位（可選重做）', '',
         '## 提示詞', '', PROMPT_JS, '',
         '> 舊 rt 對位已覆蓋 S2552–S2581，但偏粗；本檔可重判。', '',
         '## 一、J 段', '']
    for code in j7:
        L += ['### ' + code, '', jtxt[code].strip(), '']
    L += ['## 二、疏文 S 段（S2552–S2581）', '']
    for k in range(2551, 2581):
        sid = 'S%04d' % (k + 1)
        key, si, lab, txt = segs[k]
        L += ['### %s｜`%s`｜seg%d｜%s' % (sid, key, si, lab), '', txt.strip(), '']
    L += ['## 三、舊對位（僅參考）', ''] + old7 + ['', '---', '']
    io.open(os.path.join(OUT, '07_第07篇_J對S重對位.md'), 'w', encoding='utf-8',
            newline='\n').write('\n'.join(L) + '\n')

    # ---------- J0113 ----------
    L = ['# 業疏 第01篇 J0113 核對（過文是否有獨立疏文）', '',
         '## 提示詞', '',
         'J0113「已前略明緣集。已後辯緣成壞。」是過文；請依下面 S 段判斷它有沒有獨立疏文。'
         '只輸出 JSON：{"scope":"J0113","units":[{"jm":["J0113"],"shu":[…],"note":"…"}]}；'
         '若無獨立疏文，shu:[] 並在 note 說明。', '',
         '## J0113', '', jtxt['J0113'].strip(), '',
         '## 相關疏文 S0366–S0371', '']
    for k in range(365, 371):
        sid = 'S%04d' % (k + 1)
        key, si, lab, txt = segs[k]
        L += ['### %s｜`%s`｜seg%d｜%s' % (sid, key, si, lab), '', txt.strip(), '']
    L += ['## 現有相關對位', '',
          '- J0111、J0112 → S0366（多對一）',
          '- J0114 → S0367–S0371',
          '- J0113 目前未見於任何 unit', '', '---', '']
    io.open(os.path.join(OUT, '01_J0113核對.md'), 'w', encoding='utf-8',
            newline='\n').write('\n'.join(L) + '\n')

    readme = ['# 業疏羯磨 J↔S 剩餘處理材料', '',
              '## 現況（2026-12-01 重檢）', '',
              '- 第01篇：r19（S1–S540）＋r21（S541–S724，41 units）合併後，S1–724 全覆蓋、無缺、無重複；'
              '52/56 J 已用，J0113（過文）、J0151/J0154/J0155（回覆已註「疏略不別釋」）待確認。',
              '- 第02–06篇：rt2 已回；剩 J0317 切段漏 5 字要重切（本目錄 03 檔）；'
              'J0323 標點、J0401「鉤/鈎」、J0613 與 S2547–49 順序可程式修，不需材料。',
              '- 第07篇：舊 rt 已覆蓋 S2552–S2581（完整但較粗）；本目錄 07 檔可選重做。',
              '- 第08尾/09/10：r20 修正已 OK；09 需把 r20（S2610–2673）與 r18（S2674–2752）合併。',
              '- 第14篇：另有跨檔材料（材料/22），與本目錄無關。', '',
              '| 檔 | 用途 | bytes |', '|:--|:--|--:|']
    for f in sorted(os.listdir(OUT)):
        if f.endswith('.md'):
            readme.append('| `%s` | | %d |' % (f, os.path.getsize(os.path.join(OUT, f))))
    io.open(os.path.join(OUT, 'README.md'), 'w', encoding='utf-8',
            newline='\n').write('\n'.join(readme) + '\n')
    print('DONE')


if __name__ == '__main__':
    main()
