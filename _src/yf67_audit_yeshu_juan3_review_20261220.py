# -*- coding: utf-8 -*-
"""yf67：業疏卷三 _REVIEW_new_34~37 逐項審計（只讀，不改定稿）。"""
import io
import json
import os
import re
from collections import Counter, defaultdict

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(B, '定稿', 'yeshu.jsonl')
rows = [json.loads(x) for x in io.open(P, encoding='utf-8') if x.strip()]

GROUPS = [
    ('結構-內部ID', r'(?<![0-9A-Za-z_])\d+[ab]_\d+(?![0-9A-Za-z_])'),
    ('結構-雙羯磨標籤', r'【羯磨文】\s*【羯磨文】'),
    ('結構-重複夾註-四無畏', r'佛言我說聖道能出世間若人言是道不能盡苦者亦無微畏'),
    ('結構-重複夾註-論語', r'言人性若此不復更教也'),
    ('結構-重複夾註-十受', r'舊云十受中除三語八敬者非'),
    ('結構-重複夾註-膝下', r'膝下謂孩幼之時比及年長則日加尊嚴能致敬於父母'),
    ('結構-重複夾註-舊醫', r'或可故業即輪王十善涅槃所謂舊醫舊戒之例'),
    ('結構-重複按語-見具', r'造善見三業|雖具三業'),
    ('結構-漏引號重譯', r'尼戒見於單提中|意思是：如果比丘尼'),
    ('字面-牛呵', r'牛呵|呵，音詩|噍才笑反爵也'),
    ('字面-捷犍', r'非生捷妬|生捷|捷妬|但無捷|無捷'),
    ('字面-切利天', r'切利天'),
    ('字面-即入八戒', r'即入八戒'),
    ('字面-出家在家五戒', r'出家在家士女所受五戒|初、就在家士女五戒所獲多少'),
    ('字面-二根連寫', r'二根二道合道小大小便常漏涕唾常出'),
    ('字面-比丘尼漏字', r'她就不再是比丘，不再是釋種女|成比丘。|成比丘法'),
    ('字面-前二戒分提', r'前二戒分提，是威儀之首'),
    ('系統-偏該周法界等', r'所受偏周法界|皆偏生境|為通偏也|欺妄偏者|緣境則偏該十界|那云偏境行慈|偏色心也|二、偏該生境|偏法界境|惡偏法界|還偏法界|偏緣法界|四皆偏眾生境|發心偏境|可偏發故|一切境即偏眾生界|以戒善隨偏|「隨偏」非局狹|偏緣中初科|普偏生境|不偏境|偏周生境|縱令偏斷|戒須偏緣一切境|「亘」，偏也|祖師字法偏'),
    ('系統-昆毘', r'昆尼|昆曇|阿昆曇'),
    ('字面-網緣', r'網緣通局'),
    ('字面-鈔行', r'善作故名鈔行|鈔行'),
    ('字面-覡', r'覡'),
    ('字面-紗玄', r'紗玄'),
    ('字面-已己越減', r'顯已|越減|疑當作「已」'),
    ('字面-去著靡', r'去著靡|貪著與奢靡'),
    ('譯文-約束', r'約束'),
    ('校音-武亘', r'武亘反|ㄇㄥˊ|ㄇㄥˋ'),
    ('譯文-食時辰時', r'食時|辰時'),
    ('字面-劉勰括注', r'劉勰（原文作|劉勰'),
    ('系統-贏', r'贏'),
    ('字面-曰作日', r'二日阿濕卑|三日摩訶摩南|四日婆提|五日婆敷|鬱單日'),
    ('字面-頞隀', r'頞隀'),
    ('字面-䟦', r'䟦'),
    ('校記-不接威儀', r'不接威儀|不按威儀'),
    ('校記-魔摩', r'注中魔字寫誤|摩者，母也'),
    ('字面-思種通慧', r'思種通慧|通慧僧錄'),
    ('字面-昧已', r'小機昧已'),
    ('譯文-善惡報順序', r'成就善報、惡報'),
    ('譯文-成為菩提本', r'成為無上菩提本'),
    ('字面-水涸月', r'水不涸月'),
    ('字面-通指三問', r'則通指三；問|則通指三問'),
    ('譯文-措辭', r'本宗旨|要期期限'),
    ('體例-薰', r'薰'),
    ('體例-恒', r'恒'),
    ('體例-毗', r'毗'),
    ('體例-注', r'注'),
    ('體例-半形括號', r'\(|\)'),
]

FIELDS = ('display_source', 'translation')


def field_text(r, f):
    parts = [r.get(f) or '']
    parts.extend(s.get(f) or '' for s in (r.get('segments') or []))
    return '\n'.join(parts)


def ctx(text, m, width=24):
    a = max(0, m.start() - width)
    b = min(len(text), m.end() + width)
    return text[a:b].replace('\n', '⏎')


j3 = [r for r in rows if (r.get('vol') or '') == '卷三']
print('yeshu 總列 %d；卷三 %d' % (len(rows), len(j3)))
print('--- 命中統計（卷三；display_source/translation）---')
for name, pat in GROUPS:
    rx = re.compile(pat)
    hits = []
    for r in j3:
        for f in FIELDS:
            text = field_text(r, f)
            for m in rx.finditer(text):
                hits.append((r['key'], f, ctx(text, m)))
    print('%-24s %4d' % (name, len(hits)))
    for key, f, c in hits[:3]:
        print('    %s [%s] %s' % (key, f, c))

print('\n--- 全書結構命中（不受卷三限制）---')
for name in ('結構-內部ID', '結構-雙羯磨標籤', '系統-贏', '系統-昆毘', '字面-䟦'):
    pat = dict((n, p) for n, p in GROUPS)[name]
    rx = re.compile(pat)
    hits = []
    for r in rows:
        for f in FIELDS:
            text = field_text(r, f)
            for m in rx.finditer(text):
                hits.append((r['key'], r.get('vol'), f, ctx(text, m)))
    print('%-24s %4d' % (name, len(hits)))
    for key, vol, f, c in hits[:5]:
        print('    %s %s [%s] %s' % (key, vol, f, c))

print('\n--- 卷三完全重複原文/顯示原文列 ---')
for field in ('source', 'display_source'):
    d = defaultdict(list)
    for r in j3:
        v = (r.get(field) or '').strip()
        if v:
            d[v].append(r['key'])
    dups = [(v, ks) for v, ks in d.items() if len(ks) > 1]
    print('%s 重複組 %d' % (field, len(dups)))
    for v, ks in dups[:20]:
        print('    %s | %s | %s' % (' / '.join(ks[:6]), len(ks), v[:80].replace('\n', '⏎')))

print('\n--- 卷三 key / chunk 分布 ---')
print(Counter((r.get('vol'), r.get('chunk')) for r in j3).most_common())
