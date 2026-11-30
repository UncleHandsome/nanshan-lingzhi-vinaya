# -*- coding: utf-8 -*-
"""把 tr.txt ＋ tr2.txt 的翻譯回覆做成審閱材料（兩本混合，依 key 分辨）。

回覆格式三種都要吃：
  A. `**【鈔文白話】**` ＋白話（合編）
  B. `【鈔文】**白話**`（合編，標籤在句首）
  C. `**【原文】**…**【白話】**…`（業疏）；合併段落為 `**【疏文】**…**【白話】**…**【記文】**…**【白話】**…`

做法：以翻譯材料為底 → 每段原文後面接白話 → 檔頭提示詞換成審閱提示詞；
只做有回覆的檔，已產審閱版的來源材料收進 `<書>材料/已回覆/`。
輸出：`審閱版/`（`合編_*.md`、`業疏第X篇_*.md`）＋ README。
"""
import glob
import io
import os
import re
import shutil

B = '.'
D = os.path.join(B, '材料', '03_業疏_自恣法篇第七')
MATH = os.path.join(D, '合編材料')
MATY = os.path.join(D, '翻譯材料')
OUT = os.path.join(D, '審閱版')
REPLIES = [os.path.join(D, 'tr.txt'), os.path.join(D, 'tr2.txt'),
           os.path.join(D, 'tr3.txt')]

PROMPT = '''審核校閱 把備註併回各段後直接照此格式輸出：

## 代號

白話譯文

**補註**：只留必要考證或存疑處（無則略）'''
OLD_PROMPT = '翻成白話文　沒把握的地方去查母本經律與南山宗疏記'
LABELS = ('疏文', '記文', '鈔文', '註文', '序文', '律文')
HEAD = re.compile(r'^#{2,4}\s+(.+?)\s*$', re.M)
KEY_RE = re.compile(
    r'^(?:P\d+|GAP[0-9\-]+|\d+(?:-\d+)+|\d+[a-z]_卷[一二三四五]之[一二三四五]_\d+(?:-\d+)?'
    r'|YE-G[0-9\-]+|業疏-G[0-9\-]+)')
MARK = re.compile(r'【([^】]{1,16})】')
HAN = re.compile(r'[\u4e00-\u9fff]')


def split_head(h):
    m = re.match(r'^(.*?)（(.+?)）$', h)
    if m:
        return m.group(1).strip(), m.group(2).strip()
    m = re.match(r'^(.*?)[ \t]*【(.+?)】[ \t]*$', h)
    if m:
        return m.group(1).strip(), m.group(2).strip()
    return h.strip(), ''


def parse_body(body, default_genre=''):
    """→ [(genre, 白話)]；支援 A/B/C 三種格式。

    重點：白話後面可能接 `> **【校勘參考】**` 之類的註腳區塊，
    這些也屬於該段白話內容，不能切掉（切掉會只剩一個 `>`）。
    只有「段別標記」（疏文/記文/鈔文…）、【原文】、下一個白話標記才算切點。
    """
    norm = body.replace('**', '')
    norm = re.sub(r'(\n-{3,}\s*)+$', '', norm).strip()
    marks = list(MARK.finditer(norm))
    if not marks:
        return [(default_genre, norm.strip())] if norm.strip() else []

    def primary(name):
        return name in LABELS or name == '原文' or '白話' in name

    cand = []
    cur = default_genre
    for i, m in enumerate(marks):
        name = m.group(1).strip()
        if not primary(name):
            continue                      # 註腳標題等，留給前面白話區塊一併帶走
        if name == '原文':
            continue
        if name in LABELS:
            cur = name
            nxt = next((marks[j].group(1).strip() for j in range(i + 1, len(marks))
                        if primary(marks[j].group(1).strip())), '')
            if not ('白話' in nxt or nxt in LABELS or nxt == '原文'):
                text = norm[m.end():].strip()          # 格式 B：標籤＋白話直接接
                text = re.sub(r'(\n-{3,}\s*)+$', '', text).strip()
                if text:
                    cand.append((name, text))
            continue
        # 白話標記：內容一路收到下一個「段別標記／原文／白話標記」，註腳區塊保留
        end = len(norm)
        for j in range(i + 1, len(marks)):
            n2 = marks[j].group(1).strip()
            if primary(n2):
                end = marks[j].start()
                break
        text = norm[m.end():end].strip()
        text = re.sub(r'(\n-{3,}\s*)+$', '', text).strip()
        g = name.replace('白話', '').strip('：:翻譯 ') or cur
        if text:
            cand.append((g, text))
    return cand


def parse_replies(path):
    t = io.open(path, encoding='utf-8').read()
    blocks = [b for b in re.split(r'^AAA[ \t]*$', t, flags=re.M) if b.strip()]
    mp, byk = {}, {}
    for b in blocks:
        ms = list(HEAD.finditer(b))
        for i, m in enumerate(ms):
            head = m.group(1).strip()
            key, lab = split_head(head)
            if not KEY_RE.match(key):
                continue
            end = ms[i + 1].start() if i + 1 < len(ms) else len(b)
            body = b[m.end():end]
            for g, txt in parse_body(body, lab):
                g = g or lab
                if not g:
                    continue
                mp[(key, g)] = txt
                byk.setdefault(key, []).append((g, txt))
    return mp, byk


def sec_text(mp, byk, key, lab):
    if (key, lab) in mp:
        return mp[(key, lab)]
    if key in byk:
        for l, t in byk[key]:
            if l == lab:
                return t
        return byk[key][0][1]
    return ''


def build_book(matdir, pattern, mp, byk):
    rows = []
    files = sorted(glob.glob(os.path.join(matdir, pattern))) + \
        sorted(glob.glob(os.path.join(matdir, '已回覆', pattern)))
    done_dir = os.path.join(matdir, '已回覆')
    os.makedirs(done_dir, exist_ok=True)
    for p in files:
        name = os.path.basename(p)
        if os.path.isfile(os.path.join(OUT, '已回覆', name)):
            continue  # 已交 final.txt 回覆的檔不再重生
        t = io.open(p, encoding='utf-8').read()
        if OLD_PROMPT not in t:
            raise SystemExit('%s 找不到原提示詞' % name)
        if '**【' in t:
            # 來源若已是審閱版（含白話），先跳過，避免重複疊加
            raise SystemExit('%s 內含審閱白話，請確認來源' % name)
        t = t.replace(OLD_PROMPT, PROMPT, 1)
        t = re.sub(r'^(# .+?)翻譯材料', r'\1審閱材料', t, count=1, flags=re.M)

        heads = list(HEAD.finditer(t))
        res, nseg, nfill = [], 0, 0
        for i, m in enumerate(heads):
            head = m.group(1).strip()
            key, lab = split_head(head)
            if not KEY_RE.match(key):
                continue
            nseg += 1
            end = heads[i + 1].start() if i + 1 < len(heads) else len(t)
            sec = t[m.end():end].rstrip()
            if not lab:
                lm = re.search(r'【(' + '|'.join(LABELS) + r')】', sec)
                lab = lm.group(1) if lm else ''
            txt = sec_text(mp, byk, key, lab)
            if txt:
                sec = sec + '\n\n**【%s白話】**\n%s' % (lab or '譯文', txt)
                nfill += 1
            res.append((m.start(), m.end(), end, sec))
        new, pos = [], 0
        for s0, e0, end2, sec in res:
            new.append(t[pos:e0])
            new.append(sec + '\n\n')
            pos = end2
        new.append(t[pos:])
        new = re.sub(r'\n{3,}', '\n\n', ''.join(new)).rstrip() + '\n'
        if nfill == 0:
            continue
        io.open(os.path.join(OUT, name), 'w', encoding='utf-8',
                newline='\n').write(new)
        rows.append((name, nseg, nfill, len(HAN.findall(new))))
        if os.path.dirname(p) != done_dir:
            shutil.move(p, os.path.join(done_dir, name))
    return rows


def main():
    mp, byk = {}, {}
    for rp in REPLIES:
        if not os.path.isfile(rp):
            continue
        a, b = parse_replies(rp)
        mp.update(a)
        for k, v in b.items():
            byk.setdefault(k, []).extend(v)
    os.makedirs(OUT, exist_ok=True)
    for fn in os.listdir(OUT):
        if fn.endswith('.md') or fn.endswith('.txt'):
            os.remove(os.path.join(OUT, fn))

    rows_h = build_book(MATH, '合編_*.md', mp, byk)
    rows_y = build_book(MATY, '業疏第*.md', mp, byk)

    def table(rows):
        return ['| 檔 | 段數 | 已回覆段 | 漢字 |', '|:--|--:|--:|--:|'] + [
            '| `%s` | %d | %d | %d |' % r for r in rows]

    lines = ['# 業疏 7–10 篇相關・審閱材料（原文＋白話）', '',
             '- 來源：`合編材料/`、`翻譯材料/` 原文 ＋ `tr.txt`／`tr2.txt` 翻譯回覆'
             '（兩本混合，依 key＋段別分辨）。',
             '- 每檔＝原翻譯材料：提示詞換成審閱提示詞，每段**原文後面直接接白話**。',
             '- 只產生有回覆的檔；有回覆的原料已收進對應 `已回覆/`，沒回覆的留在原資料夾。', '',
             '## 合編（行事鈔＋資持記）', '']
    lines += table(rows_h)
    lines += ['', '## 業疏第七～十篇', '']
    lines += table(rows_y)
    io.open(os.path.join(OUT, 'README.md'), 'w', encoding='utf-8',
            newline='\n').write('\n'.join(lines) + '\n')
    print('合編審閱檔', len(rows_h), '段', sum(r[1] for r in rows_h),
          '已回覆', sum(r[2] for r in rows_h))
    print('業疏審閱檔', len(rows_y), '段', sum(r[1] for r in rows_y),
          '已回覆', sum(r[2] for r in rows_y))


if __name__ == '__main__':
    main()
