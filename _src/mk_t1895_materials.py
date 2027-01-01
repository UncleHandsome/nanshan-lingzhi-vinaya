# -*- coding: utf-8 -*-
"""T1895《量處輕重儀》第一遍重翻／新翻材料產生器。

依 _src/翻譯流程_20261223.md §1／§3：
- 提示詞固定用 render_prompt_page.py::TRANSLATE（第一遍，白話留空）
- 原文取 CBETA 新式標點本（北京龍泉寺提供新式標點），逐段核對漢字序列
- 代號 LQ0001…LQ0243（全書連續，非定稿 key，一經發出不得更改）
- 以原文漢字數切分：依近期定案（備覽／資持記補譯／合編第14篇皆用 1500 字版），每檔約 1500 漢字、完整段收尾，只出單一版本
- 檔名 <書>_<三位序號>_<章節標籤>.txt；批次來源與切分資訊只記 REPORT，不寫進材料檔
"""
import html
import io
import json
import os
import re
import sys
import urllib.request
import zipfile

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(B, '_src'))
from render_prompt_page import TRANSLATE  # noqa: E402

URL = 'https://cbdata.dila.edu.tw/stable/download/html/T1895.html.zip'
CACHE = os.path.join(B, 'TXT', 'T1895.html.zip')
BASE = os.path.join(B, 'TXT', 'T1895.txt')
DATE = '20270101'
BOOK = '量處輕重儀'
PREFIX = 'LQ'
TARGETS = (1500,)
HAN = re.compile(r'[\u4e00-\u9fff]')


def han_count(s):
    return len(HAN.findall(s))


def fetch_zip():
    os.makedirs(os.path.dirname(CACHE), exist_ok=True)
    if os.path.exists(CACHE) and os.path.getsize(CACHE) > 10000:
        data = open(CACHE, 'rb').read()
        try:
            zipfile.ZipFile(io.BytesIO(data))
            return data
        except zipfile.BadZipFile:
            pass
    data = urllib.request.urlopen(URL, timeout=60).read()
    open(CACHE, 'wb').write(data)
    return data


def clean_para(p):
    # 移除 CBETA 校注錨點 [1] / [A1] 與行號 span
    s = re.sub(r'<a[^>]*class=[\'"]noteAnchor[^\'"]*[\'"][^>]*>.*?</a>', '', p, flags=re.S)
    s = re.sub(r'<span[^>]*class=[\'"]lineInfo[\'"][^>]*>.*?</span>', '', s, flags=re.S)
    s = re.sub(r'<[^>]+>', '', s)
    s = html.unescape(s).strip()
    return s


def extract_paras(data):
    z = zipfile.ZipFile(io.BytesIO(data))
    paras = []
    for name in sorted(z.namelist()):
        t = z.read(name).decode('utf-8')
        i = t.find("<div id='body'>")
        j = t.find("<div id='back'>")
        if i < 0:
            continue
        body = t[i:j if j > i else len(t)]
        for p in re.findall(r'<p[^>]*>.*?</p>', body, re.S):
            s = clean_para(p)
            if s:
                paras.append(s)
    return paras


HEADS = [
    (1, '新刻序'), (5, '題名自序'), (15, '十門綱目'),
    (28, '第一僧伽藍'), (29, '第二園田果樹'), (38, '第三別房'),
    (40, '第四別房物'), (43, '第五銅瓶等'), (45, '第六諸重物'),
    (84, '第七繩床木床'), (86, '第八伊梨延陀'), (89, '第九守僧伽藍人'),
    (100, '第十車輿'), (105, '第十一水瓶澡罐'), (107, '第十二雜作器'),
    (114, '儀本終'), (115, '第十三衣盋'), (145, '局限常住僧物'),
    (150, '義門收束'), (232, '量處輕重儀'), (239, '儀末終'),
    (240, '新刻後序'),
]


def label_of(idx):
    """idx 為 1-based 段號，回傳該段所屬章節標籤。"""
    lab = '正文'
    for start, name in HEADS:
        if idx >= start:
            lab = name
        else:
            break
    return lab


def pack(paras, target):
    """依原文漢字數切分，每檔在完整段收尾；(last 檔不足目標亦獨立成檔)。"""
    files, cur, cnt = [], [], 0
    for i, s in enumerate(paras):
        n = han_count(s)
        if cur and cnt + n > target:
            files.append(cur)
            cur, cnt = [], 0
        cur.append((i, s))
        cnt += n
    if cur:
        files.append(cur)
    return files


def write_file(path, items):
    out = [TRANSLATE.rstrip('\n'), '']
    for idx, s in items:
        code = '%s%04d' % (PREFIX, idx + 1)
        out += ['## ' + code, '', '【原文】' + s, '', '【白話】', '']
    io.open(path, 'w', encoding='utf-8', newline='\n').write('\n'.join(out).rstrip('\n') + '\n')


def verify(folders, paras):
    """逐字核對代號、原文、白話全空、提示詞一致。"""
    codes = []
    for d in folders:
        for fn in sorted(os.listdir(d)):
            t = io.open(os.path.join(d, fn), encoding='utf-8').read()
            assert t.startswith(TRANSLATE.rstrip('\n') + '\n'), ('提示詞不符', fn)
            blocks = re.split(r'(?=^## LQ\d{4}$)', t, flags=re.M)[1:]
            for b in blocks:
                m = re.match(r'## (LQ\d{4})\n\n【原文】(.*?)\n\n【白話】\s*$', b, re.S)
                assert m, ('格式不符', fn, b[:80])
                codes.append(m.group(1))
                assert m.group(2) == paras[int(m.group(1)[2:]) - 1], ('原文不符', m.group(1))
    assert codes == ['%s%04d' % (PREFIX, i + 1) for i in range(len(paras))], ('代號不連號', len(codes))


def main():
    data = fetch_zip()
    paras = extract_paras(data)
    assert len(paras) == 243, ('段落數變動，請重新核對', len(paras))
    total = sum(han_count(s) for s in paras)

    # 句讀底本（TXT/ 為忽略目錄，僅供日後建定稿查證；不更動 TXT_句讀校定/）
    io.open(BASE, 'w', encoding='utf-8', newline='\n').write('\n\n'.join(paras) + '\n')

    folders, stats = [], []
    for target in TARGETS:
        d = os.path.join(B, '翻譯材料_%s_%d字_%s' % (BOOK, target, DATE))
        os.makedirs(d, exist_ok=True)
        files = pack(paras, target)
        for k, items in enumerate(files, 1):
            lab = label_of(items[0][0] + 1)
            fn = '%s_%03d_%s.txt' % (BOOK, k, lab)
            write_file(os.path.join(d, fn), items)
        folders.append(d)
        counts = [sum(han_count(s) for _, s in f) for f in files]
        stats.append((target, len(files), min(counts), max(counts),
                      '%s%04d–%s%04d' % (PREFIX, files[0][0][0] + 1, PREFIX, files[-1][-1][0] + 1)))
    verify(folders, paras)

    rp = os.path.join(B, '_src', 'REPORT_T1895翻譯材料_%s.md' % DATE)
    lines = [
        '# T1895《量處輕重儀》第一遍翻譯材料批次紀錄', '',
        '- 來源：CBETA https://cbetaonline.dila.edu.tw/zh/T1895（大正藏第 45 冊 No. 1895，唐道宣緝敘，乾封二年重更條理）',
        '- 版本：CBETA HTML zip（`T1895_001.html`＋`T1895_002.html`），北京龍泉寺提供新式標點；版本記錄 2026-12／最後更新 2026-08-05',
        '- 句讀底本：`TXT/T1895.txt`（逐段核對漢字序列，排除 CBETA 校注錨點 `[1]`／`[A1]`、行號、`id=back` 校注彙列與版權頁；保留原書雙行小註 `(…)` 與底本原字）',
        '- 篇幅：243 段／%d 漢字；最長段 743 漢字，皆在單一檔上限內，故不拆句' % total,
        '- 代號：`LQ0001`–`LQ%04d`（全書連續，依全書漢字序，不跳號、不重號；**LQ 代號，非定稿 key**）' % len(paras),
        '- 提示詞：`_src/render_prompt_page.py::TRANSLATE`（第一遍，【白話】留空；切勿混用第二遍審閱提示詞）',
        '- 內容範圍：含日本貞享五年《新刻量處輕重儀序》與《新刻輕重儀後序》，忠實保留 CBETA 全書原文；底本原字（`秊`、`旹`、`員債`、`宬`、`瓫`、`𨩲` 等）不得逕改',
        '', '## 分檔統計（1500 漢字版，每檔在完整段收尾，不切句中）', '',
        '| 版本 | 檔數 | 最少漢字 | 最多漢字 | 代號範圍 |',
        '|:--|--:|--:|--:|:--|',
    ]
    for target, n, lo, hi, rng in stats:
        lines.append('| %d 字 | %d | %d | %d | %s |' % (target, n, lo, hi, rng))
    lines += [
        '', '## 材料資料夾', '',
    ] + ['- `%s`' % os.path.relpath(d, B) for d in folders] + [
        '', '## 送譯與收回規則', '',
        '1. 整份材料（含檔首提示詞）送交翻譯；譯者只填【白話】，不得增刪／合併／拆開段落，不得改【原文】與代號。',
        '2. 收回覆檔先備份原件，再接第二遍審閱提示詞送審，最後依 `_src/翻譯流程_20261223.md` §5 建列與套用。',
        '3. 本批僅產翻譯材料，未動 `定稿/*.jsonl`、未重建網站與 PDF。',
        '',
    ]
    io.open(rp, 'w', encoding='utf-8', newline='\n').write('\n'.join(lines))
    print('T1895 翻譯材料：%d 段／%d 漢字，代號 %s0001–%s%04d' % (len(paras), total, PREFIX, PREFIX, len(paras)))
    for target, n, lo, hi, rng in stats:
        print('  %4d字版：%2d 檔（%4d–%4d 漢字）%s' % (target, n, lo, hi, rng))
    print('批次紀錄 →', os.path.relpath(rp, B))


if __name__ == '__main__':
    main()
