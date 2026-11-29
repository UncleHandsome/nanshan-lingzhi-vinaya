# -*- coding: utf-8 -*-
"""行事鈔資持記 卷首＋第01篇：分段材料（原文，供重編）。

* 依 CBETA 段落（zhichi_cbeta 單位 P1–P204）為現行分段
* 每段的原文照「長段切碎的舊 row 片段」切開顯示（〔舊N〕〔舊N·seg〕…），
  讓使用者可以按片段重編／重切
* 另出「長段切碎原文」平地清單、鈔文原文（鈔1–鈔110）、對照 JSON
"""
import io
import json
import os
import re
import sys

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(B, '_src'))
from zhichi_cut import cut_source  # noqa: E402

OUT = os.path.join(B, '行事鈔資持記_分段材料_卷首_第01篇_20261129')
JI = os.path.join(B, '定稿', 'zhichi_cbeta.jsonl')
OLD = os.path.join(B, '定稿', 'zhichi.jsonl')
CHAO = os.path.join(B, '定稿', 'xingshichao.jsonl')
MAXU = 204          # 卷首＋第01篇的記文單位上限
CHAO_MAX = 110      # 卷首＋第01篇的鈔文 key 上限
FILESIZE = 80000    # 每個 md 檔字元上限

HAN = re.compile(r'[\u4e00-\u9fff]')


def h(s):
    return len(HAN.findall(s or ''))


def build_pieces(units, rows):
    for u in units:
        rs, re_ = u['raw_start'], u['raw_end']
        out = []
        for r in rows:
            if r['raw_end'] <= rs:
                continue
            if r['raw_start'] >= re_:
                break
            a, b = max(r['raw_start'], rs), min(r['raw_end'], re_)
            if a >= b:
                continue
            src = r.get('source') or ''
            segs = r.get('segments') or []
            tot = h(src)
            if len(segs) > 1 and tot == r['raw_end'] - r['raw_start'] \
                    and sum(h(s.get('source')) for s in segs) == tot:
                acc = 0
                for si, s in enumerate(segs):
                    k1, k2 = acc, acc + h(s.get('source'))
                    acc = k2
                    oa, ob = max(k1, a - r['raw_start']), min(k2, b - r['raw_start'])
                    if oa < ob:
                        out.append(dict(old=str(r['key']), seg=si + 1,
                                        text=cut_source(src, oa, ob)))
            else:
                out.append(dict(old=str(r['key']), seg=0,
                                text=cut_source(src, a - r['raw_start'], b - r['raw_start'])))
        assert ''.join(p['text'] for p in out) == (u.get('source') or ''), u['key']
        u['pieces'] = out
    return units


def label(p):
    return '舊%s' % p['old'] + ('·%d' % p['seg'] if p['seg'] else '')


def write_chunks(prefix, lines, header_lines):
    """把 lines 依 FILESIZE 切成數檔；回傳寫出的檔名。"""
    parts, cur, size = [], [], 0
    for ln in lines:
        if size + len(ln) > FILESIZE and cur:
            parts.append(cur)
            cur, size = [], 0
        cur.append(ln)
        size += len(ln) + 1
    if cur:
        parts.append(cur)
    names = []
    for i, part in enumerate(parts, 1):
        fn = '%s_%02d.md' % (prefix, i) if len(parts) > 1 else '%s.md' % prefix
        io.open(os.path.join(OUT, fn), 'w', encoding='utf-8', newline='\n').write(
            '\n'.join(header_lines + part).rstrip() + '\n')
        names.append(fn)
    return names


def main():
    rows = [json.loads(x) for x in io.open(OLD, encoding='utf-8') if x.strip()]
    rows.sort(key=lambda r: r['raw_start'])
    units = [json.loads(x) for x in io.open(JI, encoding='utf-8') if x.strip()]
    units = sorted([u for u in units if 1 <= int(u['key']) <= MAXU], key=lambda u: int(u['key']))
    build_pieces(units, rows)

    chao = [json.loads(x) for x in io.open(CHAO, encoding='utf-8') if x.strip()]
    chao = [r for r in chao if str(r.get('key', '')).isdigit() and int(r['key']) <= CHAO_MAX]
    chao.sort(key=lambda r: int(r['key']))

    if os.path.isdir(OUT):
        for fn in os.listdir(OUT):
            if fn.endswith('.md') or fn.endswith('.json'):
                os.remove(os.path.join(OUT, fn))
    else:
        os.makedirs(OUT)

    total_h = sum(h(u['source']) for u in units)
    head = ['# 行事鈔資持記 卷首＋第01篇 分段材料（原文）', '',
            '- 記文：CBETA 段落 P1–P%d（%d 段、原文 %d 字）；每段照「長段切碎的舊 row 片段」切開，'
            '片段以〔舊N〕標示，方便重編／重切。' % (MAXU, len(units), total_h),
            '- 鈔文：鈔1–鈔%d（行事鈔卷首＋標宗顯德篇）。' % CHAO_MAX,
            '- 只有原文，沒有白話；不改字。', '', '---', '']

    # 一、記文分段材料（依 P 段，內含切碎片段）
    lines = ['## 一、記文分段（CBETA 段落 → 長段切碎片段）', '']
    for u in units:
        lines += ['### P%s　現對鈔：%s　舊 row %s–%s　%d 字'
                  % (u['key'], '、'.join(str(x) for x in (u.get('chao') or [])) or '—',
                     u['pieces'][0]['old'], u['pieces'][-1]['old'], h(u['source'])), '']
        for p in u['pieces']:
            lines += ['〔%s〕%s' % (label(p), p['text']), '']
    ji_files = write_chunks('記文_分段材料', lines, head)
    print('ji files', ji_files)

    # 二、記文長段切碎原文（平地清單）
    lines = ['## 二、記文長段切碎原文（依序，可自行重編）', '']
    for u in units:
        for p in u['pieces']:
            lines += ['〔%s〕%s' % (label(p), p['text']), '']
    flat_files = write_chunks('記文_長段切碎原文', lines, head)
    print('flat files', flat_files)

    # 三、鈔文原文
    lines = ['## 三、鈔文原文（行事鈔 卷首＋第01篇）', '']
    for r in chao:
        lines += ['### 鈔%s　%s／%s' % (r['key'], r.get('vol') or '', r.get('chunk') or ''), '',
                  '【鈔文】' + (r.get('source') or '').strip(), '']
    chao_files = write_chunks('鈔文_原文', lines, head)
    print('chao files', chao_files)

    data = dict(book='行事鈔資持記', scope='卷首＋第01篇',
                ji=[dict(p=u['key'], chao=u.get('chao') or [], source=u['source'],
                         pieces=[dict(old=p['old'], seg=p['seg'], text=p['text']) for p in u['pieces']])
                    for u in units],
                chao=[dict(key=r['key'], vol=r.get('vol'), chunk=r.get('chunk'),
                           source=(r.get('source') or '').strip()) for r in chao])
    io.open(os.path.join(OUT, '分段對照.json'), 'w', encoding='utf-8',
            newline='\n').write(json.dumps(data, ensure_ascii=False, indent=1))

    readme = ['# 行事鈔資持記 卷首＋第01篇 分段材料（原文，供重編）', '',
              '- 記文：P1–P%d（%d 段、%d 字），每段照「長段切碎的舊 row 片段」切開，片段以〔舊N〕標示。' % (MAXU, len(units), total_h),
              '- 鈔文：鈔1–鈔%d。' % CHAO_MAX,
              '- 只有原文，沒有白話；片段拼回去與現行定稿逐字相同（程式已驗證 204/204）。',
              '',
              '## 檔案', '',
              '- `記文_分段材料_*.md`：照現行 CBETA 段落（P）列，段內再切成〔舊N〕片段。',
              '- `記文_長段切碎原文_*.md`：全部片段依原文順序平列，方便自己重編、重切。',
              '- `鈔文_原文.md`：鈔文 1–110 原文，可和記文對照。',
              '- `分段對照.json`：同一份資料的機器可讀版（P 段、片段、對應舊 row、鈔文）。']
    io.open(os.path.join(OUT, 'README.md'), 'w', encoding='utf-8', newline='\n').write(
        '\n'.join(readme) + '\n')
    print('WROTE', OUT, 'units', len(units), 'pieces', sum(len(u['pieces']) for u in units))


if __name__ == '__main__':
    main()
