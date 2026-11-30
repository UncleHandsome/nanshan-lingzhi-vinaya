# -*- coding: utf-8 -*-
"""產出最終「業疏羯磨文翻譯材料」：把 rt.txt 對位回覆的羯磨文段，
用 ss.txt 的補切段＋自動結構切段補齊，切成適合翻譯的小段。

輸出：材料/10_業疏羯磨文翻譯材料/
  第NN篇_..._翻譯材料(_k).md
  mapping.json / README.md / 來源_rt.txt / 來源_ss.txt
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
SS = os.path.join(B, '材料', '11_業疏羯磨文補切段材料', '回覆', 'ss_未完整.txt')
OUT = os.path.join(B, '材料', '10_業疏羯磨文翻譯材料')
PROMPT = '翻成白話文　沒把握的地方去查母本經律與南山宗疏記'
SPLIT = {7: 2, 8: 3, 9: 6, 10: 3}


def parse_json_text(t):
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
        elif ch == '{':
            if depth == 0:
                start = i
            depth += 1
        elif ch == '}':
            depth -= 1
            if depth == 0 and start is not None:
                arrs.append(t[start:i + 1])
                start = None
    out = []
    for a in arrs:
        try:
            obj = json.loads(a)
        except Exception:
            continue
        out.extend(obj if isinstance(obj, list) else [obj])
    return out


def split_struct(text, target=130):
    """把一段羯磨文切成小段（不丟字）：先切括號夾注，再依句末標點累積到 target。"""
    t = text
    atoms = []
    buf = ''
    i = 0
    while i < len(t):
        ch = t[i]
        if ch in '（(':
            depth = 1
            j = i + 1
            while j < len(t) and depth:
                if t[j] in '（(':
                    depth += 1
                elif t[j] in '）)':
                    depth -= 1
                j += 1
            if buf:
                atoms.append(buf)
                buf = ''
            atoms.append(t[i:j])
            i = j
            continue
        buf += ch
        if ch in '。！？；':
            atoms.append(buf)
            buf = ''
        i += 1
    if buf:
        atoms.append(buf)
    # 累積成 target 左右的小段
    parts = []
    cur = ''
    for a in atoms:
        if cur and len(H.han(cur + a)) > target:
            parts.append(cur)
            cur = a
        else:
            cur += a
    if cur:
        parts.append(cur)
    assert ''.join(parts) == t, 'split_struct 丟字'
    return parts


def load_target():
    rt = parse_json_text(io.open(RT, encoding='utf-8').read())
    ss = {}
    if os.path.isfile(SS):
        for o in parse_json_text(io.open(SS, encoding='utf-8').read()):
            for c, parts in (o.get('segs') or {}).items():
                ss[c] = parts
    return rt, ss


def main():
    scopes, ss = load_target()
    jm = H.parse_jm()
    pi_of = {}
    jtext = {}
    for pi, (name, paras) in enumerate(jm, 1):
        pi_of[name] = pi
        clean = [p for p in paras if len(H.han(p)) >= 4]
        for j, p in enumerate(clean, 1):
            jtext['J%02d%02d' % (pi, j)] = p
    segs, idx = H.build_ys()
    shu_text = {'S%04d' % (k + 1): (seg[0], seg[1], seg[2], seg[3])
                for k, seg in enumerate(segs)}

    os.makedirs(OUT, exist_ok=True)
    for f in os.listdir(OUT):
        if f.endswith('.md') and f != 'README.md':
            os.remove(os.path.join(OUT, f))
    for src, dst in ((RT, '來源_rt.txt'), (SS, '來源_ss.txt')):
        if os.path.isfile(src):
            io.open(os.path.join(OUT, dst), 'w', encoding='utf-8', newline='\n').write(
                io.open(src, encoding='utf-8').read())

    mapping = []
    written = []
    for obj in scopes:
        scope = obj.get('scope') or ''
        pi = None
        for name, p in pi_of.items():
            if scope.startswith('第%02d篇' % p) or name[:4] in scope:
                pi = p
                break
        if pi is None:
            m = re.search(r'第\s*(\d+)\s*篇', scope)
            pi = int(m.group(1)) if m else None
        if pi is None:
            continue
        name = jm[pi - 1][0]
        split_rt = obj.get('segs') or {}
        entries = []
        for u in obj.get('units') or []:
            jml = u.get('jm') or []
            if not jml:
                continue
            shu = [str(x) for x in (u.get('shu') or [])]
            for code in jml:
                base = code.rsplit('-', 1)[0] if '-' in code else code
                if base not in jtext and not (base in split_rt):
                    continue
                if base in split_rt:
                    parts = [split_rt[base][int(code.rsplit('-', 1)[1]) - 1]] \
                        if '-' in code else [jtext[base]]
                elif base in ss:
                    parts = ss[base]
                else:
                    parts = split_struct(jtext[base])
                for k, piece in enumerate(parts, 1):
                    code2 = code if len(parts) == 1 else '%s-%d' % (base, k)
                    entries.append(dict(code=code2, base=base, text=piece,
                                        shu=shu, note=u.get('note') or '',
                                        pian=pi, scope=scope))
                mapping.append(dict(base=base, pian=pi, pian_name=name,
                                    unit='%02d' % len(entries),
                                    shu=shu, parts=len(parts),
                                    src_han=len(H.han(jtext.get(base, '')))))
        if not entries:
            continue
        n = SPLIT.get(pi) or max(1, int(-(-sum(len(e['text']) + 160 for e in entries) // 2400)))
        # 均衡切檔（連續）
        weights = [len(e['text']) + (110 + min(len(e['shu']), 4) * 30 if e['shu'] else 0) for e in entries]
        m = len(weights)
        n = max(1, min(n, m))
        pref = [0]
        for w in weights:
            pref.append(pref[-1] + w)
        INF = float('inf')
        dp = [[INF] * (m + 1) for _ in range(n + 1)]
        ct = [[0] * (m + 1) for _ in range(n + 1)]
        for i in range(1, m + 1):
            dp[1][i] = pref[i]
            ct[1][i] = 0
        for k in range(2, n + 1):
            for i in range(k, m + 1):
                best, bi = INF, k - 1
                for j in range(k - 1, i):
                    val = max(dp[k - 1][j], pref[i] - pref[j])
                    if val < best:
                        best, bi = val, j
                dp[k][i] = best
                ct[k][i] = bi
        bounds = [m]
        pos = m
        for k in range(n, 0, -1):
            pos = ct[k][pos]
            bounds.append(pos)
        bounds = sorted(bounds)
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
                     '- 段落已依業疏科界／夾注／句意切好，回覆照 `## 代號`＋白話即可。',
                     '- 【參考】只列對應疏文編號與開頭，不要翻譯它。', '',
                     '---', '']
            for e in chunk:
                head = '## %s' % e['code']
                if e['note']:
                    head += '（%s）' % e['note']
                lines += [head, '', '【羯磨文】' + e['text'], '']
                if e['shu']:
                    v = shu_text.get(e['shu'][0])
                    ex = (v[3][:60].replace('\n', ' ') if v else '')
                    lines += ['【參考】' + '、'.join(e['shu'][:10]) +
                              ('（例：%s…）' % ex if ex else ''), '']
            data = '\n'.join(lines).rstrip() + '\n'
            io.open(os.path.join(OUT, fn), 'w', encoding='utf-8', newline='\n').write(data)
            written.append((fn, len(chunk), len(data)))
            print('→', fn, '段', len(chunk), '字數', len(data), flush=True)

    io.open(os.path.join(OUT, 'mapping.json'), 'w', encoding='utf-8',
            newline='\n').write(json.dumps(mapping, ensure_ascii=False, indent=1) + '\n')
    readme = ['# 業疏羯磨文 翻譯材料（最終切段版）', '',
              '- 來源：`材料/09/rt.txt` 對位回覆 ＋ `材料/11/回覆/ss_未完整.txt` 補切段；',
              '  其餘未切的段由程式依夾注／句末標點自動切（不丟字，mapping.json 有各 base 段數）。',
              '- 每段一個代號（如 `J0709-1`）；只譯【羯磨文】，參考疏文不要譯。', '',
              '| 檔 | 段數 | 字數 |', '|:--|--:|--:|']
    for fn, n, ln in written:
        readme.append('| `%s` | %d | %d |' % (fn, n, ln))
    readme += ['', '## 回覆格式', '', '```', '## J0709-1', '白話：…', '```', '']
    io.open(os.path.join(OUT, 'README.md'), 'w', encoding='utf-8',
            newline='\n').write('\n'.join(readme) + '\n')
    print('完成', OUT)


if __name__ == '__main__':
    main()
