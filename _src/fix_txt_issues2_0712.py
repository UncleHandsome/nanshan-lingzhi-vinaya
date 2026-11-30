# -*- coding: utf-8 -*-
"""第二輪 txt 回報修正：12篇補夾注／漏譯／引號／舊註記；業疏補漏 4 段疏記。"""
import io
import json
import re

XS = '定稿/xingshichao.jsonl'
ZC = '定稿/zhichi.jsonl'
YS = '定稿/yeshu.jsonl'
PAIRS = '定稿/對位結果_20261125/pairs_v2_index.json'


def load(p):
    return [json.loads(l) for l in io.open(p, encoding='utf-8') if l.strip()]


def dump(rows, p):
    io.open(p, 'w', encoding='utf-8', newline='\n').write(
        '\n'.join(json.dumps(r, ensure_ascii=False) for r in rows) + '\n')


# ── 12篇：GAP21 兩處夾注 ────────────────────────────────────
JIAZHU_A = '（如是白已，與一比丘，應問言：「誰能持功德衣者？」答：「某甲能持。」）'
TR_A = '（這樣稟白之後，把衣交給一位比丘，應當問他說：「誰能守持功德衣？」回答說：「某甲能持。」）'
JIAZHU_B = '（彼從座起，禮僧足，在上座前，互跪合掌。當羯磨，持衣與之。）'
TR_B = '（那位比丘從座位起身，禮拜僧眾雙足，來到上座面前，雙膝著地合掌；應當在此時作羯磨，把衣交給他。）'

TR_531_OLD = '如果是一處只有一位比丘和四位沙彌，也是同樣的作法。'
TR_531_NEW = ('如果是一處只有一位比丘和四位沙彌，也是同樣的作法'
              '（因為這些沙彌在夏安居中也隨眾用功修行，有其功勞）。')

SRC_522_SEG2 = ('上座勅尼云：「大眾上下各並默然，不云見罪者，良由尼等內無缺犯，'
                '外得清淨，各精勤行道，謹慎如法自恣。」至寺當傳此教，告尼僧令知。餘同尼法。')
TR_522_SEG2 = ('比丘大眾靜默良久之後，上座便教勅比丘尼說：「大僧從上座到下座全體一致保持默然，'
               '沒有人說見到你們有什麼過錯，這確實是因為你們比丘尼眾內心沒有虧缺違犯，'
               '外在威儀也保持清淨；希望你們各自更加精勤修道，謹慎如法地舉行自恣。」'
               '（上座又交代：）回到尼寺之後，應當把這番教誨傳達給全體比丘尼眾知道。'
               '其餘細節，則與後文〈尼眾別行篇〉中的做法相同。')

# ── 業疏：補漏 4 段（2 疏文＋2 記文）──────────────────────────
NEW_SEGS = [
    dict(label='記文',
         source='僧祇開不語有二：初、為自己少事；「若為」下，次、為折辱弟子。'
                '竝限半月。無緣不開，故制越罪。',
         translation='《摩訶僧祇律》開許「不語」有兩種情況：第一是為了自己減少事務；'
                     '「若為」以下，第二是為了折伏管教弟子。這兩種情況都以半個月為限；'
                     '若沒有正當因緣則不予開許，所以制定越毘尼罪。'),
    dict(label='疏文',
         source='《善見》云：若僧立非法制，夏三月中莫語、莫眠、莫出、莫受供養者，不從無犯。',
         translation='《善見律》說：如果僧團立下不合法的規制，要求在夏安居三個月當中'
                     '不許說話、不許睡眠、不許外出、不許受人供養，比丘不遵從這種非法規定，'
                     '並沒有過失。'),
    dict(label='記文',
         source='善見，四竝非制，故聽不從；若如法制，違則有罪。',
         translation='《善見律》所說的這四項（莫語、莫眠、莫出、莫受供養）都不是佛制的正規制法，'
                     '所以允許不遵從；如果是如法而制的規約，違背了就有罪。'),
    dict(label='疏文',
         source='就後分文：前僧，後尼。僧中分三，即三人也。就僧分二，即廣略也；'
                '大同說戒，故不義張；廣亦如鈔，至時引用。',
         translation='就後半段的文來分：先說比丘僧，後說比丘尼。比丘僧中又分三段，'
                     '就是「三人」這部分。就比丘僧而言再分為二：即廣說與略說；'
                     '因為大致與〈說戒篇〉相同，所以不再另立義門廣張；'
                     '廣說的內容也同《行事鈔》所說，到時引用即可。'),
]


def main():
    xs_rows = load(XS)
    zc_rows = load(ZC)
    ys_rows = load(YS)
    xs = {str(r['key']): r for r in xs_rows}
    ys = {str(r['key']): r for r in ys_rows}
    log = []

    # 1) GAP21 兩處夾注
    r = xs['GAP21']
    segs = r['segments']
    for s in segs:
        src = s.get('source') or ''
        if src.startswith('應作羯磨云：') and '僧差比丘某甲，為僧持功德衣' in src:
            s['source'] = JIAZHU_A + src
            s['display_source'] = JIAZHU_A + (s.get('display_source') or src)
            s['translation'] = TR_A + (s.get('translation') or '')
            log.append('GAP21 補夾注A（差持衣人前）')
        elif src.startswith('「大德僧聽！此住處僧得可分衣') and '僧持此衣與比丘某甲' in src:
            s['source'] = JIAZHU_B + src
            s['display_source'] = JIAZHU_B + (s.get('display_source') or src)
            s['translation'] = TR_B + (s.get('translation') or '')
            log.append('GAP21 補夾注B（持衣與法前）')
    r['source'] = ''.join((s.get('source') or '') for s in segs)
    r['display_source'] = ''.join((s.get('display_source') or '') for s in segs)
    r['translation'] = ''.join((s.get('translation') or '') for s in segs)
    # 舊註記：只留第三行（記文無釋說明）
    note = r.get('note') or ''
    lines = [x for x in note.split('\n') if x.strip()]
    keep = [x for x in lines if x.strip().startswith('本段《資持記》無釋（屬「次受衣中」初科')]
    r['note'] = '\n'.join(keep)
    log.append('GAP21 舊註記清理（保留 1 行）')

    # 2) 531 白話補「以沙彌夏坐有功也」
    r = xs['531']
    for s in r['segments']:
        tr = s.get('translation') or ''
        if TR_531_OLD in tr:
            s['translation'] = tr.replace(TR_531_OLD, TR_531_NEW)
            log.append('531 補譯夾注（沙彌夏坐有功）')
    r['translation'] = ''.join((s.get('translation') or '') for s in r['segments'])

    # 3) 522 引號與白話
    r = xs['522']
    for s in r['segments']:
        if '上座勅尼云' in (s.get('source') or ''):
            s['source'] = SRC_522_SEG2
            s['display_source'] = SRC_522_SEG2
            s['translation'] = TR_522_SEG2
            log.append('522 勅語引號位置修正')
    r['source'] = ''.join((s.get('source') or '') for s in r['segments'])
    r['display_source'] = ''.join((s.get('display_source') or '') for s in r['segments'])
    r['translation'] = ''.join((s.get('translation') or '') for s in r['segments'])

    # 4) pairs units 舊註記
    idx = json.load(io.open(PAIRS, encoding='utf-8'))
    for i, u in enumerate(idx['units'].get('第12篇') or []):
        note = u.get('note') or ''
        if '原文末句略缺' in note:
            u['note'] = note.replace('，原文末句略缺「。」', '')
            log.append('units[第12篇][%d] 舊註記更新' % i)
    io.open(PAIRS, 'w', encoding='utf-8', newline='\n').write(
        json.dumps(idx, ensure_ascii=False) + '\n')

    # 5) 業疏-G21 補 4 段
    r = ys['業疏-G21']
    new = []
    for s in r['segments']:
        new.append(s)
        if '不得受不語法' in (s.get('source') or ''):
            for n in NEW_SEGS:
                new.append(dict(label=n['label'], source=n['source'],
                                translation=n['translation'],
                                display_source=n['source']))
            log.append('業疏-G21 補 4 段（2 記文＋2 疏文）')
    r['segments'] = new
    r['source'] = ''.join((s.get('source') or '') for s in new)
    r['display_source'] = ''.join((s.get('display_source') or '') for s in new)
    r['translation'] = ''.join((s.get('translation') or '') for s in new)

    dump(xs_rows, XS)
    dump(zc_rows, ZC)
    dump(ys_rows, YS)
    for x in log:
        print('✔', x)


if __name__ == '__main__':
    main()
