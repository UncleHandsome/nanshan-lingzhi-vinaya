# -*- coding: utf-8 -*-
"""yf20：為 yf16/yf17/yf19 新補列補上句讀（只加標點，不動漢字序列）。"""
import io
import json
import os
import re

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HAN = re.compile(r'[\u4e00-\u9fff]')


def han(s):
    return ''.join(HAN.findall(s or ''))


def load(p):
    with io.open(p, encoding='utf-8') as f:
        return [json.loads(x) for x in f if x.strip()]


def dump(p, rows):
    with io.open(p, 'w', encoding='utf-8', newline='\n') as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + '\n')


def punct_list(src, head, tail='。'):
    """把「一X戒二Y戒…」轉成「一、X戒；二、Y戒；…」。"""
    items = []
    i = 0
    while i < len(src):
        j = src.index('戒', i) + 1
        items.append(src[i:j])
        i = j
    out = []
    for it in items:
        m = re.match(r'^[一二三四五六七八九十百]+', it)
        num = m.group(0)
        out.append('%s、%s' % (num, it[m.end():]))
    return head + '：' + '；'.join(out) + tail


FIX = {
    'yeshu': {
        0: '四分律刪補隨機羯磨疏。南山三大部之三業疏　唐道宣律師撰　宋元照律師述記　四卷。底本卍新纂大日本續藏經第冊。',
        28718: '四分律刪補隨機羯磨疏濟緣記卷一之三。集法緣成篇第一。集法緣成篇第一。',
        80771: '四分律刪補隨機羯磨疏濟緣記卷二之一。大宋餘杭郡沙門釋元照述。四分律刪補隨機羯磨疏卷第二。'
               '大唐沙門釋道宣於終南山豐德寺撰。',
        100684: '初中：夫機教相因，同諸藥病；凡情易結，聖意開之。故此三小興，唯在難。文列「僧不和合或不同意者」，'
                '並是人難，不合作法，故開別結，以副情願，意可見也。',
        121337: '四分律刪補隨機羯磨疏濟緣記卷二之四。諸戒受法篇第三。諸戒受法篇第三。釋受法篇。',
        152952: '四分律刪補隨機羯磨疏濟緣記卷三之一。大宋餘杭郡沙門釋元照述。四分律刪補隨機羯磨疏卷第三。'
                '大唐沙門釋道宣於終南山豐德寺撰。',
        248755: '四分律刪補隨機羯磨疏濟緣記卷四之一。大宋餘杭沙門元照述。衣藥受淨篇第四。四分律刪補隨機羯磨疏卷第四。',
        278646: '四分律刪補隨機羯磨疏濟緣記卷四之三。諸眾安居法篇第六。諸眾安居法篇第六。釋安居篇。',
        307940: '四分律刪補隨機羯磨疏濟緣記卷四之五。懺六聚法篇第九。懺六聚法篇第九。',
    },
    'jieshu': {
        2673: None,
        3343: None,
        196644: '四分律含注戒本疏行宗記卷三上之一。大宋餘杭沙門元照述。疏：四分律含注戒本疏卷第三。'
                '疏：終南大一山沙門釋道宣撰。律。',
    },
}


def main():
    for book in ('yeshu', 'jieshu'):
        p = os.path.join(B, '定稿', book + '.jsonl')
        rows = load(p)
        n = 0
        for r in rows:
            a = r['raw_start']
            if a not in FIX[book]:
                continue
            if book == 'jieshu' and a == 2673:
                src = punct_list(r['source'].replace('十單提法','',1), '十單提法')
            elif book == 'jieshu' and a == 3343:
                src = punct_list(r['source'].replace('百眾學法','',1), '百眾學法')
            else:
                src = FIX[book][a]
            assert han(src) == han(r['source']), (book, a, han(src), han(r['source']))
            r['source'] = src
            r['display_source'] = src
            r['segments'][0]['source'] = src
            r['segments'][0]['display_source'] = src
            n += 1
        dump(p, rows)
        print(book, 'fixed', n, 'rows', len(rows))


if __name__ == '__main__':
    main()
