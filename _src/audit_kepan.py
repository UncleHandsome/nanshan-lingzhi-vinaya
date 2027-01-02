# -*- coding: utf-8 -*-
"""科判資料建置期稽核（唯讀，不寫任何檔案）。

把科判頁「資料層」的不變量固定成可重跑的檢查，避免只靠肉眼看頁面：

  1. 對位單調  同 (stem, block) 內 (ord, off) 必須遞增；科判不可倒退到前文，
                否則會插在別科或母科枚舉句中間（例：〈此篇大門有…〉句內）。
  2. 子科數    底本標示 (N) 與樹上實際子科數不符者列出（顯示層以 kp-count-warn 標示，
                不改底本數字；如文、經論出處如(五百)不計）。
  3. (第X) 節次 候選＝自身序號／沿「初」子鏈上溯第一個非初祖先的序號／父科 (第X)。
                不在候選內者為疑誤，須人工核對經文後才可列入 ORD_REF_REVIEWED。
  4. 序數切分  列出因兄弟序證據而改短切者（如 二十八法→二＋十八法），供人工核對。
  5. 未錨定對位 三鈔 align 不得有 anchored=False（回覆未套用者會落在舊 DP 位置）。

用法：
  python -X utf8 _src/audit_kepan.py            # 報告
  python -X utf8 _src/audit_kepan.py --strict   # 第 1、3、5 項有錯即 exit 1（build_all 用）
"""
import argparse
import io
import json
import os
import sys

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import site_kepan as SK  # noqa: E402

BOOKS = ('nicao', 'yichao', 'xingshichao', 'yeshu', 'jieshu')
ALIGN_BOOKS = ('nicao', 'yichao', 'xingshichao')

# 已人工核對經文、(第X) 與結構序號不同但屬底本節次標註者（不得隨意增加）
ORD_REF_REVIEWED = {
    ('nicao', 'n33/1/1/2/1/0/1/0/1/1/2'):
        '三下品(第二)：承父科「初合明三品(第二)」之節次，屬第二節',
    ('nicao', 'n33/1/1/2/1/1/1/1/1'):
        '二一人法(第三)：尼鈔正文作「第三一人法者」，與兄弟「初小眾懺(第二)」連讀',
}

# 義鈔回覆已全部補套後，仍因與前後已錨定科序矛盾而退回舊 DP 位置的 35 列。
# 這些列的回覆段號與鄰科衝突（多為模型把段號答成前一／後一段），需人工核文後再定，
# 不可在 build 時自動搬動；新增未錨定列不在此清單，會被第 5 項擋下。
LEGACY_UNANCHORED = {
    'kp-yichao-1379', 'kp-yichao-1404', 'kp-yichao-1405', 'kp-yichao-1406',
    'kp-yichao-1428', 'kp-yichao-1429', 'kp-yichao-1430', 'kp-yichao-1431',
    'kp-yichao-1432', 'kp-yichao-1437', 'kp-yichao-1438', 'kp-yichao-1439',
    'kp-yichao-1459', 'kp-yichao-1460', 'kp-yichao-1461', 'kp-yichao-1516',
    'kp-yichao-1517', 'kp-yichao-1518', 'kp-yichao-1519', 'kp-yichao-1530',
    'kp-yichao-1531', 'kp-yichao-1532', 'kp-yichao-1611', 'kp-yichao-1612',
    'kp-yichao-1744', 'kp-yichao-1745', 'kp-yichao-1746', 'kp-yichao-1747',
    'kp-yichao-1748', 'kp-yichao-1985', 'kp-yichao-2029', 'kp-yichao-2030',
    'kp-yichao-2031', 'kp-yichao-2032', 'kp-yichao-2033',
}

# 既有對位倒退（前科 ord 大於後科，差 1–3 個 pair）：四筆皆為舊對位遺留、非本輪引入，
# 已列入待人工核文清單；不擋 build，但新出現的倒退一律 fail。
LEGACY_INVERSIONS = {
    ('yichao', 'kp-yichao-1210', 'kp-yichao-1211'),
    ('yichao', 'kp-yichao-2028', 'kp-yichao-2034'),
    ('xingshichao', 'kp-xingshichao-42', 'kp-xingshichao-43'),
    ('xingshichao', 'kp-xingshichao-4454', 'kp-xingshichao-4455'),
}


def load(book):
    d = json.load(io.open(os.path.join(B, '定稿', book + '_kepan.json'), encoding='utf-8'))
    SK.apply_display_corriges(book, d['roots'])
    return d


def walk_pairs(roots, is_paren_cue):
    """前序走訪，回傳 (path, node, chain) 序列；chain 為由根到父的 (序號, 是否初) 清單。"""
    out = []

    def walk(ns, path, chain):
        for i, n in enumerate(ns):
            p = '%s/%d' % (path, i)
            out.append((p, n, chain))
            pl = SK.parse_kp_label(n['t'], is_paren_cue=is_paren_cue)
            own = SK.cn_num_val(pl['num'].lstrip('○')) if pl['num'] else None
            walk(n['c'], p, chain + [(own, own == 1, pl.get('ord_ref'))])

    for r in roots:
        pl = SK.parse_kp_label(r['t'], is_paren_cue=is_paren_cue)
        own = SK.cn_num_val(pl['num'].lstrip('○')) if pl['num'] else None
        out.append((r['id'], r, []))
        walk(r['c'], r['id'], [(own, own == 1, pl.get('ord_ref'))])
    return out


def audit_book(book, strict):
    errs, warns, infos = [], [], []
    is_paren_cue = (book == 'nicao')
    d = load(book)
    roots = d['roots']
    path2ord = SK.resolve_tree_ordinals(roots, is_paren_cue=is_paren_cue)

    # 1) 對位單調（先以 pair id 重算 ord：頁面重切段後舊 ord 會漂移）
    align_path = os.path.join(B, '定稿', book + '_kepan_align.json')
    if os.path.exists(align_path):
        rows = json.load(io.open(align_path, encoding='utf-8'))
        ydir = os.path.join(B, 'docs', SK.BOOKS[book].get('dir', book))
        drift, miss = SK.normalize_row_ord(ydir, rows)
        if drift:
            infos.append('ord 依 pair id 校正 %d 列（align 檔內 ord 已漂移，build 時會自動校正）' % drift)
        for aid in miss:
            errs.append('對位 id 不在頁面 pair 序列：%s' % aid)
        prev, bad = {}, []
        for r in rows:
            if not r.get('anchored'):
                if r['t'].rstrip().endswith('○'):
                    continue  # 懸科／科分目錄列：依設計不嵌正文（xingshichao 全數、yichao 卷首清單）
                if r['_aid'] in LEGACY_UNANCHORED:
                    warns.append('遺留未錨定（待人工核文）：%s %s' % (r['_aid'], r['t']))
                    continue
                errs.append('未錨定對位：%s %s（warn=%s）' % (r['_aid'], r['t'], r.get('warn')))
            if '/' not in r['path']:
                continue
            k = (r['stem'], r['block'])
            cur = (r['ord'], r.get('off', 0))
            if k in prev and cur < prev[k][0]:
                bad.append((prev[k][1], r['_aid'], r['t'], r['stem'], cur, prev[k][0], prev[k][1]))
            prev[k] = (cur, r['_aid'])
        for p_aid, aid, t, stem, cur, pcur, _ in bad:
            if (book, p_aid, aid) in LEGACY_INVERSIONS:
                warns.append('遺留對位倒退（待人工核文）：%s -> %s' % (p_aid, aid))
                continue
            errs.append('對位倒退：%s %s %s ord=%d+%d 倒退到 %s ord=%d+%d'
                        % (aid, t, stem, cur[0], cur[1], p_aid, pcur[0], pcur[1]))
        # 段內嵌科（off>0）不得落在「母科枚舉句」：同段若無句末標點界，退回後即為句首
        for r in rows:
            if r.get('off', 0) > 0:
                infos.append('段內嵌科 off>0：%s %s %s ord=%d off=%d id=%s'
                             % (r['_aid'], r['t'], r['stem'], r['ord'], r['off'], r.get('id')))

    # 2)(3)(4) 樹層檢查
    seq = walk_pairs(roots, is_paren_cue)
    for p, n, chain in seq:
        pl = SK.parse_kp_label(n['t'], is_paren_cue=is_paren_cue, expect=path2ord.get(p))
        own = SK.cn_num_val(pl['num'].lstrip('○')) if pl['num'] else None
        # 2) 子科數
        if pl['count'] is not None and not pl['ruwen'] and len(n['c']) != pl['count']:
            warns.append('子科數不符：%s %s 底本標 %d 科、實有 %d 科'
                         % (p, n['t'], pl['count'], len(n['c'])))
        # 3) (第X) 節次
        if pl['ord_ref']:
            x = SK.cn_num_val(pl['ord_ref'])
            cands = set()
            if own:
                cands.add(own)
            if own == 1:
                for o, is_chu, parent_ref in reversed(chain):
                    if o:
                        cands.add(o)
                    if parent_ref:
                        cands.add(SK.cn_num_val(parent_ref))
                    if o and o != 1:
                        break
            if x not in cands:
                if (book, p) in ORD_REF_REVIEWED:
                    infos.append('(第%s) 已覆核：%s %s — %s'
                                 % (pl['ord_ref'], p, n['t'], ORD_REF_REVIEWED[(book, p)]))
                else:
                    errs.append('(第%s) 疑誤：%s %s（自身序=%s，父鏈候選=%s）'
                                % (pl['ord_ref'], p, n['t'], own, sorted(c for c in cands if c)))
        # 4) 序數短切
        plain = SK.parse_kp_label(n['t'], is_paren_cue=is_paren_cue)
        if (plain['num'], plain['title']) != (pl['num'], pl['title']):
            infos.append('序數依兄弟序改切：%s %s → %s＋%s'
                         % (p, n['t'], pl['num'], pl['title']))

    return errs, warns, infos


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--strict', action='store_true')
    ap.add_argument('--book', default='', choices=('',) + BOOKS)
    a = ap.parse_args()
    total_e = 0
    for book in ([a.book] if a.book else BOOKS):
        errs, warns, infos = audit_book(book, a.strict)
        total_e += len(errs)
        print('=== %s：errors=%d warns=%d infos=%d ===' % (book, len(errs), len(warns), len(infos)))
        for e in errs[:20]:
            print('  ERROR:', e)
        for w in warns[:12]:
            print('  WARN :', w)
        if len(warns) > 12:
            print('  ... 其餘 %d 筆子科數警告略' % (len(warns) - 12))
        if a.strict:
            for i in infos[:0]:
                print('  INFO :', i)
        else:
            for i in infos[:30]:
                print('  INFO :', i)
            if len(infos) > 30:
                print('  ... 其餘 %d 筆資訊略' % (len(infos) - 30))
    if a.strict and total_e:
        sys.exit('科判資料稽核失敗：errors=%d' % total_e)
    print('科判資料稽核通過：errors=%d' % total_e)


if __name__ == '__main__':
    main()
