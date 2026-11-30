# -*- coding: utf-8 -*-
"""把 rt.txt（AI 的業疏合編對位回覆）轉成「羯磨文翻譯材料」。

輸入：
  材料/09_業疏羯磨文合編重編材料/rt.txt（多個 JSON scope）
  羯磨文原文：_src/mk_yeshu_hebian_materials.parse_jm()
  業疏疏文：定稿/yeshu.jsonl（S0001…）
輸出：
  材料/10_業疏羯磨文翻譯材料/
    第NN篇_<名>_翻譯材料.md（一篇一檔）
    mapping.json
    README.md
    rt_來源.txt（原回覆留存）
"""
import io
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mk_yeshu_hebian_materials as H

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RT = os.path.join(B, '材料', '09_業疏羯磨文合編重編材料', 'rt.txt')
OUT = os.path.join(B, '材料', '10_業疏羯磨文翻譯材料')
PROMPT = '翻成白話文　沒把握的地方去查母本經律與南山宗疏記'
# 各篇指定分檔數（使用者 2026-12-01 指定）；未指定者依 ~2200 字自動切
SPLIT = {7: 2, 8: 3, 9: 6, 10: 3}


def load_rt():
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
        try:
            obj = json.loads(a)
            out.extend(obj if isinstance(obj, list) else [obj])
        except Exception as e:
            raise SystemExit('rt.txt JSON 解析失敗：%s' % e)
    return out


def main():
    scopes = load_rt()
    jm = H.parse_jm()
    # 篇名 → pi、J 段原文（過濾 <4 漢字，與材料/09 相同編號）
    pi_of = {}
    jtext = {}
    for pi, (name, paras) in enumerate(jm, 1):
        pi_of[name] = pi
        clean = [p for p in paras if len(H.han(p)) >= 4]
        for j, p in enumerate(clean, 1):
            jtext['J%02d%02d' % (pi, j)] = p
    segs, idx = H.build_ys()

    os.makedirs(OUT, exist_ok=True)
    for f in os.listdir(OUT):
        if f.endswith('.md') and f != 'README.md':
            os.remove(os.path.join(OUT, f))
    io.open(os.path.join(OUT, 'rt_來源.txt'), 'w', encoding='utf-8',
            newline='\n').write(io.open(RT, encoding='utf-8').read())

    mapping = []
    unknown = []
    written = []
    for obj in scopes:
        scope = obj.get('scope') or ''
        # 找對應篇（用篇名關鍵字）
        pi = None
        for name, p in pi_of.items():
            if scope.startswith('第%02d篇' % p) or name[:4] in scope or scope.split('第')[-1][:3] in name:
                pi = p
                break
        if pi is None:
            m = re.search(r'第\s*(\d+)\s*篇', scope)
            pi = int(m.group(1)) if m else None
        if pi is None:
            unknown.append(('scope', scope))
            continue
        name = jm[pi - 1][0]
        segs_split = obj.get('segs') or {}
        units = obj.get('units') or []
        entries = []
        seq = 0
        for ui, u in enumerate(units):
            jml = u.get('jm') or []
            if not jml:
                continue
            seq += 1
            code = 'JM%02d-%02d' % (pi, seq)
            parts = []
            for codejm in jml:
                if '-' in codejm:
                    base, pn = codejm.rsplit('-', 1)
                    arr = segs_split.get(base)
                    if arr and pn.isdigit() and 1 <= int(pn) <= len(arr):
                        parts.append(arr[int(pn) - 1])
                    elif base in jtext:
                        parts.append(jtext[base])
                        unknown.append(('split_missing', codejm))
                    else:
                        unknown.append(('jm_missing', codejm))
                else:
                    if codejm in jtext:
                        parts.append(jtext[codejm])
                    else:
                        unknown.append(('jm_missing', codejm))
            if not parts:
                continue
            src = '\n'.join(x.strip() for x in parts if x.strip())
            shu = []
            for s in u.get('shu') or []:
                m = re.match(r'S(\d{4})$', str(s))
                if not m:
                    continue
                k = int(m.group(1)) - 1
                if 0 <= k < len(segs):
                    key, si, lab, txt = segs[k]
                    shu.append(dict(s=str(s), key=key, seg=si, label=lab, text=txt))
            entries.append(dict(code=code, jm=jml, src=src, shu=shu,
                                note=u.get('note') or '',
                                scope=scope, pian=pi))
            mapping.append(dict(code=code, pian=pi, pian_name=name, jm=jml,
                                shu=[x['s'] for x in shu], note=u.get('note') or '',
                                src_han=len(H.han(src))))
        if entries:
            n = SPLIT.get(pi)
            if n is None:
                total = sum(len(e['src']) + sum(len(x['text']) for x in e['shu']) for e in entries)
                n = max(1, int(-(-total // 2200)))
            n = max(1, min(n, len(entries)))
            # 依字數均衡切成 n 份（保持順序）
            weights = [len(e['src']) + sum(len(x['text']) for x in e['shu']) for e in entries]
            tot = sum(weights)
            # 切成恰好 n 份（依累積字數找切點，保證每份非空）
            cuts = [0]
            cum = 0
            for k in range(1, n):
                target = tot * k / n
                idx = None
                acc = 0
                for i, w in enumerate(weights):
                    acc += w
                    if acc >= target and (i + 1) > cuts[-1] and (len(entries) - (i + 1)) >= (n - k):
                        idx = i + 1
                        break
                if idx is None:
                    idx = len(entries) - (n - k)
                cuts.append(idx)
            cuts.append(len(entries))
            bounds = cuts
            for ci in range(len(bounds) - 1):
                chunk = entries[bounds[ci]:bounds[ci + 1]]
                if not chunk:
                    continue
                suffix = '' if len(bounds) == 2 else '_%d' % (ci + 1)
                fn = '第%02d篇_%s_翻譯材料%s.md' % (pi, re.sub(r'篇第.*$', '', name), suffix)
                lines = ['# 業疏羯磨文 翻譯材料 — 第%02d篇 %s（%d/%d）' % (pi, name, ci + 1, len(bounds) - 1), '',
                         '## 提示詞', '', PROMPT, '',
                         '說明：', '',
                         '- 本檔是《隨機羯磨》的**羯磨文**（要補進業疏合編的【羯磨文】層）；只譯【羯磨文】。',
                         '- 【參考疏文】是道宣《業疏》對該段羯磨文的疏解，供理解名相，**不要翻譯它**。',
                         '- 回覆格式：`## <代號>`＋白話（逐段）；覺得不必譯或無實義者寫「略」。', '',
                         '---', '']
                for e in chunk:
                    head = '## %s' % e['code']
                    if e['jm']:
                        head += '（%s）' % '、'.join(e['jm'])
                    lines += [head, '', '【羯磨文】' + e['src'], '']
                    if e['shu']:
                        lines.append('【參考疏文】')
                        lines.append('')
                        for x in e['shu']:
                            lines.append('- %s｜`%s#%s`｜%s'
                                         % (x['s'], x['key'], x['seg'],
                                            x['text'][:260].replace('\n', ' ')))
                        lines.append('')
                    if e['note']:
                        lines += ['【對位註記】' + e['note'], '']
                data = '\n'.join(lines).rstrip() + '\n'
                io.open(os.path.join(OUT, fn), 'w', encoding='utf-8', newline='\n').write(data)
                written.append((fn, len(chunk), len(data)))
                print('→', fn, '單位', len(chunk), '字數', len(data), flush=True)

    io.open(os.path.join(OUT, 'mapping.json'), 'w', encoding='utf-8',
            newline='\n').write(json.dumps(mapping, ensure_ascii=False, indent=1) + '\n')
    readme = ['# 業疏羯磨文 翻譯材料（來自 rt.txt 對位回覆）', '',
              '由 `_src/mk_yeshu_jm_translate_materials.py` 產生。', '',
              '- 來源：`材料/09_業疏羯磨文合編重編材料/rt.txt`（AI 對位回覆）。',
              '- 內容：對位成功的羯磨文單位（JM 代號）＋原文＋參考疏文；只譯羯磨文。', '',
              '| 檔 | 單位數 | 字數 |', '|:--|--:|--:|']
    for fn, n, ln in written:
        readme.append('| `%s` | %d | %d |' % (fn, n, ln))
    readme += ['', '## 回覆格式', '', '```', '## JM07-01', '白話：…', '```', '',
               '## 未解析/缺段', '']
    if unknown:
        for u in unknown[:40]:
            readme.append('- %s：%s' % (u[0], u[1]))
    else:
        readme.append('- 無')
    io.open(os.path.join(OUT, 'README.md'), 'w', encoding='utf-8',
            newline='\n').write('\n'.join(readme) + '\n')
    print('缺段/未知', len(unknown))
    print('完成', OUT)


if __name__ == '__main__':
    main()
