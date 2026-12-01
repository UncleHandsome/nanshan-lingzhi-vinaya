# -*- coding: utf-8 -*-
"""業疏第08篇前段 J0801–J0807 ↔ S2582–S2608 重對位材料。"""
import io
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mk_yeshu_hebian_materials as H

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(B, '材料', '24_業疏第08篇前段_J對S重對位材料')
RT = os.path.join(B, '材料', '03_業疏羯磨文/合編重編材料', 'rt.txt')
PROMPT = ('把【羯磨文】J 段對到【疏文】S 段：依文意、換科／換義處；可一對多、多對一；'
          '長 J 可拆成 Jxxxx-1、Jxxxx-2…（segs 列出各段，串接須等於原 J 全文）；'
          '無對應疏文用 shu:[] 並在 note 說明。只輸出 JSON：'
          '{"scope":"第08篇前段","segs":{…},"units":[{"jm":["J0801"],"shu":["S2584"],"note":"…"}]}')


def parse_rt(path):
    t = io.open(path, encoding='utf-8').read()
    arrs = []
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
        if ch == '[':
            if depth == 0:
                start = i
            depth += 1
        elif ch == ']':
            depth -= 1
            if depth == 0 and start is not None:
                arrs.append(t[start:i + 1])
                start = None
    out = []
    for a in arrs:
        out.extend(json.loads(a))
    return out


def main():
    jm = H.parse_jm()
    segs, _ = H.build_ys()
    name, paras = jm[7]  # 第08篇
    cl = [p for p in paras if len(H.han(p)) >= 4]
    jtxt = {'J08%02d' % (i + 1): p for i, p in enumerate(cl)}
    old = []
    for o in parse_rt(RT):
        if '第08篇' in (o.get('scope') or ''):
            for u in o.get('units') or []:
                shu = u.get('shu') or []
                if shu and max(int(re.match(r'S(\d+)', s).group(1)) for s in shu) <= 2608:
                    old.append('- %s → %s｜%s' % (u.get('jm'), '、'.join(shu),
                                                   (u.get('note') or '')[:40]))
    os.makedirs(OUT, exist_ok=True)
    L = ['# 業疏 第08篇 諸分衣法 前段 J↔S 重對位材料', '',
         '## 提示詞', '', PROMPT, '',
         '> 範圍：J0801–J0807；S2582–S2608（S2609 起為亡物十段，已另外對位，不在本檔）。', '',
         '---', '', '## 一、待對位 J 段', '']
    for code in ['J08%02d' % i for i in range(1, 8)]:
        L += ['### ' + code, '', jtxt[code].strip(), '']
    L += ['## 二、疏文 S 段（S2582–S2608）', '']
    for k in range(2581, 2608):
        sid = 'S%04d' % (k + 1)
        key, si, lab, txt = segs[k]
        L += ['### %s｜`%s`｜seg%d｜%s' % (sid, key, si, lab), '', txt.strip(), '']
    L += ['## 三、舊 rt 對位（僅參考）', ''] + old + ['', '---', '',
          '## 回覆格式（只輸出 JSON）', '',
          '```json',
          '{"scope":"第08篇前段","segs":{},"units":[{"jm":["J0801"],"shu":["S…"],"note":"…"}]}',
          '```', '']
    p = os.path.join(OUT, '08前段_第08篇_J對S重對位.md')
    io.open(p, 'w', encoding='utf-8', newline='\n').write('\n'.join(L) + '\n')
    readme = ['# 業疏第08篇前段 J↔S 重對位材料', '',
              '- 範圍：J0801–J0807、S2582–S2608（S2609 起亡物十段已在 r20 對位）。',
              '- 舊 rt 對位較粗（J0801→S2584；J0802–J0807 只分到少數 S），請重判。',
              '- 可拆長 J（J0802、J0803）；拆後 segs 串接須等於 J 原文。', '',
              '| 檔 | bytes |', '|:--|--:|',
              '| `08前段_第08篇_J對S重對位.md` | %d |' % os.path.getsize(p), '']
    io.open(os.path.join(OUT, 'README.md'), 'w', encoding='utf-8',
            newline='\n').write('\n'.join(readme) + '\n')
    print('DONE', p, os.path.getsize(p))


if __name__ == '__main__':
    main()
