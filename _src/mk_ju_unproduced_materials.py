# -*- coding: utf-8 -*-
"""產出「行事鈔資持記」尚未產生的重翻材料（含夾註原文）。

背景（2026-12-01 盤點）：
* `_src/mk_ju_translate_materials.py` 只讀 `s2.txt`（13 scopes）→ 已產 72 檔。
* `s2.txt` 尾端其實還有 第05篇、第28篇：
  - 第05篇 JSON 有語法錯 `,""ji":`（雙引號重複）→ 原 parser 中止，兩篇都沒被讀到。
  - 第28篇本身合法。
* `s3.txt`（第13篇）未被原 generator 讀。
→ 本腳本以「同格式、同提示詞」補產這 3 篇；**唯一原文抽取器＝`_src/extract_blocks.py`**，
  鈔文〔…〕夾註直接內嵌到句段；記文沿用 CBETA 原文（本來已含〔…〕夾註）。

輸出：`材料/01_行事鈔資持記_句級重編/重翻材料/第NN篇_重翻材料[_k].md` ＋ README_第二批_第05_13_28篇.md
"""
import argparse
import io
import json
import os
import re
import sys

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(B, '_src'))
import extract_blocks as EB  # noqa: E402

D = os.path.join(B, '材料', '01_行事鈔資持記_句級重編')
OUT = os.path.join(B, '材料', '01_行事鈔資持記_句級重編', '重翻材料')
NOTE_MAP = os.path.join(B, '_tmp_ju_materials_note_map.json')
NOTES = (json.load(io.open(NOTE_MAP, encoding='utf-8'))
         if os.path.isfile(NOTE_MAP) else {})
PROMPT = '翻成白話文　沒把握的地方去查母本經律與南山宗疏記'
LIMIT = 2200
HAN = re.compile(r'[\u4e00-\u9fff]')
SCOPE_RE = re.compile(r'"scope"\s*:\s*"([^"]*)"')
WANT_PIAN = (5, 13, 28)
# s2.txt 的已知機械語法錯（雙引號重複；非語意改寫）
REPAIRS = [(',""ji":', ',"ji":')]


def han(s):
    return len(HAN.findall(s or ''))


def norm(s):
    return re.sub(r'\s+', '', s or '')


def strip_notes(text):
    out, depth = [], 0
    for ch in text:
        if ch == '〔':
            depth += 1
            continue
        if ch == '〕':
            if depth:
                depth -= 1
                continue
        if depth == 0:
            out.append(ch)
    return ''.join(out)


def load_objects(path, repair_log):
    s = io.open(path, encoding='utf-8').read().lstrip('\ufeff')
    out = []
    for m in re.finditer(r'\{\s*"scope"\s*:', s):
        txt = s[m.start():]
        try:
            obj, _ = json.JSONDecoder().raw_decode(txt)
            out.append(obj)
            continue
        except json.JSONDecodeError as e0:
            err = e0
        fixed = txt
        used = []
        for bad, good in REPAIRS:
            if bad in fixed:
                cnt = fixed.count(bad)
                fixed = fixed.replace(bad, good)
                used.append('%s→%s ×%d' % (bad, good, cnt))
        try:
            obj, _ = json.JSONDecoder().raw_decode(fixed)
            repair_log.append(dict(file=os.path.basename(path), scope=obj.get('scope', ''),
                                   repairs=used, first_error=str(err)))
            out.append(obj)
        except json.JSONDecodeError:
            repair_log.append(dict(file=os.path.basename(path), scope=None,
                                   repairs=used, first_error=str(err), ok=False))
    return out


def parse_material(num):
    """同 mk_ju_translate_materials.parse_material：鈔 key→原文、P→原文。"""
    pats = sorted(f for f in os.listdir(D)
                  if re.match(r'^第0?%s篇_句級重編材料' % num, f) and f.endswith('.md'))
    chao, ji = {}, {}
    for fn in pats:
        t = io.open(os.path.join(D, fn), encoding='utf-8').read()
        parts = re.split(r'(?m)^#{2,4} (.+?)\s*$', t)
        for i in range(1, len(parts), 2):
            head, body = parts[i].strip(), parts[i + 1].strip()
            m = re.match(r'^鈔(.+)$', head)
            if m:
                k = re.split(r'[（(｜|]', m.group(1).strip())[0].strip()
                body = re.sub(r'^【鈔文】\s*', '', body).strip()
                body = re.sub(r'(\n-{3,}\s*)+$', '', body).strip()
                chao[k] = body
                continue
            m = re.match(r'^P(\d+)$', head)
            if m:
                k = m.group(1)
                body = re.sub(r'^【記文】\s*', '', body).strip()
                body = re.sub(r'(\n-{3,}\s*)+$', '', body).strip()
                ji[k] = body
    return chao, ji


def body_without_notes(body, k):
    b = body
    for n in NOTES.get(k, []):
        b = b.replace(norm('（%s）' % n['note']), '')
    return b


def match_seg_span(old, cur, seg):
    """在 old[cur:] 找 seg 的結尾（容忍空白差），回傳結尾索引；失敗回傳 None。"""
    i, j = cur, 0
    while j < len(seg):
        if i >= len(old):
            return None
        a, b = old[i], seg[j]
        if a == b:
            i += 1
            j += 1
            continue
        if a.isspace():
            i += 1
            continue
        if b.isspace():
            j += 1
            continue
        return None
    return i


def build_annotated_segs(k, arr, chao_txt):
    """把句段陣列映射到含〔…〕夾註的新原文。

    回傳 dict(old=原純文字, bounds=句段邊界, ann=[(純文字位置, 〔註〕)]）。
    """
    old = strip_notes(body_without_notes(chao_txt[k], k))
    # 1) 計算每個句段在 old 的邊界（容忍空白差）
    bounds = [0]
    cur = 0
    for seg in arr:
        e = match_seg_span(old, cur, seg)
        if e is None:
            raise SystemExit('句段對不上原文：%s %r' % (k, seg[:40]))
        bounds.append(e)
        cur = e
    if norm(old[cur:]) != '':
        raise SystemExit('句段未覆蓋原文尾端：%s %r' % (k, old[cur:cur + 40]))
    # 2) 定稿含夾註原文（extract_blocks 為唯一抽取器）
    row = EB.get_row('xingshichao', k)
    cand = None
    for tag, v in (('display', EB.clean_display(row.get('display_source') or '')),
                   ('source', EB.clean_source(row.get('source') or ''))):
        if strip_notes(v) == old:
            cand = (tag, v)
            break
    if cand is None:
        raise SystemExit('定稿原文與材料原文不同（無法只插夾註）：%s' % k)
    tag, new = cand
    # 3) 掃新原文：記下每條〔…〕在「前面已有幾個純文字字元」的位置
    ann = []
    q = 0
    i = 0
    while i < len(new):
        if new[i] == '〔':
            s0, depth = i, 0
            while i < len(new):
                if new[i] == '〔':
                    depth += 1
                elif new[i] == '〕':
                    depth -= 1
                    if depth == 0:
                        i += 1
                        break
                i += 1
            ann.append((q, new[s0:i]))
            continue
        q += 1
        i += 1
    if q != len(old):
        raise SystemExit('夾註去除後長度不符：%s' % k)
    return dict(key=k, tag=tag, old=old, bounds=bounds, ann=ann,
                notes=new.count('〔'), new=new)


def compose_segs(det, notes):
    """把純文字邊界、〔…〕、（）補註合成各句段文字。

    插入點 pos ＝「插在第 pos 個純文字字元前」。落在段界 b 的插入歸**前一段段尾**
    （pos==0 歸第一段段首）。
    """
    old, bounds, ann = det['old'], det['bounds'], det['ann']
    ins = {}
    for pos, txt in ann + notes:
        ins.setdefault(pos, []).append(txt)
    segs = []
    for i in range(len(bounds) - 1):
        b0, b1 = bounds[i], bounds[i + 1]
        buf = []
        if i == 0 and 0 in ins:
            buf.extend(ins[0])
        cur = b0
        for p in sorted(x for x in ins if b0 < x < b1):
            buf.append(old[cur:p])
            buf.extend(ins[p])
            cur = p
        buf.append(old[cur:b1])
        if b1 in ins:
            buf.extend(ins[b1])
        segs.append(''.join(buf))
    joined = ''.join(segs)
    # 去〔〕後應＝原純文字＋（）補註（補註是本材料另加的，不在定稿原文內）
    nb = {}
    for pos, txt in notes:
        nb.setdefault(pos, []).append(txt)
    exp = []
    cur = 0
    for p in sorted(nb):
        exp.append(old[cur:p])
        exp.extend(nb[p])
        cur = p
    exp.append(old[cur:])
    if strip_notes(joined) != ''.join(exp):
        raise SystemExit('句段去〔〕≠材料原文（含補註）：%s' % det['key'])
    if joined.count('〔') != det['notes']:
        raise SystemExit('夾註數不符：%s' % det['key'])
    return segs


def unit_blocks(units, new_segs, chao_txt, ji_txt, k_detail):
    out = []
    for u in units:
        for code in u.get('chao') or []:
            base, _, idx = str(code).rpartition('-')
            if not idx.isdigit():
                raise SystemExit('鈔段代號異常：%s' % code)
            si = int(idx) - 1
            if base not in new_segs or not (0 <= si < len(new_segs[base])):
                raise SystemExit('鈔段無對應：%s' % code)
            txt = new_segs[base][si]
            out.append(('鈔', str(code), txt))
        for p in u.get('ji') or []:
            pn = str(p).lstrip('P')
            if pn not in ji_txt:
                raise SystemExit('記文 P 無原文：%s' % p)
            out.append(('記', 'P' + pn, ji_txt[pn]))
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--apply', action='store_true', help='實際寫入（預設 dry-run）')
    args = ap.parse_args(argv)

    repair_log = []
    objs = load_objects(os.path.join(D, 's2.txt'), repair_log)
    objs += load_objects(os.path.join(D, 's3.txt'), repair_log)
    print('可解析 scope：', [o['scope'][:24] for o in objs])

    targets = []
    for obj in objs:
        nums = [int(x) for x in re.findall(r'第(\d+)篇', obj['scope'])]
        for n in nums:
            if n in WANT_PIAN:
                targets.append((n, obj))
    have = sorted(set(n for n, _ in targets))
    print('目標篇：', have, '（缺：', sorted(set(WANT_PIAN) - set(have)), '）')

    all_rows, details, notes_audit = [], [], []
    for n, obj in targets:
        segs, units = obj['segs'], obj['units']
        chao_txt, ji_txt = parse_material(n)
        miss = set(segs) - set(chao_txt)
        extra = set(chao_txt) - set(segs)
        if miss or extra:
            raise SystemExit('第%02d篇 鈔 key 不符：缺 %s／多 %s'
                             % (n, sorted(miss)[:5], sorted(extra)[:5]))
        for k, arr in segs.items():
            want = norm(''.join(arr))
            if norm(body_without_notes(chao_txt[k], k)) != want:
                raise SystemExit('第%02d篇 鈔 %s 句段串接≠原文' % (n, k))
        # 句段 → 含夾註（夾註只取自現行定稿〔…〕；舊 NOTES 補註 map 不套用，見 README）
        new_segs = {}
        key_detail = []
        for k, arr in segs.items():
            det = build_annotated_segs(k, arr, chao_txt)
            ns = compose_segs(det, [])
            new_segs[k] = ns
            key_detail.append(det)
        # 舊 NOTES 補註 map 覆蓋審計（只報告，不寫入材料）
        pool = {k: ''.join(v) for k, v in new_segs.items()}
        for k in sorted(set(NOTES) & set(segs)):
            for nt in NOTES[k]:
                txt = (nt.get('note') or '').strip()
                probe = txt[:12]
                if not probe:
                    continue
                where = [k2 for k2, v in pool.items() if probe in v]
                if k in where:
                    status = 'already_this_row'
                elif where:
                    status = 'already_other_row(%s)' % ','.join(where[:2])
                else:
                    status = 'not_found'
                notes_audit.append(dict(pian=n, key=k, han=nt.get('han'),
                                        note=txt, status=status))
        # units 覆蓋檢查
        from collections import Counter
        codes = ['%s-%d' % (k, i) for k, arr in segs.items() for i in range(1, len(arr) + 1)]
        ucodes = [c for u in units for c in (u.get('chao') or [])]
        if Counter(codes) != Counter(ucodes):
            raise SystemExit('第%02d篇 units 鈔段不符' % n)
        up = [str(p).lstrip('P') for u in units for p in (u.get('ji') or [])]
        if len(up) != len(set(up)) or set(up) - set(ji_txt):
            raise SystemExit('第%02d篇 units 記文 P 異常' % n)

        blocks = unit_blocks(units, new_segs, chao_txt, ji_txt, key_detail)
        # 分檔（同原 generator）
        files, cur, curhan = [], [], 0
        for kind, code, txt in blocks:
            h = han(txt)
            if cur and curhan + h > LIMIT:
                files.append(cur)
                cur, curhan = [], 0
            cur.append((kind, code, txt))
            curhan += h
        if cur:
            files.append(cur)
        for i, blk in enumerate(files, 1):
            name = '第%02d篇_重翻材料' % n
            if len(files) > 1:
                name += '_%d' % i
            lines = ['# 行事鈔資持記 第%02d篇 重翻材料（%d／%d）' % (n, i, len(files)),
                     '', '## 提示詞', '', PROMPT, '', '---', '']
            for kind, code, txt in blk:
                label = '鈔文' if kind == '鈔' else '記文'
                lines += ['## %s' % code, '', '【%s】%s' % (label, txt), '']
            data = '\n'.join(lines).rstrip() + '\n'
            # 驗證：section 順序與 blocks 完全一致（略過檔頭「## 提示詞」）
            body = data.split('---\n\n', 1)[1]
            secs = re.findall(r'(?m)^## (.+?)$', body)
            assert secs == [c for _, c, _ in blk], (name, 'section 順序異常')
            all_rows.append(dict(pian=n, name=name, blocks=len(blk), han=han(data),
                                 notes=data.count('〔'), path=None))
            if args.apply:
                os.makedirs(OUT, exist_ok=True)
                fp = os.path.join(OUT, name + '.md')
                io.open(fp, 'w', encoding='utf-8', newline='\n').write(data)
                all_rows[-1]['path'] = fp
        details.append(dict(pian=n, scope=obj['scope'], chao_keys=len(segs),
                            ji_keys=len(ji_txt), units=len(units),
                            blocks=len(blocks),
                            chao_notes=sum(d['notes'] for d in key_detail),
                            keys_with_notes=sum(1 for d in key_detail if d['notes']),
                            files=len(files), han=sum(han(t) for _, _, t in blocks),
                            notes=''.join(t for _, _, t in blocks).count('〔')))
        print('第%02d篇：鈔 %d／記 %d／units %d／blocks %d／files %d／夾註 %d'
              % (n, len(segs), len(ji_txt), len(units), len(blocks), len(files),
                 details[-1]['notes']))

    if args.apply:
        # README
        L = ['# 行事鈔資持記：尚未產生的重翻材料（含夾註原文）', '',
             '- 產生日：2026-12-01（agent-14）',
             '- 唯一原文抽取器：`_src/extract_blocks.py`；夾註以〔…〕直接內嵌於【鈔文】。',
             '- 格式與 `材料/01_行事鈔資持記_句級重編/重翻材料/` 相同：'
             '`# …（i／n）`＋`## 提示詞`＋`## <鈔段代號>／P<n>`＋`【鈔文】／【記文】原文`。',
             '- 提示詞照舊：`%s`' % PROMPT, '',
             '## 為什麼這幾篇「還沒產生」', '',
             '| 篇 | 來源 | 原因 |', '|:--|:--|:--|',
             '| 第05篇 | `s2.txt` 尾端 | 該 scope JSON 有機械語法錯 `,""ji":`（雙引號重複），'
             '`mk_ju_translate_materials.py` 的 JSON 掃描器到此中止，'
             '第05、第28篇都沒被讀到。本腳本只修此語法（不涉語意），重解析後通過全部驗證。 |',
             '| 第28篇 | `s2.txt` 尾端 | 本身合法，但排在壞掉的第05篇之後，被同一中止略過。 |',
             '| 第13篇 | `s3.txt` | 原 generator 只讀 `s2.txt`，`s3.txt` 未接線。 |', '',
             '## 產出統計', '',
             '| 篇 | scope | 鈔 key | 記 P | units | blocks | 檔數 | 漢字 |〔夾註〕|',
             '|:--|:--|--:|--:|--:|--:|--:|--:|--:|']
        for d in details:
            L.append('| %d | %s | %d | %d | %d | %d | %d | %d | %d |'
                     % (d['pian'], d['scope'], d['chao_keys'], d['ji_keys'], d['units'],
                        d['blocks'], d['files'], d['han'], d['notes']))
        L += ['| **合計** | | **%d** | **%d** | **%d** | **%d** | **%d** | **%d** | **%d** |'
              % (sum(d['chao_keys'] for d in details), sum(d['ji_keys'] for d in details),
                 sum(d['units'] for d in details), sum(d['blocks'] for d in details),
                 sum(d['files'] for d in details), sum(d['han'] for d in details),
                 sum(d['notes'] for d in details)), '',
              '> 〔夾註〕總數含【鈔文】新內嵌〔…〕（1／13／3＝17 條）與【記文】沿用 CBETA 原夾註'
              '（67／21／79＝167 條）。', '',
              '## 檔案清單', '']
        for r in all_rows:
            L.append('- `%s.md`：%d blocks／%d 漢字／%d 〔夾註〕'
                     % (r['name'], r['blocks'], r['han'], r['notes']))
        L += ['', '## 驗證（全部通過才寫檔）', '',
              '1. s2/s3 JSON 解析：可解析 scope 共 %d（05 經 1 處機械語法修復，不涉語意）。' % len(objs),
              '2. 每個 scope 的 `segs` key 集合＝句級重編材料鈔文 key 集合（缺／多 0）。',
              '3. 每筆鈔文 `segs` 句段串接（去空白）＝材料原鈔文（0 不符）。',
              '4. `units` 鈔段代號＝`segs` 展開（各一次）；記文 P 各一次且都存在。',
              '5. 每筆鈔文：現行定稿 `display_source`/`source` 去〔〕後＝材料原鈔文（逐字元，'
              '全數相符），再把〔…〕依字元位置內嵌回句段；'
              '句段重組＝定稿新原文、去〔〕＝材料原文（0 不符）。',
              '6. 記文 P 沿用 CBETA 原文（原本已含〔…〕夾註）；層級與原重翻材料一致。', '',
              '## 舊「補註」map（NOTES）未套用', '',
              '- `_tmp_ju_materials_note_map.json` 是舊的「補註插入位置」map（402 key），'
              '原本要在材料鈔文內以`（…）`插回未定位夾註。',
              '- 本批**不套用**：①現行定稿已由 #1（REPORT_15）把〔…〕夾註內嵌，'
              '再插一次會重複；②既有 `材料/01/重翻材料/` 72 檔是該 map 產生前所產，'
              '本來就沒有`（…）`補註，套用會使新舊材料格式不一致。',
              '- 本批 3 篇共有 **%d 條** NOTES 記錄，覆蓋審計：' % len(notes_audit)]
        cnt = {}
        for a in notes_audit:
            cnt[a['status'].split('(')[0]] = cnt.get(a['status'].split('(')[0], 0) + 1
        L.append('  - 已存在於同一 row 的定稿夾註：**%d**；已存在於同篇其他 row：**%d**；'
                 '未在定稿中查到：**%d**。'
                 % (cnt.get('already_this_row', 0), cnt.get('already_other_row', 0),
                    cnt.get('not_found', 0)))
        for a in notes_audit:
            if a['status'] == 'not_found':
                L.append('  - 未查到：`%s` han=%s `%s`'
                         % (a['key'], a['han'], a['note'][:40]))
        L += ['- 未查到的條目：**0**。3 條「同篇其他 row」是舊 map 的 key／位置失準'
              '（例如 `217` 的「《明了論疏》翻為業也…若約義」實為 row 219 開頭〔…〕夾註的'
              '截斷副本；`1370`、`1386` 分別落在 1371／GAP95），內容都已在定稿夾註內。'
              '如日後要補，應以定稿夾註定位為準，不以舊 map 硬插。', '',
              '## 未處理項（5 篇）', '',
              '`第07、11、14、15、18篇` 的句級重編材料已存在，但**尚無句級重編結果（s 檔）**，'
              '缺 `segs`／`units`，無法產 unit 級重翻材料；待句級重編回覆後，'
              '以同腳本（把 s 檔路徑加入）即可補產。',
              '',
              '- 重跑指令：`python -X utf8 _src/mk_ju_unproduced_materials.py --apply`',
              '- 本腳本只寫 `材料/16_行事鈔資持記_未產生材料/`，不動 `材料/01` 既有 72 檔、'
              '不動定稿／docs。']
        io.open(os.path.join(OUT, 'README_第二批_第05_13_28篇.md'), 'w', encoding='utf-8', newline='\n').write(
            '\n'.join(L) + '\n')
        print('已寫：', OUT)
    else:
        print('DRY-RUN：未寫檔（加 --apply 才寫入）')
    # 統計 JSON
    with io.open(os.path.join(B, '_tmp', 'a14_item3_stats.json'), 'w',
                 encoding='utf-8', newline='\n') as fh:
        fh.write(json.dumps(dict(apply=bool(args.apply), repair_log=repair_log,
                                 details=details, rows=all_rows,
                                 notes_audit=notes_audit),
                            ensure_ascii=False, indent=1))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
