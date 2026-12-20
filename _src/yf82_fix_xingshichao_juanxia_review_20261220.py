# -*- coding: utf-8 -*-
"""yf82：依 _REVIEW_new_45~47 修正行事鈔卷下定稿（含 segments 同步）。"""
import io
import json
import os
import re

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(B, '定稿', 'xingshichao.jsonl')
rows = [json.loads(x) for x in io.open(P, encoding='utf-8') if x.strip()]
idx = {r['key']: i for i, r in enumerate(rows)}
changes = []


def apply_text(r, old, new, fields=('source', 'display_source', 'translation')):
    """同時改列層與 segments，避免兩層不一致。"""
    n = 0
    for f in fields:
        v = r.get(f) or ''
        if old in v:
            r[f] = v.replace(old, new)
            n += 1
    for s in (r.get('segments') or []):
        for f in fields:
            v = s.get(f) or ''
            if old in v:
                s[f] = v.replace(old, new)
                n += 1
    return n


def apply_rx(r, pattern, repl, fields=('source', 'display_source', 'translation'), flags=0):
    rx = re.compile(pattern, flags)
    n = 0
    for f in fields:
        v = r.get(f) or ''
        v2, k = rx.subn(repl, v)
        if k:
            r[f] = v2
            n += k
    for s in (r.get('segments') or []):
        for f in fields:
            v = s.get(f) or ''
            v2, k = rx.subn(repl, v)
            if k:
                s[f] = v2
                n += k
    return n


def fix_orphan_bracket(key, prev_i, next_i, prev_tail):
    """把下一 segment 行首的孤立 〕 移回上一 segment 句尾。"""
    r = rows[idx[key]]
    segs = r.get('segments') or []
    n = 0
    old = prev_tail + '\n\n〕'
    if old in (r.get('translation') or ''):
        r['translation'] = r['translation'].replace(old, prev_tail + '〕')
        n += 1
    if prev_i < len(segs):
        s = segs[prev_i]
        v = (s.get('translation') or '').rstrip()
        if not v.endswith('〕'):
            s['translation'] = v + '〕'
            n += 1
    if next_i < len(segs):
        s = segs[next_i]
        v = s.get('translation') or ''
        v2, k = re.subn(r'^\s*〕\s*', '', v, count=1)
        if k:
            s['translation'] = v2
            n += k
    changes.append('%s 孤立右括號回併 %d 處' % (key, n))


# ---------- 一、草稿殘留與承諾缺漏 ----------
n = apply_text(rows[idx['1451']],
               '其餘（第十四至第十八法）如《摩訶僧祇律》所說（詳見下方《資持記》補列）。',
               '其餘（第十四至第十八法）如《摩訶僧祇律》所說。',
               fields=('translation',))
changes.append('1451 移除不存在的《資持記》補列承諾 %d 處' % n)

n = apply_text(rows[idx['1297']],
               '【鈔文（白話）】主客相待篇第二十五（附錄四威儀法）',
               '主客相待篇第二十五（附錄四威儀法）',
               fields=('translation',))
changes.append('1297 清除誤留的【鈔文（白話）】標籤 %d 處' % n)

n = apply_text(rows[idx['1082']],
               '六作法失不之義。六、說明「作法之後是否會失去效力（失不之義）」。',
               '六、說明「作法之後是否會失去效力（失不之義）」。',
               fields=('translation',))
changes.append('1082 譯文移除誤留原文句首 %d 處' % n)

# ---------- 二、孤立右括號回併 ----------
fix_orphan_bracket('1142', 1, 2, '不同。')
fix_orphan_bracket('1179', 3, 4, '很好。')
fix_orphan_bracket('1190', 1, 2, '一併防免開許。')
fix_orphan_bracket('1190', 2, 3, '產生了。')

# ---------- 三、篇題與夾註錯置 ----------
r = rows[idx['1321']]
n = apply_text(r, '諸（【鈔文原註】這是指作為比丘所依止的出世間正業等種種要行）雜要行篇第二十七',
               '諸雜要行篇第二十七〔謂出世正業，比丘所依止的種種要行〕。',
               fields=('translation',))
n += apply_text(r, '諸雜要行篇第二十七',
                '諸雜要行篇第二十七〔謂出世正業比丘所依法〕',
                fields=('display_source',))
changes.append('1321 篇題譯註退出詞中並補回原文夾註 %d 處' % n)

n = apply_text(rows[idx['1415']], '[校勘]', '〔校勘〕', fields=('translation',))
changes.append('1415 校勘標籤改全形 %d 處' % n)

n = apply_rx(rows[idx['1433']], r'(?m)^\d+\.\s+([一二三四五六七八九十]、)', r'\1',
             fields=('translation',))
changes.append('1433 移除阿拉伯序號與中文數字雙重編號 %d 處' % n)

# ---------- 四、原文句讀與異文按語 ----------
n = apply_text(rows[idx['1054']],
               '今準《薩婆多》中：三衣長五肘廣三肘',
               '今準《薩婆多》：中三衣長五肘廣三肘',
               fields=('source', 'display_source'))
n += apply_text(rows[idx['1054']],
                '現在依準《薩婆多毘尼毘婆沙》中的規定：三衣（中等正量）長五肘',
                '現在依準《薩婆多毘尼毘婆沙》：中三衣（中等正量）長五肘',
                fields=('translation',))
changes.append('1054 修「今準《薩婆多》：中三衣」句讀 %d 處' % n)

r = rows[idx['GAP64']]
n = apply_text(r,
               '〔原註：依此推準，純赤色是不合乎受持的。〕\n\n《四分律》說：',
               '《四分律》說：', fields=('translation',))
n += apply_text(r,
                '這是遭遇強盜而失去法衣的比丘。」\n\n依準上述',
                '這是遭遇強盜而失去法衣的比丘。」\n\n〔原註：依此推準，純赤色是不合乎受持的。〕\n\n依準上述',
                fields=('translation',))
changes.append('GAP64 赤色夾註移回《善見》句後 %d 處' % n)

n = apply_text(rows[idx['GAP75']],
               '火大引起的熱病，用酥來治療；',
               '火大引起的熱病（底本作「熟病」，據文義當作「熱病」），用酥來治療；',
               fields=('translation',))
changes.append('GAP75 補「熟病／熱病」底本按語 %d 處' % n)

n = apply_text(rows[idx['1133']],
               '其次第二項，是以六種味道來判定四藥的類別。',
               '其次第二項，是以六種味道來判定四藥的類別（所列甘、酸、辛、苦、澀五味之外，「鹹味」已攝於下文盡形壽藥中，故不再別列）。',
               fields=('translation',))
changes.append('1133 補六味缺鹹的說明 %d 處' % n)

n = apply_text(rows[idx['1214']],
               '飲水用的小杯器（「水凢」）',
               '飲水用的小杯器（「水凢」；《資持記》校作「卮」，音支，即飲器）',
               fields=('translation',))
changes.append('1214 補水凢／卮校註 %d 處' % n)

n = apply_text(rows[idx['1228']],
               '熔化的銅汁灌口',
               '熔化的銅汁（「洋銅」通「烊銅」）灌口',
               fields=('translation',))
changes.append('1228 補洋銅通假按語 %d 處' % n)

# ---------- 五、注音系統統一為注音符號 ----------
PINYIN = [
    ('GAP66-5', '（當，音 dàng）', '（當，音 ㄉㄤˋ）'),
    ('1131', '（音「蕤」ruí）', '（音「蕤」ㄖㄨㄟˊ）'),
    ('GAP75', '（㲲，音「疊」dié）', '（㲲，音「疊」ㄉㄧㄝˊ）'),
    ('GAP77-13', '「搘」音支 zhī', '「搘」音支 ㄓ'),
    ('1214', '「豆麨」，chǎo，', '「豆麨」，ㄔㄠˇ，'),
    ('1214', '讀音為「廉」〔lián〕', '讀音為「廉」〔ㄌㄧㄢˊ〕'),
    ('1215', '「差」音 chài', '「差」音 ㄔㄞˋ'),
]
for key, old, new in PINYIN:
    n = apply_text(rows[idx[key]], old, new, fields=('translation',))
    changes.append('%s 拼音改注音 %s→%s %d 處' % (key, old, new, n))

# ---------- 六、重複篇題與註釋標籤體例 ----------
n = apply_text(rows[idx['1370']], '沙彌別行篇第二十八\n沙彌別行篇第二十八',
               '沙彌別行篇第二十八', fields=('source', 'display_source'))
n += apply_text(rows[idx['1370']], '沙彌別行篇第二十八。\n沙彌別行篇第二十八。',
                '沙彌別行篇第二十八。', fields=('translation',))
changes.append('1370 移除重複篇題 %d 處' % n)

n = 0
for r in rows:
    if (r.get('vol') or '') != '卷下':
        continue
    for f in ('translation',):
        v = r.get(f) or ''
        v2, k = re.subn(r'（【鈔文原註】(.*?)）', r'〔原鈔注：\1〕', v, flags=re.S)
        if k:
            r[f] = v2
            n += k
    for s in (r.get('segments') or []):
        v = s.get('translation') or ''
        v2, k = re.subn(r'（【鈔文原註】(.*?)）', r'〔原鈔注：\1〕', v, flags=re.S)
        if k:
            s['translation'] = v2
            n += k
changes.append('卷下【鈔文原註】統一為〔原鈔注：…〕 %d 處' % n)

# ---------- 寫回 ----------
with io.open(P, 'w', encoding='utf-8', newline='\n') as f:
    for r in rows:
        f.write(json.dumps(r, ensure_ascii=False, sort_keys=False) + '\n')

print('行事鈔卷下定稿修正完成，列數 %d（不增減）' % len(rows))
for c in changes:
    print('  -', c)
