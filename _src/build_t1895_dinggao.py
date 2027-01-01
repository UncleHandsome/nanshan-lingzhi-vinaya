# -*- coding: utf-8 -*-
"""T1895《量處輕重儀》第一遍翻譯回覆 → 定稿建列（第八書 t1895）。

依 _src/翻譯流程_20261223.md §5 第 4 點：新書尚無定稿列者，先以建列腳本
稽核不變量（段落數／原文逐字／代號／譯文非空／體例）後建列，再走守門與驗證。

輸入：
  TXT/T1895.txt                                  句讀底本（243 段，\n\n 分隔）
  翻譯材料_量處輕重儀_1500字_20270101/rep.txt     第一遍回覆（## LQxxxx / 【白話】）

輸出：
  TXT_句讀校定/t1895.txt                         底本（raw 座標唯一實體）
  定稿/t1895.jsonl                              243 列，key 沿用 LQ0001–LQ0243

不variables：
  - source == raw 切片（han(source) == base[raw_start:raw_end]）
  - 段數、順序、代號與材料完全一致，不增刪合併拆段
  - 只修譯文層按語標籤（（註：／（注：）→（按：），不更動底本原字
"""
import io
import json
import os
import re
import sys

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(B, '_src'))
import canonical_guard as G  # noqa: E402
from mk_t1895_materials import HEADS, label_of  # noqa: E402

BASE = os.path.join(B, 'TXT', 'T1895.txt')
RAW = os.path.join(B, 'TXT_句讀校定', 't1895.txt')
REP = os.path.join(B, '翻譯材料_量處輕重儀_1500字_20270101', 'rep.txt')
OUT = os.path.join(B, '定稿', 't1895.jsonl')
LABEL = '說明'


def load_reply():
    """解析 rep.txt，回傳 {code: 白話}；重複代號內容須完全相同，否則中止。"""
    t = io.open(REP, encoding='utf-8').read()
    out = {}
    for m in re.finditer(r'(?ms)^## (LQ\d{4})[ \t]*\n(.*?)(?=^## LQ\d{4}[ \t]*$|\Z)', t):
        code, body = m.group(1), m.group(2)
        lines = [x for x in body.splitlines() if x.strip()]
        assert lines and lines[0].startswith('【白話】'), ('缺少【白話】', code)
        trans = '\n'.join([lines[0][len('【白話】'):]] + lines[1:]).strip()
        # 體例統一：譯文層按語標籤（不更動原文）
        trans = trans.replace('（註：', '（按：').replace('（注：', '（按：')
        if code in out:
            assert out[code] == trans, ('重複代號內容不同', code)
        else:
            out[code] = trans
    return out


def main():
    paras = io.open(BASE, encoding='utf-8').read().strip().split('\n\n')
    assert len(paras) == 243, ('底本段數變動', len(paras))
    rep = load_reply()
    assert set(rep) == {'LQ%04d' % i for i in range(1, 244)}, (
        '回覆代號與材料不符', len(rep), sorted(set(rep) ^ {'LQ%04d' % i for i in range(1, 244)}))

    # 底本（raw 座標）：逐段以空行分隔，漢字序不受分隔影響
    io.open(RAW, 'w', encoding='utf-8', newline='\n').write('\n\n'.join(paras) + '\n')
    base = G.han(io.open(RAW, encoding='utf-8').read())
    assert len(base) == 22473, ('底本漢字數變動', len(base))

    rows, cur = [], 0
    for i, s in enumerate(paras, 1):
        code = 'LQ%04d' % i
        n = len(G.han(s))
        r = dict(
            book='量處輕重儀',
            book_id='t1895',
            key=code,
            label=LABEL,
            source=s,
            translation=rep[code],
            revised=False,
            segments=[dict(label=LABEL, source=s, translation=rep[code], display_source=s)],
            raw_start=cur,
            raw_end=cur + n,
            vol='全書',
            chunk=label_of(i),
            display_source=s,
            note='',
        )
        assert G.han(s) == base[cur:cur + n], ('原文與底本切片不符', code)
        assert r['translation'] and not re.match(
            r'^\s*【(疏文|記文|鈔文|律文|註文|序文|羯磨文|說明)】', r['translation']), code
        for bad, name in G.STYLE_BAD:
            assert bad not in r['translation'], (code, name, bad)
        rows.append(r)
        cur += n
    assert cur == len(base), ('raw _end 與底本不符', cur, len(base))

    with io.open(OUT, 'w', encoding='utf-8', newline='\n') as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False, separators=(',', ':')) + '\n')

    chunks = []
    for r in rows:
        if not chunks or chunks[-1][0] != r['chunk']:
            chunks.append((r['chunk'], r['raw_start'], r['key']))
    print('t1895 定稿：%d 列／%d 漢字／%d 章節，原文=底本逐字核對 0 錯'
          % (len(rows), cur, len(chunks)))
    print('章節起點：', '；'.join('%s(%s@%d)' % (c, k, p) for c, p, k in chunks))


if __name__ == '__main__':
    main()
