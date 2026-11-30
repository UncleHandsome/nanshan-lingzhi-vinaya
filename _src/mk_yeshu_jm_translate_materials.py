# -*- coding: utf-8 -*-
"""把 rt.txt（AI 的業疏合編對位回覆）轉成「羯磨文翻譯材料」（逐 rt 段）。

特點：
- 一個材料段 = 一個 rt 羯磨文段（含 rt 已拆的 J0902-1… 這種），不把整個 unit 併成一大段。
- 參考疏文只列 S 編號與前 40 字（最多 4 條），避免材料過長。
- 分檔數：07→2、08→3、09→6、10→3（使用者指定），依字數連續均衡切。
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
SS_NEW = os.path.join(B, '材料', '11_業疏羯磨文補切段材料', 'ss.txt')
SS_OLD = os.path.join(B, '材料', '11_業疏羯磨文補切段材料', '回覆', 'ss_未完整.txt')
OUT = os.path.join(B, '材料', '10_業疏羯磨文翻譯材料')
PROMPT = '翻成白話文　沒把握的地方去查母本經律與南山宗疏記'
SPLIT = {7: 2, 8: 3, 9: 6, 10: 3}



def shu_full_texts(shu_codes, rows_by_key, segs):
    """S 編號 → 該 row 的整段疏文（同 row 疏文 segments 串接；若無疏文則用 row.source）。"""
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
        txt = ''.join((s.get('source') or '') for s in sl if (s.get('label') or '') == '疏文')
        if not txt:
            txt = r.get('source') or ''
        out.append((sc, key, txt.replace('\n', ' ')))
    return out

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
        obj = json.loads(a)
        out.extend(obj if isinstance(obj, list) else [obj])
    return out


def balance_parts(weights, n):
    """連續分 n 份、最小化最大份字數；回傳切點。"""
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
    scopes = load_rt()
    jm = H.parse_jm()
    pi_of = {}
    jtext = {}
    for pi, (name, paras) in enumerate(jm, 1):
        pi_of[name] = pi
        clean = [p for p in paras if len(H.han(p)) >= 4]
        for j, p in enumerate(clean, 1):
            jtext['J%02d%02d' % (pi, j)] = p
    # 讀 ss 補切段（新檔優先，舊 partial 作 fallback）
    extra_segs = {}
    for spp in (SS_NEW,):
        if not os.path.isfile(spp):
            continue
        tt = io.open(spp, encoding='utf-8').read()
        arrs = []
        depth = 0
        start = None
        instr = esc = False
        for i, ch in enumerate(tt):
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
                    arrs.append(tt[start:i + 1])
                    start = None
        for a in arrs:
            try:
                os_ = json.loads(a)
            except Exception:
                continue
            for o in (os_ if isinstance(os_, list) else [os_]):
                if not isinstance(o, dict):
                    continue
                for code_, parts_ in (o.get('segs') or {}).items():
                    extra_segs.setdefault(code_, parts_)
    segs, idx = H.build_ys()
    rows_by_key = {str(json.loads(l)['key']): json.loads(l) for l in io.open('定稿/yeshu.jsonl', encoding='utf-8') if l.strip()}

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
        pi = None
        for name, p in pi_of.items():
            if scope.startswith('第%02d篇' % p) or name[:4] in scope:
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
        for u in units:
            jml = u.get('jm') or []
            if not jml:
                continue
            seq += 1
            unote = u.get('note') or ''
            shu = []
            for s in u.get('shu') or []:
                mm = re.match(r'S(\d{4})$', str(s))
                if not mm:
                    continue
                k = int(mm.group(1)) - 1
                if 0 <= k < len(segs):
                    key, si, lab, txt = segs[k]
                    shu.append(dict(s=str(s), key=key, seg=si, label=lab, text=txt))
            # 展開 unit 內每個 jm 段，一段一個材料段
            for codejm in jml:
                parts = None
                if '-' in codejm:
                    base, pn = codejm.rsplit('-', 1)
                    arr = segs_split.get(base)
                    if arr and pn.isdigit() and 1 <= int(pn) <= len(arr):
                        parts = [arr[int(pn) - 1]]
                    elif base in jtext:
                        parts = [jtext[base]]
                        unknown.append(('split_missing', codejm))
                    else:
                        unknown.append(('jm_missing', codejm))
                else:
                    if codejm in extra_segs:
                        parts = extra_segs[codejm]
                    elif codejm in jtext:
                        parts = [jtext[codejm]]
                    else:
                        unknown.append(('jm_missing', codejm))
                if not parts:
                    continue
                basecode = 'JM' + codejm if not codejm.startswith('J') else codejm
                for pi2, piece in enumerate(parts, 1):
                    code2 = basecode if len(parts) == 1 else '%s-%d' % (basecode, pi2)
                    entries.append(dict(
                        code=code2, src=piece.strip(), shu=shu, note=unote,
                        scope=scope, pian=pi))
                    mapping.append(dict(code=code2, pian=pi, pian_name=name,
                                        unit='JM%02d-%02d' % (pi, seq), jm=[codejm],
                                        shu=[x['s'] for x in shu], note=unote,
                                        src_han=len(H.han(piece))))
        if not entries:
            continue
        weights = [len(H.han(e['src'])) + 1 for e in entries]
        n = SPLIT.get(pi) or max(1, int(-(-sum(weights) // 2200)))
        bounds = balance_parts(weights, n)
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
                     '- 每段代號即回覆代號（如 `## J0902-1`）；不必譯或無實義者可寫「略」。',
                     '- 【參考疏文】附業疏疏文全文，供理解名相，不要翻譯它。', '',
                     '---', '']
            for e in chunk:
                head = '## %s' % e['code']
                if e['note']:
                    head += '（%s）' % e['note']
                lines += [head, '', '【羯磨文】' + e['src'], '']
                if e['shu']:
                    lines.append('【參考疏文】業疏疏文（整段）：')
                    lines.append('')
                    for sc, key, ftxt in shu_full_texts([x['s'] for x in e['shu']], rows_by_key, segs):
                        lines.append('- %s｜`%s`｜%s' % (sc, key, ftxt))
                    lines.append('')
            data = '\n'.join(lines).rstrip() + '\n'
            io.open(os.path.join(OUT, fn), 'w', encoding='utf-8', newline='\n').write(data)
            written.append((fn, len(chunk), sum(len(H.han(e['src'])) for e in chunk)))
            print('→', fn, '段', len(chunk), '羯磨文字數', sum(len(H.han(e['src'])) for e in chunk), flush=True)

    io.open(os.path.join(OUT, 'mapping.json'), 'w', encoding='utf-8',
            newline='\n').write(json.dumps(mapping, ensure_ascii=False, indent=1) + '\n')
    readme = ['# 業疏羯磨文 翻譯材料（rt 對位回覆＋ss 補切段）', '',
              '由 `_src/mk_yeshu_jm_translate_materials.py` 產生。', '',
              '- 一段 = 羯磨文的一個切段（rt 已有 segs 者照用；07/08 另套 ss.txt 補切段；如 `J0703-1`）。',
              '- 【參考疏文】附整段疏文；**分檔字數只算要翻譯的羯磨文**，疏文不計。', '',
              '| 檔 | 段數 | 字數 |', '|:--|--:|--:|']
    for fn, n, ln in written:
        readme.append('| `%s` | %d | %d |' % (fn, n, ln))
    readme += ['', '## 回覆格式', '', '```', '## J0902-1', '白話：…', '```', '',
               '## 未解析/缺段', '']
    readme += (['- %s：%s' % (u[0], u[1]) for u in unknown[:40]] or ['- 無'])
    io.open(os.path.join(OUT, 'README.md'), 'w', encoding='utf-8',
            newline='\n').write('\n'.join(readme) + '\n')
    print('缺段/未知', len(unknown))
    print('完成', OUT)


if __name__ == '__main__':
    main()
