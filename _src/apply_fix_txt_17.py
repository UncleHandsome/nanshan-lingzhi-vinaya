# -*- coding: utf-8 -*-
"""解析 fix.txt（格式不統一）並套用到第17篇兩份簡單 txt。

支援：
  1) `* **修改前**：` + ```text 區塊；`* **修改後**：` + ```text 區塊
  2) 行內 `修改前：`OLD`` / `修改後：`NEW``
  3) `1. **第 N 段**：`OLD` ➔ `NEW``
  4) `前綴修改前／後`、`原文：…➔…`、`白話：…➔…`
段號：part1 1–324（_1.txt），part2 325–662（_2.txt）。
用法：python -X utf8 _src/apply_fix_txt_17.py --dry
      python -X utf8 _src/apply_fix_txt_17.py --apply
"""
import io
import os
import re
import sys

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FIX = os.path.join(B, 'fix.txt')
T1 = os.path.join(B, '行事鈔資持記_第17篇_二衣總別_1.txt')
T2 = os.path.join(B, '行事鈔資持記_第17篇_二衣總別_2.txt')


def unesc(s):
    return s.replace('\\n', '\n').strip('\n')


def parse():
    lines = io.open(FIX, encoding='utf-8').read().split('\n')
    sec = ''
    sec_h3 = ''
    cur_num = None
    items = []
    i = 0
    n = len(lines)
    while i < n:
        ln = lines[i]
        m = re.match(r'^#{2,4}\s+(.*)$', ln)
        if m:
            sec = m.group(1).strip()
            if ln.startswith('### '):
                sec_h3 = sec
            m2 = re.search(r'第\s*(\d+)\s*段', sec)
            if m2:
                cur_num = int(m2.group(1))
        found = [int(x.group(1)) for x in re.finditer(r'第\s*(\d+)\s*段', ln)]
        if not found:
            found = [int(x.group(1)) for x in re.finditer(r'段\s*(\d+)', ln)]
        if found:
            cur_num = found[0]
        # 箭頭式
        if '➔' in ln or '→' in ln:
            for mm in re.finditer(r'`([^`\n]+)`\s*(?:➔|→)\s*`([^`\n]+)`', ln):
                kind = '原文'
                pre = ln[:mm.start()]
                if '白話' in pre:
                    kind = '白話'
                elif '原文' in pre:
                    kind = '原文'
                items.append(dict(num=cur_num, old=mm.group(1), new=mm.group(2),
                                  kind=kind, line=i + 1))
        if re.search(r'(?:前綴|後綴)?修改前\**\s*[：:]', ln):
            base = sec_h3 or sec
            if '結構' in base:
                kind = '結構'
            elif '白話' in base:
                kind = '白話'
            elif '體例' in base or '補充按語' in base:
                kind = '白話'
            else:
                kind = '原文'
            if '白話' in ln:
                kind = '白話'
            old = None
            body = ln.split('修改前', 1)[1]
            if '`' in body:
                mm = re.search(r'`([^`\n]*)`', body)
                if mm:
                    old = mm.group(1)
            if old is None:
                j = i + 1
                while j < n and not lines[j].strip().startswith('```'):
                    if re.search(r'(?:前綴|後綴)?修改後\**\s*[：:]', lines[j]):
                        break
                    j += 1
                if j < n and lines[j].strip().startswith('```'):
                    buf = []
                    j += 1
                    while j < n and lines[j].strip() != '```':
                        buf.append(lines[j])
                        j += 1
                    old = '\n'.join(buf)
                    i = j
            new = None
            j = i + 1
            while j < min(n, i + 15):
                ln2 = lines[j]
                if re.search(r'(?:前綴|後綴)?修改後\**\s*[：:]', ln2):
                    body2 = ln2.split('修改後', 1)[1]
                    if '`' in body2:
                        mm = re.search(r'`([^`\n]*)`', body2)
                        if mm:
                            new = mm.group(1)
                    if new is None:
                        k = j + 1
                        while k < n and not lines[k].strip().startswith('```'):
                            if '修改前' in lines[k]:
                                break
                            k += 1
                        if k < n and lines[k].strip().startswith('```'):
                            buf = []
                            k += 1
                            while k < n and lines[k].strip() != '```':
                                buf.append(lines[k])
                                k += 1
                            new = '\n'.join(buf)
                            j = k
                    break
                j += 1
            if old is not None and new is not None:
                old, new = unesc(old), unesc(new)
                if old.strip() and old != new:
                    items.append(dict(num=cur_num, old=old, new=new,
                                      kind=kind, line=i + 1))
            i = j
        i += 1
    # 去重（part2 重複章節）
    seen, out = set(), []
    for it in items:
        key = (it['num'], it['kind'], it['old'], it['new'])
        if key in seen:
            continue
        seen.add(key)
        out.append(it)
    return out


def apply_text(text, corrections):
    """corrections: list of (num, old, new)。回傳 (text, applied, unmatched)。"""
    # 段區間：只接受「連續遞增」的段號（避開補註內列的 1. 2. 清單）
    matches = list(re.finditer(r'(?m)^(\d+)\. ', text))
    expect = int(matches[0].group(1)) if matches else 1
    spans = []
    for m in matches:
        num = int(m.group(1))
        if num == expect:
            spans.append((num, m.start()))
            expect += 1
    spans.append((None, len(text)))
    pos = {num: (start, spans[k + 1][1]) for k, (num, start) in enumerate(spans[:-1])}
    applied, unmatched = 0, []
    # 由後往前套用，避免位移
    by_num = {}
    for num, old, new in corrections:
        by_num.setdefault(num, []).append((old, new))
    for num in sorted(by_num, reverse=True):
        if num not in pos:
            unmatched.extend((num, o, n) for o, n in by_num[num])
            continue
        a, b = pos[num]
        seg = text[a:b]
        for old, new in sorted(by_num[num], key=lambda x: -len(x[0])):
            if old in seg:
                seg = seg.replace(old, new, 1)
                applied += 1
            else:
                unmatched.append((num, old, new))
        text = text[:a] + seg + text[b:]
    # 段號錯位/前綴變體：全檔唯一字串回退
    still = []
    for num, old, new in unmatched:
        variants = [old]
        if '（原注：' in old:
            variants.append(old.replace('（原注：', '（原夾注：'))
        if '（原註：' in old:
            variants.append(old.replace('（原註：', '（原夾註：'))
        done = False
        for v in variants:
            if text.count(v) == 1:
                text = text.replace(v, new, 1)
                applied += 1
                done = True
                break
        if not done:
            still.append((num, old, new))
    unmatched = still
    return text, applied, unmatched


def main():
    dry = '--dry' in sys.argv
    items = parse()
    print('解析修正項', len(items))
    struct = [it for it in items if it['kind'] == '結構']
    body = [it for it in items if it['kind'] in ('原文', '白話') and it['num']]
    print('結構', len(struct), '| 段落', len(body))
    for path, part in ((T1, 1), (T2, 2)):
        text = io.open(path, encoding='utf-8').read()
        corr = [(it['num'], it['old'], it['new']) for it in body
                if ((it['num'] <= 324) == (part == 1))]
        text2, applied, unmatched = apply_text(text, corr)
        for it in struct:
            if part == 1 and it['old'] in text2:
                text2 = text2.replace(it['old'], it['new'], 1)
                applied += 1
            elif it['old'] in text2 and it['old'] not in text2:
                pass
        print(os.path.basename(path), '套用', applied, '未套用', len(unmatched))
        for u in unmatched:
            print('  ✗ 段', u[0], repr(u[1][:45]), '→', repr(u[2][:30]))
        if not dry:
            io.open(path, 'w', encoding='utf-8', newline='\n').write(text2)


if __name__ == '__main__':
    main()
