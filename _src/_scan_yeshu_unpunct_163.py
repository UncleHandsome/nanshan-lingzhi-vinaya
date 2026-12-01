# -*- coding: utf-8 -*-
"""掃描 定稿/yeshu.jsonl：找出 display_source 仍無句讀的 segment（只讀）。

判定：
  disp = segment.display_source or segment.source
  去掉 〔…〕 與 【…】 後
  1) 最長「無標點漢字連續」>= 30 → 需補
  2) 或整段漢字 >= 18 且完全沒有內部標點（段末標點不算）→ 需補
"""
import io
import json
import re
import sys

P = '定稿/yeshu.jsonl'
PUNCT = '，。；：、！？「」『』（）《》〈〉…—·'
HAN_RE = re.compile(r'[\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff]')
BRACKET_RE = re.compile(r'〔[^〕]*〕|【[^】]*】')


def stats(disp):
    """回傳 (han_total, longest_run, has_internal_punct)"""
    s = BRACKET_RE.sub('', disp)
    hant = len(HAN_RE.findall(s))
    # 內部標點：去掉段末標點後仍有標點 → 有內部標點
    body = s.rstrip(PUNCT)
    has_internal = any(c in PUNCT for c in body)
    # 最長無標點漢字連續：允許漢字與標點以外的字元（例：〔〕已去除；
    # 英數、空白的處理：原文基本無，遇到視為中斷）
    longest = 0
    cur = 0
    for c in s:
        if HAN_RE.match(c):
            cur += 1
            longest = max(longest, cur)
        else:
            cur = 0
    return hant, longest, has_internal


def need(disp):
    hant, longest, has_internal = stats(disp)
    if longest >= 30:
        return True, 'longest=%d>=30' % longest
    if hant >= 18 and not has_internal:
        return True, 'han=%d>=18 且無內部標點' % hant
    return False, ''


def main():
    rows = [json.loads(l) for l in io.open(P, encoding='utf-8') if l.strip()]
    hits = []
    for row in rows:
        for i, seg in enumerate(row['segments']):
            disp = seg.get('display_source') or seg.get('source') or ''
            ok, why = need(disp)
            if ok:
                hant, longest, _ = stats(disp)
                hits.append(dict(key=row['key'], idx=i, label=seg.get('label'),
                                 chunk=row.get('chunk'), vol=row.get('vol'),
                                 han=hant, longest=longest, why=why,
                                 disp=disp))
    print('rows=%d segments=%d 需補=%d 漢字合計=%d'
          % (len(rows), sum(len(r['segments']) for r in rows),
             len(hits), sum(h['han'] for h in hits)))
    from collections import Counter
    c = Counter(h['chunk'] for h in hits)
    print('依 chunk：')
    for k, v in c.most_common():
        print('  %-18s %d' % (k, v))
    print('漢字 >0 的段數（disp 非空）：%d'
          % sum(1 for h in hits if h['han']))
    json.dump([{k: h[k] for k in ('key', 'idx', 'label', 'chunk', 'vol',
                                  'han', 'longest', 'why', 'disp')}
               for h in hits],
              io.open('_tmp/unpunct_163_scan.json', 'w', encoding='utf-8'),
              ensure_ascii=False, indent=1)
    print('寫出 _tmp/unpunct_163_scan.json')


if __name__ == '__main__':
    sys.exit(main())
