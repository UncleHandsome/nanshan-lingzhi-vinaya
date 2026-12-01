# -*- coding: utf-8 -*-
"""業疏合編（層級 3）對位材料：把《隨機羯磨》(T40n1808) 十篇羯磨文，
對到《業疏》定稿的疏文段，供 AI 決定「羯磨文段插在哪個疏文段之前／之後」。

輸出：材料/07_業疏羯磨文合編對位材料/第NN篇_*.md ＋ README.md ＋ 回覆/
"""
import io
import json
import os
import re

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
JM = os.path.join(B, '原文', '隨機羯磨', 'T40n1808_隨機羯磨.txt')
YS = os.path.join(B, '定稿', 'yeshu.jsonl')
OUT = os.path.join(B, '材料', '07_業疏羯磨文合編對位材料')
PIAN = ['集法緣成篇第一', '諸界結解篇第二', '諸戒受法篇第三', '衣藥受淨篇第四',
        '諸說戒法篇第五', '諸眾安居法篇第六', '諸眾自恣法篇第七', '諸分衣法篇第八',
        '懺六聚法篇第九', '雜法住持篇第十']
# 業疏定稿中已知的篇界（找不到的用前後中點估計）
KNOWN = {
    2: ('07a_卷二之一_0003', 0),
    4: ('18a_卷四之一_0002', 0),
    5: ('19a_卷四之二_0054', 0),
    7: ('21a_卷四之四_0048', 0),
    8: ('21b_卷四之四_0023', 0),
    10: ('22b_卷四之五_0070', 0),
}
HAN = re.compile(r'[\u3400-\u4dbf\u4e00-\u9fff\U00020000-\U0002ebef]')


def han(s):
    return ''.join(HAN.findall(s or ''))


def ngrams(h, n=2):
    return set(h[i:i + n] for i in range(len(h) - n + 1))


def parse_jm():
    t = io.open(JM, encoding='utf-8').read()
    # 去掉檔頭與序（到「四分律刪補隨機羯磨卷上」第一次出現後）
    pos = t.find('四分律刪補隨機羯磨卷上')
    body = t[pos:] if pos >= 0 else t
    # 篇界：行首篇名
    marks = []
    for name in PIAN:
        for m in re.finditer(r'(?m)^\s*[◎\s]*' + re.escape(name) + r'\s*$', body):
            marks.append((m.start(), name))
            break
    marks.sort()
    out = []
    for i, (p, name) in enumerate(marks):
        end = marks[i + 1][0] if i + 1 < len(marks) else len(body)
        blk = body[p + len(name):end]
        paras = [x.strip() for x in re.split(r'\n\s*\n', blk) if x.strip()]
        out.append((name, paras))
    return out


# 疏文／序文是 S 編號枚舉的段別；S 只是「舊代號」，key + seg_index 才穩定。
SHU_LABELS = ('疏文', '序文')
# 2026-12-01 commit cc6a7f3 把 03b_卷一之三_0016 段0 的段別由「疏文」改成「記文」，
# 但舊材料／units 的 S 編號是在改動前枚舉的；要重建舊 S 編號得把它插回原位。
OLD_REINSERT = ('03b_卷一之三_0016', 0)


def load_ys_rows():
    return [json.loads(l) for l in io.open(YS, encoding='utf-8') if l.strip()]


def _rows_by_raw_start(rows):
    """依 row.raw_start 排序（穩定）；定稿檔案序本來就是 raw_start 序。"""
    order = sorted(range(len(rows)),
                   key=lambda i: (rows[i].get('raw_start') if rows[i].get('raw_start') is not None else -1, i))
    if order == list(range(len(rows))):
        return rows
    return [rows[i] for i in order]


def build_ys(display=False, old_enum=False):
    """回傳 (segs, idx)。

    segs：[(key, seg_index, label, text)]，依定稿檔案序（＝row.raw_start 序）。
    display=True    text 取 display_source（空／漢字對不上才退回 source）。
    old_enum=True   依 raw_start 把 03b_卷一之三_0016 段0 插回當年位置，
                    重建 2026-12-01 改段別之前的舊 S 編號枚舉（S0001…）。
    預設參數與舊版回傳格式完全相同，既有呼叫端不受影響。
    """
    rows = load_ys_rows()
    if old_enum:
        rows = _rows_by_raw_start(rows)
    segs = []   # (key, si, label, text)
    for r in rows:
        key = str(r.get('key'))
        for si, s in enumerate(r.get('segments') or []):
            lab = s.get('label') or ''
            special = old_enum and (key, si) == OLD_REINSERT
            if lab not in SHU_LABELS and not special:
                continue
            if special and lab not in SHU_LABELS:
                lab = '疏文(舊)'   # 當年段別；僅作標記，不影響 text
            src = s.get('source') or ''
            text = src
            if display:
                d = s.get('display_source')
                if (d or '').strip() and han(d) == han(src):
                    text = d
            segs.append((key, si, lab, text))
    idx = {}
    for i, x in enumerate(segs):
        idx[(x[0], x[1])] = i
    return segs, idx


def load_seg_text_map(display=True):
    """(key, seg_index) → 該段原文；display=True 取 display_source（空才退回 source）。"""
    mp = {}
    for r in load_ys_rows():
        key = str(r.get('key'))
        for si, s in enumerate(r.get('segments') or []):
            src = s.get('source') or ''
            text = src
            if display:
                d = s.get('display_source')
                if (d or '').strip() and han(d) == han(src):
                    text = d
            mp[(key, si)] = text
    return mp


def main():
    os.makedirs(OUT, exist_ok=True)
    os.makedirs(os.path.join(OUT, '回覆'), exist_ok=True)
    for f in os.listdir(OUT):
        if f.endswith('.md') and f not in ('README.md',):
            os.remove(os.path.join(OUT, f))
    jm = parse_jm()
    segs, idx = build_ys()
    print('羯磨文篇', len(jm), '｜業疏疏文段', len(segs), flush=True)

    # 篇界：換成 S 全域索引
    bounds = {}
    for k, (key, si) in KNOWN.items():
        if (key, si) in idx:
            bounds[k] = idx[(key, si)]
    bounds[1] = 0
    bounds[11] = len(segs)
    # 補估計
    for k in range(1, 11):
        if k in bounds:
            continue
        prev = max([x for x in bounds if x < k])
        nxt = min([x for x in bounds if x > k])
        # 缺的篇依序中點
        bounds[k] = bounds[prev] + (bounds[nxt] - bounds[prev]) // (nxt - prev) * (k - prev)
    print('篇界 S 索引', {k: bounds[k] for k in range(1, 11)}, flush=True)

    ng = [ngrams(han(x[3])) for x in segs]
    total_files = 0
    lines_readme = ['# 業疏羯磨文合編對位材料（層級 3）', '',
                    '把《隨機羯磨》（`原文/隨機羯磨/T40n1808_隨機羯磨.txt`，十篇）的羯磨文段，',
                    '對到《業疏》定稿的**疏文段**（編號 S0001…），決定每段羯磨文應插在哪個疏文段之前／之後。', '',
                    '## 提示詞', '',
                    '合編對位：為每段【羯磨文】指定插入位置（某個 S 段之前／之後）；不確定寫「未定位」。', '',
                    '## 回覆格式', '',
                    '```',
                    '## J03',
                    '位置：S0123（<key>#<seg> 之前）',
                    '或',
                    '## J03',
                    '未定位：<原因>',
                    '```', '',
                    '回覆放 `回覆/` 同名檔。', '',
                    '| 檔 | 羯磨文段 |', '|:--|--:|']
    for pi, (name, paras) in enumerate(jm, 1):
        if not paras:
            continue
        s0, s1 = bounds[pi], bounds[pi + 1]
        # 每段候選：範圍內 2-gram 重疊最高 10 段 + 前後鄰段
        entries = []
        for j, p in enumerate(paras, 1):
            h = han(p)
            pn = ngrams(h)
            if not pn:
                continue
            scored = []
            for k in range(s0, s1):
                sc = len(pn & ng[k])
                if sc:
                    scored.append((sc, k))
            scored.sort(key=lambda x: -x[0])
            cand = []
            for sc, k in scored[:10]:
                key, si, lab, txt = segs[k]
                cand.append((k, key, si, lab, txt, sc))
            cand.sort(key=lambda x: x[0])
            entries.append((j, p, cand))
        total_files += 1
        fn = '第%02d篇_%s.md' % (pi, re.sub(r'篇第.*$', '', name))
        lines = ['# 業疏羯磨文合編對位材料 — 第%02d篇 %s' % (pi, name), '',
                 '## 提示詞', '',
                 '合編對位：為每段【羯磨文】指定插入位置（某個 S 段之前／之後）；不確定寫「未定位」。', '',
                 '## 回覆格式', '',
                 '```', '## J03', '位置：S0123（<key>#<seg> 之前）', '```', '',
                 '說明：S 段＝《業疏》定稿的疏文／序文段，依全書順序編號；',
                 '本檔的 S 範圍約 S%04d–S%04d（估計，可依實際前後文判斷）。' % (s0 + 1, s1),
                 '', '---', '']
        for j, p, cand in entries:
            lines += ['## J%02d｜%s 第 %d 段' % (pi * 100 + j, name, j), '',
                      '【羯磨文】' + p, '']
            if cand:
                lines.append('【候選疏文段】')
                lines.append('')
                for k, key, si, lab, txt, sc in cand:
                    lines.append('- S%04d｜`%s#%s`（%s）｜%s'
                                 % (k + 1, key, si, lab, txt[:70].replace('\n', ' ')))
                lines.append('')
            else:
                lines += ['【候選疏文段】（無相近段落）', '']
        io.open(os.path.join(OUT, fn), 'w', encoding='utf-8', newline='\n').write(
            '\n'.join(lines).rstrip() + '\n')
        lines_readme.append('| `%s` | %d |' % (fn, len(entries)))
        print('→', fn, '羯磨段', len(entries), flush=True)
    io.open(os.path.join(OUT, 'README.md'), 'w', encoding='utf-8',
            newline='\n').write('\n'.join(lines_readme) + '\n')
    print('完成', OUT)


if __name__ == '__main__':
    main()
