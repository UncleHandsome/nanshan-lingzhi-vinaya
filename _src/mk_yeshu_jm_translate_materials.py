# -*- coding: utf-8 -*-
"""用最終 units 產生業疏羯磨文翻譯材料（只譯【羯磨文】，附參考疏文）。

S 參考行改用 s_index_old.json 解析：S → 定稿 {key, seg_index} → 該段原文
（優先用 display_source 句讀校定，空才退回 source）。**不再**用「第 i 個疏文段」
的現行枚舉解 S（03b_卷一之三_0016 段0 由疏文改記文後會少一段而錯位）。

用法：
  python -X utf8 _src/mk_yeshu_jm_translate_materials.py
  python -X utf8 _src/mk_yeshu_jm_translate_materials.py --out _tmp/材料10_regen

--out 指定非預設目錄時，不刪該目錄既有檔案（只覆寫同名輸出）；寫預設目錄時只清
產生器自己的輸出（`第*_翻譯材料_N.md`、`README_01-06.md`、`index_01-06.json`），
不動 `README.md`、`mapping.json`、`來源_*.txt` 等既有檔。
"""
import argparse
import io
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mk_yeshu_hebian_materials as H

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
UNITS = os.path.join(B, '材料', '03_業疏羯磨文/合編重編材料', '最終units')
INDEX = os.path.join(B, '材料', '03_業疏羯磨文/合編重編材料', 's_index_old.json')
DEFAULT_OUT = os.path.join(B, '材料', '03_業疏羯磨文/翻譯材料')
LIMIT_HAN = 1950
PROMPT = '翻成白話文　沒把握的地方去查母本經律與南山宗疏記'
FILES = ['01_第01篇_units.json', '02_第02篇_units.json', '03_第03篇_units.json',
         '04-06_第04-06篇_units.json']
GEN_MD = re.compile(r'^第.+_翻譯材料_\d+\.md$')
GEN_NAMES = ('README_01-06.md', 'index_01-06.json')


def clean_generated(out):
    """只刪產生器自己會重建的檔，不動 README.md／mapping.json／來源_*.txt 等。"""
    for f in os.listdir(out):
        if GEN_MD.match(f) or f in GEN_NAMES:
            os.remove(os.path.join(out, f))


def han(s):
    return len(re.findall(r'[\u4e00-\u9fff]', s or ''))


def load_s_index(path=INDEX):
    """讀舊 S 索引，並檢查與現行定稿一致（key 存在、seg_index 合法）。"""
    if not os.path.exists(path):
        raise SystemExit('缺少索引 %s；請先跑 python -X utf8 _src/build_s_index_old.py' % path)
    d = json.load(io.open(path, encoding='utf-8'))
    idx = d.get('index') or {}
    nseg = {}
    for r in H.load_ys_rows():
        nseg[str(r.get('key'))] = len(r.get('segments') or [])
    bad = []
    for s, e in idx.items():
        k = str(e.get('key'))
        si = e.get('seg_index')
        if k not in nseg or not isinstance(si, int) or not (0 <= si < nseg[k]):
            bad.append((s, k, si))
    if bad:
        raise SystemExit('s_index_old.json 與現行定稿不一致（%d 筆，例 %r）；'
                         '請重跑 python -X utf8 _src/build_s_index_old.py' % (len(bad), bad[:3]))
    return d, idx


def main():
    ap = argparse.ArgumentParser(description='業疏羯磨文翻譯材料（key-based S 解析）')
    ap.add_argument('--out', default=DEFAULT_OUT,
                    help='輸出目錄（預設：材料/03_業疏羯磨文/翻譯材料）')
    ap.add_argument('--index', default=INDEX, help='舊 S 索引 JSON（預設 s_index_old.json）')
    a = ap.parse_args()
    out = os.path.abspath(a.out)
    clean_out = (os.path.normcase(out) == os.path.normcase(os.path.abspath(DEFAULT_OUT)))

    doc, sindex = load_s_index(a.index)
    textmap = H.load_seg_text_map(display=True)
    stxt = {}
    for s, e in sindex.items():
        t = textmap.get((str(e['key']), e['seg_index']))
        if t is not None:
            stxt[s] = (str(e['key']), t)
    print('舊 S 索引 %d 筆（total=%s）；輸出 %s' % (len(stxt), doc.get('total'), out), flush=True)

    jm = H.parse_jm()
    jtext = {}
    for pi, (name, paras) in enumerate(jm, 1):
        cl = [p for p in paras if len(H.han(p)) >= 4]
        for j, p in enumerate(cl, 1):
            jtext['J%02d%02d' % (pi, j)] = p
    os.makedirs(out, exist_ok=True)
    if clean_out:
        clean_generated(out)

    index = {}
    stats = []
    miss_s = {}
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
            refs = []
            for s in shu:
                ent = stxt.get(s)
                if ent is None:
                    miss_s[s] = miss_s.get(s, 0) + 1
                    continue
                refs.append('- %s｜`%s`｜%s' % (s, ent[0], ent[1]))
            for code in jm_codes:
                # 支援多層子段代號（如 J0317-3-1）：去掉尾端 -N 後到 segs 取對應子段文字。
                m = re.match(r'^(J\d{4}(?:-\d+)*)-(\d+)$', code)
                base = m.group(1) if m else code
                txt = None
                if code in segs and isinstance(segs[code], list):
                    txt = ''.join(segs[code]) if len(segs[code]) == 1 else None
                if txt is None and m and base in segs and isinstance(segs[base], list):
                    try:
                        txt = segs[base][int(m.group(2)) - 1]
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
            p = os.path.join(out, name)
            io.open(p, 'w', encoding='utf-8', newline='\n').write('\n'.join(L) + '\n')
            for code, _t, _r, _n in ch:
                index[code] = name
            stats.append((name, len(ch), sum(han(t) for _c, t, _r, _n in ch),
                          os.path.getsize(p)))
            print(name, 'blocks', len(ch), 'han', stats[-1][2], 'bytes', stats[-1][3])

    io.open(os.path.join(out, 'index_01-06.json'), 'w', encoding='utf-8', newline='\n').write(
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
    io.open(os.path.join(out, 'README_01-06.md'), 'w', encoding='utf-8',
            newline='\n').write('\n'.join(L) + '\n')
    if miss_s:
        print('WARNING 索引外 S（已略過）：%d 種 %r' % (len(miss_s), sorted(miss_s)[:10]))
    print('DONE files', len(stats), 'out', out)


if __name__ == '__main__':
    main()
