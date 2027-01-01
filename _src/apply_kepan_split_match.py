# -*- coding: utf-8 -*-
"""驗收並套用三鈔「科判配對＋雙欄同步拆段」四欄制回覆。

依 _src/三鈔科判人工配對規劃_20270101.md §7B 實作 11 項硬驗收：
  1. 格式檢查（代號 | P段號 | 原文起首片語 | 白話起首片語）
  2. ID 完整性（與 manifest.json 完全一致，零缺漏／重複／自創）
  3. 段號合法性與 src_sha1 / tr_sha1 雜湊核對
  4. 原文起首片語唯一定位（含 display_source 同步切點，不劈開《》「」英文數字）
  5. 白話起首片語唯一定位（HEAD / NO_SPLIT / 唯一命中且兩半非空），硬驗收切點落在句首（不得以標點／收尾括號起新段、不得劈在句中）
  6. 同段切刀排序去重；阻擋語序倒退（src_off 增但 tr_off 退）
  7. 全篇單調檢查（排除 overrides.json 的 post_clamp 例外）
  8. 列級不變量：join(segments.source) == row.source, join(translation) == row.translation
  9. xingshichao 同步重映射 pairs_v2_index.json 與 seg_groups.json（驗證記文零遺失零重複）
 10. 備份至專案內批次備份夾＋原子寫入
 11. 重寫 定稿/<book>_kepan_align.json 並建立 .lock（全書覆蓋時）

用法：
  python -X utf8 _src/apply_kepan_split_match.py --book yichao --reply-dir ... --manifest .../manifest.json
  python -X utf8 _src/apply_kepan_split_match.py --book yichao --reply-dir ... --manifest .../manifest.json --apply
"""
import argparse
import collections
import datetime
import hashlib
import io
import json
import os
import re
import shutil
import sys
import time

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import site_kepan as SK  # noqa: E402

LINE_RE = re.compile(r'^(\S+)\s*\|\s*P(\d+)\s*\|\s*([^|]+?)\s*\|\s*(.+?)\s*$')
QUOTE_PAIRS = [('《', '》'), ('「', '」'), ('『', '』'), ('〔', '〕'), ('（', '）')]


def sha1(s):
    return hashlib.sha1((s or '').encode('utf-8')).hexdigest()


def han_only(s):
    return re.sub(r'[^\u4e00-\u9fff]', '', s or '')


def norm_var(s):
    for orig, norm in SK.VARIANTS.items():
        if orig in s:
            s = s.replace(orig, norm)
    return s


def atomic_write(path, content):
    tmp = path + '.tmp'
    for i in range(6):
        try:
            with io.open(tmp, 'w', encoding='utf-8', newline='\n') as f:
                f.write(content)
            os.replace(tmp, path)
            return
        except OSError:
            if i == 5:
                raise
            time.sleep(0.4 * (i + 1))


def in_open_quote(text, pos):
    for op, cl in QUOTE_PAIRS:
        if text.rfind(op, 0, pos) > text.rfind(cl, 0, pos):
            return True
    return False


# 句首切點硬驗收（根源防護）：新段不得以標點／收尾括號起頭，切點前必須是句讀邊界。
# 對應 PROMPT_HEADER：「白話起首片語……必須從句首開始；冒號、分號之後的新句起點也算句首」。
# 若放寬此驗收，模型給出句中片語（如「；從四月十七日……」或「〕。……」）就會把
# 白話劈在句中／括號註記裡，產生「最初……前安居」滯留前段、「。〕。」等殘缺。
BAD_SEG_START = set('；。，、：！？〕）」』》】〉…—')
# 「，」「、」僅在原文亦於此句讀邊界切科時成立（新段必以漢字／前引號起頭，
# 由 BAD_SEG_START 把關），避免誤擋正文逗號處的合法科界。
OK_PREV_CHAR = set('，。！？；：、\n…—」』〕）》〉】')


def check_sentence_start(text, pos):
    """回傳切點不是句首的原因字串；合法則回 None。"""
    if pos <= 0:
        return None
    if text[pos] in BAD_SEG_START:
        return '新段以標點／收尾括號「%s」起頭' % text[pos]
    if text[pos - 1] not in OK_PREV_CHAR:
        return '切點不在句界（前「%s」後「%s」）' % (text[pos - 1], text[pos])
    return None


def find_unique_offset(text, phrase):
    """三段式唯一定位：精確 → 忽略空白標點 → 異體字正規化。回傳 (off|None, status)。"""
    ph = (phrase or '').strip()
    if not ph:
        return None, 'empty'
    ms = [m.start() for m in re.finditer(re.escape(ph), text)]
    if len(ms) == 1:
        return ms[0], 'exact'
    if len(ms) > 1:
        return None, 'ambiguous(%d)' % len(ms)
    # 忽略空白與標點比對漢字序列
    p_han = han_only(ph)
    if len(p_han) < 2:
        return None, 'not-found'
    t_chars, t_idx = [], []
    for i, ch in enumerate(text):
        if '\u4e00' <= ch <= '\u9fff':
            t_chars.append(ch)
            t_idx.append(i)
    t_han = ''.join(t_chars)
    ms2 = [m.start() for m in re.finditer(re.escape(p_han), t_han)]
    if len(ms2) == 1:
        return t_idx[ms2[0]], 'han-exact'
    if len(ms2) > 1:
        return None, 'ambiguous-han(%d)' % len(ms2)
    # 異體字正規化比對
    pn = norm_var(p_han)
    tn = norm_var(t_han)
    ms3 = [m.start() for m in re.finditer(re.escape(pn), tn)]
    if len(ms3) == 1:
        return t_idx[ms3[0]], 'variant-exact'
    if len(ms3) > 1:
        return None, 'ambiguous-var(%d)' % len(ms3)
    return None, 'not-found'


def map_source_to_display_offset(src, dsp, src_off):
    """依漢字序同步把 source 切點對應到 display_source（保留標點與底本原字）。"""
    if src_off <= 0:
        return 0
    if src == dsp:
        return src_off
    # 計算 source[:src_off] 之前有幾個漢字
    k = len(re.findall(r'[\u4e00-\u9fff]', src[:src_off]))
    if k == 0:
        return 0
    cnt = 0
    for i, ch in enumerate(dsp):
        if '\u4e00' <= ch <= '\u9fff':
            if cnt == k:
                # 往前吸附緊接的前引號（若切點前是句號，不跨過句號）
                j = i
                while j > 0 and dsp[j - 1] in '《「『〔（':
                    j -= 1
                return j
            cnt += 1
    return None


def parse_replies(reply_dir):
    """解析回覆資料夾內全部 .txt 檔。"""
    parsed = {}
    errors = []
    files = sorted(fn for fn in os.listdir(reply_dir) if fn.endswith('.txt'))
    if not files:
        return parsed, ['回覆資料夾內無 .txt 檔：%s' % reply_dir]
    for fn in files:
        in_fence = False
        with io.open(os.path.join(reply_dir, fn), encoding='utf-8') as f:
            for ln, raw in enumerate(f, 1):
                s = raw.strip()
                if s.startswith('```'):
                    in_fence = not in_fence
                    continue
                if not s:
                    continue
                if s.startswith('#'):
                    # 模型回報的「材料問題」備註行（僅供人工覆核，不參與解析）
                    continue
                m = LINE_RE.match(s)
                if not m:
                    errors.append('%s:%d 格式錯誤：%s' % (fn, ln, s[:80]))
                    continue
                aid, ord_s, src_ph, tr_ph = m.groups()
                if aid in parsed:
                    errors.append('%s:%d 重複代號 %s' % (fn, ln, aid))
                    continue
                parsed[aid] = {
                    'file': fn, 'line': ln, 'ord': int(ord_s),
                    'src_ph': src_ph.strip(), 'tr_ph': tr_ph.strip(),
                }
    return parsed, errors


def remap_hebian_files(p2_path, sg_path, split_maps):
    """依 split_maps: {(row_key, old_1based_seg): [new_1based_segs...]} 原子重映射合編兩支對位檔。"""
    p2 = json.load(io.open(p2_path, encoding='utf-8'))
    sg = json.load(io.open(sg_path, encoding='utf-8'))

    def expand_token(tok):
        if '-' not in tok:
            return [tok]
        k, s = tok.rsplit('-', 1)
        if not s.isdigit():
            return [tok]
        si = int(s)
        if (k, si) in split_maps:
            return ['%s-%d' % (k, ns) for ns in split_maps[(k, si)]]
        # 平移判斷
        shift = sum(len(ns) - 1 for (rk, old_i), ns in split_maps.items() if rk == k and old_i < si)
        return ['%s-%d' % (k, si + shift)] if shift else [tok]

    # 計算原本所有記文 key（驗證零遺失零重複）
    def collect_ji(p2_obj):
        cnt = collections.Counter()
        for us in p2_obj['units'].values():
            for u in us:
                for jk in u.get('ji', []):
                    cnt[str(jk)] += 1
        return cnt

    ji_before = collect_ji(p2)

    # 1. units[].chao 原地展開／平移
    for ch, us in p2['units'].items():
        for u in us:
            new_chao = []
            for tok in u.get('chao', []):
                new_chao.extend(expand_token(str(tok)))
            u['chao'] = new_chao

    # 2. chao2ji：被拆段留在第一新段（避免重複複製記文）
    new_c2j = {}
    for ck, jlist in p2['chao2ji'].items():
        ex = expand_token(ck)
        target = ex[0]
        if target in new_c2j:
            # 理論不應撞鍵；若撞鍵則去重併入
            seen = set(new_c2j[target])
            for x in jlist:
                if x not in seen:
                    new_c2j[target].append(x)
                    seen.add(x)
        else:
            new_c2j[target] = list(jlist)
    p2['chao2ji'] = new_c2j

    # 3. ji2chao 同步展開／平移
    new_j2c = {}
    for jk, clist in p2['ji2chao'].items():
        out = []
        seen = set()
        for c in clist:
            for nc in expand_token(str(c)):
                if nc not in seen:
                    out.append(nc)
                    seen.add(nc)
        new_j2c[jk] = out
    p2['ji2chao'] = new_j2c

    ji_after = collect_ji(p2)
    if ji_before != ji_after:
        diff_miss = list((ji_before - ji_after).items())[:10]
        diff_dup = list((ji_after - ji_before).items())[:10]
        return None, None, ['合編 pairs_v2_index 重映射後記文集合變動！遺失=%s 重複=%s' % (diff_miss, diff_dup)], []

    # 4. seg_groups.json 平移
    sg_warns = []
    affected_keys = {rk for rk, _ in split_maps}
    for k in affected_keys:
        if k not in sg:
            continue
        entry = sg[k]
        old_segs = entry.get('segs', 0)
        extra = sum(len(ns) - 1 for (rk, _oi), ns in split_maps.items() if rk == k)
        entry['segs'] = old_segs + extra
        new_groups = {}
        for gk, jlist in entry.get('groups', {}).items():
            if not gk.isdigit():
                new_groups[gk] = jlist
                continue
            gi = int(gk)
            ex = expand_token('%s-%d' % (k, gi))
            new_gi = ex[0].rsplit('-', 1)[1]
            new_groups[new_gi] = jlist
            if len(ex) > 1:
                sg_warns.append('seg_groups[%s] 原段 %d 拆為 %s，記文暫掛首段 %s（建議人工複核）'
                                % (k, gi, ex, new_gi))
        entry['groups'] = new_groups
    return p2, sg, [], sg_warns


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--book', required=True, choices=('yichao', 'nicao', 'xingshichao'))
    ap.add_argument('--reply-dir', required=True)
    ap.add_argument('--manifest', required=True)
    ap.add_argument('--apply', action='store_true')
    a = ap.parse_args()

    mf = json.load(io.open(a.manifest, encoding='utf-8'))
    if mf.get('book') != a.book:
        sys.exit('ERROR: manifest book=%s 與 --book=%s 不符' % (mf.get('book'), a.book))

    parsed, errors = parse_replies(a.reply_dir)
    warnings = []

    jsonl_path = os.path.join(B, '定稿', a.book + '.jsonl')
    align_path = os.path.join(B, '定稿', a.book + '_kepan_align.json')
    ov_path = os.path.join(B, '定稿', a.book + '_kepan_overrides.json')
    overrides = json.load(io.open(ov_path, encoding='utf-8')) if os.path.exists(ov_path) else {}
    post_clamp_paths = {k for k, v in overrides.items() if v.get('post_clamp')}

    rows = [json.loads(l) for l in io.open(jsonl_path, encoding='utf-8') if l.strip()]
    rows_by_key = {str(r['key']): r for r in rows}
    align_rows = json.load(io.open(align_path, encoding='utf-8'))
    align_by_aid = {r['_aid']: r for r in align_rows}

    # 2. ID 完整性檢查
    expected_aids = {}
    aid_to_batch = {}
    for b in mf['batches']:
        for aid in b['aids']:
            expected_aids[aid] = b['stem']
            aid_to_batch[aid] = b
    missing = sorted(set(expected_aids) - set(parsed))
    extra = sorted(set(parsed) - set(expected_aids))
    if missing:
        errors.append('缺漏 %d 個代號：%s' % (len(missing), missing[:10]))
    if extra:
        errors.append('多出 %d 個未知代號：%s' % (len(extra), extra[:10]))

    # 3–5. 逐代號定位與雜湊驗證
    resolved = {}  # aid -> dict
    cuts_by_seg = collections.defaultdict(list)  # (row_key, seg_idx) -> [(src_off, dsp_off, tr_off, aid)]

    for aid, rep in parsed.items():
        if aid not in aid_to_batch:
            continue
        b = aid_to_batch[aid]
        pair_map = {p['ord']: p for p in b['pairs']}
        pinfo = pair_map.get(rep['ord'])
        if pinfo is None:
            errors.append('%s:%d 段號 P%04d 不屬於 %s 合法範圍' % (rep['file'], rep['line'], rep['ord'], b['file']))
            continue
        rk, si = pinfo['row_key'], pinfo['seg_idx']
        row = rows_by_key.get(rk)
        if row is None:
            errors.append('%s 找不到定稿 key=%s' % (aid, rk))
            continue
        if si == 0:
            src, dsp, tr = row.get('source') or '', row.get('display_source') or (row.get('source') or ''), row.get('translation') or ''
        else:
            segs = row.get('segments') or []
            if si > len(segs):
                errors.append('%s seg_idx=%d 越界（key=%s 共 %d 段）' % (aid, si, rk, len(segs)))
                continue
            s = segs[si - 1]
            src, dsp, tr = s.get('source') or '', s.get('display_source') or (s.get('source') or ''), s.get('translation') or ''
        if sha1(src) != pinfo['src_sha1'] or sha1(tr) != pinfo['tr_sha1']:
            errors.append('%s 定稿內容雜湊已變動（key=%s seg=%d），請重產材料' % (aid, rk, si))
            continue
        if rep['src_ph'].upper() == 'HEAD':
            if rep['tr_ph'].upper() != 'HEAD':
                errors.append('%s 原文填 HEAD 時，白話欄亦必須填 HEAD（實際：%s）' % (aid, rep['tr_ph']))
                continue
            resolved[aid] = {'stem': b['stem'], 'ord': rep['ord'], 'row_key': rk, 'seg_idx': si,
                             'src_off': 0, 'tr_off': 0, 'no_split': False, 'html_id': pinfo['html_id']}
            continue
        s_off, s_st = find_unique_offset(src, rep['src_ph'])
        if s_off is None:
            errors.append('%s 原文片語定位失敗（%s）：「%s」 @ key=%s seg=%d' % (aid, s_st, rep['src_ph'], rk, si))
            continue
        if in_open_quote(src, s_off):
            errors.append('%s 原文切點落在引號／書名號內（off=%d）：「%s」' % (aid, s_off, rep['src_ph']))
            continue
        if rep['tr_ph'].upper() == 'NO_SPLIT':
            warnings.append('%s 標記 NO_SPLIT，將維持段內嵌科（off=%d）' % (aid, s_off))
            resolved[aid] = {'stem': b['stem'], 'ord': rep['ord'], 'row_key': rk, 'seg_idx': si,
                             'src_off': s_off, 'tr_off': None, 'no_split': True, 'html_id': pinfo['html_id']}
            continue
        if s_off == 0:
            resolved[aid] = {'stem': b['stem'], 'ord': rep['ord'], 'row_key': rk, 'seg_idx': si,
                             'src_off': 0, 'tr_off': 0, 'no_split': False, 'html_id': pinfo['html_id']}
            continue
        d_off = map_source_to_display_offset(src, dsp, s_off)
        if d_off is None:
            # 底本原註在 source／display_source 間移位（如 key=757 的〔準此…〕），
            # 漢字序 totals 不同致純計數對位失敗；改以原文起首片語的漢字序列在
            # display_source 唯一對位，仍須唯一命中，絕不猜測切點。
            d_off, d_st = find_unique_offset(dsp, han_only(rep['src_ph']))
            if d_off is None:
                errors.append('%s display_source 同步切點失敗（key=%s seg=%d src_off=%d，片語對位：%s）'
                              % (aid, rk, si, s_off, d_st))
                continue
            warnings.append('%s 原註在 source／display_source 錯位，改以片語唯一對位 display_source（off=%d）'
                            % (aid, d_off))
        t_off, t_st = find_unique_offset(tr, rep['tr_ph'])
        if t_off is None:
            errors.append('%s 白話片語定位失敗（%s）：「%s」 @ key=%s seg=%d' % (aid, t_st, rep['tr_ph'], rk, si))
            continue
        if t_off == 0 or t_off >= len(tr):
            errors.append('%s 白話切點會產生空段（tr_off=%d/%d）' % (aid, t_off, len(tr)))
            continue
        bad_cut = check_sentence_start(tr, t_off)
        if bad_cut:
            errors.append('%s 白話切點非句首（%s，tr_off=%d）：「%s」；上下文「%s｜%s」'
                          % (aid, bad_cut, t_off, rep['tr_ph'],
                             tr[max(0, t_off - 12):t_off], tr[t_off:t_off + 12]))
            continue
        if len(han_only(src[:s_off])) < 2 or len(han_only(src[s_off:])) < 2:
            warnings.append('%s 原文切開後某半少於 2 漢字（off=%d）' % (aid, s_off))
        if len(han_only(tr[:t_off])) < 2 or len(han_only(tr[t_off:])) < 2:
            warnings.append('%s 白話切開後某半少於 2 漢字（tr_off=%d）' % (aid, t_off))
        resolved[aid] = {'stem': b['stem'], 'ord': rep['ord'], 'row_key': rk, 'seg_idx': si,
                         'src_off': s_off, 'tr_off': t_off, 'no_split': False, 'html_id': pinfo['html_id']}
        cuts_by_seg[(rk, si)].append((s_off, d_off, t_off, aid))

    # 6. 同段切刀排序去重＋阻擋語序倒退
    dedup_cuts = {}
    for key, clist in cuts_by_seg.items():
        # 同 src_off 必須對應同 tr_off
        by_s = {}
        ok = True
        for s_off, d_off, t_off, aid in sorted(clist):
            if s_off in by_s and by_s[s_off][1] != t_off:
                errors.append('同段 %s 同原文切點 off=%d 卻有不同白話切點（%d vs %d，%s）'
                              % (key, s_off, by_s[s_off][1], t_off, aid))
                ok = False
                break
            by_s[s_off] = (d_off, t_off)
        if not ok:
            continue
        s_sorted = sorted(by_s)
        t_seq = [by_s[s][1] for s in s_sorted]
        if any(t_seq[i] >= t_seq[i + 1] for i in range(len(t_seq) - 1)):
            errors.append('同段 %s 出現白話切點語序倒退或重疊：src=%s tr=%s' % (key, s_sorted, t_seq))
            continue
        dedup_cuts[key] = [(s, by_s[s][0], by_s[s][1]) for s in s_sorted]

    # 7. 全篇單調檢查（排除 post_clamp 例外）
    prev_by_stem = {}
    for ar in align_rows:
        aid = ar['_aid']
        if aid not in resolved or ar['path'] in post_clamp_paths:
            continue
        if '/' not in ar['path']:
            # root 科（kepan.json 的獨立樹根，align_rows 排在末尾）不屬主樹序列，
            # 其 ord 由回覆直接給定，不參與主樹單調檢查（否則會被誤判倒退）
            continue
        res = resolved[aid]
        cur = (res['ord'], res['src_off'])
        prev = prev_by_stem.get(res['stem'])
        if prev is not None and cur < prev[0]:
            errors.append('非單調倒退：%s (%s ord=%d+%d) 退到 %s (ord=%d+%d) 之前'
                          % (aid, res['stem'], cur[0], cur[1], prev[1], prev[0][0], prev[0][1]))
        prev_by_stem[res['stem']] = (cur, aid)

    total_new_segs = sum(len(v) for v in dedup_cuts.values())
    print('=== %s 驗收統計 ===' % a.book)
    print('  代號：%d / %d；擬拆段數：%d 處（新增 +%d 段）；warnings=%d；errors=%d'
          % (len(resolved), len(expected_aids), len(dedup_cuts), total_new_segs, len(warnings), len(errors)))
    for w in warnings[:20]:
        print('  WARN:', w)
    if len(warnings) > 20:
        print('  ... 其餘 %d 筆 warnings 略' % (len(warnings) - 20))
    for e in errors[:30]:
        print('  ERROR:', e, file=sys.stderr)
    if len(errors) > 30:
        print('  ... 其餘 %d 筆 errors 略' % (len(errors) - 30), file=sys.stderr)
    if errors:
        sys.exit(1)

    # 8. 試算拆後新 jsonl 並檢查列級不變量
    split_maps = {}  # (row_key, old_1based_seg) -> [new_1based_segs...]
    seg_sub_offset = {}  # (row_key, old_seg_idx, src_off) -> new_1based_seg_idx
    for row in rows:
        rk = str(row['key'])
        raw_segs = row.get('segments')
        had_segs = bool(raw_segs)
        if not had_segs:
            if (rk, 0) not in dedup_cuts:
                continue
            segs = [{'label': row.get('label', ''), 'source': row.get('source', ''),
                     'display_source': row.get('display_source', row.get('source', '')),
                     'translation': row.get('translation', '')}]
            key_prefix = 0
        else:
            if not any((rk, si) in dedup_cuts for si in range(1, len(raw_segs) + 1)):
                continue
            segs = raw_segs
            key_prefix = 1
        new_segs = []
        for idx0, s in enumerate(segs):
            old_si = 0 if key_prefix == 0 else (idx0 + 1)
            cuts = dedup_cuts.get((rk, old_si))
            new_start = len(new_segs) + 1
            if not cuts:
                new_segs.append(s)
                seg_sub_offset[(rk, old_si, 0)] = new_start
            else:
                src, dsp, tr = s.get('source', ''), s.get('display_source', s.get('source', '')), s.get('translation', '')
                pts = [(0, 0, 0)] + cuts + [(len(src), len(dsp), len(tr))]
                for ci in range(len(pts) - 1):
                    s0, d0, t0 = pts[ci]
                    s1, d1, t1 = pts[ci + 1]
                    new_segs.append({
                        'label': s.get('label', row.get('label', '')),
                        'source': src[s0:s1],
                        'display_source': dsp[d0:d1],
                        'translation': tr[t0:t1],
                    })
                    seg_sub_offset[(rk, old_si, s0)] = new_start + ci
                if key_prefix == 1:
                    split_maps[(rk, old_si)] = list(range(new_start, new_start + len(cuts) + 1))
        # 列級不變量核對：切割前後拼接一致（原寫死對 row['source'] 比對，
        # 但 nicao 69 列／yichao 2 列／xingshichao 1 列的 segments.source 為無標點
        # 漢字序列、row.source 帶標點，須以切割前的 segments 拼接為基準）
        old_src = ''.join(s.get('source', '') for s in segs)
        old_tr = ''.join(s.get('translation', '') for s in segs)
        if ''.join(x['source'] for x in new_segs) != old_src:
            sys.exit('ERROR: key=%s 拆段後 source 拼接不一致！' % rk)
        if ''.join(x['translation'] for x in new_segs) != old_tr:
            sys.exit('ERROR: key=%s 拆段後 translation 拼接不一致！' % rk)
        row['segments'] = new_segs

    # 9. 行事鈔合編重映射試算
    p2_new = sg_new = None
    p2_path = os.path.join(B, '定稿', '對位結果_20261125', 'pairs_v2_index.json')
    sg_path = os.path.join(B, '定稿', '對位結果_20261125', 'seg_groups.json')
    if a.book == 'xingshichao' and split_maps:
        p2_new, sg_new, hb_errs, hb_warns = remap_hebian_files(p2_path, sg_path, split_maps)
        for hw in hb_warns[:10]:
            print('  HB-WARN:', hw)
        if hb_errs:
            for he in hb_errs:
                print('  ERROR:', he, file=sys.stderr)
            sys.exit(1)

    if not a.apply:
        print('dry-run 通過（0 errors）。若套用：')
        print('  1) validate_site.py 的 EXPECT_PAIRS／EXPECT_SEARCH 需 +%d（27745 -> %d，單書增量）'
              % (total_new_segs, 27745 + total_new_segs))
        print('  2) 加 --apply 寫回後，請執行 python -X utf8 _src/build_all.py --site-only 重建，再核對新 HTML id')
        return

    # 10. 備份＋原子寫入
    ts = datetime.datetime.now().strftime('%Y%m%d_%H%M%S')
    bak_dir = os.path.join(B, '科判拆段備份_%s_%s' % (a.book, ts))
    os.makedirs(bak_dir, exist_ok=True)
    shutil.copy2(jsonl_path, os.path.join(bak_dir, a.book + '.jsonl'))
    shutil.copy2(align_path, os.path.join(bak_dir, a.book + '_kepan_align.json'))
    if a.book == 'xingshichao' and split_maps:
        shutil.copy2(p2_path, os.path.join(bak_dir, 'pairs_v2_index.json'))
        shutil.copy2(sg_path, os.path.join(bak_dir, 'seg_groups.json'))

    atomic_write(jsonl_path, '\n'.join(json.dumps(r, ensure_ascii=False) for r in rows) + '\n')
    if a.book == 'xingshichao' and split_maps and p2_new is not None:
        atomic_write(p2_path, json.dumps(p2_new, ensure_ascii=False) + '\n')
        atomic_write(sg_path, json.dumps(sg_new, ensure_ascii=False, indent=1) + '\n')

    # 11. 更新 align.json（新拆段 off 歸 0；重建後請以實際 HTML 核對/回填最新 ord/id）
    # 計算每篇內既有段因拆段產生的 ord 順移（同 stem 下 ord 按原序累加新增段數）
    stem_shift_pts = collections.defaultdict(collections.Counter)
    for (rk, old_si), cuts in dedup_cuts.items():
        # 找出對應 stem 與 ord
        for b in mf['batches']:
            for p in b['pairs']:
                if not p['overlap'] and p['row_key'] == rk and p['seg_idx'] == old_si:
                    stem_shift_pts[b['stem']][p['ord']] = len(cuts)
                    break

    for ar in align_rows:
        aid = ar['_aid']
        if aid not in resolved:
            continue
        res = resolved[aid]
        st, o0 = res['stem'], res['ord']
        shift = sum(add for k_ord, add in stem_shift_pts[st].items() if k_ord < o0)
        if res['no_split']:
            ar['stem'], ar['ord'], ar['off'] = st, o0 + shift, res['src_off']
            ar['warn'] = 'manual-nosplit'
        elif res['src_off'] == 0:
            ar['stem'], ar['ord'], ar['off'] = st, o0 + shift, 0
            ar['warn'] = 'manual'
        else:
            # 落在剛切出的第 sub 段首
            cuts = dedup_cuts[(res['row_key'], res['seg_idx'])]
            sub_idx = 1 + next(i for i, c in enumerate(cuts) if c[0] == res['src_off'])
            ar['stem'], ar['ord'], ar['off'] = st, o0 + shift + sub_idx, 0
            ar['warn'] = 'manual'
        ar['id'] = res['html_id']
        ar['anchored'] = True

    atomic_write(align_path, json.dumps(align_rows, ensure_ascii=False, indent=1) + '\n')
    # 一律建立人工鎖定檔（不限 full_book）：subset（每篇一檔）套用同樣會把
    # 回覆驗證過的 stem／ord 以 warn=manual 寫進 align，若不鎖定，下次
    # build_all --site-only 的 DP 重跑會整檔覆蓋、吃掉全部人工對位
    # （2027-01-02 nicao p022 即因此被蓋，靠重放套用才復原）。
    # 需重跑 DP 時刪除本 lock 或對 align 腳本加 --force。
    lock_path = os.path.join(B, '定稿', a.book + '_kepan_align.lock')
    lock_obj = {
        'book': a.book,
        'mode': 'manual',
        'date': datetime.date.today().isoformat(),
        'total': len(align_rows),
        'added_segments': total_new_segs,
        'sha1': sha1(io.open(align_path, encoding='utf-8').read()),
    }
    if not mf.get('full_book'):
        lock_obj['scope'] = 'subset:' + ','.join(sorted({b['stem'] for b in mf['batches']}))
    atomic_write(lock_path, json.dumps(lock_obj, ensure_ascii=False, indent=1) + '\n')
    print('已建立鎖定檔：%s' % os.path.relpath(lock_path, B))

    print('套用完成！備份於 %s；請重建網站（build_all.py --site-only）並更新 validate_site.py 的 EXPECT_PAIRS／EXPECT_SEARCH（+%d）。'
          % (os.path.relpath(bak_dir, B), total_new_segs))


if __name__ == '__main__':
    main()
