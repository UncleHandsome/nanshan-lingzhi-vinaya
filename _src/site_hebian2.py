# -*- coding: utf-8 -*-
"""句級合編 v2 → docs/hebian/*.html

對位改用「文意對位」結果 pairs_v2_index.json（1:1 / 1:n / n:1 / n:m 皆支援），
不再用舊 hb_align 的段號推算。

版面沿用 site_hebian 的 emit_pair（鈔文／記文＋白話並列），
差別只在「誰配誰」由 pairs_v2 決定：
  逐條鈔段 → 先出鈔（含白話）→ 再出所有對到它的記段（可多段）
  沒有對到任何鈔段的記段（orphan）→ 補在該篇／該卷末，並標示「無對應鈔段」

句級 units 交錯（2026-11-30）
---------------------------
pairs_v2_index.json 另存 `units`：{"卷首": [...], "第01篇": [...], ...}，
每 unit 為 {"chao": ["114-1", ...], "ji": [6207, ...]}（chao 代號＝鈔<key>-<段號>，
ji 為 zhichi 新 row key）。有 units 資料的篇章改依 units 順序渲染：
  每個 unit → 先輸出該 unit 的每個鈔段 pair（原文＋白話），
              再輸出該 unit 的每個記文 pair；
  一個記文 row 只出現一次；篇頭（chao 空）unit 排該篇最前。
沒有 units 資料的篇章維持原邏輯（head 鏈、seg_groups、orphan 補位）不變。
卷首目前只重編前段（鈔1–47、P1–53）：units 只渲染該段，其餘仍走舊邏輯。

篇題釋鏈（2026-11-27）
---------------------
每一篇的「釋○篇」記文（part='head'）及其後續仍屬釋篇名的記段，必須整串排在
該篇第一個鈔段之前，順序為 head → 續段…。續段判定為通用規則（不再硬編碼）：
依記文原序納入同篇後續段，直到
  1. 段內出現「敘意中／敘來意／來意中／敘意／科判／標歎中／歎教文中／釋文」
     等邊界標記：標記在段首則該段不提前；標記在段中則整段提前後停止
     （記段不可切）；
  2. 或該段已對到本篇鈔段（表示已開始逐句釋鈔）。
見 HEAD_BOUNDARY 與 build_head_chains()。
"""
import bisect
import collections
import io
import json
import os
import re

import site_assets as SA
import site_hebian as SH

B = SH.B
SITE = SH.SITE
OUT = SH.OUT
HB = SH.HB
PAIRS = os.path.join(B, '定稿', '對位結果_20261125', 'pairs_v2_index.json')
SEGMAP_PATH = os.path.join(B, '定稿', '對位結果_20261125', 'seg_groups.json')

# 「釋○篇」之後，記文由釋篇名轉入敘意／釋文的邊界標記。
# 標記在段首：該段屬敘意／釋文，不提前；標記在段中：整段提前後停止（段不可切）。
HEAD_BOUNDARY = ('敘意中', '敘來意', '來意中', '敘意', '科判', '標歎中',
                 '歎教文中', '釋文')

# 已人工核定的例外：某些段雖無標記，卻屬「釋鈔正文」，不得提前到鈔文前。
CHAIN_EXCLUDE = {2: {'450'}}

# ── 手動段落切分（CBETA <p> 對齊；只影響合編顯示，不改定稿）────────────
# 定稿 row 以「鈔文對位」切段，常跨 CBETA 段落；下列 row 於合編再切，
# 讓記文落在正確的鈔文段落旁。值為 [(原文切點, 譯文切點), …]。
JI_SPLITS = {
    '450': [('敘意中', '在「敘意」一科中')],
    '451': [('示前後中。', '在「示前後」一科中')],
    '452': [('制法中', '制法這一段中')],
    '453': [('上明布薩時', '上面說明布薩時'),
            ('明俗打中', '在說明俗人打犍槌這一科中')],
}

# (記文 key, 第幾段（0 起）) → (鈔文 key, 掛在該鈔段第幾句段（1 起；None=整段最後））。
# 未列者沿用整 row 的對位；第一段若要進篇頭釋鏈，見 build_head_chains()。
PART_TARGETS = {
    ('451', 1): ('114', 1),
    ('452', 0): ('114', 1),
    ('452', 1): ('114', 2),
    ('453', 0): ('114', 2),
    ('453', 1): ('114', 3),
    ('453', 2): ('114', 4),
}


# ── 補註掛載錨點（2026-12-04）─────────────────────────────────────
# note 內第一個「…」或『…』的引號內文字，即 site_assets.note_html 顯示的「對「…」」位置。
NOTE_ANCHOR_RE = re.compile(r'[「『]([^」』]{1,40})[」』]')


def note_anchor(note):
    m = NOTE_ANCHOR_RE.search(note or '')
    return m.group(1) if m else ''


def pick_note_pair(pairs, note):
    """決定 note 要掛在哪個 pair（回傳 (unit 索引, 是否錨點命中)）。

    pairs：[(unit 索引, 該 pair 的 source), …]，依顯示順序。
    有錨點且某 pair 的 source（顯示原文，已含 display_source）含錨點 → 該 pair；
    否則退回最後一個 pair（原「掛該 row 最後一個句段」規則）。
    """
    anchor = note_anchor(note)
    if anchor:
        for i, src in pairs:
            if anchor in (src or ''):
                return i, True
    return pairs[-1][0], False


def split_ji_rows(ji):
    """把 JI_SPLITS 指定的記文 unit 依原文／譯文切點再切成 parts。"""
    out = []
    for u in ji:
        marks = JI_SPLITS.get(str(u.get('key')))
        if not marks:
            out.append(u)
            continue
        src = u.get('source') or ''
        tr = u.get('translation') or ''
        spos = [src.find(m[0]) for m in marks]
        tpos = [tr.find(m[1]) for m in marks]
        if any(p <= 0 for p in spos) or any(p <= 0 for p in tpos):
            print('WARN split fail', u.get('key'), spos, tpos)
            out.append(u)
            continue
        sb = [0] + spos + [len(src)]
        tb = [0] + tpos + [len(tr)]
        for pi in range(len(sb) - 1):
            v = dict(u)
            v['source'] = src[sb[pi]:sb[pi + 1]].strip()
            v['translation'] = tr[tb[pi]:tb[pi + 1]].strip()
            v['pi'] = pi
            out.append(v)
    return out


def expand_ji_code(code, ji_by_key):
    """記文代號 → 定稿實際 key 清單，相容「定稿拆 row、對位索引仍用舊 base key」。

    定稿曾把部分記文 row 依 CBETA 段拆成 <key>-1..N（如 11479→11479-1..24、
    9382→9382-2），而 pairs_v2_index.json 的 chao2ji／ji2chao／units 仍記拆分前的
    <key>。若直接查 ji_by_key 會找不到而把整串記文當 orphan 補到卷末，造成鈔記錯位
    （如第14篇「結示中…三宗戒體大綱」24 段被倒到「僧殘篇中」之後）。此處擴展還原。
    """
    code = str(code)
    if code in ji_by_key:
        return [code]
    subs = [k for k in ji_by_key
            if re.match(r'^' + re.escape(code) + r'-(\d+)$', k)]
    if subs:
        return sorted(subs, key=lambda k: int(k.rsplit('-', 1)[1]))
    return [code]


def build_units(raw_units, chao, ji, ch_by_key, ji_by_key, chao_chapter):
    """把 pairs_v2_index.json 的 `units` 解析成 {篇: [unit 索引]}。

    * scope（卷首／第01篇…）屬於哪一篇，由該 scope 內可解析的鈔段 key 決定
      （其次看記文 row 的 ch）；
    * 鈔段代號 `<key>-<段號>` 對到該 key 的第 <段號> 段（1 起；GAP key 如
      `GAP01-1-1` 為 GAP01-1 的第 1 段）；
    * 篇名／目次這類不進合編頁的鈔文（如鈔95、96、111、112）解析不到，略過
      （它們已由 <h2> 篇題呈現）；
    * 記文 row key 若因「釋○篇」切段而有 tail／head 兩筆，取與該篇同章者。
    """
    out = {}
    for scope, ulist in (raw_units or {}).items():
        votes = collections.Counter()
        for unit in ulist:
            for code in unit.get('chao') or []:
                ch = chao_chapter.get(str(code).rsplit('-', 1)[0])
                if ch is not None:
                    votes[ch] += 1
            for code in unit.get('ji') or []:
                for k in expand_ji_code(code, ji_by_key):
                    for i in ji_by_key.get(str(k), []):
                        votes[ji[i]['ch']] += 1
        if not votes:
            print('WARN units %s 無法判定篇，略過' % scope)
            continue
        ch = votes.most_common(1)[0][0]
        specs = []
        for unit in ulist:
            cidx = []
            for code in unit.get('chao') or []:
                code = str(code)
                base, _sep, seg = code.rpartition('-')
                if not (base and seg.isdigit()):
                    print('WARN units %s 鈔段代號異常：%s' % (scope, code))
                    continue
                seq = int(seg) - 1
                for i in ch_by_key.get(base, []):
                    if chao[i]['chapter'] == ch and chao[i]['seq'] == seq:
                        cidx.append(i)
            jidx = []
            for code in unit.get('ji') or []:
                for k in expand_ji_code(code, ji_by_key):
                    cand = [i for i in ji_by_key.get(str(k), [])
                            if ji[i]['ch'] == ch]
                    if not cand:
                        cand = ji_by_key.get(str(k), [])
                    if not cand:
                        print('WARN units %s 記文不存在：%s' % (scope, k))
                        continue
                    if len(cand) > 1:
                        # 同章多筆（tail／head 同章）：head／body 優先，其次取先者
                        cand = sorted(cand, key=lambda i: (ji[i].get('part') == 'tail', i))
                    jidx.append(cand[0])
            specs.append(dict(chao=cidx, ji=jidx))
        # 同一 scope：每段鈔文、每筆記文只能出現一次
        seen_c = [i for s in specs for i in s['chao']]
        seen_j = [i for s in specs for i in s['ji']]
        if len(seen_c) != len(set(seen_c)):
            raise SystemExit('units %s 鈔段重複' % scope)
        if len(seen_j) != len(set(seen_j)):
            raise SystemExit('units %s 記文重複' % scope)
        out[ch] = specs
    return out


def build_head_chains(ji, ji2c, chao_chapter):
    """回傳 {ch: [ji 索引, ...]}：每一篇「篇題釋」記文鏈（head 起）。

    規則（通用，無硬編碼）：
      * 從 part='head' 的記段起，依記文原序只納入同篇（ch 相同）的後續段；
      * 遇到段內含 HEAD_BOUNDARY 標記者：段首 → 不納入並停止；
        段中 → 整段納入後停止（該段同時是篇題釋尾巴，不可切）；
      * 遇到已對到「本篇鈔段」的記段（開始逐句釋鈔）→ 不納入並停止；
      * 其餘同篇後續段仍屬釋篇名，納入。
    """
    chains = {}
    for ch in sorted({u['ch'] for u in ji if u.get('part') == 'head'}):
        head = next(i for i, u in enumerate(ji)
                    if u['ch'] == ch and u['part'] == 'head')
        chain = [head]
        for i in range(head + 1, len(ji)):
            u = ji[i]
            if u['ch'] != ch:
                break
            src = u['source']
            # 手動切段的記文：只有第一段仍屬篇題釋，納入後停止（其餘段屬釋文）
            if str(u['key']) in JI_SPLITS:
                if u.get('pi') == 0:
                    chain.append(i)
                break
            # 已知屬「釋鈔正文」的段（不由字面推測）：目前只有第2篇記文 450
            # （「用彼決此…故今科判」），必須留在鈔文之後。
            if str(u['key']) in CHAIN_EXCLUDE.get(ch, set()):
                break
            hit = next((m for m in HEAD_BOUNDARY if m in src), None)
            mpos = src.find(hit) if hit else -1
            on_chao = any(chao_chapter.get(str(t)) == ch
                          for t in (ji2c.get(str(u['key'])) or []))
            if mpos == 0:
                break
            if mpos > 0:
                chain.append(i)
                break
            if on_chao:
                break
            chain.append(i)
        chains[ch] = chain
    return chains


def main():
    hraw, bounds = SH.volume_bounds()
    xs = SH.load_jsonl('xingshichao')
    zc = SH.load_jsonl('zhichi')
    chao, titles = SH.build_chao(xs, hraw, bounds)
    ji, _anchors = SH.build_ji(zc)
    ji = split_ji_rows(ji)

    # ── 補註（2026-12-04）：依 note 第一個引號錨點掛到對應句段 pair ──
    # 舊版一律掛該 row 最後一個句段 pair，造成審閱者看到「補註錯位」。
    # 規則：從 note 找第一個「…」或『…』錨點，在該 row 的 pair source 中找
    # 含錨點者，把 note 掛在該 pair（emit_pair 既有位置）；找不到才退回最後句段。
    # 多句段 row（鈔文逐段切）不重複顯示；記文若被切段，掛在含錨點的那一段。
    chao_note = {str(r.get('key')): (r.get('note') or '').strip() for r in xs}
    ji_note = {str(r.get('key')): (r.get('note') or '').strip() for r in zc}
    if any(chao_note.values()) or any(ji_note.values()):
        chao_pairs = collections.defaultdict(list)
        for i, u in enumerate(chao):
            chao_pairs[str(u['key'])].append((i, u['source']))
        ji_pairs = collections.defaultdict(list)
        for i, u in enumerate(ji):
            ji_pairs[str(u['key'])].append((i, u['source']))
        n_chao = n_ji = n_hit = n_back = 0
        for k, pairs in chao_pairs.items():
            note = chao_note.get(k)
            if not note:
                continue
            i, hit = pick_note_pair(pairs, note)
            chao[i]['note'] = note
            n_chao += 1
            n_hit += hit
            n_back += (not hit)
        for k, pairs in ji_pairs.items():
            note = ji_note.get(k)
            if not note:
                continue
            i, hit = pick_note_pair(pairs, note)
            ji[i]['note'] = note
            n_ji += 1
            n_hit += hit
            n_back += (not hit)
        print('補註掛載：鈔 %d 段、記 %d 段（錨點命中 %d、退回末段 %d）'
              % (n_chao, n_ji, n_hit, n_back), flush=True)

    idx = json.load(io.open(PAIRS, encoding='utf-8'))
    c2j = idx['chao2ji']
    ji2c = idx['ji2chao']

    # key → unit 索引
    ch_by_key = collections.defaultdict(list)
    for i, u in enumerate(chao):
        ch_by_key[str(u['key'])].append(i)
    ji_by_key = collections.defaultdict(list)
    for i, u in enumerate(ji):
        ji_by_key[str(u['key'])].append(i)

    # 章 → 卷（第一篇出現的卷）
    chap_vol = {}
    for u in chao:
        if u['chapter'] and u['chapter'] not in chap_vol:
            chap_vol[u['chapter']] = u['vol']

    # 記段排序用（同一鈔段的多個記段，依記段在書中的先後）
    ji_order = {i: n for n, i in enumerate(range(len(ji)))}

    # 每卷要輸出的鈔 unit（依序）
    by_vol = collections.defaultdict(list)
    for i, u in enumerate(chao):
        by_vol[u['vol']].append(i)

    # 實際存在於合編頁面的鈔段 key（篇題列會被 build_chao 排除）
    chao_unit_keys = {str(u['key']) for u in chao}

    # ── 句段級對位 ──────────────────────────────────────────────
    # 一個鈔段（定稿單位）依 segments 拆成數個句段 pair；
    # 記段預設只「掛在整個鈔段之後」，若 seg_groups.json 有指定，
    # 則改為掛在它所解釋的那一句段之下。
    segmap = {}
    if os.path.exists(SEGMAP_PATH):
        segmap = {k: v for k, v in json.load(io.open(SEGMAP_PATH, encoding='utf-8')).items()
                  if not k.startswith('_')}

    key_pos = {}
    key_last_seq = {}
    for u in chao:
        k = str(u['key'])
        key_pos.setdefault(k, u['pos'])
        key_last_seq[k] = max(key_last_seq.get(k, 0), u['seq'])

    # 每個記段的落點：(鈔 key, 句段序號 1 起；None = 整段最後；'tail' = 鈔文後延伸)
    ji_target = {}
    for i, u in enumerate(ji):
        k = str(u['key'])
        targets = [t for t in (ji2c.get(k) or []) if t in chao_unit_keys]
        if not targets and '-' in k and k.rsplit('-', 1)[1].isdigit():
            # 定稿拆出的 <key>-N：回退用舊 base key 查對位
            targets = [t for t in (ji2c.get(k.rsplit('-', 1)[0]) or [])
                       if t in chao_unit_keys]
        if not targets:
            continue
        t = min(targets, key=lambda x: key_pos.get(x, 1 << 30))
        ji_target[i] = (t, None)
    for ckey, spec in segmap.items():
        for s, jkeys in (spec.get('groups') or {}).items():
            for jk in jkeys:
                for jidx in ji_by_key.get(str(jk), []):
                    if ji_target.get(jidx, (None,))[0] == ckey:
                        ji_target[jidx] = (ckey, int(s))
        for jk in ((spec.get('tail') or {}).get('keys') or []):
            for jidx in ji_by_key.get(str(jk), []):
                if ji_target.get(jidx, (None,))[0] == ckey:
                    ji_target[jidx] = (ckey, 'tail')

    # 記文「新篇開頭」(part=head，如「2 釋集僧篇…」) 應掛到該篇的第一個鈔段，
    # 不能只依 unit key 的對位全掛在上一篇（否則第2篇開頭會漏在標宗篇）。
    # 同時，若某記段的章（ch）與對位到的鈔段章不同（跨篇切段，如 448 尾段之後的 449），
    # 一律改掛到該章第一個鈔段，確保整段篇頭與其後文都在同一篇頁、順序連續。
    chao_chapter = {str(x['key']): x.get('chapter') for x in chao}
    # 句級 units（2026-11-30）：有 units 的篇改依 units 交錯渲染（先鈔段、再記文）；
    # 沒有 units 的篇（含卷首尚未重編的後半）仍走下面的舊邏輯。
    units_by_ch = build_units(idx.get('units') or {}, chao, ji,
                              ch_by_key, ji_by_key, chao_chapter)
    if units_by_ch:
        # 未收進 pairs_v2 units 的鈔段（例如新增的卷題列）：依原文位置插回該篇的
        # unit 序列。否則 units 會先在篇首整批輸出，這些段會被排到該篇最後。
        _in_units = {i for specs in units_by_ch.values()
                     for s in specs for i in s['chao']}
        _extra = collections.defaultdict(list)
        for i, u in enumerate(chao):
            ch = u['chapter']
            if i not in _in_units and ch in units_by_ch:
                _extra[ch].append(i)
        for ch, idxs in _extra.items():
            specs = units_by_ch[ch]
            for i in sorted(idxs, key=lambda x: chao[x]['pos']):
                pos = chao[i]['pos']
                k = len(specs)
                for j, sp in enumerate(specs):
                    cs = [chao[c]['pos'] for c in sp['chao']]
                    if cs and min(cs) > pos:
                        k = j
                        break
                specs.insert(k, dict(chao=[i], ji=[]))
            print('補入未對位鈔段：第 %s 篇 +%d' % (ch, len(idxs)), flush=True)
        print('units 篇：%s' % {k: len(v) for k, v in sorted(units_by_ch.items())},
              flush=True)
    # 篇題釋鏈：每篇從「釋○篇」head 起，到敘意／釋文之前的記段（通用判定）
    head_chains = build_head_chains(ji, ji2c, chao_chapter)
    for i, u in enumerate(ji):
        ch = u.get('ch')
        if not ch:
            continue
        cur = ji_target.get(i)
        # 前篇尾巴（part=tail）：掛到本篇「最後一個鈔段」，不能掛到篇首
        if u.get('part') == 'tail':
            cks = [k for k, c in chao_chapter.items() if c == ch]
            if cks:
                ck = max(cks, key=lambda k: key_pos.get(k, -1))
                ji_target[i] = (ck, None)
            continue
        if u.get('part') != 'head' and cur and chao_chapter.get(cur[0]) == ch:
            continue
        cks = [k for k, c in chao_chapter.items() if c == ch]
        if not cks:
            continue
        ck = min(cks, key=lambda k: key_pos.get(k, 1 << 30))
        ji_target[i] = (ck, None)

    # 手動切段的掛點：指定每段掛到哪個鈔文的第幾句段（覆蓋 row 級對位與 segmap）
    for i, u in enumerate(ji):
        pi = u.get('pi')
        if pi is None:
            continue
        tgt = PART_TARGETS.get((str(u['key']), pi))
        if not tgt:
            continue
        ck, seq = tgt
        if ck in chao_unit_keys:
            ji_target[i] = (ck, seq)

    target_ji = collections.defaultdict(list)
    for jidx, tgt in ji_target.items():
        target_ji[tgt].append(jidx)
    for v in target_ji.values():
        v.sort()

    # orphan 記段：沒有鈔段對到，或對到的鈔段不在頁面上（如篇題列）
    # 已由 units 交錯輸出的記段不算 orphan（含跨卷 unit，如 14508 隨 GAP43
    # 在卷中之二輸出；若誤判為 orphan，會被所屬篇首卷提前補到卷末而錯位）。
    unit_ji = {j for specs in units_by_ch.values() for sp in specs for j in sp['ji']}
    orphan_by_vol = collections.defaultdict(list)
    for i, u in enumerate(ji):
        if i in unit_ji:
            continue
        k = str(u['key'])
        targets = ji2c.get(k) or []
        if not targets and '-' in k and k.rsplit('-', 1)[1].isdigit():
            targets = ji2c.get(k.rsplit('-', 1)[0]) or []
        if targets and any(t in chao_unit_keys for t in targets):
            continue
        v = chap_vol.get(u['ch']) or HB[0]
        orphan_by_vol[v].append(i)

    # 卷首（ch=0）記文：元照自序／標五例（sub=自序）排在卷首開頭前兩筆鈔文之後；
    # 其餘無對位的卷首記段（釋卷首題 P144）補在卷首末尾。兩者都不放卷末。
    shou_head = [i for i, u in enumerate(ji) if u['ch'] == 0 and u['sub'] == '自序']
    shou_head_done = False
    shou_orphans = sorted([i for i in orphan_by_vol.get(HB[0], [])
                           if ji[i]['ch'] == 0 and i not in set(shou_head)],
                          key=lambda x: ji_order[x])
    if shou_head or shou_orphans:
        orphan_by_vol[HB[0]] = [i for i in orphan_by_vol[HB[0]]
                                if ji[i]['ch'] != 0]

    first_vol_of_ch = {}
    for u in chao:
        ch0, v0 = u['chapter'], u['vol']
        if ch0 not in first_vol_of_ch or HB.index(v0) < HB.index(first_vol_of_ch[ch0]):
            first_vol_of_ch[ch0] = v0

    emitted_ji = set()
    emitted_chao = set()
    stats = dict(vols=0, sections=0, pairs=0, chao=0, ji=0, orphan=0, multi=0,
                 units=0)
    nav_vols = []

    for vi, vol in enumerate(HB):
        body = []
        toc = []
        cur_ch = None
        used_ids = set()
        shou_chao = 0
        covered_chao = set()   # 已由 units 交錯輸出的鈔段

        def emit_chao(uidx, many=False):
            if uidx in emitted_chao:
                return
            u = chao[uidx]
            h = SH.emit_pair(u, '鈔', 0, used_ids)
            if many:
                h = h.replace('class="pair c"', 'class="pair c has-many"', 1)
            body.append(h)
            emitted_chao.add(uidx)
            stats['chao'] += 1

        def emit_ji(jidx, note='', tie=False):
            if jidx in emitted_ji:
                return
            emitted_ji.add(jidx)
            u = ji[jidx]
            h = SH.emit_pair(u, '記', 0, used_ids)
            if tie:
                h = h.replace('class="pair j"', 'class="pair j tie"', 1)
            body.append(h)
            stats['ji'] += 1
            if note:
                body.append('<div class="pair j"><div class="t">（%s）</div></div>' % note)

        def emit_units(ch):
            """依 units 交錯輸出該篇：每個 unit 先出全部鈔段，再出全部記文段。

            2026-12-20：同一篇可能跨卷（第14篇跨中一～中三）。原本一次輸出整篇
            所有 units，導致卷中之一吃掉全部、卷中之二／三只剩空頁；改為只輸出
            屬於目前卷的 units，篇頭（無鈔段）unit 只在本篇第一卷輸出。
            """
            specs = units_by_ch.get(ch)
            if not specs:
                return False
            for spec in specs:
                spec_vols = {chao[i]['vol'] for i in spec['chao']}
                if spec_vols:
                    if vol not in spec_vols:
                        continue
                    cidx = [i for i in spec['chao']
                            if i not in covered_chao and chao[i]['vol'] == vol]
                else:
                    if vol != first_vol_of_ch.get(ch):
                        continue
                    cidx = []
                jidx = [i for i in spec['ji'] if i not in emitted_ji]
                if not cidx and not jidx:
                    continue
                many = len(jidx) > 1
                for i in cidx:
                    covered_chao.add(i)
                    emit_chao(i, many=many)
                for i in jidx:
                    # 有同 unit 鈔段的記文才上 tie（篇頭 chao 空的 unit 與舊版一樣不上）
                    emit_ji(i, tie=bool(cidx))
                stats['pairs'] += 1
                if many:
                    stats['multi'] += 1
            stats['units'] += 1
            return True

        for uidx in by_vol[vol]:
            u = chao[uidx]
            ch = u['chapter']
            if ch != cur_ch:
                if cur_ch == 0:
                    # 卷首末：補無對位的卷首記段（釋卷首題）
                    for jidx in shou_orphans:
                        emit_ji(jidx)
                cur_ch = ch
                if ch:
                    name = titles.get(ch, (0, '', None))[1]
                    label = '%s篇' % name if name else ('第 %d 篇' % ch)
                    toc.append(['p%d' % ch, label])
                    body.append('<h2 class="sec" id="p%d">%s</h2>' % (ch, SH.esc(label)))
                    stats['sections'] += 1
                if emit_units(ch):
                    # units 已交錯輸出（篇頭 chao 空的 unit 排最前），不走 head 鏈
                    pass
                elif ch:
                    # 篇題釋鏈（head→續段…）整串排在該篇第一個鈔段之前，
                    # 續段判定見 build_head_chains()（不再硬編碼 EXTRA_HEAD）。
                    for jidx in head_chains.get(ch, []):
                        emit_ji(jidx)
            if uidx in covered_chao:
                continue
            k = str(u['key'])
            spec = segmap.get(k)
            # 這一句段之下要掛的記段
            group = target_ji.get((k, u['seq'] + 1), []) if spec else []
            is_last = u['seq'] >= key_last_seq.get(k, 0)
            # 沒有句段級指定的記段，一律接在整個鈔段最後
            rest = target_ji.get((k, None), []) if is_last else []
            todo = [j for j in group + rest if j not in emitted_ji]
            emit_chao(uidx, many=len(todo) > 1)
            for jidx in todo:
                emit_ji(jidx, tie=True)
            if todo:
                stats['pairs'] += 1
                if len(todo) > 1:
                    stats['multi'] += 1
            if is_last and spec:
                tail = spec.get('tail') or {}
                tkeys = [j for jk in (tail.get('keys') or [])
                         for j in ji_by_key.get(str(jk), [])]
                tkeys = [j for j in tkeys if j not in emitted_ji]
                if tkeys:
                    if tail.get('note'):
                        body.append('<p class="hint">%s</p>' % SH.esc(tail['note']))
                    for jidx in tkeys:
                        emit_ji(jidx, tie=True)
                    stats['pairs'] += 1
                    if len(tkeys) > 1:
                        stats['multi'] += 1
            if ch == 0:
                # 卷首開頭：鈔1（書題）、鈔2（底本）之後接元照自序／標五例
                shou_chao += 1
                if not shou_head_done and shou_chao == 2:
                    for jidx in shou_head:
                        emit_ji(jidx)
                    shou_head_done = True

        # 卷首若是最後一節（理論上不會）：補篇頭序文與 orphan
        if vol == HB[0] and cur_ch == 0:
            if not shou_head_done:
                for jidx in shou_head:
                    emit_ji(jidx)
                shou_head_done = True
            for jidx in shou_orphans:
                emit_ji(jidx)

        # 本卷 orphan 補在卷末
        for jidx in sorted(orphan_by_vol.get(vol, []), key=lambda x: ji_order[x]):
            u = ji[jidx]
            if jidx in emitted_ji:
                continue
            emitted_ji.add(jidx)
            body.append(SH.emit_pair(u, '記', 0, used_ids))
            stats['ji'] += 1
            stats['orphan'] += 1

        if not body:
            raise SystemExit('%s 沒有內容' % vol)
        prev = HB[vi - 1] if vi > 0 else None
        nxt = HB[vi + 1] if vi + 1 < len(HB) else None
        ttl = '四分律行事鈔資持記・句級合編　' + vol
        body_html = ('<h1>' + SH.esc(ttl) + '</h1>'
                     '<p class="byline">鈔文（淺褐）、記文（淺藍）與白話逐段並列；'
                     '對位依文意判定，允許一對多。原文 CBETA，白話本站。</p>'
                     + '\n'.join(body))
        out = SA.page(ttl, body_html, prefix='../',
                      prev_url=(prev + '.html' if prev else None),
                      next_url=(nxt + '.html' if nxt else None),
                      prev_label=prev, next_label=nxt, current_label=vol,
                      book_label='四分律行事鈔資持記・句級合編', book_short='鈔記',
                      pager=True, tools=True,
                      description='四分律行事鈔資持記　%s：鈔文、記文與白話逐段對照。' % vol)
        if '<br><br>' in out:
            raise SystemExit('出現 <br><br>')
        io.open(os.path.join(OUT, vol + '.html'), 'w', encoding='utf-8', newline='\n').write(out)
        stats['vols'] += 1
        nav_vols.append(dict(v=vol, secs=[list(x) for x in toc]))
        print(vol, '篇', len(toc), 'body', len(body), flush=True)

    # 未輸出的記段（理論上不該有）
    left = [i for i in range(len(ji)) if i not in emitted_ji]
    if left:
        print('WARN 未輸出記段 %d：%s' % (len(left), left[:10]))
    left_c = [i for i in range(len(chao)) if i not in emitted_chao]
    if left_c:
        print('WARN 未輸出鈔段 %d：%s' % (len(left_c), left_c[:10]))

    # 先更新 nav.json（合編卷條目＝剛重繪的完整卷頁，secs 暫不帶篇頁 stem），
    # 再重建合編搜尋索引：book_volumes() 才不會拿上一次切篇留下的舊篇頁來索引。
    # 之後 split_by_section.py 會把 secs 補上篇頁 stem，最後全站索引再重建一次。
    np = os.path.join(SITE, 'nav.json')
    nav = json.load(io.open(np, encoding='utf-8'))
    for b in nav.get('books', []):
        if b.get('out') == 'hebian':
            b['vols'] = nav_vols
            b['title'] = '四分律行事鈔資持記'
            break
    tmp = np + '.tmp'
    io.open(tmp, 'w', encoding='utf-8').write(json.dumps(nav, ensure_ascii=False, indent=1) + '\n')
    os.replace(tmp, np)

    import build_search_index as BSI
    BSI.build(site=SITE, only=['hebian'], quiet=True)

    print(json.dumps(stats, ensure_ascii=False))
    return stats


if __name__ == '__main__':
    main()
