# -*- coding: utf-8 -*-
"""拾毗尼義鈔兩輪 REVIEW 源頭修正（yf99）。

修正落在定稿 yichao.jsonl：
  1. p.7-9、p.11-13 多段合併列拆成逐段 segments，恢復逐段【鈔文】／白話對照。
  2. 卷上之一標題與首段回歸卷上之一 chunk，孤立卷標移到標題上方。
  3. p.2 藏經編目題記改標【說明】，補冊次範圍與校勘體例說明。
  4. p.52 問答黏行補換行。
  5. p.84、p.42、p.13 補依底本／依義翻譯按語。
  6. 其餘 REVIEW 列出的錯字在現行定稿已修，交由 canonical_guard 防復發。

不重出 Word/PDF/網站/打包/離線版。
"""
import io
import json
import os

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(B, '定稿', 'yichao.jsonl')


def load():
    return [json.loads(x) for x in io.open(P, encoding='utf-8') if x.strip()]


def save(rows):
    with io.open(P, 'w', encoding='utf-8', newline='\n') as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + '\n')


def apply_text(r, old, new, fields=('display_source', 'translation')):
    """同步改列層與 segments，回傳命中次數。"""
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
    return n


def expect(n, want, what):
    if n != want:
        raise SystemExit('修正次數不符：%s 期待 %d，實得 %d' % (what, want, n))


def split_paragraphs(r):
    """把一個列拆成逐段 segments，列層欄位維持原 concatenated 文字。"""
    parts = {}
    for fld in ('source', 'display_source', 'translation'):
        v = r.get(fld) or ''
        ps = [x.strip() for x in v.split('\n\n') if x.strip()]
        parts[fld] = ps
    n = len(parts['source'])
    if n < 2 or any(len(parts[f]) != n for f in parts):
        raise SystemExit('%s 段落數不一致：%s' % (
            r['key'], {f: len(parts[f]) for f in parts}))
    segs = r.get('segments') or []
    if len(segs) != 1:
        raise SystemExit('%s 已有 %d 個 segment，不預期拆分' % (r['key'], len(segs)))
    lab = r.get('label') or '鈔文'
    r['segments'] = [
        {
            'label': lab,
            'source': parts['source'][i],
            'display_source': parts['display_source'][i],
            'translation': parts['translation'][i],
        }
        for i in range(n)
    ]
    return n


def main():
    rows = load()
    idx = {r['key']: i for i, r in enumerate(rows)}

    # 1. 卷首 p.2：補冊次範圍、校勘體例；No.747-A 題記改標說明。
    r = rows[idx['2']]
    old = ('本書所依據的底本，是《卍新纂大日本續藏經》第四十四冊所收 No. 747（編號 X44n0747）；'
           '卷首另收 No. 747-A〈校勘義鈔序〉，卷末附 No. 747-B〈新羅國寄還書〉與〈法寶律師批〉。')
    new = ('本書所依據的底本，是《卍新纂大日本續藏經》第四十四冊所收 No. 747（編號 X44n0747）；'
           '卷首另收 No. 747-A〈校勘義鈔序〉，卷中附 No. 747-B〈新羅國寄還書〉與〈法寶律師批〉。'
           '本定稿收卷上、卷中：卷上為前八門，後八門及上述附錄見卷中。'
           '全書校勘體例：〔〕內為底本原有或校補字，白話中的（按：）為譯者按語。')
    expect(apply_text(r, old, new), 2, '卷首說明補冊次與校勘體例')

    r = rows[idx['3']]
    r['label'] = '說明'
    for s in (r.get('segments') or []):
        s['label'] = '說明'
    expect(apply_text(r, 'No. 747-A：校對勘正《義鈔》的序文',
                      '卷首附錄：No. 747-A〈校勘義鈔序〉，屬藏經編目題記，非正文中鈔文。'),
           2, 'No.747-A 改說明標籤')

    # 2. p.7-9、p.11-13：長列拆成逐段 segments，逐段都有【鈔文】與對應白話。
    n1 = split_paragraphs(rows[idx['GAP02-7']])
    n2 = split_paragraphs(rows[idx['24']])
    print('拆分段落：GAP02-7=%d，24=%d' % (n1, n2))

    # 3. 卷上之一標題與首段回歸卷上之一 chunk，孤立卷標移到標題上方。
    for key in ('GAP02-16', '22', '23', '24'):
        rows[idx[key]]['chunk'] = '卷上之一'
    print('卷上之一 chunk 起點：GAP02-16（四分律拾毗尼義鈔卷上之一）')

    # 4. p.52 問答黏行：答前補換行。
    r = rows[idx['GAP07-18']]
    expect(apply_text(r, '耶？答：', '耶？\n答：'), 2, '問答黏行（耶）')
    expect(apply_text(r, '呢？答：', '呢？\n答：'), 2, '問答黏行（呢）')

    # 5. 三處按語補充（均為非誤譯的義理／底本說明）。
    r = rows[idx['GAP10-1']]
    expect(apply_text(
        r,
        '問：如果這樣，那麼供養本可證聖的凡夫，能得到供養聖者的福嗎？\n答：不能。',
        '問：如果這樣，那麼供養本可證聖的凡夫，能得到供養聖者的福嗎？\n'
        '答：不能。（按：底本作「供應」，此處「供應」通「供養」，白話依義譯。）'),
        2, 'p.84 供應／供養按語')

    r = rows[idx['GAP06-12']]
    expect(apply_text(
        r,
        '而那些豪門世家的子孫，本無求道出家之心',
        '而那些豪門世家的子孫（按：底本作「豪淵子孫」，「豪淵」即豪門世家，譯文依義），本無求道出家之心'),
        2, 'p.42 豪淵按語')

    r = rows[idx['25']]
    expect(apply_text(
        r,
        '第三尊佛壽命七萬年，七十年後建立詳廣的戒教；',
        '第三尊佛壽命七萬年，七十年後建立詳廣的戒教（按：底本作「七萬年」；他本或作六萬年，此處依底本）；'),
        2, 'p.13 第三佛壽命按語')

    save(rows)
    print('已寫入 %s，共 %d 列' % (P, len(rows)))


if __name__ == '__main__':
    main()
