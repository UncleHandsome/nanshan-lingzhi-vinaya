# -*- coding: utf-8 -*-
"""把 tr3 / x1 / je 三份回覆做成「審閱稿」：原文＋白話對照，集中到
材料/00_審閱檔/審閱稿/。
"""
import io
import os
import re
import glob

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OD = os.path.join(B, '材料', '00_審閱檔')
REPD = os.path.join(OD, '回覆')
OUT = os.path.join(OD, '審閱稿')
ARC = os.path.join(B, '三大部_ARCHIVE_20261122', '材料_20261201歸檔', '已回覆材料_20261201')
PROMPT = ('審核校閱 對照【原文】與【白話】，檢查誤譯、漏譯、增譯、語意不清或格式問題；'
          '只列需要改的地方，格式：\n\n## <代號>\n修改前：<照抄本稿白話>\n修改後：<修正後完整片段>')


def split_blocks(path):
    t = io.open(path, encoding='utf-8').read().replace('\r\n', '\n')
    return [p.strip() for p in re.split(r'(?m)^AAA\s*$', t) if p.strip()]


def parse_secs(txt):
    """回傳 [(code, heading_rest, body)]；code 為 ## 後第一個 token。"""
    out = []
    ms = list(re.finditer(r'(?m)^##\s+(\S+)(.*)$', txt))
    for i, m in enumerate(ms):
        raw = m.group(1)
        code = re.split(r'[（(【]', raw)[0]
        rest = (raw[len(code):] + m.group(2)).strip()
        end = ms[i + 1].start() if i + 1 < len(ms) else len(txt)
        body = txt[m.end():end].strip()
        out.append((code, rest, body))
    return out


def reply_map(path):
    mp = {}
    for b in split_blocks(path):
        for code, rest, body in parse_secs(b):
            if code in ('提示詞',):
                continue
            mp.setdefault(code, []).append(body)
    return mp


def find_reply(mp, code):
    if code in mp:
        return '\n\n'.join(x for x in mp[code] if x)
    # 前綴（例：來源 J0919、回覆 J0919-1/-2）
    subs = [k for k in mp if k.startswith(code + '-')]
    if subs:
        subs.sort(key=lambda x: int(x.rsplit('-', 1)[-1]) if x.rsplit('-', 1)[-1].isdigit() else 0)
        return '\n\n'.join('\n'.join(mp[k]) for k in subs)
    return None


def make_review(tag, source_name, source_txt, mp, out_dir):
    secs = parse_secs(source_txt)
    L = ['# 審閱稿 — %s' % source_name, '',
         '來源回覆：`材料/00_審閱檔/回覆/%s`' % tag, '',
         '## 提示詞', '', PROMPT, '', '---', '']
    miss = 0
    for code, rest, body in secs:
        if code in ('提示詞',):
            continue
        rep = find_reply(mp, code)
        if rep is None:
            miss += 1
            rep = '〈無回覆〉'
        L += ['## %s%s' % (code, (' ' + rest) if rest else ''), '',
              '【原文】', body, '',
              '【白話】', rep, '']
    if miss:
        L += ['## 未回覆代號', '', '、'.join(
            code for code, _r, _b in secs if code != '提示詞' and find_reply(mp, code) is None), '']
    L += ['## 回覆格式（只列要改的地方）', '', '```',
          '## <代號>', '修改前：<照抄本稿白話>', '修改後：<修正後完整片段>', '```', '']
    os.makedirs(out_dir, exist_ok=True)
    p = os.path.join(out_dir, source_name)
    io.open(p, 'w', encoding='utf-8', newline='\n').write('\n'.join(L))
    return p, miss


def main():
    os.makedirs(OUT, exist_ok=True)
    for f in glob.glob(os.path.join(OUT, '**', '*.md'), recursive=True):
        os.remove(f)
    report = []

    # tr3：材料/02 已歸檔 19 檔
    mp = reply_map(os.path.join(REPD, '四書_tr3_回覆.txt'))
    files = glob.glob(os.path.join(ARC, '02_四書_重翻材料', '**', '*.md'), recursive=True)
    files = [f for f in files if os.path.basename(f) not in ('README.md',)]
    for f in sorted(files):
        name = os.path.basename(f)
        out = os.path.join(OUT, 'tr3')
        p, miss = make_review('四書_tr3_回覆.txt', 'tr3_' + name,
                                     io.open(f, encoding='utf-8').read(), mp, out)
        report.append((p, miss))

    # x1：材料/01 已歸檔 12 檔
    mp = reply_map(os.path.join(REPD, '行事鈔資持記_x1_回覆.txt'))
    files = glob.glob(os.path.join(ARC, '01_重翻材料', '**', '*.md'), recursive=True)
    for f in sorted(files):
        name = 'x1_' + os.path.basename(f)
        p, miss = make_review('行事鈔資持記_x1_回覆.txt', name,
                                     io.open(f, encoding='utf-8').read(), mp,
                                     os.path.join(OUT, 'x1'))
        report.append((p, miss))

    # je：按篇合併（09-10 跨檔回覆）
    mp = reply_map(os.path.join(REPD, '業疏羯磨文_je_回覆.txt'))
    files = glob.glob(os.path.join(ARC, '10_翻譯材料', '**', '*.md'), recursive=True)
    groups = {}
    for f in sorted(files):
        name = os.path.basename(f)
        if name.startswith('第01篇'):
            g = '第01篇'
        elif name.startswith('第02篇'):
            g = '第02篇'
        elif name.startswith('第03篇'):
            g = '第03篇'
        elif name.startswith('第04-06篇'):
            g = '第04-06篇'
        elif name.startswith('第09-10篇'):
            g = '第09-10篇'
        else:
            continue
        groups.setdefault(g, []).append(f)
    for g in ('第01篇', '第02篇', '第03篇', '第04-06篇', '第09-10篇'):
        secs = []
        for f in groups.get(g, []):
            secs += [x for x in parse_secs(io.open(f, encoding='utf-8').read())
                     if x[0] not in ('提示詞',)]
        L = ['# 審閱稿 — je_%s.md' % g, '',
             '來源回覆：`材料/00_審閱檔/回覆/業疏羯磨文_je_回覆.txt`', '',
             '## 提示詞', '', PROMPT, '', '---', '']
        miss = 0
        for code, rest, body in secs:
            rep = find_reply(mp, code)
            if rep is None:
                miss += 1
                rep = '〈無回覆〉'
            L += ['## %s%s' % (code, (' ' + rest) if rest else ''), '',
                  '【原文】', body, '', '【白話】', rep, '']
        if miss:
            L += ['## 未回覆代號', '', '、'.join(
                code for code, _r, _b in secs if find_reply(mp, code) is None), '']
        L += ['## 回覆格式（只列要改的地方）', '', '```',
              '## <代號>', '修改前：<照抄本稿白話>', '修改後：<修正後完整片段>', '```', '']
        p = os.path.join(OUT, 'je', 'je_%s.md' % g)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        io.open(p, 'w', encoding='utf-8', newline='\n').write('\n'.join(L))
        report.append((p, miss))
    L = ['# 材料/00_審閱檔/審閱稿', '',
         '由三份回覆（tr3 / x1 / je）與原翻譯材料對照產生；每份＝原文＋白話＋審閱提示詞。', '',
         '## 目錄', '',
         '- `tr3/`：材料/02 四書（19 檔）',
         '- `x1/`：材料/01 重翻材料（12 檔）',
         '- `je/`：材料/10 業疏羯磨文（13 檔）', '',
         '## 用法', '',
         '1. 一次餵一份（或數份）審閱稿給 AI；只回「修改前／修改後」。',
         '2. 收回後套入定稿（另做套用腳本）。',
         '3. 套用後重建對應網站並 validate。', '',
         '## 待辦（接下來）', '',
         '- 14 篇：跑 `材料/22_.../追加跨part材料/` 五份跨區材料 → 合併最終 units → 產重翻材料。',
         '- 羯磨文：01–06 尚未回覆的翻譯材料仍待翻；09–10 已回覆（je）。',
         '- 材料/02：其餘未回覆檔案仍待翻。', '',
         '| 審閱稿 | 未回代號 |', '|:--|--:|']
    for p, miss in report:
        L.append('| `%s` | %d |' % (os.path.relpath(p, OD).replace('\\', '/'), miss))
    io.open(os.path.join(OUT, 'README.md'), 'w', encoding='utf-8',
            newline='\n').write('\n'.join(L) + '\n')
    print('DONE', len(report))


if __name__ == '__main__':
    main()
