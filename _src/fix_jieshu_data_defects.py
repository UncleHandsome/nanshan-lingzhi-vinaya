# -*- coding: utf-8 -*-
"""戒疏定稿資料層缺陷修正（2027-01-02）。

只改 label／translation／display_source，絕不改 source／raw_start／raw_end，
故 han(source) == 底本切片、raw 單調不重疊兩項守門不變。

依據：兩份戒疏稽核報告（p001–p004、p006–p008）中可確證、且不需更動
底本座標即可根治的項目；原典既有出入（科判名目、計數、底本誤刻）一律不改。
"""
import io
import json
import os

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(B, '定稿', 'jieshu.jsonl')

# (key, 段號, 欄位, 新值)
LABELS = [
    ('00_卷首_0001-g180872', 0, 'label', '註文'),      # 愛染汙心。＝含注戒本註文
    ('00_卷首_0001-g205398', 0, 'label', '註文'),      # 如上所說。＝註文
    ('00_卷首_0001-g148414', 0, 'label', '律文'),      # 三、大殺戒。＝戒本戒目
    ('00_卷首_0001-g280219', 0, 'label', '律文'),      # 二十、販賣戒。＝戒本戒目
    ('00_卷首_0001-g266101', 0, 'label', '說明'),      # 「僧戒。」＝底本訛字殘片
    ('19b_卷四下之一_0009-g366631', 0, 'label', '說明'),  # 「皃」＝異體字校記殘片
    ('14a_卷三下之二_0061', 0, 'label', '疏文'),       # 律但明奪，餘諸類解。＝道宣疏文
]

TRANSLATIONS = [
    # 譯者按語誤校：尼結夷屬第二摩觸戒；第一漏失戒比丘尼本犯波逸提，底本無訛。
    ('09b_卷二下之二_0010', 0, 'translation',
     '若作了弄陰的加行而沒有出精，犯偷蘭遮。比丘之間彼此教唆弄陰出精：若對方出精，教唆的比丘犯偷蘭遮；若沒有出精，犯突吉羅。比丘尼（若自犯弄陰失精）犯波逸提。下三眾（自犯）犯突吉羅。不犯的情形是：一切沒有出精意圖的情況。'),
    # 「四、功用者。」漏譯（已併入下一段開頭，仍須補回本段以逐段對讀）。
    ('02a_卷一上之二_0028', 0, 'translation',
     '第四、功用。'),
    # 白話括注錯解科判：本戒無「四、闕緣」科。
    ('12a_卷三上之三_0002', 0, 'translation',
     '第一，畜長衣過限戒，分為四個大綱來解釋，體例與前面各戒相同。\n'),
    # 白話混入原文所無的註釋句（「中間須能讓草車迴轉」為註文，非律文譯文）。
    ('00_卷首_0001-g196464', 0, 'translation',
     '「（於）無妨處。」'),
    # 底本重出／訛字殘片：白話明說，不逕改底本。
    ('00_卷首_0001-g266101', 0, 'translation',
     '（按：底本此處重出「僧戒」二字，承前「第九勸二居士增衣價戒」而訛，今存底本原貌。）'),
]


def main():
    rows = [json.loads(l) for l in io.open(P, encoding='utf-8')]
    idx = {r['key']: r for r in rows}
    n = 0
    for key, si, field, val in LABELS + TRANSLATIONS:
        r = idx[key]
        seg = r['segments'][si]
        if field == 'label':
            seg['label'] = val
            if len(r['segments']) == 1:
                r['label'] = val
        else:
            seg[field] = val
            if len(r['segments']) == 1:
                r[field] = val
        n += 1
    with io.open(P, 'w', encoding='utf-8', newline='\n') as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + '\n')
    print('戒疏定稿資料層修正 %d 處（label %d／translation %d）' %
          (n, len(LABELS), len(TRANSLATIONS)))


if __name__ == '__main__':
    main()
