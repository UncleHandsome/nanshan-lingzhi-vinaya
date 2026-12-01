# -*- coding: utf-8 -*-
"""業疏羯磨文「補切段」材料：針對 rt.txt 對位回覆中沒有 segs 拆段的羯磨文段，
產材料請 AI 只補「依疏文科界切段」（不重做 units）。

輸出：材料/11_業疏羯磨文補切段材料/
"""
import io
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mk_yeshu_hebian_materials as H

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RT = os.path.join(B, '材料', '03_業疏羯磨文/合編重編材料', 'rt.txt')
OUT = os.path.join(B, '三大部_ARCHIVE_20261122', '材料_20261201歸檔', '業疏羯磨文_已完成', '11_業疏羯磨文補切段材料')
MIN_HAN = 100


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

def main():
    scopes = load_rt()
    jm = H.parse_jm()
    jtext, pi_of = {}, {}
    for pi, (name, paras) in enumerate(jm, 1):
        pi_of[name] = pi
        clean = [p for p in paras if len(H.han(p)) >= 4]
        for j, p in enumerate(clean, 1):
            jtext['J%02d%02d' % (pi, j)] = p
    segs, idx = H.build_ys()
    rows_by_key = {str(json.loads(l)['key']): json.loads(l) for l in io.open('定稿/yeshu.jsonl', encoding='utf-8') if l.strip()}
    shu_text = {}
    for k, (key, si, lab, txt) in enumerate(segs):
        shu_text['S%04d' % (k + 1)] = (key, si, lab, txt)

    os.makedirs(OUT, exist_ok=True)
    for f in os.listdir(OUT):
        if f.endswith('.md') and f != 'README.md':
            os.remove(os.path.join(OUT, f))

    per_pian = {}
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
        units = obj.get('units') or []
        split_codes = set((obj.get('segs') or {}).keys())
        seen = {}
        for u in units:
            shu = [str(x) for x in (u.get('shu') or [])]
            for code in u.get('jm') or []:
                base = code.rsplit('-', 1)[0] if '-' in code else code
                if base in split_codes:
                    continue
                if base not in jtext:
                    continue
                if len(H.han(jtext[base])) < MIN_HAN:
                    continue
                rec = seen.setdefault(base, dict(code=base, text=jtext[base], shu=[], notes=set()))
                for s in shu:
                    if s not in rec['shu']:
                        rec['shu'].append(s)
                if u.get('note'):
                    rec['notes'].add(u['note'])
        if seen:
            per_pian.setdefault(pi, []).extend(seen.values())

    total = 0
    readme = ['# 業疏羯磨文「補切段」材料', '',
              '用途：`材料/09` 的 rt.txt 回覆中，08/09 有些羯磨文段已用 `segs` 再切，',
              '但 07/10（及其他未切的段）只給了 units、沒有切段，導致翻譯材料一段太長。',
              '本材料只請 AI **補切段**（不重做 units、不改字）；每段附上【疏文對應】的**疏文原文**，',
              '切點請依疏文的換科／換義處。', '',
              '## 提示詞', '',
              '切段：把每段【羯磨文】依【疏文對應】的換科／換義處切成數段（原文不可改字增刪）。',
              '只輸出 JSON：`{"scope":"…","segs":{"J0709":["段1","段2"]}}`。', '',
              '回覆放 `回覆/`。', '',
              '| 檔 | 段數 |', '|:--|--:|']
    for pi in sorted(per_pian):
        recs = per_pian[pi]
        total += len(recs)
        name = jm[pi - 1][0]
        fn = '第%02d篇_%s_補切段材料.md' % (pi, re.sub(r'篇第.*$', '', name))
        lines = ['# 第%02d篇 %s — 補切段材料' % (pi, name), '',
                 '## 提示詞', '',
                 '切段：把每段【羯磨文】依【疏文對應】的換科／換義處切成數段（原文不可改字增刪）。',
                 '只輸出 JSON：`{"scope":"%s","segs":{"J0709":["段1","段2"]}}`。' % name, '',
                 '---', '']
        for rec in sorted(recs, key=lambda x: x['code']):
            lines += ['## %s（%d 漢字）' % (rec['code'], len(H.han(rec['text']))), '',
                      '【羯磨文】' + rec['text'], '']
            if rec['shu']:
                lines.append('【疏文對應】業疏疏文（整段；切點請依這些段的換義處）：')
                lines.append('')
                for sc, key, ftxt in shu_full_texts(rec['shu'], rows_by_key, segs):
                    lines.append('- %s｜`%s`｜%s' % (sc, key, ftxt))
                lines.append('')
            if rec['notes']:
                lines.append('【原對位註記】' + '；'.join(sorted(rec['notes'])))
                lines.append('')
        io.open(os.path.join(OUT, fn), 'w', encoding='utf-8', newline='\n').write(
            '\n'.join(lines).rstrip() + '\n')
        readme.append('| `%s` | %d |' % (fn, len(recs)))
        print('→', fn, '段', len(recs))
    io.open(os.path.join(OUT, 'README.md'), 'w', encoding='utf-8',
            newline='\n').write('\n'.join(readme) + '\n')
    print('合計需補切段', total)


if __name__ == '__main__':
    main()
