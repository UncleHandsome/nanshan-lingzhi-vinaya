# -*- coding: utf-8 -*-
"""套用 fixx.txt（行事鈔資持記第12篇）與 fixy.txt（業疏第七篇）的修正到定稿。

fixx：逐條「原版文字 → 修改後版本」替換（限第12篇相關 rows：鈔 510–566、記 P1170–P1281）
fixy：逐段（第 N 段）修正白話；若有【疏文】／【記文】原文＋白話，則整段改寫（可拆段）

跑完後用 `_src/mk_simple_txt_0712.py` 重出兩份 txt。
"""
import io
import json
import os
import re
import sys

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FIX_X = os.path.join(B, 'fixx.txt')
FIX_Y = os.path.join(B, 'fixy.txt')
XS = os.path.join(B, '定稿', 'xingshichao.jsonl')
ZC = os.path.join(B, '定稿', 'zhichi.jsonl')
YS = os.path.join(B, '定稿', 'yeshu.jsonl')
PAIRS = os.path.join(B, '定稿', '對位結果_20261125', 'pairs_v2_index.json')
D3 = os.path.join(B, '材料', '03_業疏_自恣法篇第七')
HAN = re.compile(r'[\u3400-\u4dbf\u4e00-\u9fff\U00020000-\U0002ebef]')


def load(p):
    return [json.loads(l) for l in io.open(p, encoding='utf-8') if l.strip()]


def dump(rows, p):
    io.open(p, 'w', encoding='utf-8', newline='\n').write(
        '\n'.join(json.dumps(r, ensure_ascii=False) for r in rows) + '\n')


# ── 解析 fixx ─────────────────────────────────────────────────
def parse_fixx():
    """→ [(num, label, old, new)] ＋ [(num, 'src', label, old, new)] 型別混合。

    第一部：`**原版文字**` / `**修改後版本**`（可多組）
    第二部：`**原版【鈔文】**` / `**修改後【鈔文】**`（可多組，另可能帶 `**修改後【白話】**`）
    """
    t = io.open(FIX_X, encoding='utf-8').read()
    blocks = re.split(r'(?m)^### #(\d+)', t)
    out = []
    for i in range(1, len(blocks), 2):
        num = int(blocks[i])
        body = blocks[i + 1]
        # 第二部樣式（先處理）
        m0 = re.search(r'\*\*原版【(鈔文|記文|疏文)】\*\*：\s*`(.*?)`', body, re.S)
        if m0:
            marks = []
            for m in re.finditer(r'\*\*(原版|修改後)【(鈔文|記文|疏文|白話)】\*\*：\s*`(.*?)`',
                                 body, re.S):
                marks.append((m.group(1), m.group(2), m.group(3).strip(), m.start()))
            marks.sort(key=lambda x: x[3])
            cur = None
            for kind, lab, text, _pos in marks:
                if kind == '原版':
                    cur = (lab, text)
                elif cur is not None:
                    out.append(('part2', num, cur[0], cur[1], lab, text))
                    cur = None
            continue
        # 全域型（#19：整批把〔原註： 改成〔元照原注：）
        if '原註' in body and '元照原注' in body:
            out.append(('global', num, '〔原註：', '〔元照原注：'))
            continue
        # 編號清單（#55 等）：原版 1. `…` ／ 修改後 1. `…`
        mo = body.find('**原版文字**')
        mn = body.find('**修改後版本**')
        if mo >= 0 and mn > mo:
            olds = re.findall(r'^\s*(\d+)\.\s*`(.*?)`',
                              body[mo:mn], re.M | re.S)
            news = re.findall(r'^\s*(\d+)\.\s*`(.*?)`',
                              body[mn:], re.M | re.S)
            if olds and len(olds) == len(news):
                for (no, o), (nn, nw) in zip(olds, news):
                    out.append(('part1', num, '', o.strip(), '', nw.strip()))
                continue
        # 第一部樣式
        marks = []
        for m in re.finditer(r'\*\*原版文字(?:（([^）]*)）)?\*\*：\s*`(.*?)`', body, re.S):
            marks.append(('old', m.group(1) or '', m.group(2).strip(), m.start()))
        for m in re.finditer(r'\*\*修改後版本(?:（([^）]*)）)?\*\*：\s*`(.*?)`', body, re.S):
            marks.append(('new', m.group(1) or '', m.group(2).strip(), m.start()))
        marks.sort(key=lambda x: x[3])
        cur = None
        for kind, label, text, _pos in marks:
            if kind == 'old':
                cur = (label, text)
            elif cur is not None:
                out.append(('part1', num, cur[0], cur[1], '', text))
                cur = None
    return out


# ── 解析 fixy ─────────────────────────────────────────────────
def parse_fixy():
    """→ [{num, segno, white?, sources:[(label,text)]}]"""
    t = io.open(FIX_Y, encoding='utf-8').read()
    blocks = re.split(r'(?m)^### 編號\s*(\d+)', t)
    out = []
    for i in range(1, len(blocks), 2):
        num = int(blocks[i])
        body = blocks[i + 1]
        hm = re.search(r'第\s*(\d+)\s*段', body)
        if not hm:
            continue
        segno = int(hm.group(1))
        item = dict(num=num, segno=segno, sources=[])
        # 原文（可能多段：疏文/記文…）
        for m in re.finditer(r'\*\*【(疏文|記文|鈔文|序文|註文|律文)】\*\*(.*?)(?=\n\s*\*\*白話\*\*：|\n\s*\*\*【|\n\s*---|\Z)',
                             body, re.S):
            src = m.group(2).strip()
            src = re.sub(r'\n+\*\*白話\*\*：.*$', '', src, flags=re.S).strip()
            if src:
                item['sources'].append((m.group(1), src))
        # 白話（同段可能多段，依序對應 sources）
        whites = []
        for m in re.finditer(r'\*\*白話\*\*：\s*(.*?)(?=\n\s*\*\*【|\n\s*---|\Z)', body, re.S):
            w = m.group(1).strip()
            w = re.sub(r'\n\s*\*\(.*?\*\)\s*$', '', w, flags=re.S).strip()
            whites.append(w)
        if whites:
            item['whites'] = whites
        elif not item['sources']:
            continue
        out.append(item)
    return out


# ── 修正範圍 ─────────────────────────────────────────────────
def p12_rows():
    idx = json.load(io.open(PAIRS, encoding='utf-8'))
    chao_keys, ji_keys = set(), set()
    for u in idx['units'].get('第12篇') or []:
        for c in u.get('chao') or []:
            chao_keys.add(str(c).rpartition('-')[0])
        for j in u.get('ji') or []:
            ji_keys.add(str(j))
    return chao_keys, ji_keys


def _replace_in_row(r, old, new):
    hit = False
    for field in ('translation', 'source', 'display_source'):
        v = r.get(field)
        if v and old in v:
            r[field] = v.replace(old, new)
            hit = True
    for seg in r.get('segments') or []:
        for field in ('translation', 'source', 'display_source'):
            v = seg.get(field)
            if v and old in v:
                seg[field] = v.replace(old, new)
                hit = True
    return hit


def apply_fixx():
    fixes = parse_fixx()
    print('fixx 條目', len(fixes))
    xs = load(XS)
    zc = load(ZC)
    chao_keys, ji_keys = p12_rows()
    xs_map = {str(r['key']): r for r in xs}
    zc_map = {str(r['key']): r for r in zc}
    targets = [(r, '鈔') for k, r in xs_map.items() if k in chao_keys] + \
              [(r, '記') for k, r in zc_map.items() if k in ji_keys]
    applied = unapplied = 0
    miss = []
    for item in fixes:
        kind, num = item[0], item[1]
        if kind == 'global':
            old, new = item[2], item[3]
            n = 0
            for r, _k in targets:
                for field in ('translation', 'source', 'display_source'):
                    v = r.get(field)
                    if v and old in v:
                        r[field] = v.replace(old, new)
                        n += 1
                for seg in r.get('segments') or []:
                    for field in ('translation', 'source', 'display_source'):
                        v = seg.get(field)
                        if v and old in v:
                            seg[field] = v.replace(old, new)
                n += 0
            if n:
                applied += 1
            else:
                unapplied += 1
                miss.append(('#%02d' % num, old))
            continue
        if kind == 'part1':
            _lab, old, new = item[2], item[3], item[5]
            hit = False
            for r, _k in targets:
                if _replace_in_row(r, old, new):
                    hit = True
            if not hit:
                pref = old[:14]
                for r, _k in targets:
                    for seg in r.get('segments') or []:
                        tv = seg.get('translation') or ''
                        sv = seg.get('source') or ''
                        if pref and (pref in tv or pref in sv):
                            if '白話' in (_lab or '') or '白話' in (new or '')[:0]:
                                                seg['translation'] = new if '白話' in _lab else seg.get('translation')
                            if '白話' not in _lab:
                                seg['source'] = new
                                seg['display_source'] = new
                            hit = True
                            break
                    if hit:
                        break
            if hit:
                applied += 1
            else:
                unapplied += 1
                miss.append(('#%02d' % num, old[:36]))
        else:
            old_lab, old, new_lab, new = item[2], item[3], item[4], item[5]
            hit = False
            for r, _k in targets:
                if _replace_in_row(r, old, new):
                    hit = True
                    if new_lab == '白話':
                        # 白話整段替換：找含新鈔文的段，換掉它的白話
                        for seg in r.get('segments') or []:
                            if new in (seg.get('source') or '') or new in (seg.get('display_source') or ''):
                                seg['translation'] = new
                        if new in (r.get('source') or '') or new in (r.get('display_source') or ''):
                            r['translation'] = new
            if hit:
                applied += 1
            else:
                unapplied += 1
                miss.append(('#%02d' % num, old[:36]))
    # 重組 row-level 欄位
    for r, _kind in targets:
        sl = r.get('segments') or []
        if sl:
            r['translation'] = ''.join((seg.get('translation') or '') for seg in sl)
            if any(seg.get('source') for seg in sl):
                r['source'] = ''.join((seg.get('source') or '') for seg in sl)
            if r.get('display_source') is not None and any(seg.get('display_source') for seg in sl):
                r['display_source'] = ''.join((seg.get('display_source') or '') for seg in sl)
    print('fixx 套用', applied, '未找到', unapplied)
    for m in miss:
        print('  未套用', m[0], m[1])
    dump(xs, XS)
    dump(zc, ZC)
    return applied, unapplied


def ys_seven_segments():
    """→ [(row, seg_idx)] 依 txt 輸出順序（第七篇）。"""
    keys = []
    d = os.path.join(D3, '翻譯材料', '已回覆')
    for f in ('業疏第七篇_001.md', '業疏第七篇_002.md'):
        t = io.open(os.path.join(d, f), encoding='utf-8').read()
        for h in re.findall(r'(?m)^## (.+)$', t):
            m = re.match(r'^(\S+?)（', h.strip())
            if m and m.group(1) not in keys:
                keys.append(m.group(1))
    rows = {str(r['key']): r for r in load(YS)}
    order = []
    for k in keys:
        r = rows.get(k)
        if not r:
            continue
        for si, _s in enumerate(r.get('segments') or []):
            order.append((r, si))
    return order


def apply_fixy():
    import difflib
    fixes = parse_fixy()
    print('fixy 條目', len(fixes))
    keys = []
    d = os.path.join(D3, '翻譯材料', '已回覆')
    for f in ('業疏第七篇_001.md', '業疏第七篇_002.md'):
        t = io.open(os.path.join(d, f), encoding='utf-8').read()
        for h in re.findall(r'(?m)^## (.+)$', t):
            m = re.match(r'^(\S+?)（', h.strip())
            if m and m.group(1) not in keys:
                keys.append(m.group(1))
    rows_all = load(YS)
    ym = {str(r['key']): r for r in rows_all}
    cands = []          # (row, seg)
    for k in keys:
        r = ym.get(k)
        if not r:
            continue
        for seg in r.get('segments') or []:
            cands.append((r, seg))

    def best(text, field):
        best_score = 0.0
        best = None
        for r, seg in cands:
            v = (seg.get(field) or '')
            if not v:
                continue
            sc = difflib.SequenceMatcher(None, text, v).ratio()
            if sc > best_score:
                best_score = sc
                best = (r, seg)
        return best, best_score

    applied = unapplied = 0
    changed_rows = set()
    for f in fixes:
        whites = f.get('whites') or []
        sources = f.get('sources') or []
        hit = False
        if sources:
            for lab, src in sources:
                tgt, sc = best(src, 'source')
                if tgt and sc > 0.45:
                    r, seg = tgt
                    seg['source'] = src
                    seg['display_source'] = src
                    seg['label'] = lab
                    changed_rows.add(id(r))
                    hit = True
        if whites:
            w = whites[0]
            tgt, sc = best(w, 'translation')
            if tgt and sc > 0.45:
                r, seg = tgt
                seg['translation'] = w
                changed_rows.add(id(r))
                hit = True
        if hit:
            applied += 1
        else:
            unapplied += 1
            print('  未套用', f['num'], (sources[0][1] if sources else whites[0])[:30])
    for r in rows_all:
        if id(r) not in changed_rows:
            continue
        sl = r.get('segments') or []
        if sl:
            r['translation'] = ''.join((seg.get('translation') or '') for seg in sl)
            if any(seg.get('source') for seg in sl):
                r['source'] = ''.join((seg.get('source') or '') for seg in sl)
                r['display_source'] = ''.join((seg.get('display_source') or '') for seg in sl)
    print('fixy 套用', applied, '未套用', unapplied)
    dump(rows_all, YS)


if __name__ == '__main__':
    which = sys.argv[1] if len(sys.argv) > 1 else 'all'
    if which in ('all', 'x'):
        apply_fixx()
    if which in ('all', 'y'):
        apply_fixy()
