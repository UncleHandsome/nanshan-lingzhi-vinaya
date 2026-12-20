# -*- coding: utf-8 -*-
"""拾毗尼義鈔新增兩輪 REVIEW 源頭修正（yf101）。

處理 _REVIEW_new_58~59.txt。大多數系統性錯字在現行定稿已修好，本輪只修殘留：
  1. CBETA 缺字組字式改為可讀顯示＋按語（source 保留底本）。
  2. 綿𢶀按語補充 CBETA 組字式與「綿絣」釋義。
  3. 有問無答、觀軍宿戒界限、不應爾如法治、三十捨墮門數等按語／譯法。
  4. 附錄標籤與譯法、案→按、半形括號、跨類重複按語、問縷／犯提短註。
  5. 五大部序次：義鈔之四、尼鈔之五（同步兩書translation）。

不重出 Word/PDF/網站/打包/離線版。
"""
import io
import json
import os

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
YC = os.path.join(B, '定稿', 'yichao.jsonl')
NC = os.path.join(B, '定稿', 'nicao.jsonl')


def load(path):
    return [json.loads(x) for x in io.open(path, encoding='utf-8') if x.strip()]


def save(path, rows):
    with io.open(path, 'w', encoding='utf-8', newline='\n') as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + '\n')


def apply_text(r, old, new, fields=('source', 'display_source', 'translation')):
    n = 0
    for fld in fields:
        v = r.get(fld) or ''
        if old in v:
            r[fld] = v.replace(old, new)
            n += 1
    for s in (r.get('segments') or []):
        for fld in fields:
            v = s.get(fld) or ''
            if old in v:
                s[fld] = v.replace(old, new)
                n += 1
    return n


def expect(n, want, what):
    if n != want:
        raise SystemExit('修正次數不符：%s 期待 %d，實得 %d' % (what, want, n))


def main():
    yrows = load(YC)
    yidx = {r['key']: i for i, r in enumerate(yrows)}

    # 1. 五大部序次：義鈔為第四，尼鈔為第五。
    r = yrows[yidx['1']]
    expect(apply_text(r, '南山五大部之五', '南山五大部之四', ('source', 'display_source')),
           4, 'yichao 五大部序次顯示')
    expect(apply_text(r, '第五部', '第四部', ('translation',)),
           2, 'yichao 五大部序次譯文')

    nrows = load(NC)
    nidx = {r['key']: i for i, r in enumerate(nrows)}
    expect(apply_text(nrows[nidx['1']], '第四部', '第五部', ('translation',)),
           2, 'nicao 五大部序次譯文')

    # 2. p.100 CBETA 缺字組字式：source 保留底本，顯示層改可讀文字，譯文加按語。
    r = yrows[yidx['138']]
    expect(apply_text(r, '脚[月*(臣-巨)*辛]', '脚跟劈裂', ('display_source',)),
           2, 'CBETA 組字式顯示層可讀化')
    expect(apply_text(
        r,
        '答：所謂病，是指腳跟劈裂之類的病；因為',
        '答：所謂病，是指腳跟劈裂之類的病（按：底本此字作CBETA組字式「[月*(臣-巨)*辛]」，'
        '《善見律》釋為「脚破沙土入中，不能行」，故白話依義譯）；因為',
        ('translation',)),
        2, 'CBETA 組字式按語')

    # 3. p.58 綿𢶀按語補充組字式與「綿絣」釋義。
    r = yrows[yidx['82']]
    expect(apply_text(
        r,
        '（續藏本作「綿𢶀」，依《行事鈔》「線絣裁割」校改）',
        '（按：底本作「綿𢶀」，即 CBETA 組字式「綿[打-丁+迸]」，也就是「綿絣」；'
        '依《行事鈔》「線絣裁割」校改）',
        ('translation',)),
        2, '綿𢶀按語補充')

    # 4. p.53 有問無答：保留底本，加按語提醒。
    r = yrows[yidx['76']]
    expect(apply_text(
        r,
        '問：如果是這樣，為什麼畜存七日藥罪也重，食用不淨藥罪也輕，穿用白色衣罪也重呢？',
        '問：如果是這樣，為什麼畜存七日藥罪也重，食用不淨藥罪也輕，穿用白色衣罪也重呢？'
        '（按：底本此問下未見答文，逕接「更問」，疑原闕，譯文仍照底本保留。）',
        ('translation',)),
        2, '有問無答按語')

    # 5. p.84–85 觀軍宿戒界限。
    r = yrows[yidx['117']]
    expect(apply_text(
        r,
        '後來依因緣開許留宿二、三夜（至第三夜明相未出前），另立的戒文規定超過三夜才犯；',
        '後來依因緣開許留宿二、三夜（即第三夜明相未出前皆可，第三夜明相出後乃犯），'
        '另立的戒文規定滿三夜才犯；',
        ('translation',)),
        2, '觀軍宿戒界限')

    # 6. p.28 「不應爾如法治」保留整體譯法。
    r = yrows[yidx['GAP15-1']]
    expect(apply_text(r, '「不應爾」、「如法治」', '「不應爾，如法治」', ('translation',)),
           2, '不應爾如法治整體譯法')

    # 7. 三十捨墮總標二門而另有第三門：補按語。
    r = yrows[yidx['67']]
    expect(apply_text(
        r,
        '現在將要講解三十條捨墮戒，先簡略地列出兩個門類。',
        '現在將要講解三十條捨墮戒，先簡略地列出兩個門類。'
        '（按：底本總標「略存二門」，其後卻另有「第三隨難別解者」；'
        '與〈眾學〉總標「略存四門」而缺第四標目同類，係原文門數與標目未盡相符，譯文仍照底本保留。）',
        ('translation',)),
        2, '三十捨墮門數按語')

    # 8. 附錄標題與譯法。
    r = yrows[yidx['185']]
    r['label'] = '跋文'
    for s in (r.get('segments') or []):
        s['label'] = '跋文'
    expect(apply_text(
        r,
        'No. 747-B：新羅國寄還《義鈔》時所附的書信。',
        '附錄：No. 747-B〈新羅國寄還書〉——新羅國寄還《義鈔》時所附的書信。',
        ('translation',)),
        2, 'No.747-B 附錄譯法')

    r = yrows[yidx['189']]
    r['label'] = '說明'
    for s in (r.get('segments') or []):
        s['label'] = '說明'
    expect(apply_text(r, '唐代法寶律師所加的批語。', '附錄：唐代法寶律師所加的批語。', ('translation',)),
           2, '法寶律師批附錄譯法')

    # 9. 抄寫題記方括號校補說明。
    r = yrows[yidx['188']]
    expect(apply_text(
        r,
        '專門負責檢核校對與抄寫的東泉寺沙門〔玄靈〕。',
        '專門負責檢核校對與抄寫的東泉寺沙門〔玄靈〕。（按：〔玄靈〕為底本以方括號校補之人名。）',
        ('translation',)),
        2, '玄靈校補按語')

    # 10. 案：→按：，半形括號→全形。
    r = yrows[yidx['154']]
    expect(apply_text(r, '〔案：', '〔按：', ('translation',)), 2, '案改按')

    r = yrows[yidx['66']]
    expect(apply_text(r, '(云云)', '（云云）', ('source', 'display_source')), 4, '云云全形括號')

    # 11. 三處短註：跨類重複、問縷、犯提省稱。
    r = yrows[yidx['60']]
    expect(apply_text(
        r,
        '眾學法中以飯覆羹、在生草上與淨水中大小便涕唾戒——這些都屬於偷盜的一類。',
        '眾學法中以飯覆羹、在生草上與淨水中大小便涕唾戒（按：底本此處作「艸淨水」，'
        '下列殺類又作「淨艸水」，兩處文字互倒而白話相同；係照《義鈔》原引文並列，譯文仍依底本）'
        '——這些都屬於偷盜的一類。',
        ('translation',)),
        2, '艸淨水／淨艸水按語')

    r = yrows[yidx['100']]
    expect(apply_text(
        r,
        '問：勸織師這條戒，損害的是居士的縷線；它與前面勸一位、兩位居士求增縷線的戒有什麼不同，而要另外制立這一條呢？\n答：',
        '問：勸織師這條戒，損害的是居士的縷線；它與前面勸一位、兩位居士求增縷線的戒有什麼不同，'
        '而要另外制立這一條呢？（按：底本作「問縷」，即求索絮縷，令居士增縷線；'
        '「問」為求請之義，非問答之問。）\n答：',
        ('translation',)),
        2, '問縷短註')

    r = yrows[yidx['105']]
    expect(apply_text(
        r,
        '問：把施主已答應布施給僧眾的物品轉迴給自己，犯捨墮；為什麼',
        '問：把施主已答應布施給僧眾的物品轉迴給自己，犯捨墮'
        '（按：底本「犯提」之「提」為尼薩耆波逸提／捨墮的省稱，非九十單提）；為什麼',
        ('translation',)),
        2, '犯提省稱短註')

    save(YC, yrows)
    save(NC, nrows)
    print('已寫入 %s（%d 列）與 %s（%d 列）' % (YC, len(yrows), NC, len(nrows)))


if __name__ == '__main__':
    main()
