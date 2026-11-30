# -*- coding: utf-8 -*-
"""修正《行事鈔資持記_第12篇》與《業疏_第07篇》txt 回報的問題（寫回定稿）。"""
import io
import json
import re

B = '.'
XS = '定稿/xingshichao.jsonl'
ZC = '定稿/zhichi.jsonl'
YS = '定稿/yeshu.jsonl'


def load(p):
    return [json.loads(l) for l in io.open(p, encoding='utf-8') if l.strip()]


def dump(rows, p):
    io.open(p, 'w', encoding='utf-8', newline='\n').write(
        '\n'.join(json.dumps(r, ensure_ascii=False) for r in rows) + '\n')


def set_text(row, field, text):
    row[field] = text


# ── 1) 7277：記文原文被白話覆蓋 → 還原 T40n1805 原文 ─────────
YUANWEN_7277 = (
    '通塞中，初通列五相，總開八罪：畜長攝三（十日、月望、急施），離衣含二（聚、蘭）；'
    '釋相具明，竝指如後。所以開者，夏竟營衣，出入多務；若不開通，無成濟故也。'
    '準《十誦》，得九利：一、十夜（長衣），二、六夜，三、一夜（即二離衣），'
    '四、五緣留僧伽梨（一、恐怖，二、雨，三、營大衣，四、浣染，五、深藏），'
    '五、五緣留雨衣，六、數數食，七、別眾，八、九、二時不白入聚落'
    '（《四分》不開非時，部別不同）。其下，別簡畜長，初明分齊。')

# ── GAP21 鈔文：白話補漏譯（頭尾）────────────────────────────
GAP21_PRE = '（第一位接衣的比丘）把衣交付之後，回到第二位（第二上座）的座前下方，親手拿著這件衣，'
GAP21_POST = '（四位比丘）這樣各自說完之後，（上座）答道：「好！」'

# ── 511 篇名白話 ─────────────────────────────────────────────
TR_511 = ('自恣宗要篇第十二（附錄：迦絺那衣法）。迦絺那衣法：《明了論》將此衣譯為「堅實」，'
          '能感得多衣，使衣服不會敗壞；又名「難活」，因為窮人維持生活本已困難，'
          '若捨少許財物來成就此衣，功德勝過以須彌山般巨大的衣聚布施；'
          '或譯「堅固」；或名「廕覆」；古人譯為「賞善罰惡衣」，'
          '因為只賞給前安居的人，後安居的人則不得；又名「功德衣」，'
          '因為僧眾共同受持此衣，便能招感五種利益功德。')


def main():
    xs_rows = load(XS)
    zc_rows = load(ZC)
    ys_rows = load(YS)
    xs = {str(r['key']): r for r in xs_rows}
    zc = {str(r['key']): r for r in zc_rows}
    ys = {str(r['key']): r for r in ys_rows}
    log = []

    # 1) 7277
    r = zc.get('7277')
    if r:
        set_text(r, 'source', YUANWEN_7277)
        set_text(r, 'display_source', YUANWEN_7277)
        for s in r.get('segments') or []:
            s['source'] = YUANWEN_7277
            s['display_source'] = YUANWEN_7277
        log.append('7277 記文原文還原（%d 字）' % len(YUANWEN_7277))

    # 2) GAP21 白話補頭尾
    r = xs.get('GAP21')
    if r:
        for s in r.get('segments') or []:
            src = s.get('source') or ''
            if '彼付衣已' in src:
                tr = s.get('translation') or ''
                if not tr.startswith('（第一位'):
                    tr = GAP21_PRE + tr
                if not tr.endswith('「好！」'):
                    tr = tr.rstrip() + GAP21_POST
                s['translation'] = tr
                log.append('GAP21 白話補頭尾')
        r['translation'] = ''.join((s.get('translation') or '')
                                   for s in r.get('segments') or [])

    # 3) 511 篇名白話
    r = xs.get('511')
    if r:
        for s in r.get('segments') or []:
            s['translation'] = TR_511
            log.append('511 篇名白話改譯')
        r['translation'] = TR_511

    # 4) 7172「二句有已」→「二約有犯」
    r = zc.get('7172')
    if r:
        n = 0
        for s in r.get('segments') or []:
            if '二句有已' in (s.get('translation') or ''):
                s['translation'] = s['translation'].replace('二句有已', '二約有犯')
                n += 1
        if n:
            r['translation'] = ''.join((s.get('translation') or '')
                                       for s in r.get('segments') or [])
            log.append('7172 二句有已→二約有犯（%d 處）' % n)

    # 5) PUA 缺字（第12篇）：7244 錢寶󰝿帛 → 錢寶穀帛
    for r in zc_rows + xs_rows:
        k = str(r.get('key'))
        try:
            inrange = (k.isdigit() and 7170 <= int(k) <= 7281) or \
                (k.isdigit() and 510 <= int(k) <= 566) or k.startswith('GAP21') or k.startswith('GAP22')
        except ValueError:
            inrange = False
        if not inrange:
            continue
        for field in ('source', 'display_source', 'translation'):
            v = r.get(field)
            if v and '\U000f077f' in v:
                r[field] = v.replace('\U000f077f', '穀')
                log.append('%s %s PUA→穀' % (k, field))
        for s in r.get('segments') or []:
            for field in ('source', 'display_source', 'translation'):
                v = s.get(field)
                if v and '\U000f077f' in v:
                    s[field] = v.replace('\U000f077f', '穀')
                    log.append('%s seg %s PUA→穀' % (k, field))

    # 6) 7195「今謂此文。注上敷草」→逗號
    r = zc.get('7195')
    if r:
        for field in ('source', 'display_source'):
            v = r.get(field)
            if v and '今謂此文。注上敷草' in v:
                r[field] = v.replace('今謂此文。注上敷草', '今謂此文，注上敷草')
                log.append('7195 句號→逗號')
        for s in r.get('segments') or []:
            for field in ('source', 'display_source'):
                v = s.get(field)
                if v and '今謂此文。注上敷草' in v:
                    s[field] = v.replace('今謂此文。注上敷草', '今謂此文，注上敷草')

    # 7) GAP21 鈔文：羯磨引號內補句號
    r = xs.get('GAP21')
    if r:
        for s in r.get('segments') or []:
            for field in ('source', 'display_source'):
                v = s.get(field or '')
                if v and '受迦絺那衣羯磨」上座白言' in v:
                    s[field] = v.replace('受迦絺那衣羯磨」上座白言',
                                         '受迦絺那衣羯磨。」上座白言')
                    log.append('GAP21 補引號句號')
        for field in ('source', 'display_source'):
            v = r.get(field)
            if v and '受迦絺那衣羯磨」上座白言' in v:
                r[field] = v.replace('受迦絺那衣羯磨」上座白言',
                                     '受迦絺那衣羯磨。」上座白言')

    # 8) 業疏 0050：引號與殘留註記
    r = ys.get('21a_卷四之四_0050')
    if r:
        for s in r.get('segments') or []:
            tr = s.get('translation') or ''
            tr = tr.replace('「累』', '「累」')
            tr = re.sub(r'\n+\*\(註：.*?\)\*\s*$', '', tr, flags=re.S).strip()
            s['translation'] = tr
        r['translation'] = ''.join((s.get('translation') or '')
                                   for s in r.get('segments') or [])
        r['translation'] = r['translation'].replace('「累』', '「累」')
        r['translation'] = re.sub(r'\n+\*\(註：.*?\)\*\s*$', '',
                                  r['translation'], flags=re.S).strip()
        log.append('業疏 0050 引號/殘註修正')

    dump(xs_rows, XS)
    dump(zc_rows, ZC)
    dump(ys_rows, YS)
    for x in log:
        print('✔', x)


if __name__ == '__main__':
    main()
