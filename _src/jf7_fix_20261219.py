# -*- coding: utf-8 -*-
"""jf7：2026-12-19 第五轮 REVIEW 修正（戒疏定稿）。

逐项：
1. 15a_0052 错贴 0060 译文 → 依原文重译。
2. 11a_0024 删除白話末尾 AI 回覆語；14c_0067 删除「# 問題檢視與修正說明」。
3. 删 JE-G09（与 11b_0043 重复）；11b_0043 标签改律文、去校按前缀；
   11b_0044 标签改疏文、去校按前缀。
4. JE-G10 拆出記文段；11b_0059 修「疏】」→「【疏】」、删 seg2 断尾重复。
5. 11a_0055 律文从疏文拆回；14b_0025 去重（留律文段）。
6. 15a_0001 移至 15a_0006 之后，raw 坐标改 280870。
7. 114 个空律文段补译（76 个唯一原文）。
8. 清除冗余前缀；11c_0004 引号归位。
"""
import io
import json
import os
import re
import shutil

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(B, '定稿', 'jieshu.jsonl')
BAK = os.path.join(B, '定稿', '_舊_jieshu_before_jf7_20261219.jsonl')

HAN = re.compile(r'[\u4e00-\u9fff]')


def han(s):
    return ''.join(HAN.findall(s or ''))


def load():
    with io.open(P, encoding='utf-8') as f:
        return [json.loads(x) for x in f if x.strip()]


def dump(rows):
    with io.open(P, 'w', encoding='utf-8', newline='\n') as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + '\n')


def sync_row_text(r):
    """segments 变了之后，同步 row.source / translation / display_source（若原本等于拼接）。"""
    segs = r['segments']
    new_src = ''.join(s.get('source', '') for s in segs)
    new_disp = ''.join(s.get('display_source', s.get('source', '')) for s in segs)
    new_tr = ''.join(s.get('translation', '') for s in segs)
    r['source'] = new_src
    r['display_source'] = new_disp
    r['translation'] = new_tr
    r['raw_end'] = r['raw_start'] + len(han(new_src))


# 76 个唯一空律文原文 → 译文
LÜ_TR = {
    '諸賢咸共聽。譬如人毀足，不堪有所涉，\n毀戒亦如是，不得生天人。欲得生天上，\n若生人中者，常當護戒足，勿令有毀損。\n如御入險道，失轄折軸憂，毀戒亦如是，\n死時懷恐懼。如人自照鏡，好醜生欣慼，\n說戒亦如是，全毀生憂喜。如兩陣共戰，\n勇怯有進退，說戒亦如是，淨穢生安畏。':
        '「諸位賢者，請大家一同諦聽。好比有人毀傷了雙足，就無法行走跋涉。毀犯戒行的人也是這樣，不能生到天上人間。想要生於天上，或生於人間的人，應當恆常守護戒足，不要讓它有所毀損。就像駕車的人駛入險惡的道路，因車轄脫落、車軸折斷而憂懼。毀犯戒行的人也是這樣，臨死之時心懷恐懼。就像人自己照鏡子，容貌美好便歡喜，醜陋便憂傷。說戒也是這樣，持戒完具的人歡喜，毀犯戒行的人憂愁。就像兩軍對陣交戰，勇敢的向前進，怯懦的向後退。說戒也是這樣，清淨的人安穩，染污的人畏懼。」',
    '眾聖佛為最，一切眾律中，《戒經》為上最；\n如來立禁戒，半月半月說。':
        '「在一切聖者之中，佛是最尊上的；在一切律之中，《戒經》是最上第一的。如來制定了禁戒，每半個月誦說一次。」',
    '和合？': '「（僧眾）和合嗎？」',
    '大德僧聽！': '「大德僧眾，請聽！」',
    '布薩說戒。': '「舉行布薩說戒。」',
    '諸大德！我已說「戒經序」。\n今問諸大德：是中清淨不？\n諸大德！是中清淨，默然故。是事如是持。':
        '「各位大德！我已宣說了『戒經序』。現在請問各位大德：在座的僧眾是否清淨？」〔連說三遍。〕「各位大德！在座的僧眾都是清淨的，因為默然的緣故。這件事就應當如此受持。」',
    '共比丘。': '「（與）諸比丘（同戒）。」',
    '同戒。': '「（共）同戒法。」',
    '不共住。': '「不與僧眾共住。」',
    '二、大盜戒。': '「第二、大盜戒。」',
    '不與。': '「（物主）不給與。」',
    '盜心取。': '「以盜心取。」',
    '三、大殺戒。': '「第三、大殺戒。」',
    '人命。': '「（斷）人命。」',
    '是比丘波羅夷。': '「這樣的比丘犯了波羅夷罪。」',
    '四、大妄語戒。': '「第四、大妄語戒。」',
    '除增上慢。': '「（但）除增上慢。」',
    '僧伽婆尸沙。': '「犯僧伽婆尸沙（僧殘）罪。」',
    '身。': '「（與女人）身（相觸）。」',
    '相觸。': '「（身）相觸。」',
    '「修善法。」': '「（為他）說『修習善法』。」',
    '五、媒人戒。': '「第五、媒人戒。」',
    '無主。': '「（房舍）無主。」',
    '無難處。': '「（於）無難處。」',
    '無妨處。': '「（於）無妨處。」',
    '有主。': '「（房舍）有主。」',
    '非波羅夷比丘。': '「（被誹謗者）非犯波羅夷的比丘。」',
    '和合僧。': '「和合僧。」',
    '堅持不捨。': '「堅持不捨。」',
    '是比丘如是諫時，堅持不捨。': '「這名比丘在被這樣勸諫時，仍然堅持不捨。」',
    '若比丘。': '「若有比丘。」',
    '露處不定戒。': '「露處不定戒。」',
    '畜長衣。': '「畜長衣。」',
    '尼薩耆波逸提。': '「犯尼薩耆波逸提（捨墮）罪。」',
    '若比丘，衣已竟。': '「若有比丘，衣已竟（三衣已具足）。」',
    '迦絺那衣已出。': '「迦絺那衣（功德衣）已出（出期已結束）。」',
    '四、取非親尼衣戒。': '「第四、取非親尼衣戒。」',
    '取衣。': '「取衣。」',
    '浣故衣。': '「浣洗故衣。」',
    '七、過分取衣戒。': '「第七、過分取衣戒。」',
    '〔比丘尼同僧犯。〕若不得衣，從所得衣價處，若自往，若遣使往，語言：「汝先遣使持衣價與某甲比丘，是比丘竟不得衣。汝還取，莫使失。」此是時。':
        '〔比丘尼違犯此戒，與比丘同樣結犯。〕如果仍得不到衣服，比丘應到當初送來衣價的施主那裡，或親自前往，或派遣使者前往，告訴他說：「你先前派使者帶著衣價要給某甲比丘，這位比丘終究沒有得到衣服。你把衣價取回去，不要讓它損失了。」這是合於時宜的作法。',
    '十二、黑毛臥具戒。': '「第十二、黑毛臥具戒。」',
    '十八、畜錢寶戒。': '「第十八、畜錢寶戒。」',
    '波逸提。': '「犯波逸提（墮）罪。」',
    '二十、販賣戒。': '「第二十、販賣戒。」',
    '販賣。': '「販賣。」',
    '不淨施。': '「未淨施。」',
    '齊十日。': '「限齊十日。」',
    '過者，尼薩耆波逸提。': '「超過期限者，犯尼薩耆波逸提（捨墮）罪。」',
    '若過畜者，尼薩耆波逸提。': '「若超過期限而畜者，犯尼薩耆波逸提（捨墮）罪。」',
    '若過者，尼薩耆波逸提。': '「若超過期限者，犯尼薩耆波逸提（捨墮）罪。」',
    '三十、迴僧物戒。': '「第三十、迴僧物戒。」',
    '同室。': '「同室。」',
    '宿者。': '「宿者。」',
    '法者。': '「法者。」',
    '地。': '「地。」',
    '沙門施衣時。': '「沙門施衣時。」',
    '此是時。': '「此是時。」',
    '不作餘食法。': '「不作餘食法。」',
    '受食。': '「受食。」',
    '食者，波逸提。': '「食者，犯波逸提罪。」',
    '食。': '「食。」',
    '而食者。': '「而食者。」',
    '若藥。': '「若藥。」',
    '是謂時。': '「是謂時。」',
    '若比丘，故。': '「若有比丘，故意。」',
    '言語者。': '「言語者。」',
    '作如是因緣，非餘。': '「作如是因緣，非餘。」',
    '若比丘，非時。': '「若有比丘，非時。」',
    '二、食尼指授食戒。': '「第二、食尼指授食戒。」',
    '著涅槃僧。': '「著涅槃僧（下裙）。」',
    '式叉迦羅尼。': '「犯式叉迦羅尼（應學法）罪。」',
    '比丘出聚然，不違戾他事，不觀作不作，\n但自觀身行，若正若不正。」':
        '比丘外出到聚落乞食（或乞食完從聚落返回僧園），也是這樣；不去違逆抵觸他人的事務，不去窺探評斷別人做了什麼、沒做什麼，\n只反觀檢視自己的行為（自身所行），看它是端正還是不正。」',
    '與如是教戒：「莫謂我涅槃，淨行者無護；\n\n我今說《戒經》，亦善說毗尼，我雖般涅槃，\n\n當視如世尊。此經久住世，佛法得熾盛；\n\n以是熾盛故，得入於涅槃。」':
        '（接續前文偈頌：）給予這樣的教誡：「不要認為我入涅槃之後，修持清淨梵行的人就失去了依護；我如今已宣說了《戒經》（波羅提木叉），也善巧地宣說了毗尼（廣律與行持儀軌），所以我雖然進入般涅槃，你們應當把這戒法看作如同世尊在世一般。這部《戒經》若能長久住於世間，佛法就能興隆昌盛；因為佛法如此興盛的緣故，修行者就能證得並趣入涅槃。」',
    '世界皆闇冥。當護持此戒，如犛牛愛尾；\n和合一處坐，如佛之所說。':
        '（接續前文偈頌：）整個世界全都陷入黑暗冥昧之中。應當謹慎護持這部戒法，就像犛牛愛惜自己的尾巴一樣；僧眾也應當和合共坐一處（舉行布薩），如同佛陀當初所宣說教導的那樣。',
    '所說諸功德，施一切眾生，皆共成佛道。':
        '（接續前文偈頌：）當中所宣說的一切功德，布施迴向給一切眾生，願大家共同成就佛道。',
}


def main():
    rows = load()
    if not os.path.exists(BAK):
        shutil.copyfile(P, BAK)
    bykey = {r['key']: r for r in rows}
    log = []

    # 1. 15a_0052 重译
    r = bykey['15a_卷三下之三_0052']
    assert r['segments'][0]['source'].startswith('「彼比丘應往僧捨')
    r['segments'][0]['translation'] = (
        '「那位比丘應當前往僧眾的住處（僧捨），取其中最下劣的鉢令其持用」，'
        '這是次第交換法中最下等的罰則。目的是為了折伏他的貪心，所以從上座依次向下交換（最下者歸他）。')
    r['segments'][1]['translation'] = (
        '第五，解釋疏文中的文句，這是第一科。首先點示戒文的文相，其中具含兩種作法：'
        '說「取最下」，是指先以單白羯磨次第交換；說「令持」，是指以白二羯磨制令其持用。'
        '「為」字以下，是顯示懲罰的用意（即為折伏其貪）。')
    r['translation'] = ''.join(s['translation'] for s in r['segments'])
    log.append('15a_0052 重譯')

    # 2. AI 殘留 / 標題殘留
    r = bykey['11a_卷三上之二_0024']
    tail = '\n已完成逐字比對《卍續藏·四分律含注戒本疏行宗記》（X0714）原典與白話譯文，以下依指定格式輸出修正結果，並在文末附上修正重點說明。'
    for s in r['segments']:
        if s['translation'].endswith(tail):
            s['translation'] = s['translation'][:-len(tail)]
    if r['translation'].endswith(tail):
        r['translation'] = r['translation'][:-len(tail)]
    log.append('11a_0024 去 AI 殘留')

    r = bykey['14c_卷三下之二_0067']
    for s in r['segments']:
        s['translation'] = s['translation'].replace('\n\n# 問題檢視與修正說明', '')
    r['translation'] = r['translation'].replace('\n\n# 問題檢視與修正說明', '')
    log.append('14c_0067 去標題殘留')

    # 3. 删 JE-G09；11b_0043/0044 标签
    rows = [x for x in rows if x['key'] != 'JE-G09']
    bykey.pop('JE-G09', None)
    r = bykey['11b_卷三上之二_0043']
    r['label'] = '律文'
    for s in r['segments']:
        s['label'] = '律文'
        s['translation'] = re.sub(r'^\[校按：[^\]]*\]\s*', '', s['translation'])
    r['translation'] = ''.join(s['translation'] for s in r['segments'])
    log.append('删 JE-G09；11b_0043 → 律文')

    r = bykey['11b_卷三上之二_0044']
    r['label'] = '疏文'
    for s in r['segments']:
        s['label'] = '疏文'
        s['translation'] = re.sub(r'^\[校按：[^\]]*\]\s*', '', s['translation'])
    r['translation'] = ''.join(s['translation'] for s in r['segments'])
    log.append('11b_0044 → 疏文')

    # 4. JE-G10 拆記文
    r = bykey['JE-G10']
    seg0 = r['segments'][0]
    src = seg0['source']
    cut = src.index('次八戒中。')
    tr = seg0['translation']
    cuttr = tr.index('\n\n在其次說明的這八條戒中')
    s0 = {'label': '疏文', 'source': src[:cut], 'translation': tr[:cuttr],
          'display_source': src[:cut]}
    s1 = {'label': '記文', 'source': src[cut:], 'translation': tr[cuttr + 2:],
          'display_source': src[cut:]}
    r['segments'] = [s0, s1]
    sync_row_text(r)
    log.append('JE-G10 拆記文')

    # 5. 11b_0059 修「疏】」+ 删 seg2
    r = bykey['11b_卷三上之二_0059']
    assert r['segments'][0]['source'].startswith('疏】')
    r['segments'][0]['source'] = '【' + r['segments'][0]['source']
    if r['segments'][0].get('display_source', '').startswith('疏】'):
        r['segments'][0]['display_source'] = '【' + r['segments'][0]['display_source']
    r['segments'] = r['segments'][:2]
    sync_row_text(r)
    log.append('11b_0059 修括號、删 seg2')

    # 6. 11a_0055 拆律文
    r = bykey['11a_卷三上之二_0055']
    seg0 = r['segments'][0]
    src = seg0['source']
    cut = src.index('就結十三章門中')
    tr = seg0['translation']
    cuttr = tr.index('\n\n在總結十三僧殘的章門中')
    s_lv = {'label': '律文', 'source': src[:cut], 'translation': tr[:cuttr],
            'display_source': src[:cut]}
    s_su = {'label': '疏文', 'source': src[cut:], 'translation': tr[cuttr + 2:],
            'display_source': src[cut:]}
    r['segments'] = [s_lv, s_su] + r['segments'][1:]
    sync_row_text(r)
    log.append('11a_0055 拆律文')

    # 7. 14b_0025 去重
    r = bykey['14b_卷三下之二_0025']
    segs = r['segments']
    assert segs[0]['label'] == '律文' and segs[1]['label'] == '疏文'
    assert segs[0]['source'] == segs[1]['source']
    segs[0]['translation'] = segs[1]['translation']
    segs[0]['display_source'] = segs[1].get('display_source', segs[1]['source'])
    r['segments'] = [segs[0]]
    r['label'] = '律文'
    sync_row_text(r)
    log.append('14b_0025 去重')

    # 8. 15a_0001 移位
    r1 = bykey['15a_卷三下之三_0001']
    r1['raw_start'] = 280870
    r1['raw_end'] = 280870 + len(han(r1['source']))
    rows = [x for x in rows if x['key'] != '15a_卷三下之三_0001']
    idx6 = next(i for i, x in enumerate(rows) if x['key'] == '15a_卷三下之三_0006')
    rows.insert(idx6 + 1, r1)
    log.append('15a_0001 移至 15a_0006 後')

    # 9. 补 114 个空律文
    filled = 0
    missing = set()
    for r in rows:
        segs = r.get('segments', [])
        old_cat = ''.join(s.get('translation', '') for s in segs)
        row_derived = (r['translation'] == old_cat)
        changed = False
        for s in segs:
            if s.get('label') == '律文' and not (s.get('translation') or '').strip():
                src = s['source']
                if src in LÜ_TR:
                    s['translation'] = LÜ_TR[src]
                    filled += 1
                    changed = True
                else:
                    missing.add(src)
        if changed and row_derived:
            r['translation'] = ''.join(s.get('translation', '') for s in segs)
    log.append('空律文补译 %d 段' % filled)
    if missing:
        log.append('未匹配律文 %d: %r' % (len(missing), list(missing)[:5]))

    # 10. 14a_0007/0008：律文已独立成段，seg1 去掉〔律文〕…〔疏文〕前缀
    for k in ('14a_卷三下之二_0007', '14a_卷三下之二_0008'):
        r = bykey[k]
        s1 = r['segments'][1]
        s1['translation'] = re.sub(r'^〔律文〕[^\n]*\n\n〔疏文〕', '', s1['translation'])
        r['translation'] = ''.join(s.get('translation', '') for s in r['segments'])

    # 11. 清冗余前缀
    def strip_prefix(r, segidx, pref):
        s = r['segments'][segidx]
        if s['translation'].startswith(pref):
            s['translation'] = s['translation'][len(pref):]
            r['translation'] = ''.join(x.get('translation', '') for x in r['segments'])

    strip_prefix(bykey['08b_卷二下之一_0053'], 0, '【註文】\n')
    strip_prefix(bykey['09b_卷二下之二_0046'], 0, '【註文】\n')
    r = bykey['18b_卷四上之三_0010']
    r['segments'][1]['translation'] = r['segments'][1]['translation'].replace('【註文】中說', '註文中說', 1)
    r['translation'] = ''.join(x.get('translation', '') for x in r['segments'])
    for k in ('21b_卷四下之三_0008', '21b_卷四下之三_0011', '21b_卷四下之三_0012'):
        r = bykey[k]
        for s in r['segments']:
            for pref in ('〔疏文〕', '〔記文〕'):
                if s['translation'].startswith(pref):
                    s['translation'] = s['translation'][len(pref):]
        r['translation'] = ''.join(x.get('translation', '') for x in r['segments'])
    log.append('清冗余前缀')

    # 12. 11c_0004 引号归位
    r = bykey['11c_卷三上之二_0004']
    s0, s1 = r['segments'][0], r['segments'][1]
    if not s0['translation'].endswith('」') and s1['translation'].startswith('」'):
        s0['translation'] = s0['translation'] + '」'
        s1['translation'] = s1['translation'][1:].lstrip('\n')
        r['translation'] = ''.join(x.get('translation', '') for x in r['segments'])
        log.append('11c_0004 引号归位')

    # 21b_0060 清 markdown 星号
    r = bykey['21b_卷四下之三_0060']
    for s in r['segments']:
        s['translation'] = s['translation'].replace('*〔按：', '〔按：').replace('〕*', '〕')
    r['translation'] = ''.join(x.get('translation', '') for x in r['segments'])

    dump(rows)
    print('rows', len(rows))
    for x in log:
        print(' -', x)


if __name__ == '__main__':
    main()
