# -*- coding: utf-8 -*-
"""把 tr3 / x1 / je 回覆「對回原本的材料檔」做成審閱版：
- 檔名用原素材檔名（業疏_016.md、第04篇_重翻材料_1.md、第01篇_翻譯材料_3.md…）
- 全部平放在 材料/審閱版/ 根目錄
- 每檔：提示詞＋逐段原文＋【白話】（回覆）
"""
import io
import os
import re
import glob
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import yeshu_display_ref as YDR

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ARC = os.path.join(B, '三大部_ARCHIVE_20261122', '材料_20261201歸檔', '已回覆材料_20261201')
REPD = os.path.join(B, '材料', '審閱版', '回覆')
OUT = os.path.join(B, '材料', '審閱版')
PROMPT = ('補譯夾註 審核校閱 把備註併回各段後直接照此格式輸出：\n\n'
          '## 代號\n\n白話譯文\n\n**補註**：只留必要考證或存疑處（無則略）')
TAGS = [
    ('tr3', '四書_tr3_回覆.txt',
     os.path.join(ARC, '02_四書_重翻材料', '**', '*.md'),
     os.path.join(B, '材料', '審閱版', '四書')),
    ('x1', '行事鈔資持記_x1_回覆.txt',
     os.path.join(ARC, '01_重翻材料', '**', '*.md'),
     os.path.join(B, '材料', '審閱版')),
    ('je', '業疏羯磨文_je_回覆.txt',
     os.path.join(ARC, '10_翻譯材料', '**', '*.md'),
     os.path.join(B, '材料', '審閱版')),
]
# x1 只回覆這 12 檔；歸檔目錄後來也收了 x2 的 105 檔，不能一起重產
# （x2 的審閱材料由 x2 回覆產生，與 x1 回覆檔無關）。
X1_KEEP = {
    '第04篇_重翻材料_1.md', '第04篇_重翻材料_2.md',
    '第04篇_重翻材料_3.md', '第04篇_重翻材料_4.md',
    '第05篇_重翻材料_1.md', '第05篇_重翻材料_2.md',
    '第05篇_重翻材料_3.md', '第05篇_重翻材料_4.md',
    '第05篇_重翻材料_5.md', '第05篇_重翻材料_6.md',
    '第05篇_重翻材料_7.md', '第06篇_重翻材料_1.md',
}


def split_blocks(path):
    t = io.open(path, encoding='utf-8').read().replace('\r\n', '\n')
    return [p.strip() for p in re.split(r'(?m)^AAA\s*$', t) if p.strip()]


def parse_secs(txt):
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
            if code == '提示詞':
                continue
            mp.setdefault(code, []).append(body)
    return mp


def find_reply(mp, code):
    if code in mp:
        return '\n\n'.join(x for x in mp[code] if x)
    subs = [k for k in mp if k.startswith(code + '-')]
    if subs:
        subs.sort(key=lambda x: int(x.rsplit('-', 1)[-1]) if x.rsplit('-', 1)[-1].isdigit() else 0)
        return '\n\n'.join('\n'.join(mp[k]) for k in subs)
    return None


def main():
    # 清掉舊的 tr3_/x1_/je_ 回覆稿（改成原檔名）
    for f in glob.glob(os.path.join(OUT, 'tr3_回覆*.md')) + \
             glob.glob(os.path.join(OUT, 'x1_回覆*.md')) + \
             glob.glob(os.path.join(OUT, 'je_回覆*.md')):
        os.remove(f)
    ys_map = YDR.load_display_map(B, 'yeshu')
    report = []
    for tag, repname, src_glob, target_dir in TAGS:
        rep = reply_map(os.path.join(REPD, repname))
        files = sorted(glob.glob(src_glob, recursive=True))
        for f in files:
            name = os.path.basename(f)
            if name == 'README.md':
                continue
            if tag == 'x1' and name not in X1_KEEP:
                continue
            if tag == 'x1':
                name = '行事鈔資持記_' + name
            elif tag == 'je':
                name = '業疏羯磨文_' + name
            secs = [x for x in parse_secs(io.open(f, encoding='utf-8').read())
                    if x[0] != '提示詞']
            if not secs:
                continue
            src_text = io.open(f, encoding='utf-8').read()
            head0 = src_text.split('\n', 1)[0].strip()
            if head0.startswith('# '):
                head0 = (head0.replace('重翻材料', '審閱材料')
                         .replace('翻譯材料', '審閱材料'))
            else:
                head0 = '# %s 審閱材料' % tag
            L = [head0, '', '## 提示詞', '', PROMPT, '', '---', '']
            miss = 0
            fix_st = dict(lines=0, fixed=0, miss=0)
            for code, rest, body in secs:
                if tag == 'je':
                    body, st = YDR.fix_s_blocks(body, ys_map)
                    fix_st['lines'] += st['lines']
                    fix_st['fixed'] += st['fixed']
                    fix_st['miss'] += st['miss']
                r = find_reply(rep, code)
                if r is None:
                    r = '〈無回覆〉'
                    miss += 1
                L += ['## %s%s' % (code, (' ' + rest) if rest else ''), '',
                      body, '', '**【白話】**', r, '']
            p = os.path.join(target_dir, name)
            io.open(p, 'w', encoding='utf-8', newline='\n').write('\n'.join(L))
            report.append((name, tag, miss))
            print(name, tag, 'sections', len(secs), 'miss', miss,
                  'S行', fix_st['lines'], '改用句讀', fix_st['fixed'],
                  '未對', fix_st['miss'])
    # README
    L = ['# 材料/審閱版（所有審閱材料集中）', '',
         '根目錄的審閱版檔名＝**原素材檔名**，已把 tr3 / x1 / je 回覆對回原檔：',
         '- 四書 tr3：業疏_016/017/034–037/040–048、戒疏_001、尼鈔_033/044、義鈔_016',
         '- 行事鈔資持記 x1：第04篇_重翻材料_1–4、第05篇_重翻材料_1–7、第06篇_重翻材料_1',
         '- 業疏羯磨文 je：第01篇_翻譯材料_3、第02篇_翻譯材料_2、第03篇_翻譯材料_3–6、'
         '第04-06篇_翻譯材料_2/3、第09-10篇_翻譯材料_1–5', '',
         '- `四書/`：原有 02 審閱版（未回覆部分）',
         '- `回覆/`：tr3/x1/je 原始回覆', '',
         '用法：一次餵一份；依檔頭提示詞回覆（`## 代號`＋白話譯文＋必要 `**補註**`）。',
         '- 另有 x2 回覆（行事鈔資持記 重翻材料）105 份審閱材料在根目錄：'
         '`行事鈔資持記_第NN篇_重翻材料_*.md`（見 `材料/01.../重翻材料/README.md`）。', '',
         '| 檔 | 來源 | 未回段 |', '|:--|:--|--:|']
    for name, tag, miss in sorted(report):
        L.append('| `%s` | %s | %d |' % (name, tag, miss))
    io.open(os.path.join(OUT, 'README.md'), 'w', encoding='utf-8',
            newline='\n').write('\n'.join(L) + '\n')
    print('DONE', len(report))


if __name__ == '__main__':
    main()
