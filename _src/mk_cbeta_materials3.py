# -*- coding: utf-8 -*-
"""第三輪材料：
A. 切分材料（第三輪）：尚未切段、跨 CBETA 段落的 row（以段落結尾為切點，含非 inline 邊界）
B. 位置材料：重組後已完成的 CBETA 段落單位中，鈔文對位缺漏或多重的單位（決定合編位置）

輸出：
  資持記_切分材料_第三輪_20261129/   （A）
  資持記_段落位置材料_20261129/       （B）
"""
import bisect
import glob
import io
import json
import os
import re

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
Z = os.path.join(B, '定稿', 'zhichi.jsonl')
SK = os.path.join(B, '定稿', 'zhichi_cbeta.jsonl')
PARA = os.path.join(B, '定稿', '資持記_CBETA段落對照_20261129.json')
PAIRS = os.path.join(B, '定稿', '對位結果_20261125', 'pairs_v2_index.json')
OUT_A = os.path.join(B, '資持記_切分材料_第三輪_20261129')
OUT_B = os.path.join(B, '資持記_段落位置材料_20261129')
LIMIT = 100_000

HAN = re.compile(r'[\u4e00-\u9fff]')
LABEL_RE = re.compile(r'^\s*(?:【(?:疏文|記文|鈔文|律文|註文|序文)】\s*)+')


def han(s):
    return ''.join(HAN.findall(s or ''))


def strip_label(t):
    return LABEL_RE.sub('', (t or '').strip())


def cut_source(source, k1, k2):
    pos = [i for i, ch in enumerate(source) if '\u4e00' <= ch <= '\u9fff']
    n = len(pos)
    s = 0 if k1 <= 0 else pos[k1]
    e = len(source) if k2 >= n else pos[k2]
    return source[s:e]


class ChaoIndex:
    def __init__(self):
        xs = [json.loads(x) for x in io.open(os.path.join(B, '定稿', 'xingshichao.jsonl'),
                                             encoding='utf-8') if x.strip()]
        self.row = {str(r['key']): r for r in xs}
        self.order = [str(r['key']) for r in xs]
        self.pos = {k: i for i, k in enumerate(self.order)}
        idx = json.load(io.open(PAIRS, encoding='utf-8'))
        self.ji2c = {str(k): [str(t) for t in v] for k, v in idx['ji2chao'].items()}

    def segs(self, key):
        r = self.row.get(str(key)) or {}
        segs = r.get('segments') or []
        if not segs:
            return [(r.get('source') or '', r.get('translation') or '')]
        return [((s.get('display_source') or s.get('source') or ''), (s.get('translation') or ''))
                for s in segs]

    def candidates(self, keys, extra=2):
        ps = []
        for k in keys:
            for t in self.ji2c.get(str(k), []):
                if t in self.pos:
                    ps.append(self.pos[t])
        if not ps:
            return []
        lo = max(0, min(ps) - extra)
        hi = min(len(self.order) - 1, max(ps) + extra)
        return self.order[lo:hi + 1]

    def candidates_from_chao(self, keys, extra=2):
        ps = [self.pos[k] for k in keys if k in self.pos]
        if not ps:
            return []
        lo = max(0, min(ps) - extra)
        hi = min(len(self.order) - 1, max(ps) + extra)
        return self.order[lo:hi + 1]

    def block(self, keys):
        lines = []
        for k in keys:
            segs = self.segs(k)
            if len(segs) == 1:
                lines.append('- 鈔文 key **%s**（單段）：\n\n【鈔文】%s\n' % (k, segs[0][0].strip()))
            else:
                lines.append('- 鈔文 key **%s**（共 %d 段）：' % (k, len(segs)))
                for i, (src, _tr) in enumerate(segs, 1):
                    lines.append('  - 【段%d】【鈔文】%s' % (i, src.strip()))
                lines.append('')
        return '\n'.join(lines)


PROMPT_A = '''下面是《資持記》定稿中尚未切段的 row。原文中的【切1】【切2】…是 **CBETA 大正藏 `<p>` 的段落結尾切點**（此為唯一分段標準，不得自行改切點、合併或再細分）。

【任務A：切分白話】把現行白話依切點切成「切點數＋1」段。只切分，不改字、不增刪、不重譯、不換標點。
【任務B：對應鈔文】為每一段判斷它主要解釋《行事鈔》哪一段鈔文：只能從該條「鈔文候選」選 key（可多個）；無法判斷則 chao 留空並在 note 說明。若該鈔文有多段，另填 seg（段號，1 起）。evidence 引鈔文原句（十字內）。
【判定】全部有把握 → "ok"；任一處無法切分或無法判定 → "uncertain"，note 寫原因（parts 仍要填）。
【輸出】只輸出 JSONL（勿加 code fence）：
<<<JSONL_START>>>
{"key":"## 後代號","status":"ok|uncertain","parts":[{"text":"第1段白話","chao":["鈔文key"],"seg":[段號],"evidence":"鈔文原句"}],"note":""}
<<<JSONL_END>>>

---

'''

PROMPT_B = '''下面是《資持記》重組後的「CBETA 段落單位」（一段＝一個單位，以 CBETA 大正藏 `<p>` 為準）。這些單位是舊 row 合併而成，鈔文對位需要重新確認，用來決定合編本裡的閱讀位置。

【任務】為每個單位判斷它在《行事鈔》裡主要解釋哪一段鈔文（可多個，按文中引用的先後順序）：
- 合編的排法是：這個單位要排在它所解釋的「最後一個」鈔文之後；若它屬於某篇的篇題釋（要排在該篇第一個鈔文之前），請在 place 填 "head"。
- chao 只能從該單位的「鈔文候選」選；若純屬序文、凡例、科文而沒有對應鈔文，chao 留空並在 note 說明。
- 若鈔文有多段，另填 seg（段號，1 起）。evidence 引鈔文原句（十字內）。
【判定】有把握 → "ok"；無法判斷 → "uncertain"，note 寫原因。
【輸出】只輸出 JSONL（勿加 code fence）：
<<<JSONL_START>>>
{"key":"單位key","status":"ok|uncertain","chao":["鈔文key"],"seg":[段號],"place":"head 或空","evidence":"鈔文原句","note":""}
<<<JSONL_END>>>

---

'''


def pack(outdir, prompt, entries, title, notes):
    if not os.path.isdir(outdir):
        os.makedirs(outdir)
    # 清掉上次產生的舊檔，避免殘檔
    for f in os.listdir(outdir):
        if f.endswith('.md') or f == 'keys.txt':
            os.remove(os.path.join(outdir, f))
    files, cur, curlen, cnt = [], [prompt], len(prompt.encode('utf-8')), 0
    for e in entries:
        n = len(e.encode('utf-8'))
        if curlen + n > LIMIT and len(cur) > 1:
            files.append((''.join(cur), cnt))
            cur, curlen, cnt = [prompt], len(prompt.encode('utf-8')), 0
        cur.append(e)
        curlen += n
        cnt += 1
    if len(cur) > 1:
        files.append((''.join(cur), cnt))
    names = []
    for i, (txt, c) in enumerate(files, 1):
        name = '%02d.md' % i
        io.open(os.path.join(outdir, name), 'w', encoding='utf-8', newline='\n').write(txt)
        names.append((name, len(txt.encode('utf-8')), c))
    readme = [title, ''] + notes + ['', '| 檔 | bytes | 筆數 |', '|:--|--:|--:|']
    for name, size, c in names:
        readme.append('| %s | %d | %d |' % (name, size, c))
    io.open(os.path.join(outdir, 'README.md'), 'w', encoding='utf-8', newline='\n').write(
        '\n'.join(readme) + '\n')
    return names


def main():
    chao = ChaoIndex()
    rows = [json.loads(x) for x in io.open(Z, encoding='utf-8') if x.strip()]
    rows.sort(key=lambda r: (r['raw_start'], int(r['key'])))
    paras = [p for p in json.load(io.open(PARA, encoding='utf-8')) if p['start'] >= 0]
    bounds = sorted({p['end'] for p in paras})

    import rebuild_zhichi_cbeta as RB

    # A：未切、跨段、且白話段落無法自動對上的 row
    entries = []
    keys_a = []
    for r in rows:
        a, b = r['raw_start'], r['raw_end']
        nseg = len(r.get('segments') or [])
        cuts = [x for x in bounds if a < x < b]
        if nseg > 1 or not cuts:
            continue
        if RB.auto_parts(r, cuts):
            continue  # 白話已有可用段落 → 直接回歸，不用 AI
        src = r.get('source') or ''
        parts = []
        prev = a
        for c in cuts:
            parts.append(cut_source(src, prev - a, c - a))
            prev = c
        parts.append(cut_source(src, prev - a, b - a))
        marked = parts[0]
        for i, p in enumerate(parts[1:], 1):
            marked += '【切%d】' % i + p
        cand = chao.candidates([str(r['key'])])
        entries.append('## 資持記／%s\n\n### 原文（CBETA 段落切點已標記）\n\n【記文】\n%s\n\n'
                       '### 現行白話\n\n【記文】\n%s\n\n### 鈔文候選\n\n%s\n'
                       % (r['key'], marked, strip_label(r.get('translation')), chao.block(cand)))
        keys_a.append(str(r['key']))
    names_a = pack(OUT_A, PROMPT_A, entries,
                   '# 資持記 切分材料（第三輪・未切段 %d 筆）' % len(keys_a),
                   ['切點＝**CBETA 大正藏 `<p>` 的段落結尾**（含行首段與 inline 段）。',
                    '每筆：原文（含切點）＋現行白話＋鈔文候選（舊對應 ±2 段，含句段）。',
                    '用法：整檔丟 AI，收回 JSONL（parts.text／chao／seg）；回覆放回來我套用後重組。'])
    io.open(os.path.join(OUT_A, 'keys.txt'), 'w', encoding='utf-8', newline='\n').write(
        '\n'.join(keys_a) + '\n')

    # B：位置材料（已完成單位、完全沒有 chao 者；多重 chao 用「排在最後一個鈔文之後」規則）
    sk = [json.loads(x) for x in io.open(SK, encoding='utf-8') if x.strip()]
    unit_chao = {u['key']: u['chao'] for u in sk}
    b_entries, keys_b = [], []
    for idx, u in enumerate(sk):
        if u['pending_split']:
            continue
        if u['chao']:
            continue
            cand = chao.candidates(u['old_keys'])
        if not cand:
            # 用前後單位的 chao 當候選（序文、卷首等本來就沒有對位的情況）
            near = []
            for j in list(range(max(0, idx - 3), idx)) + list(range(idx + 1, min(len(sk), idx + 4))):
                near.extend(unit_chao.get(sk[j]['key']) or [])
            cand = chao.candidates_from_chao(near) if near else []
        b_entries.append('## 資持記／%s\n\n### 原文（CBETA 段落）\n\n【記文】\n%s\n\n'
                         '### 現行白話\n\n%s\n\n### 舊對位紀錄\n\n%s\n\n### 鈔文候選\n\n%s\n'
                         % (u['key'], u['source'], strip_label(u['translation']) or '（待切）',
                            '、'.join(u['old_keys']) + '；chao=（無）',
                            chao.block(cand)))
        keys_b.append(u['key'])
    names_b = pack(OUT_B, PROMPT_B, b_entries,
                   '# 資持記 段落位置材料（已完成單位、完全無鈔文對位：%d 筆）' % len(keys_b),
                   ['這些單位＝一個 CBETA 段落，白話已好；缺「它解釋哪一段鈔文」。',
                    '多重鈔文的單位已用規則「排在最後一個鈔文之後」自動處理，不在此批。',
                    '每筆：段落原文＋白話＋鈔文候選（前後單位的對位 ±2 段，含句段）。',
                    '用法：整檔丟 AI，收回 JSONL（chao／seg／place）；回覆放回來我寫回重組檔。'])
    io.open(os.path.join(OUT_B, 'keys.txt'), 'w', encoding='utf-8', newline='\n').write(
        '\n'.join(keys_b) + '\n')

    print('A split rows:', len(keys_a), 'files:', len(names_a))
    print('B position units:', len(keys_b), 'files:', len(names_b))


if __name__ == '__main__':
    main()
