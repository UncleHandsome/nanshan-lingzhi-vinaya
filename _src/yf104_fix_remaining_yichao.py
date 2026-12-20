# -*- coding: utf-8 -*-
"""義鈔收尾：補 CBETA diff 與 REVIEW 58/59 尚未落地的最後幾項（定稿根源修正）。"""
import io
import json
import os

B = r'C:\Users\lionc\OneDrive\桌面\XW\三大部'
P = os.path.join(B, '定稿', 'yichao.jsonl')


def apply_text(r, old, new, fields=('source', 'display_source', 'translation'), expect=None):
    """同時改列層與 segments；回傳實際替換欄位數。"""
    n = 0
    for fld in fields:
        v = r.get(fld) or ''
        if old in v:
            r[fld] = v.replace(old, new)
            n += 1
    for s in (r.get('segments') or []):
        for fld in fields:
            v = s.get(fld) or ''
            if old in v:
                s[fld] = v.replace(old, new)
                n += 1
    if expect is not None and n != expect:
        raise SystemExit('替換次數不符：%r → %r，期待 %d，實得 %d' % (old, new, expect, n))
    return n


def main():
    with io.open(P, encoding='utf-8') as f:
        rows = [json.loads(x) for x in f if x.strip()]
    idx = {r['key']: r for r in rows}

    # 1) 凡例：補校勘標記原則與異體字處理（REVIEW 58 §三.3、REVIEW 59 §三.3）
    old = '全書校勘體例：〔〕內為底本原有或校補字，白話中的（按：）為譯者按語。'
    new = ('全書校勘體例：〔〕內為底本原有或校補字，白話中的（按：）為譯者按語；'
           '鈔文所見〔＝○〕表示底本作前字、依他本校改為後字，若底本訛字已於白話按語說明，'
           '則鈔文仍保留底本字。底本異體字（如撿／檢、勿捨／勿舍、鍼／針）一仍其舊，不強行統一。')
    apply_text(idx['2'], old, new, fields=('translation',), expect=2)
    idx['2']['revised'] = True

    # 2) CBETA diff key 72：CBETA 於 p0779c20 校補「己」；定稿誤作「已」
    apply_text(idx['72'], '不說已作衣', '不說己作衣',
               fields=('source', 'display_source'), expect=4)
    apply_text(idx['72'],
               '為什麼不先說淨了再去作衣呢？這與鉢已作成的情形究竟有什麼差別，而開緣不同呢？',
               '為什麼不說是「己作衣」（自己作成的衣）呢？這與鉢已作成的情形究竟有什麼差別，而開緣不同呢？',
               fields=('translation',), expect=2)
    idx['72']['revised'] = True

    # 3) CBETA diff key 82：source 應保留底本組字式，顯示層才作可讀校改
    apply_text(idx['82'], '當日不割線絣', '當日不割綿[打-丁+迸]',
               fields=('source',), expect=2)
    idx['82']['revised'] = True

    # 4) 附錄〔自相〕與〔玄靈〕體例一致：補底本方括號校補人名按語
    apply_text(idx['187'],
               '大中三年五月三日，新羅國都城慧明寺沙門〔自相〕呈上此狀。',
               '大中三年五月三日，新羅國都城慧明寺沙門〔自相〕呈上此狀。'
               '（按：〔自相〕為底本以方括號校補之人名。）',
               fields=('translation',), expect=2)
    idx['187']['revised'] = True

    with io.open(P, 'w', encoding='utf-8') as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + '\n')
    print('已寫入 %s（%d 列）' % (P, len(rows)))
    for k in ('2', '72', '82', '187'):
        print('  %s revised=%s' % (k, idx[k]['revised']))


if __name__ == '__main__':
    main()
