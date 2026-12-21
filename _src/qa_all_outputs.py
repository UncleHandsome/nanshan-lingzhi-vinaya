# -*- coding: utf-8 -*-
"""全量交付物 QA：128 份 DOCX/PDF、17 個 ZIP（含 8 個影印版）、manifest 與本機檔案一致性。

用 Python 3.14 執行（需 python-docx／pypdf）：
  python -X utf8 _src/qa_all_outputs.py

檢查項目：
  - DOCX：ZIP 結構、無 JUSTIFY(w:jc=both)、內文非空
  - PDF：可讀、頁數 >=1、可抽取文字
  - 合編 12 卷：單欄/雙欄 DOCX+PDF 都必須有足量本文，拒絕空檔
  - 9 個 ZIP：testzip 通過
  - manifest：128 份 Word/PDF 名稱與大小與本機一致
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
docx_files = sorted(glob.glob(os.path.join(B, '白話對照本', '*DOCX', '*.docx')))
pdf_files = sorted(glob.glob(os.path.join(B, '白話對照本', '*PDF', '*.pdf')))
check(len(docx_files) == 64, 'DOCX 數量 %d ≠ 64' % len(docx_files))
check(len(pdf_files) == 64, 'PDF 數量 %d ≠ 64' % len(pdf_files))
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
        for vol in EB.VOLS:
            fn = '四分律行事鈔資持記合編_%s_白話對照本_%s.%s' % (vol, layout, ext)
            p = os.path.join(B, '白話對照本', '標楷_%s_%s' % (layout, ext.upper()), fn)
            check(os.path.exists(p), '缺檔：%s' % fn)
            if not os.path.exists(p):
                continue
            n, t = pdf_info(p) if ext == 'pdf' else (0, docx_text_len(p))
            check(t > 1000, '合編內文過短(%d)：%s' % (t, fn))
    print(layout, '合編每段數', {v: expect[v] for v in EB.VOLS})

print('== ZIP ==')
zips = sorted(glob.glob(os.path.join(B, '打包下載_ZIP', '*.zip')))
check(len(zips) == 17, 'ZIP 數量 %d ≠ 17' % len(zips))
for p in zips:
    with zipfile.ZipFile(p) as z:
        check(z.testzip() is None, 'ZIP 損壞：%s' % os.path.basename(p))
print('ZIP', len(zips))

print('== manifest ==')
man = json.load(io.open(os.path.join(B, 'docs', 'download_manifest.json'), encoding='utf-8'))
for f in man['files']:
    if f['kind'] not in ('docx', 'pdf'):
        continue
    layout = f.get('layout') or ('雙欄' if 'double' in f.get('asset', '') else '單欄')
    folder = '標楷_%s_%s' % (layout, f['kind'].upper())
    p = os.path.join(B, '白話對照本', folder, f['name'])
    check(os.path.exists(p), 'manifest 缺檔：%s' % f['name'])
    if os.path.exists(p):
        check(os.path.getsize(p) == f['size'],
              'manifest 大小不符：%s (%d≠%d)' % (f['name'], os.path.getsize(p), f['size']))
print('manifest files', len(man['files']))

print('== 戒疏卷別 ==')
jrows = [json.loads(x) for x in io.open(os.path.join(B, '定稿', 'jieshu.jsonl'), encoding='utf-8') if x.strip()]
BOUNDS = [4860, 95429, 196644, 304670]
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
