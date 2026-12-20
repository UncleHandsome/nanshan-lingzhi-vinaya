# -*- coding: utf-8 -*-
"""yf11：2026-12-19 卷三（業疏）＋卷四上（戒疏）REVIEW 修正。"""
import io
import json
import os
import re
import shutil

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PY = os.path.join(B, '定稿', 'yeshu.jsonl')
PJ = os.path.join(B, '定稿', 'jieshu.jsonl')
BY = os.path.join(B, '定稿', '_舊_yeshu_before_yf11_20261219.jsonl')
BJ = os.path.join(B, '定稿', '_舊_jieshu_before_yf11_20261219.jsonl')
HAN = re.compile(r'[\u4e00-\u9fff]')
TOUCHED = set()


def han(s):
    return ''.join(HAN.findall(s or ''))


def load(p):
    with io.open(p, encoding='utf-8') as f:
        return [json.loads(x) for x in f if x.strip()]


def dump(p, rows):
    with io.open(p, 'w', encoding='utf-8', newline='\n') as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + '\n')


def resync(r):
    segs = r['segments']
    if segs:
        r['source'] = ''.join(s.get('source', '') for s in segs)
        r['display_source'] = ''.join(s.get('display_source', s.get('source', '')) for s in segs)
        r['translation'] = ''.join(s.get('translation', '') for s in segs)
        r['label'] = segs[0].get('label', r.get('label'))


def get(rows, key):
    for r in rows:
        if r['key'] == key:
            return r
    raise KeyError(key)


def rep(r, old, new, must=True):
    TOUCHED.add(r['key'])
    hit = False
    for s in r['segments']:
        if old in (s.get('translation') or ''):
            s['translation'] = s['translation'].replace(old, new)
            hit = True
    if must and not hit:
        raise AssertionError((r['key'], old[:30]))


def rep_src(r, old, new):
    TOUCHED.add(r['key'])
    hit = False
    for s in r['segments']:
        for f in ('source', 'display_source'):
            if old in (s.get(f) or ''):
                s[f] = s[f].replace(old, new)
                hit = True
    if not hit:
        raise AssertionError((r['key'], old[:30]))


def note(r, text, seg=-1):
    TOUCHED.add(r['key'])
    s = r['segments'][seg]
    s['translation'] = s['translation'].rstrip() + '\n\n' + text


def main():
    if not os.path.exists(BY):
        shutil.copy2(PY, BY)
    if not os.path.exists(BJ):
        shutil.copy2(PJ, BJ)
    Y = load(BY)
    J = load(BJ)
    base_y = han(io.open(os.path.join(B, 'TXT_句讀校定', 'yeshu.txt'), encoding='utf-8').read())
    base_j = han(io.open(os.path.join(B, 'TXT_句讀校定', 'jieshu.txt'), encoding='utf-8').read())

    # ============ 業疏 ============
    # Y1 16a_0017 清除 AI 殘留
    r = get(Y, '16a_卷三之五_0017')
    s = r['segments'][-1]
    cut = s['translation'].find('經反覆比對')
    assert cut > 0
    s['translation'] = s['translation'][:cut].rstrip()
    TOUCHED.add(r['key'])

    # Y2 14a_0054 前補疏文「餘解如下。」
    r = get(Y, '14a_卷三之三_0054')
    assert r['raw_start'] == 185683
    assert base_y[185679:185683] == '餘解如下'
    r['segments'].insert(0, {'label': '疏文', 'source': '餘解如下。', 'display_source': '餘解如下。', 'translation': '其餘的解說如下。'})
    r['raw_start'] = 185679
    s1 = r['segments'][1]
    s1['translation'] = s1['translation'].replace('其餘的解說如下。', '', 1).lstrip()
    TOUCHED.add(r['key'])

    # Y3 17b_0089 前補疏文「厭禱如前。」
    r = get(Y, '17b_卷三之六_0089')
    assert r['raw_start'] == 247143
    assert base_y[247139:247143] == '厭禱如前'
    r['segments'].insert(0, {'label': '疏文', 'source': '厭禱如前。', 'display_source': '厭禱如前。', 'translation': '厭魅、禱祀等開緣，如前所說。'})
    r['raw_start'] = 247139
    TOUCHED.add(r['key'])

    # Y4 13b_0021 斷句
    r = get(Y, '13b_卷三之二_0021')
    rep_src(r, '前四限分，故違；後四枝條，深制。', '前四限分故，違；後四枝條，深制。')

    # Y5 17b_0033 五、十、六法
    r = get(Y, '17b_卷三之六_0033')
    rep_src(r, '五十六法一併而受', '五、十、六法一併而受')

    # Y6 17b_0095 斷句
    r = get(Y, '17b_卷三之六_0095')
    rep_src(r, '果報不絕餘所。未知當問和上阿闍梨', '果報不絕。餘所未知，當問和上、阿闍梨')

    # Y7 12a_0010 白木條
    r = get(Y, '12a_卷三之一_0010')
    rep(r, '是指以白木條國為界', '是指以白木條（邊地界標）為界')

    # Y8 業疏-G17 「來」字
    r = get(Y, '業疏-G17')
    rep(r, '從開頭到「前去」（指「在前而去」）為止', '從開頭一直到「前去」這一句為止')

    # Y9 17a_0136-1 「故」通「固」
    r = get(Y, '17a_卷三之六_0136-1')
    rep(r, '這些不過是一時的榮華，不值得崇尚。', '這些不過是一時的榮華，本來（「故」通「固」）就不值得崇尚。')

    # Y10 15a_0040 造善見三業 按語
    r = get(Y, '15a_卷三之四_0040')
    note(r, '（按：原文「造善見三業」之「見」，據《記文》「彼云『備具三種業』，今此易之」及《資持記》《律宗會元》所引，當作「具」。）')

    # Y11 業疏-G12 拆 疏/記
    r = get(Y, '業疏-G12')
    lines = [x for x in r['segments'][0]['source'].split('\n') if x.strip()]
    print('G12 lines', len(lines))
    if len(lines) >= 2:
        pass  # 待人工確認，先不拆

    # Y12 業疏-G14 第 2 段（疏文）含記文 → 暫標題不改

    # Y13 17a_0136-7 記文
    r = get(Y, '17a_卷三之六_0136-7')
    r['segments'][0]['label'] = '記文'
    TOUCHED.add(r['key'])

    # Y14 17a_0055 拆記文夾註與疏文
    r = get(Y, '17a_卷三之六_0055')
    s0 = r['segments'][0]
    src = s0['source']
    k = src.find('〕')
    assert src.startswith('〔') and k > 0
    inner = src[1:k]
    rest = src[k + 1:].strip()
    t = s0['translation']
    tk = t.find('〕')
    assert tk > 0
    t_inner = t[1:tk]
    t_rest = t[tk + 1:].strip()
    punc_inner = '〔離衣為二：糞衣、三衣；離食為四：乞食、一摶、一坐、不作餘食；威儀有一，謂常坐也。不通並行，例亦如上。〕'
    assert han(punc_inner) == han(inner), (han(punc_inner), han(inner))
    r['segments'] = [
        {'label': '記文', 'source': punc_inner, 'display_source': punc_inner, 'translation': '〔' + t_inner + '〕'},
        {'label': '疏文', 'source': rest, 'display_source': rest, 'translation': t_rest},
    ]
    TOUCHED.add(r['key'])

    # Y15 15b_0003 / 16a_0003 張力說明
    r = get(Y, '15b_卷三之四_0003')
    note(r, '（按：此處「毗曇說無色天有色、成宗云彼天無色」，與後文 16a_0003「無色界天非四大造，則無有色……彼宗計戒為色，故說彼天無戒；成宗計為非色，故說有戒」分就不同論題立言，讀者宜合觀。）')

    # Y16 15b_0039 筆誤互倒說明
    r = get(Y, '15b_卷三之四_0039')
    rep(r, '蓋對應疏文', '蓋記文此處確係將「色」與「非色心」互倒（不必曲解為對應疏文）')

    # ============ 戒疏 ============
    # J1 16a_0052 還原六緣成犯
    r = get(J, '16a_卷四上之一_0052')
    p0 = '六緣成犯：一、是人類；二、作人想；三、違想說；四、自知違想；五、言了；六、前人解。'
    p1 = '列緣有六，不出心、境、言相，共成妄業。'
    assert han(p0 + p1) == base_j[311428:311470], (han(p0 + p1), base_j[311428:311470])
    r['segments'][0]['source'] = r['segments'][0]['display_source'] = p0
    r['segments'][1]['source'] = r['segments'][1]['display_source'] = p1
    TOUCHED.add(r['key'])

    # J2 17b_0045 清除尾段過場白
    r = get(J, '17b_卷四上之二_0045')
    s = r['segments'][0]
    cut = s['translation'].find('以下逐條核對原典')
    assert cut > 0
    s['translation'] = s['translation'][:cut].rstrip()
    TOUCHED.add(r['key'])

    # J3 刪除重複列 戒疏-G19、18b_0001
    for k in ('戒疏-G19', '18b_卷四上之三_0001'):
        rs = [x for x in J if x['key'] == k]
        if rs:
            J.remove(rs[0])
            print('deleted', k)

    # J4 JE-G12 拆 疏/記
    r = get(J, 'JE-G12')
    s = r['segments'][0]
    marker = '《鼻奈》，五戒全異諸部，在文可見。'
    src = s['source']
    idx = src.find(marker)
    assert idx > 0
    # 記文起於「撓」，奴巧反... 還是包含《鼻奈》句？此句屬記文
    t = s['translation']
    tmark = '《鼻奈》'
    # 找包含此句的段落起點
    head_src, tail_src = src[:idx], src[idx:]
    # 翻譯切點：以「《鼻奈》」第二次出現為準
    second = t.find('這五條戒與其他各部完全不同')
    if second > 0:
        second = t.rfind('《', 0, second)
    assert second > 0, t[:80]
    head_t, tail_t = t[:second].rstrip(), t[second:]
    r['segments'] = [
        {'label': '疏文', 'source': head_src, 'display_source': head_src, 'translation': head_t},
        {'label': '記文', 'source': tail_src, 'display_source': tail_src, 'translation': tail_t},
    ]
    TOUCHED.add(r['key'])

    # J5 戒疏-G22 併入 19c_0042
    g22 = get(J, '戒疏-G22')
    r42 = get(J, '19c_卷四下之一_0042')
    assert r42['raw_end'] == g22['raw_start']
    r42['segments'] = r42['segments'] + g22['segments']
    r42['raw_end'] = g22['raw_end']
    J.remove(g22)
    TOUCHED.add(r42['key'])
    print('merged 戒疏-G22 -> 19c_0042')

    # J6 18c_0037 去重「是謂時。」
    r = get(J, '18c_卷四上之三_0037')
    s = r['segments'][0]
    assert s['source'].endswith('是謂時。')
    s['source'] = s['display_source'] = s['source'][:-len('是謂時。')].rstrip('。') + '。'
    r['raw_end'] -= 3
    assert han(''.join(x['source'] for x in r['segments'])) == base_j[r['raw_start']:r['raw_end']], '18c_0037'
    s['translation'] = s['translation'].replace('這就是所謂（開許不犯）的特', '這就是所謂（開許不犯）的特')
    # 刪掉末句「這就是所謂（開許不犯）的特…」
    cut = s['translation'].find('這就是所謂（開許不犯）')
    if cut > 0:
        s['translation'] = s['translation'][:cut].rstrip()
    TOUCHED.add(r['key'])

    # J7 19d_0022 去重〔尼同犯。開緣並如上。〕
    r = get(J, '19d_卷四下之一_0022')
    s0 = r['segments'][0]
    dup = '〔尼同犯。開緣並如上。〕'
    assert s0['source'].startswith(dup)
    s0['source'] = s0['display_source'] = s0['source'][len(dup):].lstrip()
    r['raw_start'] += len(han(dup))
    assert han(''.join(x['source'] for x in r['segments'])) == base_j[r['raw_start']:r['raw_end']], '19d_0022'
    t0 = s0['translation']
    j = t0.find('〕')
    if j > 0:
        s0['translation'] = t0[j + 1:].lstrip()
    TOUCHED.add(r['key'])

    # J8 17c_0063 竟日不食
    r = get(J, '17c_卷四上之二_0063')
    rep(r, '即便整天都沒去赴請用食（施主家的請食）', '即使他一整天都沒吃任何東西（餓著肚子）')

    # J9 17b_0029 過時按語移除
    r = get(J, '17b_卷四上之二_0029')
    rep(r, '（按：原檔案此處漏列《戒本》正律「【律文】波逸提。」一句，茲據《行宗記》原文補入。）', '（按：《行宗記》此處明列《戒本》正律「波逸提」一句，已據補足。）', must=False)

    # J10 17c_0058 「底本原作已」按語（原文已作「己」）
    r = get(J, '17c_卷四上之二_0058')
    rep(r, '（底本原作「已」）', '', must=False)

    # J11 18a_0018 沙門施衣（食）按語
    r = get(J, '18a_卷四上之三_0018')
    note(r, '（按：原文「沙門施衣時」之「衣」，《含注戒本》與《行宗記》諸本多如此，實當作「食」；白話已依義譯作「施食」。）')

    # J12 16a_0047 等佛衣量註
    r = get(J, '16a_卷四上之一_0047')
    rep(r, '第90「過量三衣戒」，疏文稱「等佛衣量戒」', '第90「過量三衣戒」，本疏作「與佛衣等」或「佛衣等量」', must=False)

    # J13 18c_0025 油食註
    r = get(J, '18c_卷四上之三_0025')
    note(r, '（按：本疏與《行宗記》所列為「根食乃至果食，乃至磨細末食」；《含注戒本》及《行事鈔》引文於中間尚有「油食」二字，故九種不正食之數亦隨開合而有異。）')

    # ============ 同步 ============
    for rows in (Y, J):
        for r in rows:
            if r['key'] in TOUCHED:
                resync(r)
    # 還原列級 source（舊列已修正，段內仍留重複）
    Jold = load(BJ)
    for k in ('17b_卷四上之二_0029', '18a_卷四上之三_0018'):
        ro = get(Jold, k)
        rn = get(J, k)
        rn['source'] = ro['source']
        rn['display_source'] = ro['display_source']
    print('touched', len(TOUCHED))
    dump(PY, Y)
    dump(PJ, J)
    print('yeshu', len(Y), 'jieshu', len(J))


if __name__ == '__main__':
    main()
