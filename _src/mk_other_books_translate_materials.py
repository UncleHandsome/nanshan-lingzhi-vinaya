# -*- coding: utf-8 -*-
"""四書「重翻材料」產生器：業疏／戒疏／尼鈔／義鈔。

來源（唯一）：
    定稿/yeshu.jsonl、定稿/jieshu.jsonl、定稿/nicao.jsonl、定稿/yichao.jsonl
    * 每 row 取 display_source；空才退回 source。
    * 定稿檔案序即 raw_start 遞增＝原書順序（不另依 vol/chunk 重排，該兩欄有雜訊）。

做法：
    * 業疏、戒疏：同一單元內把相關的疏文、記文、註文等 rows 依原序放一起。
      row 內的 segments 依其 label 拆成【疏文】【記文】【註文】【律文】【序文】。
      單元＝連續 rows 的意義群組（疏文＋其記文；律文／註文＋所釋疏文＋記文），
      單元不跨檔；若單元 > 2000 字，在 row／段邊界切，後半開頭附〔前段接續〕與單元 key。
    * 尼鈔、義鈔：每 row 為一段，段前 `## <key>`；相鄰段合併成檔。
    * 每檔上限 2000 漢字（以 display_source 的漢字計；不含標題、提示詞、
      `## key` 與【標籤】）。
    * 檔頭固定：`# <書> 重翻材料（NN／NN）` ＋ `## 提示詞`。

輸出：
    材料/02_四書_重翻材料/業疏/業疏_001.md …
    材料/02_四書_重翻材料/戒疏/戒疏_001.md …
    材料/02_四書_重翻材料/尼鈔/尼鈔_001.md …
    材料/02_四書_重翻材料/義鈔/義鈔_001.md …
    各書 README.md。

可重複執行：只重寫本程式自己產生的 `<書>_NNN.md` 與該書 README.md，
不動資料夾內其他檔案。
"""
import io
import json
import os
import re
import sys

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC_DIR = os.path.join(B, '定稿')
OUT_ROOT = os.path.join(B, '材料', '02_四書_重翻材料')

LIMIT = 2000
PROMPT = '翻成白話文　沒把握的地方去查母本經律與南山宗疏記'
EXTRA_UNIT = '原文不可改、標籤照錄。'

BOOKS = [
    dict(name='業疏', src='yeshu', mode='unit'),
    dict(name='戒疏', src='jieshu', mode='unit'),
    dict(name='尼鈔', src='nicao', mode='flat'),
    dict(name='義鈔', src='yichao', mode='flat'),
]

HAN = re.compile(r'[\u4e00-\u9fff]')
SENT_SPLIT = re.compile(r'[^。！？；…\n]*[。！？；…\n]*')
OWN_FILE = re.compile(r'^(.+)_\d{3}\.md$')


def han(s):
    return len(HAN.findall(s or ''))


def han_str(s):
    return ''.join(HAN.findall(s or ''))


def load_rows(src):
    path = os.path.join(SRC_DIR, src + '.jsonl')
    rows = [json.loads(l) for l in io.open(path, encoding='utf-8') if l.strip()]
    rs = [int(r.get('raw_start') or 0) for r in rows]
    if any(b < a for a, b in zip(rs, rs[1:])):
        order = sorted(range(len(rows)), key=lambda i: rs[i])
        rows = [rows[i] for i in order]
    # 業疏：〈諸眾自恣法篇第七〉單獨處理，不進四書重翻材料
    if src == 'yeshu':
        s = e = None
        for i, r in enumerate(rows):
            t = (r.get('display_source') or r.get('source') or '')
            if s is None and '諸眾自恣法篇第七' in t:
                s = i
            elif s is not None and '諸分衣法篇第八' in t:
                e = i
                break
        if s is not None:
            rows = rows[:s] + rows[(e if e is not None else len(rows)):]
    return rows


def row_text(r):
    return (r.get('display_source') or r.get('source') or '').strip()


def segs_of(r):
    """row 內的段落：依 segments 的 label 拆；沒有 segments 才用 row 本身。"""
    ss = r.get('segments') or []
    out = []
    if ss:
        for s in ss:
            lab = (s.get('label') or r.get('label') or '').strip()
            text = (s.get('display_source') or s.get('source') or '').strip()
            if text:
                out.append((lab, text))
    if not out:
        lab = (r.get('label') or '').strip()
        text = row_text(r)
        if text:
            out.append((lab, text))
    return out


def row_label(r):
    return (r.get('label') or '').strip()


def has_body(unit):
    """unit（rows 清單）是否已含疏文／記文（正文）段。"""
    for r in unit:
        for lab, _ in segs_of(r):
            if lab in ('疏文', '記文'):
                return True
    return False


def build_units(rows):
    """把 rows 併成語意單元：
    單元起點＝律文／註文／序文／記文 或（前單元已收記文後的）新疏文；
    疏文行接在律文／註文後；其後記文行併入同一單元。
    """
    units = []
    cur = None

    def flush():
        nonlocal cur
        if cur:
            units.append(cur)
            cur = None

    for r in rows:
        labs = [lab for lab, _ in segs_of(r)]
        if not labs:
            if cur is not None and not has_body(cur):
                cur.append(r)
            else:
                flush()
                cur = [r]
            continue
        ispure = len(set(labs)) == 1
        lab = labs[0]
        body = any(l in ('疏文', '記文') for l in labs)
        if body and ispure and lab == '記文':
            # 記文接在既有正文之後；否則自成單元
            if cur is not None and has_body(cur):
                cur.append(r)
            else:
                flush()
                cur = [r]
        elif body and ispure and lab == '疏文':
            if cur is None:
                cur = [r]
            elif has_body(cur):
                flush()
                cur = [r]
            else:
                cur.append(r)
        elif body:  # 疏文＋記文等混合 row：自成一單元（可再接後續記文）
            if cur is None:
                cur = [r]
            elif not has_body(cur):
                cur.append(r)
            else:
                flush()
                cur = [r]
        else:  # 律文／註文／序文
            if cur is None:
                cur = [r]
            elif not has_body(cur):
                cur.append(r)
            else:
                flush()
                cur = [r]
    flush()
    return units


def split_text(text, limit):
    """沿句末標點把一段切成 ≤limit 漢字的片段；單句過長才硬切。"""
    units = [u for u in SENT_SPLIT.findall(text or '') if u]
    parts, cur, curh = [], '', 0
    for u in units:
        hu = han(u)
        if hu > limit:
            if cur:
                parts.append(cur)
                cur, curh = '', 0
            buf, bh = '', 0
            for ch in u:
                inc = 1 if '\u4e00' <= ch <= '\u9fff' else 0
                if bh + inc > limit and buf:
                    parts.append(buf)
                    buf, bh = '', 0
                buf += ch
                bh += inc
            if buf:
                parts.append(buf)
            continue
        if curh + hu > limit and cur:
            parts.append(cur)
            cur, curh = '', 0
        cur += u
        curh += hu
    if cur:
        parts.append(cur)
    parts = [p for p in parts if han(p)]
    assert all(han(p) <= limit for p in parts)
    return parts


def split_row(r, limit):
    """單一 row 超過上限：依 segment 邊界（必要時句末）切成數段。"""
    pieces, cur, curh = [], [], 0
    for lab, text in segs_of(r):
        th = han(text)
        if th > limit:
            if cur:
                pieces.append(cur)
                cur, curh = [], 0
            for p in split_text(text, limit):
                pieces.append([(lab, p)])
            continue
        if curh + th > limit and cur:
            pieces.append(cur)
            cur, curh = [], 0
        cur.append((lab, text))
        curh += th
    if cur:
        pieces.append(cur)
    return pieces


def build_items(rows, mode):
    """回傳輸出單元（items）。item 是不可拆的一組 blocks：
    key（單元 key）、blocks、han、cont（是否為超長單元／段落的後半）。

    業疏／戒疏：一個語意單元＝一個 item，**同一 item 不跨檔**；
    單元 > 上限時才切成多個 item（row／段落邊界），後半 cont=True。
    尼鈔／義鈔：一個 row＝一個 item；row > 上限時沿句末切。
    """
    items = []
    if mode == 'flat':
        for r in rows:
            key = str(r.get('key'))
            text = row_text(r)
            h = han(text)
            if h <= LIMIT:
                items.append(dict(unit_key=key,
                                  blocks=[dict(key=key, segs=[(None, text)], han=h)],
                                  han=h, cont=False))
            else:
                for i, p in enumerate(split_text(text, LIMIT)):
                    ph = han(p)
                    items.append(dict(unit_key=key,
                                      blocks=[dict(key=key, segs=[(None, p)],
                                                   han=ph)],
                                      han=ph, cont=(i > 0)))
        return items

    for u in build_units(rows):
        ukey = str(u[0].get('key'))
        uh = sum(han(row_text(r)) for r in u)
        if uh <= LIMIT:
            blocks = [dict(key=str(r.get('key')), segs=segs_of(r),
                           han=han(row_text(r))) for r in u]
            items.append(dict(unit_key=ukey, blocks=blocks, han=uh, cont=False))
            continue
        # 單元 > 上限：先依 row 邊界切；單 row 仍過大再依 segment／句末切
        chunks, cur, curh = [], [], 0
        for r in u:
            rh = han(row_text(r))
            if rh > LIMIT:
                if cur:
                    chunks.append([dict(key=str(x.get('key')), segs=segs_of(x),
                                        han=han(row_text(x))) for x in cur])
                    cur, curh = [], 0
                for piece in split_row(r, LIMIT):
                    chunks.append([dict(key=str(r.get('key')), segs=piece,
                                        han=sum(han(t) for _, t in piece))])
                continue
            if curh + rh > LIMIT and cur:
                chunks.append([dict(key=str(x.get('key')), segs=segs_of(x),
                                    han=han(row_text(x))) for x in cur])
                cur, curh = [], 0
            cur.append(r)
            curh += rh
        if cur:
            chunks.append([dict(key=str(x.get('key')), segs=segs_of(x),
                                han=han(row_text(x))) for x in cur])
        for ci, ch in enumerate(chunks):
            items.append(dict(unit_key=ukey, blocks=ch,
                              han=sum(b['han'] for b in ch), cont=(ci > 0)))
    return items


def pack(items, limit):
    """items 整組放檔、不拆；超長單元後半（cont）一定開新檔。"""
    files, cur, curh = [], [], 0
    for it in items:
        if it['han'] > limit:
            raise ValueError('item 超過上限：%s %d' % (it['unit_key'], it['han']))
        if it['cont'] and cur:
            files.append(cur)
            cur, curh = [], 0
        if curh + it['han'] > limit and cur:
            files.append(cur)
            cur, curh = [], 0
        cur.append(it)
        curh += it['han']
    if cur:
        files.append(cur)
    return files


def write(path, text):
    io.open(path, 'w', encoding='utf-8', newline='\n').write(text)


def chunk_key(ch):
    """chunk 欄位正規化：去掉 01a_ 這類前綴。"""
    return re.sub(r'^\d+[a-z]_', '', str(ch or '')).strip()


def fmt_int(n):
    return '{:,}'.format(n)


def cleanup(outdir, name):
    if not os.path.isdir(outdir):
        return
    for fn in os.listdir(outdir):
        fp = os.path.join(outdir, fn)
        if not os.path.isfile(fp):
            continue
        m = OWN_FILE.match(fn)
        if fn == 'README.md' or (m and m.group(1) == name):
            os.remove(fp)


def write_readme(cfg, rows, units, files, split_rows, stats):
    name, src, mode = cfg['name'], cfg['src'], cfg['mode']
    total_rows = len(rows)
    total_han = sum(han(row_text(r)) for r in rows)
    per_file = [sum(it['han'] for it in f) for f in files]
    seg_cnt = {}
    row_cnt = {}
    for r in rows:
        row_cnt[row_label(r)] = row_cnt.get(row_label(r), 0) + 1
        for lab, _ in segs_of(r):
            seg_cnt[lab] = seg_cnt.get(lab, 0) + 1
    # 卷篇涵蓋（依 chunk 正規化，保持書序）
    order, crows, chan = [], {}, {}
    for r in rows:
        ck = chunk_key(r.get('chunk')) or '（未標）'
        if ck not in crows:
            order.append(ck)
            crows[ck] = 0
            chan[ck] = 0
        crows[ck] += 1
        chan[ck] += han(row_text(r))
    # vol/chunk 雜訊統計
    empty_vol = sum(1 for r in rows if not (r.get('vol') or '').strip())
    prefixed_chunk = sum(1 for r in rows
                         if re.match(r'^\d+[a-z]_', str(r.get('chunk') or '')))
    vols = [(r.get('vol') or '').strip() for r in rows]
    seen_v, vol_back = set(), 0
    for i, v in enumerate(vols):
        if i == 0:
            seen_v.add(v)
            continue
        if v != vols[i - 1]:
            if v in seen_v:
                vol_back += 1
            seen_v.add(v)
    norm_ch = [chunk_key(r.get('chunk')) for r in rows]
    seen_c, chunk_back = set(), 0
    for i, c in enumerate(norm_ch):
        if i == 0:
            seen_c.add(c)
            continue
        if c != norm_ch[i - 1]:
            if c in seen_c:
                chunk_back += 1
            seen_c.add(c)
    empty_chunk = sum(1 for c in norm_ch if not c)
    vol_order = []
    for v in vols:
        if v and v not in vol_order:
            vol_order.append(v)
    noise = []
    if empty_vol:
        noise.append('vol 空白 %d 筆' % empty_vol)
    if vol_back:
        noise.append('vol 非連續重複 %d 處（疑誤值）' % vol_back)
    if prefixed_chunk and prefixed_chunk != total_rows:
        noise.append('chunk 兩種寫法（帶 `01a_` 前綴 %d 筆、無前綴 %d 筆）'
                     % (prefixed_chunk, total_rows - prefixed_chunk))
    if chunk_back:
        noise.append('chunk 非連續重複 %d 處（疑誤值）' % chunk_back)
    if empty_chunk:
        noise.append('chunk 空白 %d 筆' % empty_chunk)
    if noise:
        sort_note = ('- 排序：定稿檔案序（`raw_start` 遞增）＝原書順序；'
                     '**不另依 vol/chunk 重排**（%s）。' % '；'.join(noise))
    else:
        sort_note = ('- 排序：定稿檔案序（`raw_start` 遞增）＝原書順序；'
                     '`vol`（%s）與 `chunk`（%d 段）在此順序中連續一致，無須重排。'
                     % ('→'.join(vol_order), len([c for c in dict.fromkeys(norm_ch) if c])))

    L = ['# %s 重翻材料' % name, '', '## 來源與做法', '',
         '- 來源：`定稿/%s.jsonl`（%d rows，原文 %s 字）；每 row 取 `display_source`，'
         '空才退回 `source`。' % (src, total_rows, fmt_int(total_han)),
         sort_note,
         '- 每檔上限 **2000 漢字**（以 `display_source` 漢字計；不含標題、提示詞、'
         '`## key` 與【標籤】）。',
         '- 檔頭固定：`# %s 重翻材料（NN／NN）` ＋ `## 提示詞`。' % name, '']
    big_units = []
    if mode == 'unit':
        uhan = [sum(han(row_text(r)) for r in u) for u in units]
        big_units = [(str(u[0].get('key')), h) for u, h in zip(units, uhan)
                     if h > LIMIT]
        L += ['## 單元與標籤', '',
              '- 業疏／戒疏採「單元」：把相關的疏文＋其記文＋註文等 rows 依原序放同一單元，'
              '同一單元不跨檔。',
              '- row 內含多種段別時，依 `segments` 的 label 拆開，標籤照錄：'
              '【疏文】【記文】【註文】【律文】【序文】（定稿 row label 為首段標籤，'
              '混合 row 以段為準）。',
              '- 本書單元 %d 個（多 row 單元 %d 個）；單元原文字數最大 %s 字，'
              '%s。'
              % (len(units), sum(1 for u in units if len(u) > 1),
                 fmt_int(max(uhan, default=0)),
                 ('無單元超過 2000 字，故**無單元被拆檔**' if not big_units
                  else '超過 2000 字的單元 %d 個（%s），已於段落邊界切檔，'
                       '後半檔開頭附〔前段接續〕與單元 key'
                       % (len(big_units),
                          '、'.join('%s（%s 字）' % (k, fmt_int(h))
                                   for k, h in big_units)))),
              '- 段別統計（以 segments 計）：' +
              '、'.join('【%s】%s' % (k, fmt_int(seg_cnt.get(k, 0)))
                        for k in ('疏文', '記文', '註文', '律文', '序文') if seg_cnt.get(k)),
              '- row label 統計：' +
              '、'.join('%s %s' % (k, fmt_int(v)) for k, v in row_cnt.items()),
              '- 記文／註文納入確認：記文 %s 段（row %s 筆）、註文 %s 段（row %s 筆）。'
              % (fmt_int(seg_cnt.get('記文', 0)), fmt_int(row_cnt.get('記文', 0)),
                 fmt_int(seg_cnt.get('註文', 0)), fmt_int(row_cnt.get('註文', 0))),
              '']
    else:
        L += ['## 分段與標籤', '',
              '- 每 row 為一段，段前 `## <key>`（key 即 `定稿/%s.jsonl` 的 row key）。'
              % src,
              '- rows 超過 2000 字者，沿句末標點切成數段，續段前加'
              '〔前段接續〕＋同一個 key：%s。'
              % ('、'.join('%s（%s 字）' % (k, fmt_int(h)) for k, h in split_rows)
                 if split_rows else '無'),
              '- 本書共 %d 段（＝rows）；row label 統計：%s（無記文／註文 rows）。'
              % (total_rows,
                 '、'.join('%s %s' % (k, fmt_int(v)) for k, v in row_cnt.items())),
              '']
    if mode == 'unit':
        check_note = '被拆單元 %d' % len(big_units)
    else:
        check_note = '超長切段 %d 段' % len(split_rows)
    L += ['## 產出統計', '',
          '- 檔數：**%d**（`%s_001.md`～`%s_%03d.md`）。' % (len(files), name, name,
                                                            len(files)),
          '- 每檔漢字：最小 %s、最大 %s（皆 ≤ 2000）。'
          % (fmt_int(min(per_file) if per_file else 0),
             fmt_int(max(per_file) if per_file else 0)),
          '- 總字數（display_source 漢字）：**%s**。' % fmt_int(sum(per_file)),
          '- 檢查：rows 全數納入 %s／%s（缺漏 0）；%s；'
          '重複／漏收 key 0。'
          % (fmt_int(total_rows), fmt_int(total_rows), check_note),
          '']
    L += ['## 卷篇涵蓋（依 chunk 正規化，書序）', '',
          '| 卷篇 | rows | 原文漢字 |', '|:--|--:|--:|']
    for ck in order:
        L.append('| %s | %s | %s |' % (ck, fmt_int(crows[ck]), fmt_int(chan[ck])))
    L += ['| **合計** | **%s** | **%s** |' % (fmt_int(total_rows), fmt_int(total_han)),
          '']
    L += ['## 備註', '',
          '- `定稿/索引.json` 是舊快照（業疏 2,580、戒疏 4,637、尼鈔 774、義鈔 207），'
          '與現行 jsonl 實檔 rows 數不同；本材料以 jsonl 實檔為準。',
          '- 原文照錄，未改字、未增刪；GAP／補段 rows 亦照定稿順序收錄。']
    if mode == 'unit':
        L.append('- 定稿原文如夾帶卷題／舊印記（例如 `【疏】四分律含注戒本疏卷第三`），'
                 '照原樣收錄，未代改。')
    L.append('')
    write(os.path.join(OUT_ROOT, name, 'README.md'), '\n'.join(L))


def process(cfg):
    name, src, mode = cfg['name'], cfg['src'], cfg['mode']
    rows = load_rows(src)
    outdir = os.path.join(OUT_ROOT, name)
    os.makedirs(outdir, exist_ok=True)
    cleanup(outdir, name)

    units = build_units(rows) if mode == 'unit' else [[r] for r in rows]
    items = build_items(rows, mode)
    files = pack(items, LIMIT)

    total = len(files)
    file_stats = []
    written_han = 0
    for i, group in enumerate(files, 1):
        lines = ['# %s 重翻材料（%03d／%03d）' % (name, i, total), '',
                 '## 提示詞', '', PROMPT]
        if mode == 'unit':
            lines.append(EXTRA_UNIT)
        lines += ['', '---', '']
        for it in group:
            if it['cont']:
                lines += ['〔前段接續〕%s' % it['unit_key'], '']
            for b in it['blocks']:
                if mode == 'unit':
                    lines += ['## %s' % b['key'], '']
                    for lab, text in b['segs']:
                        lines += ['【%s】%s' % (lab, text), '']
                else:
                    lines += ['## %s' % b['key'], '', b['segs'][0][1], '']
        txt = '\n'.join(lines).rstrip() + '\n'
        fp = os.path.join(outdir, '%s_%03d.md' % (name, i))
        write(fp, txt)
        fh = sum(it['han'] for it in group)
        assert fh <= LIMIT, (fp, fh)
        written_han += fh
        file_stats.append(fh)

    # 驗證：原文全數納入、key 全數出現
    src_han = sum(han(row_text(r)) for r in rows)
    assert written_han == src_han, (name, written_han, src_han)
    keys = [str(r.get('key')) for r in rows]
    seen = [b['key'] for it in items for b in it['blocks']]
    if mode == 'flat':
        dedup = []
        for k in seen:
            if not dedup or dedup[-1] != k:
                dedup.append(k)
        assert dedup == keys, (name, 'key 對不上')
    else:
        assert seen == keys, (name, 'key 對不上')

    # 單元不跨檔（unit 模式）：每個 item 完整落在單一檔案內
    if mode == 'unit':
        seen_item = set()
        for group in files:
            for it in group:
                seen_item.add(id(it))
        assert len(seen_item) == len(items)
        # 同一單元的 items（僅超長單元會有多個）必須在相鄰檔且順序一致
        units_ok = True
        for u in units:
            ukey = str(u[0].get('key'))
            locs = []
            for fi, group in enumerate(files):
                for it in group:
                    if it['unit_key'] == ukey:
                        locs.append(fi)
            if len(locs) > 1:
                units_ok = units_ok and all(b >= a for a, b in zip(locs, locs[1:]))
        assert units_ok, (name, '單元順序異常')

    # 超長切段清單（給 README）
    split_rows = []
    if mode == 'flat':
        for r in rows:
            h = han(row_text(r))
            if h > LIMIT:
                split_rows.append((str(r.get('key')), h))

    write_readme(cfg, rows, units, files, split_rows, file_stats)
    per = file_stats
    print('[%s] rows=%d units=%d files=%d han=%d min=%d max=%d split=%s'
          % (name, len(rows), len(units), total, src_han,
             min(per) if per else 0, max(per) if per else 0, split_rows))
    return dict(name=name, rows=len(rows), units=len(units), files=total,
                han=src_han, min=min(per) if per else 0,
                max=max(per) if per else 0, split=split_rows)


def main():
    if not os.path.isdir(OUT_ROOT):
        os.makedirs(OUT_ROOT)
    results = [process(cfg) for cfg in BOOKS]
    print('DONE', OUT_ROOT)
    for r in results:
        print('%(name)s: %(files)d 檔、%(han)d 字（%(min)d–%(max)d）、'
              'rows %(rows)d' % r)


if __name__ == '__main__':
    main()
