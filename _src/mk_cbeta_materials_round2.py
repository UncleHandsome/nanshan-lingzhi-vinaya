# -*- coding: utf-8 -*-
"""產生第二輪材料（以 CBETA 段落為分段標準）。

A. 資持記_切分材料_剩餘_20261129/：尚未回覆的 660 筆（切分＋鈔文對位）
B. 資持記_鈔文對位補_20261129/：已切分但回覆 uncertain（只剩鈔文對位）

每檔 ≤100K bytes；檔頭附提示詞，每筆含 CBETA 切點原文、現行白話／已切分段、放寬後的鈔文候選。
"""
import glob
import io
import json
import os
import re

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MAT = os.path.join(B, '資持記_白話切分材料_20261129')
OUT_A = os.path.join(B, '資持記_切分材料_剩餘_20261129')
OUT_B = os.path.join(B, '資持記_鈔文對位補_20261129')
Z = os.path.join(B, '定稿', 'zhichi.jsonl')
X = os.path.join(B, '定稿', 'xingshichao.jsonl')
PAIRS = os.path.join(B, '定稿', '對位結果_20261125', 'pairs_v2_index.json')

LIMIT = 100_000

PROMPT_A = '''下面是《資持記》定稿段落與現行白話。原文中的【切1】【切2】…是 **CBETA 大正藏 `<p>` 的新段落起點**；這是唯一分段標準，不得自行改切點、合併或再細分。

【任務A：切分白話】把現行白話依切點切成「切點數＋1」段。只切分，不改字、不增刪、不重譯、不換標點。
【任務B：對應鈔文】為每一段判斷主要解釋《行事鈔》哪一段鈔文：只能從該條「鈔文候選」選 key（可多個）；無法判斷則 chao 留空並在 note 說明。evidence 引鈔文原句（十字內）。
【判定】全部有把握 → "ok"；任一處無法切分或無法判定 → "uncertain"，note 寫原因（parts 仍要填）。
【輸出】只輸出 JSONL（勿加 code fence）：
<<<JSONL_START>>>
{"key":"## 後代號","status":"ok|uncertain","parts":[{"text":"第1段白話","chao":["鈔文key"],"evidence":"鈔文原句"}],"note":""}
<<<JSONL_END>>>

---

'''

PROMPT_B = '''下面是《資持記》**已依 CBETA 分段切好**的段落（每段＝一個 CBETA `<p>`）。請只做「鈔文對位」，不要改動原文、白話或分段。

【任務】為每一段判斷主要解釋《行事鈔》哪一段鈔文：只能從該條「鈔文候選」選 key（可多個）；無法判定則 chao 留空並在 note 說明。evidence 引鈔文原句（十字內）。
【判定】全部有把握 → "ok"；任一處無法判定 → "uncertain"，note 寫原因。
【輸出】只輸出 JSONL（勿加 code fence）：
<<<JSONL_START>>>
{"key":"## 後代號","status":"ok|uncertain","parts":[{"index":1,"chao":["鈔文key"],"evidence":"鈔文原句"}],"note":""}
<<<JSONL_END>>>

---

'''


def read_rows(path):
    return [json.loads(x) for x in io.open(path, encoding='utf-8') if x.strip()]


def parse_materials():
    out = {}
    for p in sorted(glob.glob(os.path.join(MAT, '*.md'))):
        if os.path.basename(p) == 'README.md':
            continue
        txt = io.open(p, encoding='utf-8').read()
        for b in re.split(r'(?m)^## 資持記／', txt)[1:]:
            name = b.split('\n', 1)[0].strip()
            m = re.search(r'### 原文（切點已標記）\n\n【記文】\n(.*?)\n\n### 現行白話', b, re.S)
            t = re.search(r'### 現行白話\n\n【記文】\n(.*?)\n\n### 本段切點數', b, re.S)
            if m:
                out[name] = {'src': m.group(1), 'tr': t.group(1) if t else ''}
    return out


def parse_replies():
    out = {}
    for line in io.open(os.path.join(MAT, 'ss.txt'), encoding='utf-8'):
        line = line.strip()
        if not line or line.startswith('<<<'):
            continue
        d = json.loads(line)
        k = str(d.get('key', '')).rsplit('／', 1)[-1]
        out.setdefault(k, d)
    return out


class ChaoIndex:
    def __init__(self):
        self.rows = read_rows(X)
        self.text = {str(r['key']): (r.get('source') or '') for r in self.rows}
        self.order = [str(r['key']) for r in self.rows]
        self.pos = {k: i for i, k in enumerate(self.order)}
        idx = json.load(io.open(PAIRS, encoding='utf-8'))
        self.ji2c = {str(k): [str(t) for t in v] for k, v in idx['ji2chao'].items()}

    def candidates(self, key, prev_keys, next_keys):
        keys = [t for t in self.ji2c.get(str(key), []) if t in self.pos]
        if keys:
            ps = [self.pos[t] for t in keys]
            lo, hi = min(ps) - 2, max(ps) + 2
        else:
            ps = []
            for nk in prev_keys + next_keys:
                for t in self.ji2c.get(str(nk), []):
                    if t in self.pos:
                        ps.append(self.pos[t])
            if not ps:
                return []
            lo, hi = min(ps) - 2, max(ps) + 2
        lo = max(0, lo)
        hi = min(len(self.order) - 1, hi)
        seen, out = set(), []
        for i in range(lo, hi + 1):
            k = self.order[i]
            if k in seen:
                continue
            seen.add(k)
            out.append(k)
        return out

    def block(self, keys):
        parts = []
        for k in keys:
            parts.append('- 鈔文 key **%s**：\n\n【鈔文】%s\n' % (k, self.text.get(k, '')))
        return '\n'.join(parts)


def pack(outdir, prompt, entries, readme_lines):
    if not os.path.isdir(outdir):
        os.makedirs(outdir)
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
    readme_lines = list(readme_lines)
    for name, size, c in names:
        readme_lines.append('| %s | %d | %d |' % (name, size, c))
    with io.open(os.path.join(outdir, 'README.md'), 'w', encoding='utf-8', newline='\n') as f:
        f.write('\n'.join(readme_lines) + '\n')
    return names


def main():
    mat = parse_materials()
    replies = parse_replies()
    rows = read_rows(Z)
    by_key = {str(r['key']): r for r in rows}
    order = [str(r['key']) for r in rows]
    keyset = set(mat)
    done = set(replies)
    uncertain = {k for k, d in replies.items() if d.get('status') == 'uncertain'}

    chao = ChaoIndex()
    pos_of = {k: i for i, k in enumerate(order)}

    def neighbours(k):
        i = pos_of.get(k)
        if i is None:
            return [], []
        lo = [order[j] for j in range(max(0, i - 3), i)]
        hi = [order[j] for j in range(i + 1, min(len(order), i + 4))]
        return lo, hi

    # A：尚未回覆
    a_keys = [k for k in order if k in keyset and k not in done]
    a_entries = []
    for k in a_keys:
        lo, hi = neighbours(k)
        cand = chao.candidates(k, lo, hi)
        e = ('## 資持記／%s\n\n'
             '### 原文（CBETA 段落切點已標記）\n\n【記文】\n%s\n\n'
             '### 現行白話\n\n【記文】\n%s\n\n'
             '### 鈔文候選\n\n%s\n'
             % (k, mat[k]['src'], mat[k]['tr'], chao.block(cand)))
        a_entries.append(e)

    names_a = pack(OUT_A, PROMPT_A, a_entries, [
        '# 資持記 切分材料（第二輪・剩餘 %d 筆）' % len(a_keys),
        '',
        '分段標準：**CBETA 大正藏 `<p>`**（原文【切N】＝段起點）。',
        '每筆：原文（含切點）＋現行白話＋放寬後的鈔文候選（原對應 ±2 段）。',
        '用法：把每個 .md 檔整份丟給 AI，收回 JSONL（parts.text + chao）。',
        '',
        '| 檔 | bytes | 筆數 |',
        '|:--|--:|--:|',
    ])
    with io.open(os.path.join(OUT_A, 'keys.txt'), 'w', encoding='utf-8', newline='\n') as f:
        f.write('\n'.join(a_keys) + '\n')

    # B：已切分但對位 uncertain
    b_keys = [k for k in order if k in uncertain]
    b_entries = []
    for k in b_keys:
        r = by_key[k]
        segs = r.get('segments') or []
        lo, hi = neighbours(k)
        cand = chao.candidates(k, lo, hi)
        parts = []
        for i, s in enumerate(segs, 1):
            parts.append('%d. 原文：%s\n   白話：%s' % (i, (s.get('source') or '').strip(),
                                                     (s.get('translation') or '').strip()))
        e = ('## 資持記／%s\n\n'
             '### 已切分段（共 %d 段；切點＝CBETA `<p>`）\n\n%s\n\n'
             '### 鈔文候選\n\n%s\n'
             % (k, len(segs), '\n'.join(parts), chao.block(cand)))
        b_entries.append(e)

    names_b = pack(OUT_B, PROMPT_B, b_entries, [
        '# 資持記 鈔文對位補（已切分、回覆 uncertain：%d 筆）' % len(b_keys),
        '',
        '這些 row 已依 CBETA 分段切好（segments），只缺每段對應的鈔文 key。',
        '每筆：已切分段（原文＋白話）＋放寬後的鈔文候選（原對應 ±2 段）。',
        '用法：把每個 .md 檔整份丟給 AI，收回 JSONL（parts.index + chao）。',
        '',
        '| 檔 | bytes | 筆數 |',
        '|:--|--:|--:|',
    ])
    with io.open(os.path.join(OUT_B, 'keys.txt'), 'w', encoding='utf-8', newline='\n') as f:
        f.write('\n'.join(b_keys) + '\n')

    print('A remaining:', len(a_keys), 'files:', names_a)
    print('B uncertain:', len(b_keys), 'files:', names_b)


if __name__ == '__main__':
    main()
