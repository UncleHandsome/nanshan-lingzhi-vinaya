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


def build_id2vol_kp(book, rows, kp):
    """與 render_canonical_cb.make_id 同源：由 key_pian 建立「頁上 pair id → 卷」。

    過往先看篇章標題再用 key_pian 的篇名分布估算，跨卷拆分篇（僧殘一／二）會
    各自拿到整篇總段數，beilan「卷首（全書）」更因標題不含「卷X」而得到空卷。
    根源改法：直接照渲染器的 id 生成規則（含同卷碰撞後綴 -2…）把每個 pair id
    映射到 key_pian 的正確卷，再從實際章節頁統計卷與段數，不靠標題猜測。
    """
    import render_canonical_cb as rc
    used = collections.defaultdict(set)
    m = {}
    for r in rows:
        key = str(r.get('key'))
        ent = kp.get(key)
        if not ent:
            continue
        vol = ent['vol']
        for si, pr in enumerate(rc.pairs(book, r)):
            if not pr[1]:
                continue
            base = uid('u', key, (si + 1) if si else '')
            if not base:
                continue
            cand, n = base, 1
            while cand in used[vol]:
                n += 1
                cand = base + '-%d' % n
            used[vol].add(cand)
            m[cand] = vol
    return m


def vols_of(pair_ids, id2vol):
    """統計 pair 落在哪些卷；回傳卷清單與本章節頁實際 pair 數。"""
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
            id2vol = build_id2vol(load_rows('zhichi'), prefix='uj')
            pair_re = re.compile(r'id="(uj-[^"]+)"')
        else:
            # 其餘七書：由 key_pian＋渲染器 id 規則精確還原每個 pair 的卷
            kp_path = os.path.join(B, '定稿', book + '_key_pian.json')
            kp = json.load(io.open(kp_path, encoding='utf-8')) if os.path.isfile(kp_path) else None
            id2vol = build_id2vol_kp(book, load_rows(book), kp) if kp \
                else build_id2vol(load_rows(book))
            pair_re = PAIR_ID

        items = []
        unmapped = 0
        for _sid, label, stem in chapters:
            p = os.path.join(DOCS, book, stem + '.html')
            if not os.path.isfile(p):
                continue
            t = io.open(p, encoding='utf-8').read()
            ids = pair_re.findall(t)
            unmapped += sum(1 for x in ids if x not in id2vol)
            vols, npair = vols_of(ids, id2vol)
            items.append(dict(label=label, stem=stem, vols=vols, pairs=npair))
        out[book] = items
        cross = [it for it in items if len(it['vols']) > 1]
        print('%s：%d 篇，跨卷 %d 篇，覆蓋 pair %d（未對應 id %d）'
              % (book, len(items), len(cross), sum(it['pairs'] for it in items), unmapped))
        for it in cross:
            print('   跨卷 %s → %s' % (it['label'], '、'.join(it['vols'])))
    # 守住不變量：任何一本书的映射為空即中止，絕不把空映射覆寫到既有檔
    # （空的 pian_volume_map.json 會讓三鈔 kepan.html 整頁變空殼）。
    empty = [k for k, v in out.items() if not v]
    if len(out) < 7 or empty:
        raise SystemExit('篇→卷映射不完整（書數 %d，空書 %s）：'
                         '請確認 site_chapters／site_hebian_chapters 已寫回 nav.json.chapters，'
                         '拒絕覆寫 %s' % (len(out), empty, OUT))
    io.open(OUT, 'w', encoding='utf-8', newline='\n').write(
        json.dumps(out, ensure_ascii=False, indent=1) + '\n')
    print('已寫', OUT)


if __name__ == '__main__':
    main()
