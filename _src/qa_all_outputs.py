# -*- coding: utf-8 -*-
"""全量交付物 QA：一般版 54 份 DOCX＋54 份 PDF、影印版合訂 2 份 PDF、ZIP 與 manifest（僅供參考）。

用 Python 3.14 執行（需 python-docx／pypdf）：
  python -X utf8 _src/qa_all_outputs.py              # 含 14 個 ZIP 檢查
  python -X utf8 _src/qa_all_outputs.py --no-bundles # PDF 模式（未重打包 ZIP）略過 ZIP 段

檢查項目：
  - DOCX：ZIP 結構、無 JUSTIFY(w:jc=both)、內文非空
  - PDF：可讀、頁數 >=1、可抽取文字
  - 合編 12 卷：單欄/雙欄 DOCX+PDF 都必須有足量本文，拒絕空檔
  - 影印版合訂：尼鈔・義鈔合訂本 PDF 2 份存在且可讀
  - 14 個 ZIP：testzip 通過（--no-bundles 略過）
  - manifest：未同步時僅印出與本機不符數，不計入錯誤
"""
import collections
import glob
import io
import json
import os
import re
import sys
import zipfile

from docx import Document
from pypdf import PdfReader

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(B, '_src'))
import export_hebian_books as EB
from canonical_guard import validate_all

if not validate_all():
    raise SystemExit('定稿守門失敗，QA 中止')

errors = []


def check(cond, msg):
    if not cond:
        errors.append(msg)


def docx_text_len(path):
    import re as _re
    with zipfile.ZipFile(path) as z:
        check(z.testzip() is None, 'DOCX ZIP 損壞：%s' % path)
        x = z.read('word/document.xml').decode('utf-8')
    check('w:val="both"' not in x, 'DOCX 仍有 JUSTIFY：%s' % path)
    # 雙欄版內文在表格儲存格，不能只算 paragraphs；直接統計所有 <w:t> 文字。
    return sum(len(t.strip()) for t in _re.findall(r'<w:t[^>]*>(.*?)</w:t>', x, re.S))


def pdf_info(path):
    r = PdfReader(path)
    n = len(r.pages)
    txt = ''.join((p.extract_text() or '') for p in r.pages[:5])
    return n, len(txt.strip())


print('== DOCX/PDF ==')
# 只檢查一般版（標楷_）；影印版扁平資料夾由 qa_photocopy.py 單獨檢查
docx_files = sorted(glob.glob(os.path.join(B, '白話對照本', '標楷_*DOCX', '*.docx')))
pdf_files = sorted(glob.glob(os.path.join(B, '白話對照本', '標楷_*PDF', '*.pdf')))
# 行事鈔／資持記單本已停出，只留合編；另加備覽略編（beilan）1 卷：
# 戒疏5＋業疏4＋尼鈔3＋義鈔2＋合編12＋備覽1＝27 卷 × 2 版面＝54
check(len(docx_files) == 54, 'DOCX 數量 %d ≠ 54' % len(docx_files))
check(len(pdf_files) == 54, 'PDF 數量 %d ≠ 54' % len(pdf_files))
for p in docx_files:
    n = docx_text_len(p)
    check(n > 500, 'DOCX 內文過短(%d)：%s' % (n, os.path.basename(p)))
for p in pdf_files:
    n, t = pdf_info(p)
    check(n >= 1 and t > 100, 'PDF 異常(pages=%d,text=%d)：%s' % (n, t, os.path.basename(p)))
print('DOCX', len(docx_files), 'PDF', len(pdf_files))

print('== 合編 12 卷 ==')
expect = {}
for vol in EB.VOLS:
    expect[vol] = sum(1 for it in EB.load_vol(vol) if it[0] == 'p')
    check(expect[vol] > 0, '合編卷別 %s 無段落' % vol)
for layout in ('單欄', '雙欄'):
    for ext in ('docx', 'pdf'):
        for no, vol in enumerate(EB.VOLS, 1):
            fn = '四分律行事鈔資持記合編_第%02d冊_%s_白話對照本_%s.%s' % (no, vol, layout, ext)
            p = os.path.join(B, '白話對照本', '標楷_%s_%s' % (layout, ext.upper()), fn)
            check(os.path.exists(p), '缺檔：%s' % fn)
            if not os.path.exists(p):
                continue
            n, t = pdf_info(p) if ext == 'pdf' else (0, docx_text_len(p))
            check(t > 1000, '合編內文過短(%d)：%s' % (t, fn))
    print(layout, '合編每段數', {v: expect[v] for v in EB.VOLS})

print('== 影印版合訂 ==')
for layout in ('單欄', '雙欄'):
    fn = '四分比丘尼鈔・四分律拾毗尼義鈔_%s_合訂本.pdf' % layout
    p = os.path.join(B, '白話對照本', '影印版_合訂', fn)
    check(os.path.exists(p), '缺影印版合訂本：%s' % fn)
    if os.path.exists(p):
        n, t = pdf_info(p)
        check(n >= 1 and t > 100, '影印版合訂本異常(pages=%d,text=%d)：%s' % (n, t, fn))
print('合訂 PDF 2 份')

print('== ZIP ==')
if '--no-bundles' in sys.argv[1:]:
    print('（PDF 模式未重打包 ZIP，略過 ZIP 檢查）')
else:
    zips = sorted(glob.glob(os.path.join(B, '打包下載_ZIP', '*.zip')))
    # 一般版 7（全部＋五書＋備覽）＋影印版 6（全部＋五書）＋離線版網站 1 = 14
    check(len(zips) == 14, 'ZIP 數量 %d ≠ 14' % len(zips))
    for p in zips:
        with zipfile.ZipFile(p) as z:
            check(z.testzip() is None, 'ZIP 損壞：%s' % os.path.basename(p))
    print('ZIP', len(zips))

print('== manifest（未同步時僅供參考，不計入錯誤）==')
man = json.load(io.open(os.path.join(B, 'docs', 'download_manifest.json'), encoding='utf-8'))
stale = 0
for f in man['files']:
    if f['kind'] not in ('docx', 'pdf'):
        continue
    layout = f.get('layout') or ('雙欄' if 'double' in f.get('asset', '') else '單欄')
    folder = '標楷_%s_%s' % (layout, f['kind'].upper())
    p = os.path.join(B, '白話對照本', folder, f['name'])
    if not os.path.exists(p) or os.path.getsize(p) != f['size']:
        stale += 1
print('manifest files %d，與本機不符 %d（待使用者允許同步時再更新）'
      % (len(man['files']), stale))

print('== 戒疏卷別 ==')
jrows = [json.loads(x) for x in io.open(os.path.join(B, '定稿', 'jieshu.jsonl'), encoding='utf-8') if x.strip()]
# 2026-12-23 戒疏底本源頭修刪 7 處重複夾注殘列（底本 -132 漢字），卷界同步平移（與 canonical_guard.py JIESHU_BOUNDS 一致）
BOUNDS = [4860, 95418, 196531, 304538]
VOLS_J = ['卷首', '卷一', '卷二', '卷三', '卷四']
def jvol(raw):
    for i, b in enumerate(BOUNDS):
        if raw < b:
            return VOLS_J[i]
    return '卷四'
jbad = [r['key'] for r in jrows if (r.get('vol') or '') != jvol(r['raw_start'])]
check(not jbad, '戒疏 vol 與 raw 邊界不符 %d 列：%s' % (len(jbad), jbad[:3]))
jcnt = collections.Counter(r.get('vol') or '' for r in jrows)
check(jcnt.get('卷首', 0) >= 58, '戒疏卷首列數過少：%d' % jcnt.get('卷首', 0))
print('戒疏卷別', dict(jcnt))

print('== 結果 ==')
if errors:
    print('ERRORS', len(errors))
    for e in errors[:30]:
        print(' -', e)
    sys.exit(1)
print('ALL OK')
