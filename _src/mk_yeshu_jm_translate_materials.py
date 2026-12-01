# -*- coding: utf-8 -*-
"""用最終 units 產生業疏羯磨文翻譯材料（只譯【羯磨文】，附參考疏文）。"""
import io
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mk_yeshu_hebian_materials as H

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
UNITS = os.path.join(B, '材料', '09_業疏羯磨文合編重編材料', '最終units')
OUT = os.path.join(B, '材料', '10_業疏羯磨文翻譯材料')
LIMIT_HAN = 1950
PROMPT = '翻成白話文　沒把握的地方去查母本經律與南山宗疏記'
FILES = ['01_第01篇_units.json', '02_第02篇_units.json', '03_第03篇_units.json',
         '04-06_第04-06篇_units.json']


def han(s):
    return len(re.findall(r'[\u4e00-\u9fff]', s or ''))


def main():
    jm = H.parse_jm()
    segs_s, _ = H.build_ys()
    stxt = {}
    for i, (key, si, lab, txt) in enumerate(segs_s, 1):
        stxt['S%04d' % i] = (key, lab, txt)
    jtext = {}
    for pi, (name, paras) in enumerate(jm, 1):
        cl = [p for p in paras if len(H.han(p)) >= 4]
        for j, p in enumerate(cl, 1):
            jtext['J%02d%02d' % (pi, j)] = p
    os.makedirs(OUT, exist_ok=True)
    for f in os.listdir(OUT):
        if f.endswith('.md') or f.endswith('.json'):
            os.remove(os.path.join(OUT, f))

    index = {}
    stats = []
    for fn in FILES:
        d = json.load(io.open(os.path.join(UNITS, fn), encoding='utf-8'))
        scope = d.get('scope') or ''
        units = d.get('units') or []
        segs = d.get('segs') or {}
        # 逐 unit 收集 (code, 羯磨文)
        blocks = []
        for u in units:
            jm_codes = [str(x) for x in (u.get('jm') or [])]
            if not jm_codes:
                continue
            shu = [str(x) for x in (u.get('shu') or [])]
            refs = ['- %s｜`%s`｜%s' % (s, stxt[s][0], stxt[s][2])
                    for s in shu if s in stxt]
            for code in jm_codes:
                base = code.rsplit('-', 1)[0] if re.match(r'^J\d{4}-\d+$', code) else code
                txt = None
                if code in segs and isinstance(segs[code], list):
                    txt = ''.join(segs[code]) if len(segs[code]) == 1 else None
                if '-' in code and base in segs and isinstance(segs[base], list):
                    try:
                        txt = segs[base][int(code.rsplit('-', 1)[1]) - 1]
                    except (ValueError, IndexError):
                        txt = None
                if txt is None:
                    txt = jtext.get(base) or jtext.get(code) or ''
                blocks.append((code, txt, refs, u.get('note') or ''))
        # 分檔（只算羯磨文漢字）
        chunks = []
        cur, curhan, used = [], 0, set()
        for b in blocks:
            h = han(b[1])
            key = b[0]
            if key in used:
                # 同一 J 在多 unit 重複，只取第一次
                continue
            if cur and curhan + h > LIMIT_HAN:
                chunks.append(cur)
                cur, curhan = [], 0
            cur.append(b)
            curhan += h
            used.add(key)
        if cur:
            chunks.append(cur)
        for i, ch in enumerate(chunks, 1):
            name = '第%s篇_翻譯材料_%d.md' % (fn.split('_')[0].split('第')[-1], i)
            L = ['# 業疏羯磨文 翻譯材料 — %s（%d／%d）' % (scope, i, len(chunks)), '',
                 '## 提示詞', '', PROMPT, '',
                 '說明：', '',
                 '- 本檔是《隨機羯磨》的**羯磨文**（要補進業疏合編的【羯磨文】層）；只譯【羯磨文】。',
                 '- 每段代號即回覆代號（如 `## J0703-1`）；無實義者可寫「略」。',
                 '- 【參考疏文】供理解名相，不要翻譯它。', '', '---', '']
            for code, txt, refs, note in ch:
                L += ['## %s' % code, '', '【羯磨文】%s' % txt.strip(), '']
                if refs:
                    L += ['【參考疏文】業疏疏文（整段）：', ''] + refs + ['']
                else:
                    L += ['【參考疏文】無（疏略）', '']
            p = os.path.join(OUT, name)
            io.open(p, 'w', encoding='utf-8', newline='\n').write('\n'.join(L) + '\n')
            for code, _t, _r, _n in ch:
                index[code] = name
            stats.append((name, len(ch), sum(han(t) for _c, t, _r, _n in ch),
                          os.path.getsize(p)))
            print(name, 'blocks', len(ch), 'han', stats[-1][2], 'bytes', stats[-1][3])

    io.open(os.path.join(OUT, 'index_01-06.json'), 'w', encoding='utf-8', newline='\n').write(
        json.dumps({'prompt': PROMPT, 'files': index}, ensure_ascii=False, indent=1) + '\n')
    L = ['# 業疏羯磨文 翻譯材料（第01–06篇）', '',
         '- 來源：`材料/09_.../最終units/` 第01–06篇（J↔S 對位已驗證）。',
         '- 第07、08篇早已翻譯並上站（定稿有白話）；第09、10篇的翻譯材料原在 `材料/10`，不在此重複。',
         '- 只譯【羯磨文】；【參考疏文】不要翻。',
         '- 提示詞：`%s`' % PROMPT, '',
         '| 檔 | 段數 | 羯磨文漢字 | bytes |', '|:--|--:|--:|--:|']
    for name, nb, nh, sz in stats:
        L.append('| `%s` | %d | %d | %d |' % (name, nb, nh, sz))
    L += ['| **合計** | **%d** | **%d** | |' % (sum(s[1] for s in stats),
                                                 sum(s[2] for s in stats)), '',
          '回覆格式：`## <代號>`＋白話；無實義寫「略」。']
    io.open(os.path.join(OUT, 'README_01-06.md'), 'w', encoding='utf-8',
            newline='\n').write('\n'.join(L) + '\n')
    print('DONE files', len(stats))


if __name__ == '__main__':
    main()
