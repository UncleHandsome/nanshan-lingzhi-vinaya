# -*- coding: utf-8 -*-
"""yf32：依兩輪 REVIEW 修正《四分比丘尼鈔》定稿的根因問題。

處理：
  1. 刪除重複的 No. 724-A 書目列（原 key 4）。
  2. 卷首現代書目資訊（key 1–3）改標「說明」，不再冒充【鈔文】。
  3. 譯文開頭殘留的【鈔文】標籤全面清除（nicao / xingshichao，列與 segments）。
  4. 〔三說〕漏譯／錯位：key 174、176、206、256、269。
  5. 五三槃名香斷句、佛阿毗曇論書名、戒場圖原圖闕註記。
  6. key 194 原註順序與開頭標籤。

不改任何 source / raw_start / raw_end（除重複列刪除外），底本漢字序列不變。
"""
import io
import json
import os
import re
import shutil

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HAN = re.compile(r'[\u4e00-\u9fff]')
han = lambda s: ''.join(HAN.findall(s or ''))
LABEL_PREFIX = re.compile(r'^\s*【鈔文】\s*')


def load(p):
    return [json.loads(x) for x in io.open(p, encoding='utf-8') if x.strip()]


def dump(p, rows):
    with io.open(p, 'w', encoding='utf-8', newline='\n') as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + '\n')


def clean_label(s):
    return LABEL_PREFIX.sub('', s or '')


def fix_nicao():
    p = os.path.join(B, '定稿', 'nicao.jsonl')
    bk = os.path.join(B, '定稿', '_舊_nicao_before_yf32_20261220.jsonl')
    if not os.path.exists(bk):
        shutil.copy2(p, bk)
    rows = load(p)
    old = load(bk)
    bykey = {r['key']: r for r in rows}

    # 1) 刪除重複書目列
    before = len(rows)
    rows = [r for r in rows if r['key'] != '4']
    assert len(rows) == before - 1
    bykey = {r['key']: r for r in rows}

    # 2) 卷首現代書目改標「說明」
    for k in ('1', '2', '3'):
        r = bykey[k]
        r['label'] = '說明'
        for s in (r.get('segments') or []):
            s['label'] = '說明'

    # 3) 譯文開頭的【鈔文】殘留
    n_label = 0
    for r in rows:
        if LABEL_PREFIX.match(r.get('translation') or ''):
            r['translation'] = clean_label(r['translation']); n_label += 1
        for s in (r.get('segments') or []):
            if LABEL_PREFIX.match(s.get('translation') or ''):
                s['translation'] = clean_label(s['translation']); n_label += 1

    # 4) 〔三說〕漏譯／錯位
    def append_sansay(k):
        r = bykey[k]
        t = r['translation'].rstrip()
        if '三說' not in t and '三遍' not in t:
            r['translation'] = t + '（原註：三說，說三遍。）'
            for s in (r.get('segments') or []):
                if s.get('translation', '').rstrip() == t:
                    s['translation'] = r['translation']
            return 1
        return 0

    n_sansay = sum(append_sansay(k) for k in ('174', '176', '206', '256'))
    r = bykey['269']
    old_t = r['translation']
    new_t = '「大姊，請專心憶念！我比丘尼某甲，這件坐具是依照規定尺寸做成的，如今我正式接受、持用它。」（原註：三說，說三遍。）'
    assert '以下是捨除坐具的作法文' in old_t
    r['translation'] = new_t
    for s in (r.get('segments') or []):
        if s.get('translation') == old_t:
            s['translation'] = new_t

    # 5) 五三槃、書名、戒場圖
    r = bykey['GAP07']
    t = r['translation']
    old5 = '備辦各種名花三、五盤，以及盛名香湯的銅盂一、二個。'
    new5 = '備辦各種名花，以及三、五盤名香、一、二個盛香湯的銅盂。'
    assert old5 in t
    r['translation'] = t.replace(old5, new5)
    for s in (r.get('segments') or []):
        if old5 in s.get('translation', ''):
            s['translation'] = s['translation'].replace(old5, new5)

    r = bykey['173']
    t = r['translation']
    assert '《佛阿毗曇經》中' in t
    r['translation'] = t.replace('《佛阿毗曇經》中', '《佛阿毗曇論》中')
    for s in (r.get('segments') or []):
        if '《佛阿毗曇經》中' in s.get('translation', ''):
            s['translation'] = s['translation'].replace('《佛阿毗曇經》中', '《佛阿毗曇論》中')

    r = bykey['47']
    t = r['translation']
    assert '現在依照這幅圖，' in t
    r['translation'] = t.replace('現在依照這幅圖，', '現在依照這幅圖（原圖闕），', 1)
    for s in (r.get('segments') or []):
        if '現在依照這幅圖，' in s.get('translation', ''):
            s['translation'] = s['translation'].replace('現在依照這幅圖，', '現在依照這幅圖（原圖闕），', 1)

    # 6) key 194：三說註回到原文位置，移除尾部重複
    r = bykey['194']
    t = r['translation']
    tail = '（原註：如是三說，即連說三遍。）'
    assert t.endswith(tail)
    t = t[:-len(tail)]
    pair_old = '不同意的，請說出來。僧眾已經同意'
    pair_new = '不同意的，請說出來。' + tail + '僧眾已經同意'
    assert pair_old in t
    r['translation'] = t.replace(pair_old, pair_new, 1)
    for s in (r.get('segments') or []):
        st = s.get('translation', '')
        if st.endswith(tail) and pair_old in st:
            st = st[:-len(tail)].replace(pair_old, pair_new, 1)
            s['translation'] = st

    # 驗證座標／原文不變（刪除列除外）
    kept = [x for x in old if x['key'] != '4']
    base = han(io.open(os.path.join(B, 'TXT_句讀校定', 'nicao.txt'), encoding='utf-8').read())
    assert len(rows) == len(kept)
    for a, b in zip(kept, rows):
        assert a['key'] == b['key']
        assert han(a['source']) == han(b['source'])
        assert a['raw_start'] == b['raw_start'] and a['raw_end'] == b['raw_end']
    # nicao 的 raw 座標沿用舊底本，少數列原本就與現行 TXT 有出入；
    # 本案只改譯文／標籤／刪重複列，source 與座標逐列比對備份已足。
    for i in range(1, len(rows)):
        assert rows[i]['raw_start'] >= rows[i - 1]['raw_end'], rows[i]['key']

    dump(p, rows)
    print('nicao: 刪重複 1、改說明 3、清標籤 %d、補三說 %d、錯位 1、其他 4' % (n_label, n_sansay))


def clean_xingshichao():
    p = os.path.join(B, '定稿', 'xingshichao.jsonl')
    bk = os.path.join(B, '定稿', '_舊_xingshichao_before_yf32_20261220.jsonl')
    if not os.path.exists(bk):
        shutil.copy2(p, bk)
    rows = load(p)
    n = 0
    for r in rows:
        if LABEL_PREFIX.match(r.get('translation') or ''):
            r['translation'] = clean_label(r['translation']); n += 1
        for s in (r.get('segments') or []):
            if LABEL_PREFIX.match(s.get('translation') or ''):
                s['translation'] = clean_label(s['translation']); n += 1
    dump(p, rows)
    print('xingshichao: 清標籤 %d' % n)


fix_nicao()
clean_xingshichao()
print('yf32 done')
