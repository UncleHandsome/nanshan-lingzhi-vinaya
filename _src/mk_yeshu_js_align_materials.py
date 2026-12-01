# -*- coding: utf-8 -*-
"""產「業疏 08尾＋09＋10 J↔S 重對位材料」。

每檔給：
  - 待對位的《隨機羯磨》J 段全文
  - 對應範圍的《業疏》疏文 S 段全文（含 key、段別）
  - 舊對位（僅參考，可能錯）
要求 AI 只輸出 JSON：{"scope":..., "units":[{"jm":[J...],"shu":[S...],"note":"..."}]}
"""
import io
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mk_yeshu_hebian_materials as H

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RT = os.path.join(B, '材料', '03_業疏羯磨文/合編重編材料', 'rt.txt')
OUT = os.path.join(B, '材料', '18_業疏08尾-09-10_J對S重對位材料')
PROMPT = ('把【羯磨文】J 段對到【疏文】S 段：依文意、換科／換義處；可一對多、多對一；'
          '無對應疏文寫 shu:[] 並在 note 說明。只輸出 JSON：'
          '{"scope":"…","units":[{"jm":["J0901"],"shu":["S2610"],"note":"…"}]}')


def parse_rt():
    t = io.open(RT, encoding='utf-8').read()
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
    s_of = {'S%04d' % (i + 1): segs[i] for i in range(len(segs))}
    jtxt = {}
    for pi, (name, paras) in enumerate(jm, 1):
        cl = [p for p in paras if len(H.han(p)) >= 4]
        for j, p in enumerate(cl, 1):
            jtxt['J%02d%02d' % (pi, j)] = p
    old = {}
    for o in parse_rt():
        nm = o.get('scope') or ''
        pi = None
        for p in (8, 9, 10):
            if nm.startswith('第%02d篇' % p):
                pi = p
        if pi is None:
            continue
        for u in o.get('units') or []:
            for j in u.get('jm') or []:
                base = str(j).rsplit('-', 1)[0]
                old.setdefault(base, []).extend(u.get('shu') or [])

    scopes = [
        dict(key='08tail', pi=8, title='第08篇尾（亡物十段）',
             js=['J08%02d' % i for i in range(8, 18)],
             s0=2584, s1=2609),
        dict(key='09', pi=9, title='第09篇 懺六聚法',
             js=['J09%02d' % i for i in range(1, 30)],
             s0=2610, s1=2752),
        dict(key='10', pi=10, title='第10篇 雜法住持',
             js=['J10%02d' % i for i in range(1, 40)],
             s0=2753, s1=2762),
    ]
    os.makedirs(OUT, exist_ok=True)
    stats = []
    for sc in scopes:
        lines = ['# 業疏 %s — J↔S 重對位材料' % sc['title'], '',
                 '## 提示詞', '', PROMPT, '', '---', '',
                 '## 一、待對位《隨機羯磨》J 段', '']
        n_j = 0
        for code in sc['js']:
            txt = jtxt.get(code)
            if not txt:
                continue
            n_j += 1
            lines += ['### %s' % code, '', txt.strip(), '']
        lines += ['## 二、《業疏》疏文 S 段（對位範圍 S%04d–S%04d）' % (sc['s0'], sc['s1']), '']
        n_s = 0
        for k in range(sc['s0'] - 1, sc['s1']):
            sid = 'S%04d' % (k + 1)
            key, si, lab, txt = segs[k]
            n_s += 1
            lines += ['### %s｜`%s`｜seg%d｜%s' % (sid, key, si, lab), '',
                      txt.strip(), '']
        oldlines = []
        for code in sc['js']:
            shu = old.get(code)
            if shu:
                oldlines.append('- %s → %s' % (code, '、'.join(shu)))
        if oldlines:
            lines += ['## 三、舊對位（僅參考，可能錯，可全部重判）', ''] + oldlines + ['']
        lines += ['---', '', '## 回覆格式（只輸出 JSON）', '',
                  '```json', '{"scope":"%s","units":[{"jm":["…"],"shu":["…"],"note":"…"}]}' % sc['title'],
                  '```', '']
        path = os.path.join(OUT, '%s_%s_J對S.md' % (sc['key'], sc['title'].split('（')[0]))
        io.open(path, 'w', encoding='utf-8', newline='\n').write('\n'.join(lines).rstrip() + '\n')
        size = os.path.getsize(path)
        stats.append((sc['key'], sc['title'], n_j, n_s, size))
    readme = ['# 業疏 08尾＋09＋10 J↔S 重對位材料', '',
              '由 `_src/mk_yeshu_js_align_materials.py` 產生。', '',
              '- 目的：重做第08篇尾（亡物十段）、第09篇、第10篇的《隨機羯磨》J 段 ↔《業疏》疏文 S 段對位。',
              '- 每檔含：待對位 J 段全文、對位範圍 S 段全文（含 key/段別）、舊對位（僅參考）。',
              '- 回覆：只輸出 JSON `{"scope":…,"units":[{"jm":[…],"shu":[…],"note":…}]}`；可 1對多／多對1；無疏文給 shu:[]。', '',
              '| 檔 | 待對位 J | 疏文 S | bytes |', '|:--|--:|--:|--:|']
    for k, t, nj, ns, sz in stats:
        readme.append('| `%s_%s_J對S.md` | %d | %d | %d |' % (k, t.split('（')[0], nj, ns, sz))
    readme += ['', '## 已知問題（要修的）', '',
               '- 第09篇：S2610–S2666 舊材料完全沒被任何 unit 覆蓋（J0901/J0902-1 被標「屬其他檔」但實際有對應疏文）。',
               '- 第10篇：J1001–J1021 舊材料多為「多 J→單 S」粗對位；J1022–J1039 卷尾/附錄無疏文（底本卷四之五末段殘缺）。',
               '- 第08篇尾：J0808–J0817 舊材料全部對到 S2609 一段，需重判是否一對多或正確。', '']
    io.open(os.path.join(OUT, 'README.md'), 'w', encoding='utf-8',
            newline='\n').write('\n'.join(readme) + '\n')
    print('DONE')
    for row in stats:
        print(row)


if __name__ == '__main__':
    main()
