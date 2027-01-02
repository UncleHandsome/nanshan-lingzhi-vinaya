# -*- coding: utf-8 -*-
"""套用 AA.txt 的 31 案人工判斷（戒疏三份稽核報告，A01–A13、B01–B18）。

設計原則
--------
1. **只改顯示／白話／段別層**（`display_source`／`translation`／`label`／`segments` 結構）；
   `source`、`raw_start`、`raw_end`、列序與 `key` 一律不變，守住
   `canonical_guard.py` 的 `han(source) == base[raw_start:raw_end]` 與座標單調。
2. 涉及跨段移動／插入／順序調整者（A11、A12、B01、B02、B04、B07、B14–B18）
   以「顯示層搬移」实现；B02 因底本 raw 座標順序固定，採用等長顯示層輪轉，
   把結章問眾移到第30戒疏記之後，並拆出卷上尾題獨立段。
3. 每一處字串替換都要求唯一命中；任一失配即中止，不寫入任何資料。
4. 先跑 `python -X utf8 _src/apply_aa_reply.py`（dry-run + 守門預判），
   無錯再跑 `... --apply`；完成後依 §2 標準流程重跑排科對位、重建與驗證。
"""
from __future__ import annotations

import argparse
import collections
import io
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import canonical_guard as CG

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PATH = os.path.join(B, '定稿', 'jieshu.jsonl')
HAN = CG.HAN
han = CG.han


def load():
    return [json.loads(l) for l in io.open(PATH, encoding='utf-8') if l.strip()]


def index(rows):
    return {r['key']: r for r in rows}


def seg(ix, key, si):
    r = ix[key]
    return r['segments'][si]


def disp(ix, key, si):
    """目前網站實際顯示的原文（對應 extract_blocks 的 display）。"""
    s = seg(ix, key, si)
    d = s.get('display_source') or ''
    src = s.get('source') or ''
    return d if (d and (re.search(r'[，。；：！？、]', d) or '【' not in src and '】' not in src)) else src


def set_d(ix, key, si, value):
    s = seg(ix, key, si)
    s['display_source'] = value
    return s


def set_t(ix, key, si, value):
    s = seg(ix, key, si)
    s['translation'] = value
    return s


def rep(text, old, new, tag):
    """唯一命中替換；失配即中止。"""
    n = text.count(old)
    if n != 1:
        raise AssertionError('%s：期望唯一命中 %r，實得 %d 次' % (tag, old[:60], n))
    return text.replace(old, new, 1)


def cut_head(text, old, tag):
    if not text.startswith(old):
        raise AssertionError('%s：開頭不符 %r，實為 %r' % (tag, old[:60], text[:80]))
    return text[len(old):]


def cut_tail(text, old, tag):
    if not text.endswith(old):
        raise AssertionError('%s：結尾不符 %r，實為 %r' % (tag, old[-60:], text[-80:]))
    return text[:-len(old)]


def clone_segment(src_seg, label=None, display=None, translation=None):
    d = dict(src_seg)
    if label is not None:
        d['label'] = label
    if display is not None:
        d['display_source'] = display
    if translation is not None:
        d['translation'] = translation
    return d


def apply_all(rows):
    ix = index(rows)
    log = []

    def note(cid, msg):
        log.append('%s｜%s' % (cid, msg))

    # ── A01 十種離處小科標目移位 ──────────────────────────────────
    k = '07b_卷二上之三_0010'
    # e28c970 已由 extract_blocks.py「乾淨 display_source 優先」在根源修好 A01：
    # 小科標目已各歸所屬段首，夾注已併回五中末。避免重複搬移而中止。
    a01_done = (not disp(ix, k, 0).endswith('\n二中。')
                and disp(ix, k, 1).startswith('二中。\n')
                and disp(ix, k, 2).startswith('三中。\n')
                and disp(ix, k, 3).startswith('四中。\n')
                and '五中。並指' in disp(ix, k, 3)
                and disp(ix, k, 3).endswith('〔上三，即如九中所引。〕')
                and disp(ix, k, 4).startswith('六中。')
                and disp(ix, k, 5).startswith('七中。\n'))
    if a01_done:
        note('A01', '已由 extract_blocks 乾淨顯示層根源修復（小科標目與夾注皆已歸位），跳過')
    else:
        for prev, nxt, mark, tmark in [
            (0, 1, '二中。', '第二項當中，'),
            (1, 2, '三中。', '第三項當中，'),
            (2, 3, '四中。', '第四項當中，'),
            (4, 5, '七中。', '第七項當中，'),
        ]:
            d0 = cut_tail(disp(ix, k, prev), '\n' + mark, 'A01 D%d' % prev)
            set_d(ix, k, prev, d0)
            t0 = cut_tail(seg(ix, k, prev)['translation'], '\n', 'A01 T%d' % prev)
            set_t(ix, k, prev, t0)
            d1 = disp(ix, k, nxt)
            if not seg(ix, k, nxt)['translation'].startswith(tmark):
                raise AssertionError('A01 %s 白話開頭不符' % nxt)
            set_d(ix, k, nxt, mark + '\n' + d1)
        # 〔上三，即如九中所引。〕由 -5 移回 -4 末
        note_d = '〔上三，即如九中所引。〕'
        note_t = '〔上面「破、燒、埋」這三項，就是後面第九項「無離明離」中所引用的內容。〕'
        d5 = cut_head(disp(ix, k, 4), note_d + '\n', 'A01 D4')
        t5 = cut_head(seg(ix, k, 4)['translation'], note_t + '\n', 'A01 T4')
        set_d(ix, k, 4, d5)
        set_t(ix, k, 4, t5)
        set_d(ix, k, 3, disp(ix, k, 3) + '\n' + note_d)
        set_t(ix, k, 3, seg(ix, k, 3)['translation'] + '\n' + note_t)
        note('A01', '二中／三中／四中／七中移回所屬段首；〔上三，即如九中所引。〕併回五中末')

    # ── A02 維持；A05／A06／A07 維持 ────────────────────────────

    # ── A03 u08d-0054 拆至第2行 ─────────────────────────────────
    k = '08d_卷二下之一_0054'
    s = seg(ix, k, 0)
    d = disp(ix, k, 0)
    t = s['translation']
    d0, d1 = d.split('\n', 1)
    t0, t1 = t.split('\n', 1)
    assert d0 == '不共住。' and t0 == '不得與僧眾共住。'
    assert t1.startswith('諸位大德！我已經宣說')
    s['display_source'] = d0
    s['translation'] = t0
    ix[k]['segments'].insert(1, clone_segment(s, label=s.get('label'),
                                              display=d1, translation=t1))
    note('A03', 'u08d-0054 拆成「不共住。」與「諸大德！我已說四波羅夷法…」二段')

    # ── A04 u00-0001-g160962 拆至第2行並刪 T3 按語 ───────────────
    k = '00_卷首_0001-g160962'
    s = seg(ix, k, 0)
    d = disp(ix, k, 0)
    t = s['translation']
    d0, d1 = d.split('\n', 1)
    t0, rest = t.split('\n', 1)
    t1, t3 = rest.split('\n', 1)
    assert d0 == '不共住。' and d1 == '四、大妄語戒。'
    assert t1 == '「第四、大妄語戒。」'
    assert t3.startswith('（按：底本將前戒結語')
    s['display_source'] = d0
    s['translation'] = t0
    ix[k]['segments'].insert(1, clone_segment(s, label=s.get('label'),
                                              display=d1, translation=t1))
    note('A04', '拆出「四、大妄語戒。」並刪除失效按語')

    # ── A08 偈頌腰斬與重複律文 ───────────────────────────────────
    k19 = '02b_卷一上之二_0019'
    rowD19 = ix[k19].get('display_source') or ''
    verse19 = disp(ix, k19, 0)
    assert rowD19.startswith(verse19 + '\n')
    shudong19 = cut_tail(rowD19[len(verse19) + 1:], disp(ix, k19, 2), 'A08 D1')
    t_shudong19 = cut_head(seg(ix, k19, 1)['translation'],
                           seg(ix, k19, 0)['translation'] + '\n\n', 'A08 T1')
    # 疏文段：移除重複律文（含白話）
    set_d(ix, k19, 1, shudong19)
    set_t(ix, k19, 1, t_shudong19)
    # 律文段：首句「諸賢咸共聽。」移往前段末（保留引號）
    d19 = cut_head(disp(ix, k19, 0), '諸賢咸共聽。', 'A08 D19')
    t19 = cut_head(seg(ix, k19, 0)['translation'], '「諸位賢者，請大家一同諦聽。', 'A08 T19')
    set_d(ix, k19, 0, d19)
    set_t(ix, k19, 0, '「' + t19)
    k18 = '02b_卷一上之二_0018'
    d18 = disp(ix, k18, 0)
    set_d(ix, k18, 0, d18 + '\n諸賢咸共聽。')
    t18 = cut_tail(seg(ix, k18, 0)['translation'], '」', 'A08 T18')
    set_t(ix, k18, 0, t18 + '諸位賢者，請大家一同諦聽。」')
    note('A08', '「諸賢咸共聽。」移併 u02b-0018；u02b-0019-2 移除重複偈頌與 T1')

    # ── A09 同上 ─────────────────────────────────────────────────
    k26 = '02c_卷一上之二_0026'
    rowD26 = ix[k26].get('display_source') or ''
    verse26 = disp(ix, k26, 0)
    assert rowD26.startswith(verse26 + '\n')
    shudong26 = cut_tail(rowD26[len(verse26) + 1:], disp(ix, k26, 2), 'A09 D1')
    t_shudong26 = cut_head(seg(ix, k26, 1)['translation'],
                           seg(ix, k26, 0)['translation'] + '\n', 'A09 T1')
    set_d(ix, k26, 1, shudong26)
    set_t(ix, k26, 1, t_shudong26)
    d26 = cut_head(disp(ix, k26, 0), '眾聖佛為最，', 'A09 D26')
    t26 = cut_head(seg(ix, k26, 0)['translation'], '「在一切聖者之中，佛是最尊上的；', 'A09 T26')
    set_d(ix, k26, 0, d26)
    set_t(ix, k26, 0, '「' + t26)
    k25 = '02c_卷一上之二_0025'
    set_d(ix, k25, 0, disp(ix, k25, 0) + '\n眾聖佛為最，')
    set_t(ix, k25, 0, cut_tail(seg(ix, k25, 0)['translation'], '」', 'A09 T25')
          + '在一切聖者之中，佛是最尊上的；」')
    note('A09', '「眾聖佛為最，」移併 u02c-0025；u02c-0026-2 移除重複偈頌與 T1')

    # ── A10 g67745 補〔三說。〕、移「廣教」夾注、移除重複律文 ─────
    kg = '00_卷首_0001-g67745'
    dg = disp(ix, kg, 0)
    dg = rep(dg, '今問諸大德：是中清淨不？\n',
             '今問諸大德：是中清淨不？〔三說。〕\n', 'A10 D2')
    note_d10 = '〔自此已前，「廣教」之別序也；後說之文，即「廣教」之正宗也。〕'
    note_t10 = '〔在此以前的文句，是「廣教」的別序；後面所說的文句，就是「廣教」的正宗。〕'
    set_d(ix, kg, 0, dg + note_d10)
    set_t(ix, kg, 0, seg(ix, kg, 0)['translation'] + note_t10)
    k62 = '03b_卷一下之一_0062'
    dup_d10 = ('諸大德！我已說「戒經序」。今問諸大德：是中清淨不？〔三說。〕'
               '諸大德！是中清淨，默然故。是事如是持。' + note_d10)
    t62 = seg(ix, k62, 0)['translation']
    dup_t10 = t62.split('\n\n', 1)[0]
    assert dup_t10.endswith(note_t10)
    set_d(ix, k62, 0, cut_head(disp(ix, k62, 0), dup_d10, 'A10 D62'))
    set_t(ix, k62, 0, cut_head(t62, dup_t10 + '\n\n', 'A10 T62b'))
    note('A10', 'g67745 補〔三說。〕並收「廣教」別序夾注；u03b-0062 移除重複律文')

    # ── A11 補【律文】白如是。 ───────────────────────────────────
    k = '03a_卷一下之一_0021'
    new = {'label': '律文', 'source': '', 'display_source': '白如是。',
           'translation': '白如是（以上稟白內容就是如此）。'}
    ix[k]['segments'].insert(0, new)
    note('A11', '於 u03a-0021 前補獨立【律文】「白如是。」')

    # ── A12 補【律文】若比丘。（依 X0714 原序置於「次就戒本。」前） ──
    k = '06a_卷二上之二_0014'
    assert disp(ix, k, 0).strip() == '次就戒本。'
    new = {'label': '律文', 'source': '', 'display_source': '若比丘。',
           'translation': '「若有比丘。」'}
    ix[k]['segments'].insert(0, new)
    note('A12', '依 X0714 原序於 u06a-0014 前補獨立【律文】「若比丘。」')

    # ── A13 目錄條目前綴 ─────────────────────────────────────────
    for k in ('00_卷首_0001-g2673', '00_卷首_0001-g3343'):
        s = seg(ix, k, 0)
        set_d(ix, k, 0, '【條目】○' + disp(ix, k, 0))
        set_t(ix, k, 0, rep(s['translation'], '【條目】', '【條目】○', 'A13 ' + k))
    note('A13', 'g2673／g3343 補「【條目】○」前綴；u00-0023 維持')

    # ── B01 行宗記卷四上之一首題移 u16a-0001 ─────────────────────
    k78 = '15d_卷三下之三_0078'
    d78 = disp(ix, k78, 0)
    mark_d = '【四分律含注戒本疏行宗記卷四上之一】\n\n\u3000\u3000大宋餘杭沙門\u3000元照\u3000述。'
    d78_keep, d78_move = d78.split('\n\n', 1)
    assert d78_keep == '四分律含注戒本疏卷第三' and d78_move == mark_d
    set_d(ix, k78, 0, d78_keep)
    t78 = seg(ix, k78, 0)['translation']
    t78_keep, t78_move = t78.split('\n', 1)
    assert t78_keep == '《四分律含注戒本疏》卷第三（卷終標記）'
    set_t(ix, k78, 0, t78_keep)
    k1 = '16a_卷四上之一_0001'
    set_d(ix, k1, 0, mark_d + '\n' + disp(ix, k1, 0))
    set_t(ix, k1, 0, t78_move + '\n' + seg(ix, k1, 0)['translation'])
    note('B01', '行宗記卷四上之一首題與元照題署移併 u16a-0001')

    # ── B02 結章問眾移到第30戒疏記後，拆出卷上尾題 ────────────────
    # 底本 raw 座標固定，故以顯示層等長輪轉实现 AA 指定的閱讀次序。
    chain = [
        ('15d_卷三下之三_0074', 0),
        ('15d_卷三下之三_0075', 0),
        ('15d_卷三下之三_0075', 1),
        ('15d_卷三下之三_0075', 2),
        ('15d_卷三下之三_0075', 3),
        ('15d_卷三下之三_0076', 0),
        ('15d_卷三下之三_0076', 1),
        ('15d_卷三下之三_0077', 0),
        ('15d_卷三下之三_0077', 1),
    ]
    snap = [(disp(ix, k, si), seg(ix, k, si)['translation'], seg(ix, k, si)['label'])
            for k, si in chain]
    jie_d, jie_t, _ = snap[0]
    jie_lines_d = jie_d.split('\n')
    jie_lines_t = jie_t.split('\n')
    assert len(jie_lines_d) == 4 and len(jie_lines_t) == 4
    for i, (k, si) in enumerate(chain[:-1]):
        d_new, t_new, l_new = snap[i + 1]
        set_d(ix, k, si, d_new)
        set_t(ix, k, si, t_new)
        seg(ix, k, si)['label'] = l_new
    # chain[-1] = u15d-0077-2 ← 結章問眾（前三行）
    set_d(ix, *chain[-1], '\n'.join(jie_lines_d[:3]))
    set_t(ix, *chain[-1], '\n'.join(jie_lines_t[:3]))
    seg(ix, *chain[-1])['label'] = '律文'
    # 拆出 L4／T4 為卷上尾題，另插兩段於 15d_0077 末尾（在 0078 之前）
    extra = [
        {'label': '律文', 'source': '', 'display_source': jie_lines_d[3],
         'translation': jie_lines_t[3]},
    ]
    ix['15d_卷三下之三_0077']['segments'].extend(extra)
    note('B02', '結章問眾移到第30戒疏記後，並拆出「四分律比丘含注戒本〔上〕」為獨立卷上尾題')

    # ── B03 補〔中〕 ──────────────────────────────────────────────
    k = '16a_卷四上之一_0048'
    assert disp(ix, k, 0) == '四分律比丘含注戒本'
    set_d(ix, k, 0, '四分律比丘含注戒本〔中〕')
    set_t(ix, k, 0, '《四分律比丘含注戒本》〔卷中（始）〕')
    note('B03', 'u16a-0048 補卷次〔中〕')

    # ── B04 「含注戒本〔下〕」移 u20b-0024a ───────────────────────
    k24 = '20b_卷四下之二_0024'
    d24 = disp(ix, k24, 0)
    d24a, d24b = d24.split('\n', 1)
    assert d24a == '四分律比丘含注戒本中' and d24b == '四分律比丘含注戒本〔下〕'
    t24a, t24b = seg(ix, k24, 0)['translation'].split('\n', 1)
    set_d(ix, k24, 0, d24a)
    set_t(ix, k24, 0, t24a)
    k24a = '20b_卷四下之二_0024a'
    set_d(ix, k24a, 0, d24b + '\n' + disp(ix, k24a, 0))
    set_t(ix, k24a, 0, t24b + '\n' + seg(ix, k24a, 0)['translation'])
    note('B04', '「四分律比丘含注戒本〔下〕」移併 u20b-0024a（p009 篇首）')

    # ── B05 「又闕第三，捨還非用。」併回 u11b-0052 ───────────────
    k52 = '11b_卷三上之二_0052'
    move_d = '又闕第三，捨還非用。'
    move_t = '這四戒又缺少第三項要件：捨財之後即使返還，也不歸自己受用。'
    set_d(ix, k52, 0, disp(ix, k52, 0) + '\n' + move_d)
    set_t(ix, k52, 0, cut_tail(seg(ix, k52, 0)['translation'], '\n\n', 'B05 T52')
          + move_t + '\n\n')
    old_note = cut_tail(seg(ix, k52, 1)['translation'].split('\n', 1)[0], '）', 'B05 note')
    new_note = ('（按：續藏本《行宗記》分會時依科文「又下三戒單闕」誤於第一個「又」字斷章，'
                '將「又闕第三，捨還非用」併入下段；今依文義併回前段「非己物也」之下，'
                '合指前四戒兼闕第一、第三兩緣，故「疏文」言「闕初緣」而「記文」言「前四雙闕」。'
                '又「初七戒」係合本段前四戒與下段將列之「輒用施、過三鉢、與外道食」後三戒而言）')
    set_t(ix, k52, 1, rep(seg(ix, k52, 1)['translation'], old_note + '）', new_note, 'B05 note2'))
    k53 = '11b_卷三上之二_0053'
    set_d(ix, k53, 0, cut_head(disp(ix, k53, 0), move_d, 'B05 D53'))
    set_t(ix, k53, 0, cut_head(seg(ix, k53, 0)['translation'], move_t, 'B05 T53'))
    note('B05', '「又闕第三，捨還非用。」併回 u11b-0052，並更新校按')

    # ── B06 「作便有犯。」併回 u16a-0024 ─────────────────────────
    k24 = '16a_卷四上之一_0024'
    set_d(ix, k24, 0, disp(ix, k24, 0) + '作便有犯。')
    set_t(ix, k24, 0, rep(seg(ix, k24, 0)['translation'],
                          '全都是「止持」（文意連下文「作便有犯」）',
                          '全都是「止持」，只要去造作就會犯戒（作犯）', 'B06 T24'))
    k25 = '16a_卷四上之一_0025'
    d25 = cut_head(disp(ix, k25, 0), '作便有犯。', 'B06 D25')
    t25 = seg(ix, k25, 0)['translation']
    t25 = cut_head(t25, '——只要去造作就會犯戒（作犯）。（按：「作便有犯」四字實為上一條末句'
                    '「餘七十六，並是止持」的後半句，連讀為「餘七十六，並是止持，作便有犯」。）\n',
                   'B06 T25')
    set_d(ix, k25, 0, d25)
    set_t(ix, k25, 0, t25)
    note('B06', '「作便有犯。」併回 u16a-0024，移除兩處舊括注')

    # ── B07 「屏處不定戒。」移 u11b-0029-2 後 ────────────────────
    k4 = '11b_卷三上之二_0004'
    d4 = cut_tail(disp(ix, k4, 0), '屏處不定戒。', 'B07 D4')
    t4 = seg(ix, k4, 0)['translation']
    t4 = rep(t4, '\n\n屏處不定戒', '', 'B07 T4')
    set_d(ix, k4, 0, d4)
    set_t(ix, k4, 0, t4)
    k29 = '11b_卷三上之二_0029'
    ix[k29]['segments'].append({'label': '律文', 'source': '',
                                'display_source': '屏處不定戒。',
                                'translation': '屏處不定戒'})
    note('B07', '「屏處不定戒。」移為 u11b-0029-2 後獨立戒目')

    # ── B08 u16a-0048a 拆至第2行 ─────────────────────────────────
    k = '16a_卷四上之一_0048a'
    s = seg(ix, k, 0)
    d0, d1 = disp(ix, k, 0).split('\n', 1)
    t0, t1 = s['translation'].split('\n', 1)
    assert d1 == '初、故妄語戒。' and t1 == '第一條、故妄語戒。'
    s['display_source'] = d0
    s['translation'] = t0
    ix[k]['segments'].insert(1, clone_segment(s, label=s.get('label'),
                                              display=d1, translation=t1))
    note('B08', 'u16a-0048a 拆出「初、故妄語戒。」')

    # ── B09 刪除重複的「過者，尼薩耆波逸提。」段 ───────────────────
    k = '15a_卷三下之三_0030'
    s0 = seg(ix, k, 0)
    assert s0['source'] == '過者，尼薩耆波逸提。'
    ix[k]['segments'].pop(0)
    note('B09', '刪除 u15a-0030 重複律文段（保留 u00-0001-g282886）')

    # ── B10 刪除 u17a-0025 末尾重複「波逸提。」 ──────────────────
    k = '17a_卷四上之二_0025'
    set_d(ix, k, 0, cut_tail(disp(ix, k, 0), '波逸提。', 'B10 D'))
    set_t(ix, k, 0, cut_tail(seg(ix, k, 0)['translation'], '\n\n（戒本結罪：）波逸提。', 'B10 T'))
    note('B10', '刪除 u17a-0025 末尾重複「波逸提。」')

    # ── B11／B12 刪除疏文開頭重複律文 ───────────────────────────
    set_d(ix, '14a_卷三下之二_0007', 1,
          cut_head(disp(ix, '14a_卷三下之二_0007', 1), '若比丘，衣已竟。', 'B11'))
    set_d(ix, '14a_卷三下之二_0008', 1,
          cut_head(disp(ix, '14a_卷三下之二_0008', 1), '迦絺那衣已出。', 'B12'))
    note('B11/B12', '移除 u14a-0007-2／u14a-0008-2 開頭重複律文')

    # ── B13 刪除重複夾注 ─────────────────────────────────────────
    k = '14b_卷三下之二_0009'
    set_d(ix, k, 0, cut_head(disp(ix, k, 0), '〔戒相成犯、開通並如前戒。〕', 'B13 D'))
    set_t(ix, k, 0, cut_head(seg(ix, k, 0)['translation'],
                             '〔本戒的戒相、成犯條件及開緣、通犯等規定，都和前一戒相同。〕\n', 'B13 T'))
    note('B13', '移除 u14b-0009 重複夾注')

    # ── B14–B18 夾注移回前接【律文】末（前接律文皆未收錄） ─────────
    moves = [
        ('B14', '15d_卷三下之三_0053b', '15d_卷三下之三_0054', 0,
         '〔開緣如前「離衣戒」。〕',
         '〔夾註：本戒的開緣，同於前面的「聚落離衣戒」。〕'),
        ('B16', '18c_卷四上之三_0087', '18c_卷四上之三_0088', 0,
         '〔不犯如前開也。〕',
         '（戒本夾註：不犯戒的情況，就如同前面所開許的四種請一樣。）'),
        ('B17', '19a_卷四下之一_0020', '19a_卷四下之一_0021', 0,
         '〔餘如前戒明之。〕',
         '（戒本夾注：其餘細相與開緣，都如同前面觀軍戒所說明的。）'),
        ('B18', '19c_卷四下之一_0048', '19c_卷四下之一_0049', 0,
         '〔尼犯同僧。餘如「諫戒」，唯罪名優降。〕',
         '〔註文：比丘尼違犯此戒的規定與比丘相同。其餘細節都與前面「（僧殘中的四種）違諫戒」一樣，'
         '只是在所結的罪名上有輕重高低（優降）的差別而已。〕'),
    ]
    for cid, kprev, kcur, si, nd, nt in moves:
        assert nd not in disp(ix, kprev, 0), '%s 前接律文已含夾注，須改為刪除' % cid
        assert disp(ix, kcur, si).startswith(nd), '%s 現段開頭不符' % cid
        assert seg(ix, kcur, si)['translation'].startswith(nt), '%s 白話開頭不符' % cid
        set_d(ix, kprev, 0, disp(ix, kprev, 0) + '\n' + nd)
        set_t(ix, kprev, 0, seg(ix, kprev, 0)['translation'] + '\n' + nt)
        d_cur = cut_head(disp(ix, kcur, si), nd, cid + ' D').lstrip('\n')
        t_cur = cut_head(seg(ix, kcur, si)['translation'], nt, cid + ' T').lstrip('\n')
        set_d(ix, kcur, si, d_cur)
        set_t(ix, kcur, si, t_cur)
        note(cid, '夾注移回前接【律文】末尾（已核對前段未收錄）')

    # B15 特殊：刪重複「波逸提。」＋移「〔尼等四眾突吉羅。〕」回 u18b-0026
    k26 = '18b_卷四上之三_0026'
    nd = '〔尼等四眾突吉羅。〕'
    nt = '〔比丘尼、式叉摩那、沙彌、沙彌尼等其餘四眾犯突吉羅罪。〕'
    assert nd not in disp(ix, k26, 0)
    set_d(ix, k26, 0, disp(ix, k26, 0) + nd)
    set_t(ix, k26, 0, seg(ix, k26, 0)['translation'] + nt)
    d2 = disp(ix, k26, 1)
    d2 = cut_head(d2, '波逸提。', 'B15 D2')
    d2 = cut_head(d2, nd, 'B15 D2b')
    t2 = seg(ix, k26, 1)['translation']
    t2 = cut_head(t2, '（勸食者）犯波逸提罪。', 'B15 T2')
    t2 = cut_head(t2, nt + '\n\n', 'B15 T2b')
    set_d(ix, k26, 1, d2)
    set_t(ix, k26, 1, t2)
    note('B15', '刪重複「波逸提。」；〔尼等四眾突吉羅。〕移回 u18b-0026 末')

    return log


def guard_preview(rows):
    """在寫檔前重跑 canonical_guard 的核心檢查（以記憶體列為準）。"""
    errs = []
    base = han(io.open(os.path.join(B, 'TXT_句讀校定', 'jieshu.txt'), encoding='utf-8').read())
    keys = collections.Counter(r['key'] for r in rows)
    dup = [k for k, n in keys.items() if n > 1]
    if dup:
        errs.append('key 重複：%s' % dup[:5])
    for r in rows:
        k = r['key']
        if han(r.get('source', '')) != base[r['raw_start']:r['raw_end']]:
            errs.append('%s 原文與底本切片不符' % k)
        t_all = (r.get('translation') or '') + '\n' + '\n'.join(
            s.get('translation') or '' for s in (r.get('segments') or []))
        dsp = (r.get('display_source') or '') + '\n' + '\n'.join(
            s.get('display_source') or '' for s in (r.get('segments') or []))
        if not (r.get('translation') or '').strip():
            errs.append('%s 譯文為空' % k)
        if re.match(r'^\s*【(疏文|記文|鈔文|律文|註文|序文|羯磨文|說明)】', r.get('translation') or ''):
            errs.append('%s 譯文開頭殘留段別標籤' % k)
        for bad, name in CG.STYLE_BAD:
            if bad in t_all:
                errs.append('%s 體例未統一：%s' % (k, name))
        for pat, name in CG.JIESHU_PATTERNS:
            if re.search(pat, dsp) or re.search(pat, t_all):
                errs.append('%s 殘留戒疏已知錯字：%s' % (k, name))
        if k.startswith('JE-G01-'):
            for pat, name in CG.JUANXU_PATTERNS:
                if re.search(pat, dsp) or re.search(pat, t_all):
                    errs.append('%s 卷首序文錯字：%s' % (k, name))
        segs = r.get('segments') or []
        if segs:
            if han(r.get('source', '')) not in han(''.join(s.get('source', '') for s in segs)):
                errs.append('%s segments 原文未包含列原文' % k)
            for s in segs:
                if (s.get('label') or '') not in CG.LABELS:
                    errs.append('%s segment label 異常：%s' % (k, s.get('label')))
                if not (s.get('translation') or '').strip():
                    errs.append('%s seg 白話為空' % k)
        if (r.get('label') or '') not in CG.LABELS:
            errs.append('%s label 異常：%s' % (k, r.get('label')))
        if not (r.get('vol') or ''):
            errs.append('%s vol 為空' % k)
        mj = re.match(r'^(\d+[a-z]?_卷[一二三四]之[一二三四])_', k)
        if mj and (r.get('chunk') or '') != mj.group(1):
            errs.append('%s chunk 不符' % k)
        if (r.get('vol') or '') and r['vol'] != CG.jieshu_vol(r['raw_start']):
            errs.append('%s raw 卷別不符' % k)
    for i in range(1, len(rows)):
        if rows[i]['raw_start'] < rows[i - 1]['raw_end']:
            errs.append('%s 與前列重疊' % rows[i]['key'])
        if rows[i]['source'] == rows[i - 1]['source'] and \
           rows[i]['translation'] == rows[i - 1]['translation']:
            errs.append('%s 與前列完全重複' % rows[i]['key'])
    return errs


def aa_already_applied(rows):
    """冪等判準：檢查 A01–B18 代表性落點是否皆已就位（e28c970 等已根源修復）。"""
    ix = index(rows)
    def d(k, si=0):
        s = ix[k]['segments'][si]
        return s.get('display_source') or ''
    try:
        return (
            d('07b_卷二上之三_0010', 1).startswith('二中。\n')
            and len(ix['08d_卷二下之一_0054']['segments']) == 2
            and len(ix['00_卷首_0001-g160962']['segments']) == 2
            and d('02b_卷一上之二_0018').endswith('諸賢咸共聽。')
            and d('02c_卷一上之二_0025').endswith('眾聖佛為最，')
            and '〔三說。〕' in d('00_卷首_0001-g67745')
            and d('03a_卷一下之一_0021', 0) == '白如是。'
            and d('06a_卷二上之二_0014', 0) == '若比丘。'
            and d('00_卷首_0001-g2673').startswith('【條目】○')
            and d('15d_卷三下之三_0078') == '四分律含注戒本疏卷第三'
            and d('15d_卷三下之三_0074').startswith('戒本六句。')
            and d('16a_卷四上之一_0048') == '四分律比丘含注戒本〔中〕'
            and d('20b_卷四下之二_0024a').startswith('四分律比丘含注戒本〔下〕')
            and '又闕第三，捨還非用。' in d('11b_卷三上之二_0052')
            and '作便有犯。' in d('16a_卷四上之一_0024')
            and '屏處不定戒。' not in d('11b_卷三上之二_0004')
            and len(ix['16a_卷四上之一_0048a']['segments']) == 2
            and '〔開緣如前「離衣戒」。〕' in d('15d_卷三下之三_0053b')
            and '〔尼等四眾突吉羅。〕' in d('18b_卷四上之三_0026')
        )
    except (KeyError, IndexError):
        return False


def main():
    ap = argparse.ArgumentParser(description='套用 AA.txt 31 案人工判斷（dry-run 優先）')
    ap.add_argument('--apply', action='store_true')
    a = ap.parse_args()
    rows = load()
    if aa_already_applied(rows):
        print('AA.txt 31 案已全部套用（A01–B18 落點核對通過），無須重複寫入')
        return
    before_pairs = sum(len(r.get('segments') or [1]) for r in rows)
    try:
        log = apply_all(rows)
    except AssertionError as exc:
        raise SystemExit('套用中止：%s' % exc)
    errs = guard_preview(rows)
    after_pairs = sum(len(r.get('segments') or [1]) for r in rows)
    print('AA.txt 31 案：已規劃 %d 項操作；pairs %d → %d（%+d）；守門預判 %d 錯'
          % (len(log), before_pairs, after_pairs, after_pairs - before_pairs, len(errs)))
    for e in errs[:30]:
        print('  ERR', e)
    if errs:
        raise SystemExit('檢查未通過，未寫入任何資料')
    if not a.apply:
        print('（dry-run，未寫入；加 --apply 正式寫回）')
        return
    backup = os.path.join(B, '_backup_定稿_AA_20270102', 'jieshu.jsonl')
    os.makedirs(os.path.dirname(backup), exist_ok=True)
    if not os.path.exists(backup):
        with io.open(backup, 'w', encoding='utf-8', newline='\n') as f:
            f.write(io.open(PATH, encoding='utf-8').read())
    with io.open(PATH, 'w', encoding='utf-8', newline='\n') as f:
        f.write('\n'.join(json.dumps(r, ensure_ascii=False) for r in rows) + '\n')
    print('已寫回 %s（備份 %s）' % (PATH, backup))
    for line in log:
        print('  ✓', line)


if __name__ == '__main__':
    main()
