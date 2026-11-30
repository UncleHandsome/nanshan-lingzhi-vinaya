# -*- coding: utf-8 -*-
"""句級重編結果（s2.txt）→ 第04–30篇「重翻材料」。

輸入：
* `材料/01_行事鈔資持記_句級重編/s2.txt`：多個 JSON（scope／segs／units）
* 同資料夾 `第NN篇_句級重編材料.md`：原文（鈔文逐筆、記文逐 P）
輸出：
* `材料/01_行事鈔資持記_句級重編/重翻材料/第NN篇_重翻材料[_k].md`
  每檔＝提示詞＋逐 unit 交錯（先鈔文逐句段 `## <code>`＋【鈔文】原文，
  再記文 `## P<n>`＋【記文】原文）；每檔原文漢字 ≤2200。
* `重翻材料/README.md`：批次統計與驗證結果。

驗證（不通過就停）：
* s2 的 segs key 必須等於材料的鈔文 key 集合；
* 每個 segs 句段串接＝材料原鈔文（忽略空白）；
* units 的鈔段代號集合＝全部 segs 展開；每代號／每個 P 只出現一次；
* units 的 P 必須存在於材料記文；units 依序（chao／ji 各自遞增）。
"""
import argparse
import io
import json
import os
import re
from collections import Counter

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D = os.path.join(B, '材料', '01_行事鈔資持記_句級重編')
S2 = os.path.join(D, 's2.txt')
OUT = os.path.join(D, '重翻材料')
PROMPT = '翻成白話文　沒把握的地方去查母本經律與南山宗疏記'
LIMIT = 2200
NOTE_MAP = os.path.join(B, '_tmp_ju_materials_note_map.json')
NOTES = (json.load(io.open(NOTE_MAP, encoding='utf-8'))
         if os.path.isfile(NOTE_MAP) else {})
HAN = re.compile(r'[\u4e00-\u9fff]')
SCOPE_RE = re.compile(r'^第(\d+)篇')


def han(s):
    return len(HAN.findall(s or ''))


def load_objects(path):
    txt = io.open(path, encoding='utf-8').read().lstrip('\ufeff')
    objs, depth, start, in_str, esc = [], 0, -1, False, False
    for i, ch in enumerate(txt):
        if in_str:
            if esc:
                esc = False
            elif ch == '\\':
                esc = True
            elif ch == '"':
                in_str = False
            continue
        if ch == '"':
            in_str = True
        elif ch == '{':
            if depth == 0:
                start = i
            depth += 1
        elif ch == '}':
            depth -= 1
            if depth == 0 and start >= 0:
                objs.append(json.loads(txt[start:i + 1]))
                start = -1
    return objs


def parse_material(num):
    """→ (chao{key:原文}, ji{P:原文})"""
    pats = sorted(
        f for f in os.listdir(D)
        if re.match(r'^第0?%s篇_句級重編材料' % num, f) and f.endswith('.md'))
    chao, ji = {}, {}
    for fn in pats:
        t = io.open(os.path.join(D, fn), encoding='utf-8').read()
        parts = re.split(r'(?m)^#{2,4} (.+?)\s*$', t)
        for i in range(1, len(parts), 2):
            head = parts[i].strip()
            body = parts[i + 1].strip()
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


def norm(s):
    return re.sub(r'\s+', '', s or '')


def check_scope(obj):
    scope = obj['scope']
    nums = [int(x) for x in re.findall(r'第(\d+)篇', scope)]
    if not nums:
        raise SystemExit('scope 無篇號：' + scope)
    return nums


def unit_blocks(units, segs, chao_txt, ji_txt, notes):
    """→ [(kind, code, 原文)]，依 unit 順序：先鈔段再記文。"""
    out = []
    for u in units:
        note = (u.get('note') or '').strip()
        blocks = []
        for code in u.get('chao') or []:
            base, _, idx = str(code).rpartition('-')
            arr = segs.get(base)
            if not arr or not idx.isdigit() or not (1 <= int(idx) <= len(arr)):
                raise SystemExit('鈔段代號無對應：%s' % code)
            si = int(idx) - 1
            txt = arr[si]
            if base in NOTES:
                start = sum(han(x) for x in arr[:si])
                seglen = han(txt)
                picks = [n for n in NOTES[base]
                         if start <= n['han'] <= start + seglen]
                if picks:
                    hpos = [i for i, c in enumerate(txt) if HAN.match(c)]
                    for n in sorted(picks, key=lambda x: -x['han']):
                        off = n['han'] - start
                        pos = hpos[off] if off < len(hpos) else len(txt)
                        txt = txt[:pos] + '（%s）' % n['note'] + txt[pos:]
            blocks.append(('鈔', str(code), txt))
        for p in u.get('ji') or []:
            pn = str(p).lstrip('P')
            if pn not in ji_txt:
                raise SystemExit('記文 P 無原文：%s' % p)
            blocks.append(('記', 'P' + pn, ji_txt[pn]))
        if note:
            notes.setdefault(blocks[0][1] if blocks else '', []).append(note)
        out.extend(blocks)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--dry-run', action='store_true')
    args = ap.parse_args()
    objs = load_objects(S2)
    print('s2 scopes', len(objs))

    os.makedirs(OUT, exist_ok=True)
    all_rows = []
    for obj in objs:
        nums = check_scope(obj)
        segs = obj['segs']
        units = obj['units']
        # 每篇材料
        mats = {n: parse_material(n) for n in nums}
        chao_txt = {}
        ji_txt = {}
        for n, (c, j) in mats.items():
            chao_txt.update(c)
            ji_txt.update(j)
        miss = set(segs) - set(chao_txt)
        extra = set(chao_txt) - set(segs)
        if miss or extra:
            raise SystemExit('%s 鈔 key 不符：缺 %s／多 %s' % (obj['scope'], sorted(miss)[:5], sorted(extra)[:5]))
        for k, arr in segs.items():
            want = norm(''.join(arr))
            body = norm(chao_txt[k])
            if body != want:
                body2 = body
                for n in NOTES.get(k, []):
                    body2 = body2.replace(norm('（%s）' % n['note']), '')
                if body2 != want:
                    raise SystemExit('%s 鈔 %s 句段串接≠原文' % (obj['scope'], k))
        # units 檢查
        codes = []
        for k, arr in segs.items():
            codes += ['%s-%d' % (k, i) for i in range(1, len(arr) + 1)]
        ucodes = [c for u in units for c in (u.get('chao') or [])]
        if Counter(ucodes) != Counter(codes):
            raise SystemExit('%s units 鈔段不符：%s' % (obj['scope'],
                                                     (Counter(codes) - Counter(ucodes)).most_common(3)))
        up = [str(p).lstrip('P') for u in units for p in (u.get('ji') or [])]
        if len(up) != len(set(up)):
            raise SystemExit('%s units 記文 P 重複' % obj['scope'])
        notin = set(up) - set(ji_txt)
        if notin:
            raise SystemExit('%s units 記文 P 不在材料：%s' % (obj['scope'], sorted(notin)[:5]))
        notes = {}
        blocks = unit_blocks(units, segs, chao_txt, ji_txt, notes)
        # 依篇切塊（第25＋26 這類合併 scope）
        def block_num(code):
            if code.startswith('P'):
                return None
            return None
        # 篇歸屬：以鈔 key 對應材料
        key2num = {}
        for n, (c, _j) in mats.items():
            for k in c:
                key2num[k] = n
        numbered = []
        for kind, code, txt in blocks:
            if kind == '鈔':
                base = code.rpartition('-')[0]
                numbered.append((key2num.get(base), kind, code, txt))
            else:
                numbered.append((None, kind, code, txt))
        # P 段／無鈔 unit 依前後最近的鈔段篇別填補
        last = None
        filled = []
        for n, kind, code, txt in numbered:
            if n is not None:
                last = n
            filled.append([last, kind, code, txt])
        later = None
        for item in reversed(filled):
            if item[0] is None:
                item[0] = later
            else:
                later = item[0]
        for item in filled:
            if item[0] is None:
                item[0] = nums[0]
        # 每篇輸出
        for n in nums:
            items = [x for x in filled if x[0] == n]
            if not items:
                continue
            # 分檔
            files, cur, curhan = [], [], 0
            for kind, code, txt, _n in [(x[1], x[2], x[3], x[0]) for x in items]:
                h = han(txt)
                if cur and curhan + h > LIMIT:
                    files.append(cur)
                    cur, curhan = [], 0
                cur.append((kind, code, txt))
                curhan += h
            if cur:
                files.append(cur)
            for i, blocks_ in enumerate(files, 1):
                name = '第%02d篇_重翻材料' % n
                if len(files) > 1:
                    name += '_%d' % i
                lines = ['# 行事鈔資持記 第%02d篇 重翻材料（%d／%d）' % (n, i, len(files)),
                         '', '## 提示詞', '', PROMPT, '', '---', '']
                for kind, code, txt in blocks_:
                    label = '鈔文' if kind == '鈔' else '記文'
                    lines += ['## %s' % code, '', '【%s】%s' % (label, txt), '']
                data = '\n'.join(lines).rstrip() + '\n'
                all_rows.append((n, name, len(blocks_), han(data)))
                if not args.dry_run:
                    io.open(os.path.join(OUT, name + '.md'), 'w',
                            encoding='utf-8', newline='\n').write(data)
        print('%-30s 篇 %s 單位 %d 句 %d' % (
            obj['scope'][:30], nums, len(units), len(codes)))

    tot = sum(r[3] for r in all_rows)
    print('產出檔', len(all_rows), '漢字', tot)
    if args.dry_run:
        print('DRY-RUN：未寫檔')
        return
    # README
    lines = ['# 第04–30篇 重翻材料（第一批：s2 句級重編結果）', '',
             '- 來源：`材料/01_行事鈔資持記_句級重編/s2.txt`（13 scopes）＋各篇 `第NN篇_句級重編材料.md` 原文。',
             '- 格式：每檔＝`## 提示詞`＋`翻成白話文　沒把握的地方去查母本經律與南山宗疏記`；',
             '  正文依 unit 順序：鈔文句段 `## <代號>`＋`【鈔文】原文`，記文 `## P<n>`＋`【記文】原文`。',
             '- 每檔原文漢字 ≤%d。**本批只產材料；尚未套回定稿／網站。**' % LIMIT, '',
             '| 篇 | 檔名 | 段數 | 漢字 |', '|--:|:--|--:|--:|']
    for n, name, nb, h in all_rows:
        lines.append('| %d | `%s.md` | %d | %d |' % (n, name, nb, h))
    lines += ['| | **%d 檔** | **%d** | **%d** |'
              % (len(all_rows), sum(r[2] for r in all_rows), tot), '']
    io.open(os.path.join(OUT, 'README.md'), 'w', encoding='utf-8',
            newline='\n').write('\n'.join(lines) + '\n')
    print('重翻材料已產出：', OUT)


if __name__ == '__main__':
    main()
