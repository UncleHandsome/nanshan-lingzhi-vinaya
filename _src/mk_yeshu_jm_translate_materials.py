# -*- coding: utf-8 -*-
"""業疏羯磨文翻譯材料：rt 對位回覆 + ss 補切段，羯磨文逐段輸出。

分檔：只算「要翻譯的羯磨文」字數（疏文不計）。
  - 第07＋08篇合併成一組，固定 2 檔（使用者指定）。
  - 其餘篇依 2000 字/檔自動切。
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
SS = os.path.join(B, '材料', '11_業疏羯磨文補切段材料', 'ss.txt')
SS2 = os.path.join(B, '材料', '11_業疏羯磨文補切段材料', 'ss2.txt')
OUT = os.path.join(B, '材料', '10_業疏羯磨文翻譯材料')
PROMPT = '翻成白話文　沒把握的地方去查母本經律與南山宗疏記'
GROUPS = [([7, 8], 2), ([9], None), ([10], None)]   # (篇 list, 固定檔數 or None=自動 2000字)
LIMIT = 2000


def parse_json_text(t):
    """解析檔案中的 JSON：可為陣列或連續多個物件／陣列。"""
    objs = []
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
                    o = json.loads(t[start:i + 1])
                except Exception:
                    o = None
                if isinstance(o, dict):
                    objs.append(o)
                elif isinstance(o, list):
                    for x in o:
                        if isinstance(x, dict):
                            objs.append(x)
                start = None
    return objs


def shu_full_texts(shu_codes, rows_by_key, segs):
    key_of = {}
    for k, (key, si, lab, txt) in enumerate(segs):
        key_of['S%04d' % (k + 1)] = key
    out = []
    seen = set()
    for sc in shu_codes:
        key = key_of.get(str(sc))
        if not key or key in seen:
            continue
        seen.add(key)
        r = rows_by_key.get(str(key))
        if not r:
            continue
        sl = r.get('segments') or []
        txt = ''.join((s.get('source') or '') for s in sl
                      if (s.get('label') or '') == '疏文')
        if not txt:
            txt = r.get('source') or ''
        out.append((sc, key, txt.replace('\n', ' ')))
    return out


def balance_parts(weights, n):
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
    return sorted(bounds)


def main():
    scopes = parse_json_text(io.open(RT, encoding='utf-8').read())
    extra_segs = {}
    for spp in (SS, SS2):
        if not os.path.isfile(spp):
            continue
        for o in parse_json_text(io.open(spp, encoding='utf-8').read()):
            for code, parts in (o.get('segs') or {}).items():
                extra_segs.setdefault(code, parts)
    jm = H.parse_jm()
    pi_of, jtext = {}, {}
    for pi, (name, paras) in enumerate(jm, 1):
        pi_of[name] = pi
        clean = [p for p in paras if len(H.han(p)) >= 4]
        for j, p in enumerate(clean, 1):
            jtext['J%02d%02d' % (pi, j)] = p
    segs, idx = H.build_ys()
    rows_by_key = {str(json.loads(l)['key']): json.loads(l)
                   for l in io.open('定稿/yeshu.jsonl', encoding='utf-8') if l.strip()}

    by_pi = {}
    mapping = []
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
        split_rt = obj.get('segs') or {}
        entries = by_pi.setdefault(pi, [])
        for u in obj.get('units') or []:
            jml = u.get('jm') or []
            if not jml:
                continue
            shu = [str(x) for x in (u.get('shu') or [])]
            for code in jml:
                base = code.rsplit('-', 1)[0] if '-' in code else code
                if '-' in code:
                    arr = split_rt.get(base)
                    pn = code.rsplit('-', 1)[1]
                    if arr and pn.isdigit() and 1 <= int(pn) <= len(arr):
                        parts = [arr[int(pn) - 1]]
                    elif base in jtext:
                        parts = [jtext[base]]
                    else:
                        continue
                elif base in extra_segs:
                    parts = extra_segs[base]
                elif base in jtext:
                    parts = [jtext[base]]
                else:
                    continue
                basecode = 'JM' + code if not code.startswith('J') else code
                for k, piece in enumerate(parts, 1):
                    code2 = basecode if len(parts) == 1 else '%s-%d' % (basecode, k)
                    entries.append(dict(code=code2, src=piece.strip(), shu=shu,
                                        note=u.get('note') or '', pian=pi))
                    mapping.append(dict(code=code2, pian=pi, jm=[code],
                                        shu=shu, src_han=len(H.han(piece))))

    os.makedirs(OUT, exist_ok=True)
    for f in os.listdir(OUT):
        if f.endswith('.md') and f != 'README.md':
            os.remove(os.path.join(OUT, f))
    for src, dst in ((RT, '來源_rt.txt'), (SS, '來源_ss.txt'), (SS2, '來源_ss2.txt')):
        if os.path.isfile(src):
            io.open(os.path.join(OUT, dst), 'w', encoding='utf-8', newline='\n').write(
                io.open(src, encoding='utf-8').read())

    written = []
    for pians, fixed in GROUPS:
        group_entries = []
        for p in pians:
            group_entries.extend(by_pi.get(p, []))
        if not group_entries:
            continue
        weights = [len(H.han(e['src'])) + 1 for e in group_entries]
        n = fixed or max(1, int(-(-sum(weights) // LIMIT)))
        bounds = balance_parts(weights, n)
        for ci in range(len(bounds) - 1):
            chunk = group_entries[bounds[ci]:bounds[ci + 1]]
            if not chunk:
                continue
            suffix = '' if len(bounds) == 2 else '_%d' % (ci + 1)
            if len(pians) == 1:
                name = jm[pians[0] - 1][0]
                fn = '第%02d篇_%s_翻譯材料%s.md' % (pians[0], re.sub(r'篇第.*$', '', name), suffix)
                title = '第%02d篇 %s' % (pians[0], name)
            else:
                nm = '＋'.join('第%02d篇 %s' % (p, jm[p - 1][0]) for p in pians)
                fn = '第%s篇_翻譯材料%s.md' % ('-'.join('%02d' % p for p in pians), suffix)
                title = nm
            lines = ['# 業疏羯磨文 翻譯材料 — %s（%d/%d）' % (title, ci + 1, len(bounds) - 1), '',
                     '## 提示詞', '', PROMPT, '',
                     '說明：', '',
                     '- 本檔是《隨機羯磨》的**羯磨文**（要補進業疏合編的【羯磨文】層）；只譯【羯磨文】。',
                     '- 每段代號即回覆代號（如 `## J0703-1`）；不必譯或無實義者可寫「略」。',
                     '- 【參考疏文】附整段疏文，供理解名相，不要翻譯它。', '',
                     '---', '']
            for e in chunk:
                head = '## %s' % e['code']
                if e['note']:
                    head += '（%s）' % e['note']
                lines += [head, '', '【羯磨文】' + e['src'], '']
                if e['shu']:
                    lines.append('【參考疏文】業疏疏文（整段）：')
                    lines.append('')
                    for sc, key, ftxt in shu_full_texts(e['shu'], rows_by_key, segs):
                        lines.append('- %s｜`%s`｜%s' % (sc, key, ftxt))
                    lines.append('')
            data = '\n'.join(lines).rstrip() + '\n'
            io.open(os.path.join(OUT, fn), 'w', encoding='utf-8', newline='\n').write(data)
            written.append((fn, len(chunk), sum(len(H.han(e['src'])) for e in chunk)))
            print('→', fn, '段', len(chunk), '羯磨文字數',
                  sum(len(H.han(e['src'])) for e in chunk), flush=True)

    io.open(os.path.join(OUT, 'mapping.json'), 'w', encoding='utf-8',
            newline='\n').write(json.dumps(mapping, ensure_ascii=False, indent=1) + '\n')
    readme = ['# 業疏羯磨文 翻譯材料（rt 對位回覆＋ss 補切段）', '',
              '- 一段 = 羯磨文的一個切段（rt 有 segs 者照用；07/08 另套 ss.txt；如 `J0703-1`）。',
              '- 【參考疏文】附整段疏文；**分檔字數只算要翻譯的羯磨文**，疏文不計。',
              '- 第07＋08篇合併分 2 檔（使用者指定）；其餘篇依 2000 字/檔自動切。', '',
              '| 檔 | 段數 | 羯磨文字數 |', '|:--|--:|--:|']
    for fn, n, ln in written:
        readme.append('| `%s` | %d | %d |' % (fn, n, ln))
    readme += ['', '## 回覆格式', '', '```', '## J0703-1', '白話：…', '```', '']
    io.open(os.path.join(OUT, 'README.md'), 'w', encoding='utf-8',
            newline='\n').write('\n'.join(readme) + '\n')
    print('完成', OUT)


if __name__ == '__main__':
    main()
