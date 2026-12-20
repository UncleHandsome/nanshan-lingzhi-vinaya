# -*- coding: utf-8 -*-
"""建立「篇（網站章節）→ 它落在哪些卷（Word／PDF 檔）」的映射 JSON。

用途：下載頁「按篇找」與網站篇頁「下載本篇」共用，解決「看到第4篇捨墮，
卻不知道要下哪個卷檔」的問題。根源做法：篇的邊界、pair 的 id、定稿的 vol
全部來自現有成品（章節頁 HTML ＋ 定稿 jsonl ＋ nav.json），不手寫對照表；
定稿更新後重跑渲染器＋本腳本即自動同步。

方法：
  1. 讀 nav.json 的 chapters（每書的篇清單，含 stem）。
  2. 讀章節頁 HTML 的所有 pair id（u<key代號>-<段>）。
  3. 用 site_assets.uid() 正向為每個定稿 key 建立 id → vol 查表。
  4. 每個篇：統計其 pair 落在哪些 vol，取「有意義」的卷（門檻以上），
     依卷序排序。跨卷篇（如僧殘）會列多個卷。
  5. 同時記下 book slug、篇 label、章節 stem，供下載頁／篇頁產生器連結。

輸出：docs/pian_volume_map.json
  {
    "jieshu": [
      {"label": "第4篇　捨墮", "stem": "p007", "vols": ["卷二","卷三"], "pairs": 1507},
      ...
    ],
    ...
  }
"""
import collections
import io
import json
import os
import re
import sys

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(B, '_src'))
from site_assets import uid  # noqa: E402

DOCS = os.path.join(B, 'docs')
NAV = os.path.join(DOCS, 'nav.json')
OUT = os.path.join(DOCS, 'pian_volume_map.json')
PAIR_ID = re.compile(r'id="(u[^"]+)"')

# 卷序（與下載頁 volkey 一致）
VOL_ORDER = {'卷首': 0, '卷上': 1, '卷中': 2, '卷下': 3,
             '卷一': 1, '卷二': 2, '卷三': 3, '卷四': 4, '卷五': 5, '卷六': 6}


def vol_sort_key(v):
    m = re.search(r'卷([上中下一二三四五六])之([一二三四])', v)
    if m:
        return (VOL_ORDER.get('卷' + m.group(1), 9),
                {'一': 1, '二': 2, '三': 3, '四': 4}.get(m.group(2), 9))
    return (VOL_ORDER.get(v, 9), 0)


def load_rows(book):
    p = os.path.join(B, '定稿', book + '.jsonl')
    return [json.loads(x) for x in io.open(p, encoding='utf-8') if x.strip()]


def norm_zc(ch):
    """合編卷名：資持記 chunk（如 05c_中一上）→「卷中之一」，與
    export_hebian_books._norm_zc 一致。"""
    m = re.match(r'^\d+[a-z]?_(上|中|下)([一二三四])', ch or '')
    if m:
        return '卷%s之%s' % (m.group(1), m.group(2))
    return None


def build_id2vol(rows, prefix='u'):
    """正向：定稿 key → id → vol；含多段後綴 -1..-8 以覆蓋碰撞後綴。

    prefix='u'  → 四書章節頁 pair id（u05b-0052），vol 用 r['vol']
    prefix='uj' → 合編章節頁 pair id（uj-11396，key 為資持記 row key），
                  卷名用 chunk 算出的小卷（卷上之一…卷下之四），非 zhichi 的 vol。
    """
    m = {}
    for r in rows:
        key = str(r.get('key'))
        if prefix == 'uj':
            vol = norm_zc(r.get('chunk')) or (r.get('vol') or '卷首')
            base = 'uj-' + key
            m[base] = vol
            m.setdefault('uj-' + re.sub(r'-h$', '', key), vol)
        else:
            vol = r.get('vol') or '卷首'
            base = uid('u', key)
            if not base:
                continue
            m[base] = vol
            for s in range(1, 9):
                m.setdefault(base + '-' + str(s), vol)
    return m


def vols_of(pair_ids, id2vol):
    """統計 pair 落在哪些卷；回傳有意義的卷清單（含跨卷）。"""
    c = collections.Counter(id2vol.get(x) for x in pair_ids if x in id2vol)
    if not c:
        return [], 0
    total = sum(c.values())
    # 主卷：佔比 >= 8% 即視為該篇確實跨入此卷（濾掉單一殘段）
    vols = [v for v, n in c.items() if n / total >= 0.08]
    return sorted(vols, key=vol_sort_key), total


def norm_pid(pid):
    """u05b-0052-2 → u05b-0052（去掉多段/碰撞後綴）"""
    return re.sub(r'-\d+$', '', pid) if re.search(r'-\d+$', pid) else pid


def base_pian(s):
    """章節 label / 篇顯示名歸一：去掉（續）（續一）與（一）（二）…後綴，取篇名主體。

    网站的跨卷篇會在標題加（一）（二）…（見 site_chapters.build_rows），
    渲染器的篇顯示名則用（續）；兩者都要歸一到主篇名才能對應。
    """
    s = re.sub(r'（續[^）]*）$', '', s or '').strip()
    s = re.sub(r'（[一二三四五六七八九十]+）$', '', s).strip()
    return s


def main():
    nav = json.load(io.open(NAV, encoding='utf-8'))
    out = {}
    for b in nav['books']:
        book = b.get('out')
        if not b.get('chapters'):
            continue
        chapters = b['chapters']  # [[sid, label, stem], ...]

        if book == 'hebian':
            # 合編沒有自己的定稿；pair 的 key 是資持記 row key，查 zhichi 定稿的 vol。
            rows = load_rows('zhichi')
            id2vol = build_id2vol(rows, prefix='uj')
            pair_re = re.compile(r'id="(uj-[^"]+)"')
            kp = None
        else:
            # 四書：用渲染器同源的 key→(卷,篇) 映射（render_canonical_cb.py 匯出），
            # 不用 pair id 反查（id 後綴規則會造成大量誤判集中到單一卷）。
            kp_path = os.path.join(B, '定稿', book + '_key_pian.json')
            kp = json.load(io.open(kp_path, encoding='utf-8')) if os.path.isfile(kp_path) else None
            id2vol = build_id2vol(load_rows(book)) if not kp else None
            pair_re = PAIR_ID

        # 若用 key_pian：先按「歸一篇名」彙總每篇的卷分布
        pian_vols = None
        if kp:
            pian_vols = collections.defaultdict(collections.Counter)
            for _key, v in kp.items():
                pian_vols[base_pian(v['pian'])][v['vol']] += 1

        # 同一主篇若被切成（一）（二）多個章節頁，按出現順序把篇的卷分布依序分配：
        # 第 k 個分塊對應按卷序排的第 k 個卷段（戒疏僧殘（一）→卷二、（二）→卷三）。
        pian_parts = collections.defaultdict(list)
        if pian_vols is not None:
            for idx, (_sid, label, stem) in enumerate(chapters):
                pian_parts[base_pian(label)].append(idx)
        part_seq = {}
        for bp, idxs in pian_parts.items():
            bc = pian_vols.get(bp, collections.Counter())
            ordered = sorted([v for v, n in bc.items() if n >= 1], key=vol_sort_key)
            for seq, idx in enumerate(idxs):
                part_seq[idx] = (ordered, seq)

        items = []
        for idx, (_sid, label, stem) in enumerate(chapters):
            p = os.path.join(DOCS, book, stem + '.html')
            if not os.path.isfile(p):
                continue
            t = io.open(p, encoding='utf-8').read()
            if pian_vols is not None:
                # 卷首（卷N）章節頁：key_pian 篇名是「卷首」，直接取其括號內卷名
                m_shou = re.match(r'^卷首[（(](卷[上中下一二三四]+)[）)]$', label)
                if m_shou:
                    vols = [m_shou.group(1)]
                    npair = len(PAIR_ID.findall(t))
                    items.append(dict(label=label, stem=stem, vols=vols, pairs=npair))
                    continue
                bc = pian_vols.get(base_pian(label), collections.Counter())
                total = sum(bc.values())
                ordered, seq = part_seq.get(idx, ([], 0))
                if len(ordered) > 1 and idx in part_seq:
                    # 跨卷篇且被切成多塊：每塊只認自己那一段卷
                    vols = [ordered[seq]] if seq < len(ordered) else [ordered[-1]]
                else:
                    vols = [v for v, n in bc.items()
                            if n / total >= 0.08] if total else []
                    vols = sorted(vols, key=vol_sort_key)
                npair = total
            else:
                ids = pair_re.findall(t)
                vols, npair = vols_of(ids, id2vol)
            items.append(dict(label=label, stem=stem, vols=vols, pairs=npair))
        out[book] = items
        cross = [it for it in items if len(it['vols']) > 1]
        print('%s：%d 篇，跨卷 %d 篇，覆蓋 pair %d'
              % (book, len(items), len(cross), sum(it['pairs'] for it in items)))
        for it in cross:
            print('   跨卷 %s → %s' % (it['label'], '、'.join(it['vols'])))
    io.open(OUT, 'w', encoding='utf-8', newline='\n').write(
        json.dumps(out, ensure_ascii=False, indent=1) + '\n')
    print('已寫', OUT)


if __name__ == '__main__':
    main()
