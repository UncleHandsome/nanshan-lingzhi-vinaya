# -*- coding: utf-8 -*-
"""整理三份回覆（tr3 / x1 / je）：
1. 回覆檔集中到 材料/00_審閱檔/回覆/
2. 把「已完整回覆」的材料檔歸檔（拿掉有回覆的）
3. 未完整回覆者保留
"""
import io
import os
import re
import shutil
import glob

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OD = os.path.join(B, '材料', '00_審閱檔')
ODR = os.path.join(OD, '回覆')
ARC = os.path.join(B, '三大部_ARCHIVE_20261122', '材料_20261201歸檔', '已回覆材料_20261201')
GEN = re.compile(r'^(提示詞|回覆格式|說明|README|格式|注意|一、|二、|三、)')


def heads(path):
    return [m.group(1) for m in re.finditer(r'(?m)^##\s+(\S+)\s*$',
                                           io.open(path, encoding='utf-8').read())]


def codes(path):
    return [h for h in heads(path) if not GEN.match(h)]


def move_reply(src, name):
    os.makedirs(ODR, exist_ok=True)
    dst = os.path.join(ODR, name)
    if os.path.exists(dst):
        os.remove(dst)
    shutil.move(src, dst)
    return dst


def covered_files(reply_path, pattern):
    rep = set(codes(reply_path))
    full = []
    for f in sorted(glob.glob(pattern)):
        hs = set(codes(f))
        if hs and hs <= rep:
            full.append(f)
    return full


def archive(files, sub):
    n = 0
    for f in files:
        rel = os.path.relpath(f, B)
        dst = os.path.join(ARC, sub, rel)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        if os.path.exists(dst):
            os.remove(dst)
        shutil.move(f, dst)
        n += 1
    return n


def main():
    os.makedirs(ODR, exist_ok=True)
    rep_tr3 = move_reply(os.path.join(B, '材料', '02_四書_重翻材料', 'tr3.txt'),
                         '四書_tr3_回覆.txt')
    rep_x1 = move_reply(os.path.join(B, '材料', '01_行事鈔資持記_句級重編', 'x1.txt'),
                        '行事鈔資持記_x1_回覆.txt')
    rep_je = move_reply(os.path.join(B, '材料', '03_業疏羯磨文/翻譯材料', 'je.txt'),
                        '業疏羯磨文_je_回覆.txt')
    cov = {}
    cov['tr3'] = covered_files(rep_tr3, os.path.join(B, '材料', '02_四書_重翻材料', '*', '*.md'))
    cov['x1'] = covered_files(rep_x1, os.path.join(B, '材料', '01_行事鈔資持記_句級重編',
                                                   '重翻材料', '第*.md'))
    cov['je'] = covered_files(rep_je, os.path.join(B, '材料', '03_業疏羯磨文/翻譯材料', '第*.md'))
    n1 = archive(cov['tr3'], '02_四書_重翻材料')
    n2 = archive(cov['x1'], '01_重翻材料')
    n3 = archive(cov['je'], '10_翻譯材料')
    L = ['# 材料/00_審閱檔', '',
         '三份回覆集中在此；已完整回覆的材料檔已從原目錄歸檔（未完整回覆者保留）。', '',
         '## 回覆檔', '',
         '| 檔 | 涵蓋 | 已完整回覆材料檔 |', '|:--|:--|--:|',
         '| `回覆/四書_tr3_回覆.txt` | 材料/02 四書（業疏、戒疏、尼鈔） | %d |' % n1,
         '| `回覆/行事鈔資持記_x1_回覆.txt` | 材料/01 重翻材料（第04–06篇） | %d |' % n2,
         '| `回覆/業疏羯磨文_je_回覆.txt` | 材料/10 業疏羯磨文（01–06 部分＋09–10 部分） | %d |' % n3, '',
         '## 已歸檔材料', '',
         '- `%s`' % os.path.relpath(ARC, B),
         '- tr3：%s' % '、'.join(os.path.basename(x) for x in cov['tr3']),
         '- x1：%s' % '、'.join(os.path.basename(x) for x in cov['x1']),
         '- je：%s' % '、'.join(os.path.basename(x) for x in cov['je']), '',
         '> 未完整回覆的材料（例如 09–10 翻譯材料部分未回）仍留在原目錄。',
         '> 回覆尚未套入定稿；要套用時再處理。', '']
    io.open(os.path.join(OD, 'README.md'), 'w', encoding='utf-8',
            newline='\n').write('\n'.join(L))
    print('審閱檔', ODR)
    print('歸檔：tr3', n1, 'x1', n2, 'je', n3)


if __name__ == '__main__':
    main()
