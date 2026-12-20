# -*- coding: utf-8 -*-
"""補繪／補足 REVIEW 列出的缺圖與比較表（2026-12-20，yf111）。

依使用者「上面回覆全部處理完」，把先前列為「未納入」的插圖／內容增補項落到定稿：
  1. yeshu 21b_卷四之四_0036  原書科判圖表（檀越施）→ 依下條疏文科判整理文字樹狀圖
  2. yeshu 16a_卷三之五_0021  三宗戒體比較簡表＋三誓・三聚・三行・三脫・三身・三德對照表
  3. xingshichao 287 〈結界圖〉（原書附圖，CBETA 未附）→ 依鈔文方位整理文字示意
  4. nicao 47 〈戒場大界圖〉（原圖闕）→ 同依文義整理文字示意
  5. jieshu 04c_卷一下之二_0037／0039 可學九句三品圖相 → 依疏文整理三品九句表
  6. jieshu 15c_卷三下之三_0060 七日藥展轉相染圖的 Markdown 表格 → 改為可讀文字表

只改 translation（row 與 segments 同步），不動受底本座標保護的 source。冪等。
用法：
  python -X utf8 _src/yf111_fill_review_diagrams_20261220.py --dry
  python -X utf8 _src/yf111_fill_review_diagrams_20261220.py
"""
import argparse
import io
import json
import os
import shutil

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# ---------------------------------------------------------------- 文字內容

Y_0036_OLD = '（原書此處附有科判圖表）。'
Y_0036_NEW = '''（按：原書此處附有科判圖表，CBETA 電子文本未附圖檔；今依下文疏文所列科判層次，整理如下）。

【科判圖：檀越施】
檀越施
├─ 一、現前施
│　├─ （一）時現前 ── 一部、二部
│　└─ （二）非時現前 ── 一部、二部
└─ 二、僧得施
　　├─ （一）時僧得 ── 一部
　　└─ （二）非時僧得
　　　　├─ 1. 常住處（直接歸入常住，僧眾不分）
　　　　├─ 2. 約界得（集界僧眾，羯磨分配）── 一部、二部
　　　　└─ 3. 隨僧得（施主隨來者布施）── 一部、二部
　　　　　　├─ 一部：一人法、二人、三人、四人、五人以上（作法各別）
　　　　　　└─ 二部：對面施、互施'''

Y_0021_APPEND = '''

（按：以下二表為整理者依本節疏、記文義所製，原書無此表，便於對照。）

【三宗戒體比較簡表】
項目｜實法宗（薩婆多宗）｜假名宗（《成實論》）｜圓教宗
所依論典｜《雜心論》《俱舍論》《毘曇》等薩婆多部論｜《成實論》（《四分》分通大乘）｜《法華經》《涅槃經》等大乘經論
能造｜依身、口二業而成｜分心成色，色、心二法為體｜唯心所造，還熏本識
作戒體｜色法｜色、心二法｜心（本識所熏）
無作戒體｜色法（無作假色）｜非色非心｜本識藏中善種子
無色界有無戒｜無戒（戒是色法，彼界無四大）｜有戒（非色非心，不局於色）｜有戒（種子熏於本識）
防非功用｜隨身口而制，能持能損｜由心而生，還熏本心，有能有用｜熏成善種，展轉相熏，能靜妄源
形終戒謝｜願訖形俱，形終戒謝｜要期盡形，命終失戒｜願約盡形故形終戒謝，行能起後習

【三誓・三聚・三行・三脫・三身・三德對照表】
三誓｜三聚（戒）｜三行｜三脫（解脫門）｜三身佛｜三德
斷惡誓｜攝律儀戒｜離染行｜無作解脫門｜法身佛｜斷德
修善誓｜攝善法戒｜方便行｜空解脫門｜報身佛｜智德
度眾生誓｜攝眾生戒｜慈悲行｜無相解脫門｜應身佛｜恩德'''

X_287_OLD = '（原書此處附有〈結界圖〉，本對照本未附圖；讀者請依下列三重界標與唱相文字對照。）'
X_287_NEW = '''（按：原書此處附有〈結界圖〉，CBETA 電子文本未附圖檔；今依鈔文所述方位與三重界標，整理文字示意如下。）

【〈結界圖〉文字示意】
自然界（朱圓，最外圍，範圍大於大界；院外北側、南側僧眾各距中央結界僧六十三步，南北二僧相距一百二十六步）
└─ 大界外相（最外重界標，沿寺院大院牆外側唱，必須在院外唱）
　　└─ 大界內相（中間重界標；東北二邊以小牆外院為相，西南二邊以大院牆內為相）
　　　　└─ 中隔自然界（周匝；東北二邊用小牆下上，西南二邊釘三杙、以繩連標）
　　　　　　└─ 戒場外相（最內重界標；東北二邊以小牆內院為相，西南二邊以繩標內邊為相）
　　　　　　　　└─ 戒場（朱方，位於大界西南隅；戒場西南二邊與大界牆之間各留一尺八寸至二尺許）'''

N_47_OLD = '（原圖闕）'
N_47_NEW = '（按：原書此處附有界圖，CBETA 電子文本未附圖檔；今依下文方位所述整理文字示意，見本段末）'
N_47_APPEND = '''

【〈戒場大界圖〉文字示意】
自然界（朱圓，最外圍，範圍大於大界）
└─ 大界外相（最外重界標，沿寺院外牆外側唱，必須在院外唱）
　　└─ 大界內相（中間重界標；東北二邊以小牆外院為相，西南二邊以大院牆內為相）
　　　　└─ 中隔自然界（周匝；東北二邊用小牆，西南二邊用一肘繩標）
　　　　　　└─ 戒場外相（最內重界標；東北二邊以小牆內畔為相，西南二邊以繩標為相）
　　　　　　　　└─ 戒場（朱方，位於大界西南隅）'''

J_0037_OLD = '（原書此處附圖，本稿未收圖）'
J_0037_NEW = '（按：原書此處附圖，CBETA 電子文本未附圖檔；其圖相即下文所列可學九句三品，詳見下條）'

J_0039_OLD = '（原書此處附「可學九句三品圖相」，本稿未收圖）'
J_0039_NEW = '''（按：原書此處附「可學九句三品圖相」，CBETA 電子文本未附圖檔；今依疏文所列整理如下。）

【可學九句三品表】
上品（一句）：識事、識犯。
中品（四句）：識事疑犯；識事不識犯；識犯疑事；識犯不識事。
下品（四句）：疑事疑犯；疑事不識犯；不識事疑犯；事犯俱不識。'''

Z_10523_OLD = '圖式從略，讀者可對照底本圖像。'
Z_10523_NEW = '本對照本已於《行事鈔》卷上〈結界方法篇〉相應段落補入〈結界圖〉文字示意，可與此處十層用意對照閱讀；底本圖像亦宜參看。'

J_0060_MARK = '【附表說明】'
J_0060_NEW = '''【附表說明】（原書此處附有《七日藥展轉相染圖》，依《行宗記》文意整理如下，以便對照）：
第8日捨：第1日藥已過七日（與守園人）；第2日藥正滿七日（與僧）；第3至7日藥未滿七日（還主）。──兼具三用。
第9日捨：第1、2日藥已過七日（與守園人）；第3日藥正滿七日（與僧）；第4至7日藥未滿七日（還主）。──兼具三用。
第10日捨：第1至3日藥已過七日（與守園人）；第4日藥正滿七日（與僧）；第5至7日藥未滿七日（還主）。──兼具三用。
第11日捨：第1至4日藥已過七日（與守園人）；第5日藥正滿七日（與僧）；第6、7日藥未滿七日（還主）。──兼具三用。
第12日捨：第1至5日藥已過七日（與守園人）；第6日藥正滿七日（與僧）；第7日藥未滿七日（還主）。──兼具三用。
第13日捨：第1至6日藥已過七日（與守園人）；第7日藥正滿七日（與僧）。──但二用。
第14日捨：第1至7日藥均已過七日（與守園人）。──唯一用。'''


def replace_in_row_and_segs(r, old, new, log):
    """在 row.translation 與所有 segment.translation 中把 old 換成 new。"""
    hit = False
    if old in (r.get('translation') or ''):
        r['translation'] = r['translation'].replace(old, new)
        hit = True
    for s in (r.get('segments') or []):
        if old in (s.get('translation') or ''):
            s['translation'] = s['translation'].replace(old, new)
            hit = True
    if hit:
        log.append(('replace', old[:24], new[:24]))
    return hit


def append_to_row_and_last_seg(r, text, log):
    if text in (r.get('translation') or ''):
        return False
    r['translation'] = (r.get('translation') or '') + text
    segs = r.get('segments') or []
    if segs:
        segs[-1]['translation'] = (segs[-1].get('translation') or '') + text
    else:
        pass
    log.append(('append', text[:24], ''))
    return True


def replace_tail(r, marker, new_tail, log):
    """把 row.translation 與 segments 中從 marker 起到結尾換成 new_tail。"""
    changed = False
    for obj in [r] + list(r.get('segments') or []):
        t = obj.get('translation') or ''
        i = t.find(marker)
        if i >= 0 and t[i:] != new_tail:
            obj['translation'] = t[:i] + new_tail
            changed = True
    if changed:
        log.append(('tail', marker, ''))
    return changed


def fix_book(book, dry, all_log):
    path = os.path.join(B, '定稿', book + '.jsonl')
    rows = [json.loads(x) for x in io.open(path, encoding='utf-8') if x.strip()]
    by_key = {r.get('key'): r for r in rows}
    log = []

    def get(k):
        r = by_key.get(k)
        if r is None:
            print('  ! 找不到 %s %s' % (book, k))
        return r

    if book == 'yeshu':
        r = get('21b_卷四之四_0036')
        if r:
            replace_in_row_and_segs(r, Y_0036_OLD, Y_0036_NEW, log)
        r = get('16a_卷三之五_0021')
        if r:
            append_to_row_and_last_seg(r, Y_0021_APPEND, log)
    elif book == 'xingshichao':
        r = get('287')
        if r:
            replace_in_row_and_segs(r, X_287_OLD, X_287_NEW, log)
    elif book == 'nicao':
        r = get('47')
        if r:
            # 修正早期版本留下的「見本段末。），」
            replace_in_row_and_segs(r, '見本段末。），', '見本段末），', log)
            replace_in_row_and_segs(r, N_47_OLD, N_47_NEW, log)
            append_to_row_and_last_seg(r, N_47_APPEND, log)
    elif book == 'zhichi':
        r = get('10523')
        if r:
            replace_in_row_and_segs(r, Z_10523_OLD, Z_10523_NEW, log)
    elif book == 'jieshu':
        r = get('04c_卷一下之二_0037')
        if r:
            replace_in_row_and_segs(r, '詳見下條。）。', '詳見下條）。', log)
            replace_in_row_and_segs(r, J_0037_OLD, J_0037_NEW, log)
        r = get('04c_卷一下之二_0039')
        if r:
            replace_in_row_and_segs(r, J_0039_OLD, J_0039_NEW, log)
        r = get('15c_卷三下之三_0060')
        if r:
            replace_tail(r, J_0060_MARK, J_0060_NEW, log)

    if log:
        print('%s 改 %d 處' % (book, len(log)))
        for item in log:
            print('   ', item[0], item[1])
        all_log.append((book, log))
    else:
        print('%s 無需修改（已是最新）' % book)

    if log and not dry:
        with io.open(path, 'w', encoding='utf-8', newline='\n') as f:
            for r in rows:
                f.write(json.dumps(r, ensure_ascii=False) + '\n')
    return len(log)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--dry', action='store_true')
    a = ap.parse_args()

    if not a.dry:
        bdir = os.path.join(B, '_備份_定稿_before_yf111_20261220')
        if not os.path.isdir(bdir):
            os.makedirs(bdir)
        for book in ('yeshu', 'xingshichao', 'nicao', 'zhichi', 'jieshu'):
            src = os.path.join(B, '定稿', book + '.jsonl')
            dst = os.path.join(bdir, book + '.jsonl')
            if not os.path.exists(dst):
                shutil.copy2(src, dst)

    all_log = []
    total = 0
    for book in ('yeshu', 'xingshichao', 'nicao', 'zhichi', 'jieshu'):
        total += fix_book(book, a.dry, all_log)
    print('合計 %d 處%s' % (total, '（dry-run）' if a.dry else ''))


if __name__ == '__main__':
    main()
