# -*- coding: utf-8 -*-
"""前二十餘輪總整理後續修正（2026-12-20，yf112）。

只改 `translation`（row 與 segments 同步），不動受底本座標保護的 `source`。
冪等：重複執行不重複套用。
"""
import io
import json
import os

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FIXED = 0


def rows_of(book):
    p = os.path.join(B, '定稿', book + '.jsonl')
    return [json.loads(x) for x in io.open(p, encoding='utf-8')]


def save(book, rows):
    p = os.path.join(B, '定稿', book + '.jsonl')
    tmp = p + '.tmp'
    with io.open(tmp, 'w', encoding='utf-8', newline='\n') as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + '\n')
    os.replace(tmp, p)


def fix_row_seg_gap(book, key, log):
    """row translation = seg0 + '\\n\\n' + seg1；把換行還原到 seg0，讓 join 與 row 一致。"""
    global FIXED
    rows = rows_of(book)
    hit = False
    for r in rows:
        if str(r.get('key')) != key:
            continue
        segs = r.get('segments') or []
        if len(segs) != 2:
            continue
        tr = r.get('translation') or ''
        a, b = (segs[0].get('translation') or ''), (segs[1].get('translation') or '')
        # 只保留 seg0 末尾恰好兩個換行；重複執行會把多餘換行收回，真正冪等。
        base = a.rstrip('\n')
        if tr == base + '\n\n' + b:
            if a != base + '\n\n':
                segs[0]['translation'] = base + '\n\n'
                hit = True
        elif tr == a + b:
            hit = True
    if hit:
        save(book, rows)
        FIXED += 1
        log.append('%s %s：row/segments 換行對齊' % (book, key))


def normalize_display_parens(book, log):
    """顯示層半形括號 → 全角；source（底本）不動，CBETA 組字式不動。"""
    import re
    global FIXED
    rows = rows_of(book)
    pat = re.compile(r'\(([^)]{2,20})\)', re.S)
    hit = 0
    for r in rows:
        key = str(r.get('key'))
        for obj in [r] + list(r.get('segments') or []):
            old = obj.get('display_source') or ''
            new = pat.sub(lambda m: '（' + m.group(1) + '）', old)
            if new != old:
                obj['display_source'] = new
                hit += 1
        # 義鈔翻译层若有半形括號也統一（排除 CBETA 組字式）
        if book == 'yichao':
            old = r.get('translation') or ''
            new = pat.sub(lambda m: '（' + m.group(1) + '）', old)
            if new != old and '[月*' not in old:
                r['translation'] = new
                hit += 1
            for s in r.get('segments') or []:
                old = s.get('translation') or ''
                new = pat.sub(lambda m: '（' + m.group(1) + '）', old)
                if new != old and '[月*' not in old:
                    s['translation'] = new
                    hit += 1
    if hit:
        save(book, rows)
        FIXED += hit
        log.append('%s 顯示層半形括號 %d 處' % (book, hit))


# ── A4 譯名／專名異體統一 ─────────────────────────────────
TERM_RULES = [
    ('《毗尼母經》', '《毘尼母經》'), ('《毗尼母論》', '《毘尼母經》'),
    ('《毘尼母論》', '《毘尼母經》'), ('《母論》', '《毘尼母經》'),
    ('《薩婆多毗尼毗婆沙》', '《薩婆多論》'), ('《薩婆多毘尼毘婆沙》', '《薩婆多論》'),
    ('《多論》', '《薩婆多論》'),
    ('《律二十二明了論》', '《明了論》'), ('《了論》', '《明了論》'),
    ('《善見律毗婆沙》', '《善見律毘婆沙》'), ('《善見律》', '《善見律毘婆沙》'),
    ('《善見》', '《善見律毘婆沙》'), ('《見論》', '《善見律毘婆沙》'),
    ('《雜阿毘曇心論》', '《雜心論》'), ('《雜阿毗曇心論》', '《雜心論》'),
    ('毗尼', '毘尼'), ('毗婆沙', '毘婆沙'), ('毗曇', '毘曇'),
    ('毗奈耶', '毘奈耶'), ('毗盧', '毘盧'), ('鬬', '鬪'),
]


def _rep_terms(t, old, new, ctx=14):
    """替換譯名；若新名稱已在前後文出現（解釋性括注），跳過以免重複。"""
    out, pos, n = [], 0, 0
    while True:
        i = t.find(old, pos)
        if i < 0:
            out.append(t[pos:])
            break
        if new in t[max(0, i - ctx):i] or new in t[i + len(old):i + len(old) + ctx]:
            out.append(t[pos:i + len(old)])
        else:
            out.append(t[pos:i]); out.append(new)
            n += 1
        pos = i + len(old)
    return ''.join(out), n


def unify_terms(book, log):
    global FIXED
    rows = rows_of(book)
    hit = 0
    for r in rows:
        for obj in [r] + list(r.get('segments') or []):
            t = obj.get('translation') or ''
            o = t
            for old, new in TERM_RULES:
                t, _ = _rep_terms(t, old, new)
            if t != o:
                obj['translation'] = t
                hit += 1
    if hit:
        save(book, rows)
        FIXED += hit
        log.append('%s 譯名／異體統一 %d 欄' % (book, hit))


# ── A5/A7 按語補入 ─────────────────────────────────
NOTES = [
    ('jieshu', '01a_卷一上之一_0008', '𩰖即「鬪」，異體字，指鬪諍。'),
    ('jieshu', '02c_卷一上之二_0019', '𩰖即「鬪」，異體字，指鬪戰。'),
    ('jieshu', '11b_卷三上之二_0010', '𦙄即「胸」，任𦙄臆即任意逞其胸臆。'),
    ('jieshu', '12b_卷三上之三_0015', '𨤲即「釐」，十毫為釐，此處為長度單位。'),
    ('jieshu', '14c_卷三下之二_0032', '底本作「毳𮖢」，《四分律》與《含注戒本》原作「毳莊」，《行事鈔》作「毳裝」，《資持記》釋為細羊毛裘；「𮖢」係字形訛變或異體。'),
    ('jieshu', '14b_卷三下之二_0062', '𧙕即「襪」，底本異體字。'),
    ('nicao', '529', '𦙄即「胸」，推𦙄哭即推胸而哭。'),
    ('yichao', '178', '𩰖即「鬪」，諍是鬪亂，故須滅之。'),
    ('yichao', 'GAP25', '𩰖即「鬪」；「二人同競名𩰖，徒黨相助名諍」。'),
    ('xingshichao', '1131', '𮒂音蕤（ㄖㄨㄟˊ），果名，即下文「儒佳反」者。'),
    ('zhichi', '13710', '𮒂音蕤（ㄖㄨㄟˊ），其果味甘，出北方。'),
    ('jieshu', '11a_卷三上之二_0061', '疏文標「六緣成犯」，X0714 原典實只列五緣；據《行事鈔》及《南山律學辭典》，所缺第六緣為「領受，便犯」。'),
    ('jieshu', '14c_卷三下之二_0057', '記文「令淨人賞」之「賞」實為「掌」（保管）之訛，對照 14c_0053 原文正作「勅淨人使掌之」。'),
    ('jieshu', '13b_卷三下之一_0024', '「中分勢分一尺五寸」係假設兩界相距極近（如三尺）時各分一半之例；原本勢分為十三步，與此不同。'),
    ('jieshu', '13a_卷三下之一_0016', '疏文作「鳥知其雌雄」，記文引《詩經》作「烏之雌雄」，「鳥」「烏」形近，譯文並存兩讀。'),
    ('jieshu', '13a_卷三下之一_0019', '「七樹中間六十三步」為《僧祇律》算法；另依《善見律毘婆沙》八樹七間為五十八步四尺八寸，兩算法不同。'),
    ('jieshu', '14b_卷三下之二_0055', '記文末「如注所引『得已成者斧』」在 X0714 底本即截斷，非漏抄。'),
    ('jieshu', '12b_卷三上之三_0031', '兩條同舉「如暗中施者」：一為暗中觸身，一為暗中既不見亦不觸而但作意受，情形不同。'),
    ('jieshu', '11b_卷三上之二_0035', '律文與註文作「憂婆私」，疏文及白話作「優婆私」；「憂」通「優」，為譯寫異字。'),
    ('jieshu', '19d_卷四下之一_0072', '記文「下一句不同分」之「同」疑指「不同眾分」，或為「可」之訛，存疑。'),
    ('jieshu', '12a_卷三上之三_0031', '記文「滿尺六也」只言長；兼廣八寸，詳見下文周尺算法段。'),
    ('jieshu', '14b_卷三下之二_0047', '記文說「挫」字合作「剉」，而前段原文註文已作「剉」，属版本與註釋不一致。'),
    ('jieshu', '12b_卷三上之三_0016', '周尺長一尺六寸、廣八寸；唐尺以一寸二分為寸，精算為 13.33 寸與 6.67 寸，疏文「一尺三寸二分、六寸六分強」為道宣當時略算。'),
    ('jieshu', '08d_卷二下之一_0003', '「婆求河」又作「婆裘河」（見本卷〈異時〉段及《資持記》釋大妄語戒處），譯寫異字，指同一處。'),
    ('jieshu', '08d_卷二下之一_0038', '「婆裘河」又作「婆求河」（見本卷〈大妄語戒〉因緣段），譯寫異字，指同一處。'),
    ('zhichi', '11733', '「婆求河」又作「婆裘河」（見《戒疏》大妄語戒因緣段），譯寫異字，指同一處。'),
    ('xingshichao', '203', '《四分律》實列十八＋七＋三＝二十八種，《濟緣記》《簡正記》等古記有二十七／二十八之異；譯文依底本「二十七」，並存異說。'),
    ('xingshichao', 'GAP04', '此處十種非法以「若僧不和」為前提；〔婆羅門面前〕等夾注標明處所，部分場合合併算一項，故條目看似多於十。'),
    ('xingshichao', '341', '上引《大集經》卷二十九〈護法品〉，今《大正藏》六十卷本作卷二十四；此處卷三十一〈護法品〉亦應對照，兩處卷次依所用藏本不同而異。'),
]

# A12：業疏卷四 p.4 引文內的版本校語移到段末按語。
QUOTE_REWRITE = [
    ('蓄持三衣就足夠了（大正藏本作「二衣」，宋、元、明、宮諸本及《四分律》本律、南山宗疏記皆作「三衣」），不得超過。」',
     '蓄持三衣就足夠了，不得超過。」（按：大正藏本作「二衣」，宋、元、明、宮諸本及《四分律》本律、南山宗疏記皆作「三衣」。）'),
]

# 內部條號不可出現在譯文（canonical_guard 會攔）；把初版按語改寫為可讀描述。
NOTE_REWRITE = [
    ('「婆求河」又作「婆裘河」（見 08d_0038、zhichi 11733）',
     '「婆求河」又作「婆裘河」（見本卷〈異時〉段及《資持記》釋大妄語戒處）'),
    ('「婆裘河」又作「婆求河」（見 08d_0003）',
     '「婆裘河」又作「婆求河」（見本卷〈大妄語戒〉因緣段）'),
    ('「婆求河」又作「婆裘河」（戒疏 08d_0038）',
     '「婆求河」又作「婆裘河」（見《戒疏》大妄語戒因緣段）'),
    ('詳見 12b_0016', '詳見下文周尺算法段'),
    ('；13a_0020／13b_0010 依', '；另依'),
    ('0047 記文說「挫」字合作「剉」，而 0043 原文註文已作「剉」',
     '記文說「挫」字合作「剉」，而前段原文註文已作「剉」'),
    ('對照 14c_0053 原文正作「勅淨人使掌之」',
     '對照前文「勅淨人使掌之」原文正作「掌」'),
]


def add_note(book, key, note, log):
    global FIXED
    rows = rows_of(book)
    hit = False
    for r in rows:
        if str(r.get('key')) != key:
            continue
        marker = note[:6]
        t = r.get('translation') or ''
        if marker not in t:
            r['translation'] = t + '\n\n（按：' + note + '）'
            segs = r.get('segments') or []
            if segs:
                segs[-1]['translation'] = (segs[-1].get('translation') or '') + '\n\n（按：' + note + '）'
            hit = True
    if hit:
        save(book, rows)
        FIXED += 1
        log.append('%s %s：補按語' % (book, key))


# ── A6 校按打架措辭 ────────────────────────────────
JIAOAN_KEYS = [
    ('jieshu', '19d_卷四下之一_0064'), ('jieshu', '11b_卷三上之二_0034'),
    ('jieshu', '11c_卷三上之二_0055'), ('jieshu', '14a_卷三下之一_0024'),
    ('jieshu', '15a_卷三下之三_0045'), ('jieshu', '15a_卷三下之三_0051'),
]


def reword_jiaoan(book, key, log):
    global FIXED
    rows = rows_of(book)
    hit = False
    for r in rows:
        if str(r.get('key')) != key:
            continue
        for obj in [r] + list(r.get('segments') or []):
            t = obj.get('translation') or ''
            o = t
            t = t.replace('底本誤作', '異本原作').replace('《續藏經》本誤作', '《續藏經》本原作')
            t = t.replace('刻本作', '刻本或作').replace('今徑正為', '定稿徑正為')
            if t != o:
                obj['translation'] = t
                hit = True
    if hit:
        save(book, rows)
        FIXED += 1
        log.append('%s %s：校按措辞改為異本原作' % (book, key))


def normalize_notes(log):
    """把已寫入的內部條號按語改寫為可讀描述（守門不允許譯文出現條號）。"""
    global FIXED
    for b in ('jieshu', 'zhichi'):
        rows = rows_of(b)
        hit = 0
        for r in rows:
            for obj in [r] + list(r.get('segments') or []):
                t = obj.get('translation') or ''
                o = t
                for old, new in NOTE_REWRITE:
                    t = t.replace(old, new)
                if t != o:
                    obj['translation'] = t
                    hit += 1
        if hit:
            save(b, rows)
            FIXED += hit
            log.append('%s 內部條號按語改寫 %d 欄' % (b, hit))


def fix_quote_note(log):
    global FIXED
    rows = rows_of('yeshu')
    hit = 0
    for r in rows:
        if str(r.get('key')) != '18a_卷四之一_0008':
            continue
        for obj in [r] + list(r.get('segments') or []):
            t = obj.get('translation') or ''
            o = t
            for old, new in QUOTE_REWRITE:
                t = t.replace(old, new)
            if t != o:
                obj['translation'] = t
                hit += 1
    if hit:
        save('yeshu', rows)
        FIXED += hit
        log.append('yeshu 18a_0008：版本校語移出引號')


def main():
    log = []
    normalize_notes(log)
    fix_quote_note(log)
    for book, key in [
        ('jieshu', '18c_卷四上之三_0033'),
        ('jieshu', '19d_卷四下之一_0026'),
        ('yeshu', '21a_卷四之四_0023'),
    ]:
        fix_row_seg_gap(book, key, log)
    for book in ('jieshu', 'nicao', 'yichao'):
        normalize_display_parens(book, log)
    for book in ('jieshu', 'yeshu', 'xingshichao', 'zhichi', 'nicao', 'yichao'):
        unify_terms(book, log)
    for book, key, note in NOTES:
        add_note(book, key, note, log)
    for book, key in JIAOAN_KEYS:
        reword_jiaoan(book, key, log)
    print('\n'.join(log) if log else '（無變動）')
    print('yf112 處理 %d 處' % FIXED)


if __name__ == '__main__':
    main()
