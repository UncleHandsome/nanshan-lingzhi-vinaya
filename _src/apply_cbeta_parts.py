# -*- coding: utf-8 -*-
"""套用 ss.txt 的 CBETA 切段回覆：把 zhichi 定稿 row 切成 segments（每段＝一個 CBETA 段落）。

- 原文切點取自 35 檔切分材料（【切N】＝ CBETA <p> 新段起點）
- 白話以回覆 parts 為準（parts 數＝原文段數）
- 每段記錄 chao（該段解釋的鈔文 key）
用法：
  python -X utf8 _src/apply_cbeta_parts.py --dry-run
  python -X utf8 _src/apply_cbeta_parts.py --apply
"""
import argparse
import glob
import io
import json
import os
import re
import shutil

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MAT = os.path.join(B, '資持記_白話切分材料_20261129')
Z = os.path.join(B, '定稿', 'zhichi.jsonl')
BACKUP = os.path.join(B, '定稿', '_舊_zhichi_before_cbeta_parts_20261129.jsonl')
REPORT = os.path.join(MAT, '套用報告_ss_20261129.md')

HAN = re.compile(r'[\u4e00-\u9fff]')
LABEL_RE = re.compile(r'^\s*(?:【(?:疏文|記文|鈔文|律文|註文|序文)】\s*)+')


def han(s):
    return ''.join(HAN.findall(s or ''))


def clean_part(text):
    t = LABEL_RE.sub('', (text or '').strip())
    return t.strip()


def parse_materials():
    """key -> (source_with_markers, translation)"""
    out = {}
    for p in sorted(glob.glob(os.path.join(MAT, '*.md'))):
        if os.path.basename(p) == 'README.md':
            continue
        txt = io.open(p, encoding='utf-8').read()
        for b in re.split(r'(?m)^## 資持記／', txt)[1:]:
            name = b.split('\n', 1)[0].strip()
            m = re.search(r'### 原文(?:（CBETA 段落切點已標記）|（切點已標記）)\n\n【記文】\n(.*?)\n\n### 現行白話', b, re.S)
            if not m:
                continue
            mt = re.search(r'### 現行白話\n\n【記文】\n(.*?)\n\n### 本段切點數', b, re.S)
            out[name] = {'src': m.group(1), 'tr': mt.group(1) if mt else ''}
    return out


def parse_replies():
    out = {}
    dup = 0
    for line in io.open(os.path.join(MAT, 'ss.txt'), encoding='utf-8'):
        line = line.strip()
        if not line or line.startswith('<<<'):
            continue
        d = json.loads(line)
        k = str(d.get('key', '')).rsplit('／', 1)[-1]
        if k in out:
            dup += 1
            continue
        out[k] = d
    return out, dup


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--apply', action='store_true')
    args = ap.parse_args()

    mat = parse_materials()
    replies, dup = parse_replies()
    rows = [json.loads(x) for x in io.open(Z, encoding='utf-8') if x.strip()]
    by_key = {str(r['key']): r for r in rows}

    ok = 0
    skipped = []
    tr_fixed = []
    for k, d in replies.items():
        r = by_key.get(k)
        if r is None:
            skipped.append((k, 'no row'))
            continue
        if k not in mat:
            skipped.append((k, 'no material'))
            continue
        parts_src = [x.strip() for x in re.split(r'【切\d+】', mat[k]['src'])]
        parts_src = [x for x in parts_src if x]
        parts = d.get('parts') or []
        if len(parts) != len(parts_src):
            skipped.append((k, 'parts %d vs src %d' % (len(parts), len(parts_src))))
            continue
        if han(''.join(parts_src)) != han(r.get('source') or ''):
            skipped.append((k, 'source mismatch'))
            continue
        texts = [clean_part(p.get('text')) for p in parts]
        old_tr = han(LABEL_RE.sub('', (r.get('translation') or '').strip()))
        if han(''.join(texts)) != old_tr:
            tr_fixed.append(k)
        segs = []
        for sp, p, tx in zip(parts_src, parts, texts):
            segs.append({'label': r.get('label') or '記文',
                         'source': sp,
                         'display_source': sp,
                         'translation': tx,
                         'chao': list(p.get('chao') or [])})
        r['segments'] = segs
        r['translation'] = '\n\n'.join(texts)
        ok += 1

    print('replies=%d dup=%d applied=%d skipped=%d tr_changed=%d'
          % (len(replies), dup, ok, len(skipped), len(tr_fixed)))
    print('skipped:', skipped[:10])

    lines = ['# ss.txt 套用報告（CBETA 切段）', '',
             '- 回覆行數：1203（重複 %d 行略過）' % dup,
             '- 套用成功：%d 筆（切成 segments，每段＝一個 CBETA 段落）' % ok,
             '- 跳過：%d 筆' % len(skipped),
             '- 白話有增刪字（以回覆為準）：%d 筆 %s' % (len(tr_fixed), '、'.join(tr_fixed)),
             '', '## 跳過清單', '']
    for k, why in skipped:
        lines.append('- %s：%s' % (k, why))
    if not skipped:
        lines.append('（無）')

    if not args.apply:
        print('\n'.join(lines))
        return
    shutil.copy2(Z, BACKUP)
    with io.open(Z, 'w', encoding='utf-8', newline='\n') as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + '\n')
    io.open(REPORT, 'w', encoding='utf-8', newline='\n').write('\n'.join(lines) + '\n')
    print('WROTE', Z, '| backup', BACKUP)
    print('REPORT', REPORT)


if __name__ == '__main__':
    main()
